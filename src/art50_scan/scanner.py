"""One site, one page load, read-only.

What this module may do on a site: fetch robots.txt, load the homepage once, wait
for it to settle, read the DOM and frames, click a known vendor's launcher to
reveal its greeting, and take one screenshot cropped to the widget.

What it never does: type, press keys, fill or submit a form, click a consent
banner, click anything matched only by the generic fallback, follow a link, or
log in. tests/test_art50_scanner.py asserts that none of those Playwright calls
appear in this file, and every page also gets an init script that cancels form
submission as a second guard.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw

from art50_scan import CONTROL_ID, USER_AGENT, __version__
from art50_scan.classify import Observation, confidence, decide, signatures
from art50_scan.finding import finding_sentence
from art50_scan.models import AiLikely, Disclosure, ScanRecord, Status
from art50_scan.politeness import RateLimiter, check_robots

SITE_TIMEOUT_S = 45.0
LAZY_WIDGET_DELAY_S = 4.0
NETWORK_IDLE_CAP_S = 15.0
AFTER_LAUNCH_DELAY_S = 3.0
VIEWPORT = {"width": 1440, "height": 900}
MAX_WIDGET_SHARE = 0.7  # a "widget" covering more of the viewport than this is not cropped to a widget

_NO_SUBMIT = """
(() => {
  document.addEventListener('submit', e => { e.preventDefault(); e.stopImmediatePropagation(); }, true);
  const noop = function () {};
  HTMLFormElement.prototype.submit = noop;
  HTMLFormElement.prototype.requestSubmit = noop;
})();
"""

_VISIBLE_JS = """el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) !== 0; }"""


@dataclass
class Target:
    domain: str
    country: str | None
    url: str  # the homepage
    robots_url: str


def target_for(domain: str, country: str | None = None) -> Target:
    return Target(domain, country, f"https://{domain}/", f"https://{domain}/robots.txt")


@dataclass
class Evidence:
    signals: dict = field(default_factory=dict)

    def put(self, key: str, value) -> None:
        self.signals[key] = value


class Deadline:
    def __init__(self, seconds: float):
        self.end = time.monotonic() + seconds

    def left_ms(self, cap_s: float | None = None) -> int:
        left = max(0.0, self.end - time.monotonic())
        return int(1000 * (min(left, cap_s) if cap_s is not None else left))

    def expired(self) -> bool:
        return time.monotonic() >= self.end


def _host(url: str) -> str:
    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def _visible(handle) -> bool:
    try:
        return bool(handle.evaluate(_VISIBLE_JS))
    except Exception:
        return False


def _first_visible(frames, selectors: list[str]):
    for sel in selectors:
        for fr in frames:
            try:
                for h in fr.query_selector_all(sel):
                    if _visible(h):
                        return h
            except Exception:
                continue
    return None


def _text(handle) -> str | None:
    try:
        t = " ".join((handle.inner_text() or "").split())
        return t or None
    except Exception:
        return None


def _label(handle) -> str | None:
    try:
        return (handle.get_attribute("aria-label") or handle.get_attribute("title") or _text(handle) or None)
    except Exception:
        return None


def detect_vendor(page) -> tuple[str | None, list[str], dict[str, list[str]]]:
    """(vendor id or "generic" or None, the winning vendor's signals, every vendor's signals)."""
    sig = signatures()
    scripts = page.eval_on_selector_all("script[src]", "els => els.map(e => e.src)")
    frame_urls = [f.url for f in page.frames]
    found: dict[str, list[str]] = {}
    for v in sig["vendors"]:
        hits = [f"script {h}" for h in v["script_hosts"] if any(h in s for s in scripts)]
        hits += [f"frame {h}" for h in v["script_hosts"] if any(h in u for u in frame_urls)]
        for g in v["globals"]:
            try:
                if page.evaluate("g => typeof window[g] !== 'undefined'", g):
                    hits.append(f"global window.{g}")
            except Exception:
                pass
        for c in v["containers"]:
            try:
                if page.query_selector(c):
                    hits.append(f"element {c}")
            except Exception:
                pass
        if hits:
            found[v["id"]] = hits
    if found:
        best = max(found, key=lambda k: len(found[k]))
        return best, found[best], found
    generic = _first_visible([page.main_frame], sig["generic"]["selectors"])
    if generic is not None:
        return "generic", ["generic chat element visible"], {"generic": ["generic chat element visible"]}
    return None, [], {}


def _widget_frames(page, vendor: dict | None) -> list:
    if vendor is None:
        return [page.main_frame]
    frames = [page.main_frame]
    for fr in page.frames[1:]:
        try:
            el = fr.frame_element()
            if any(el.evaluate("(e, s) => e.matches(s)", c) for c in vendor["containers"] if c.startswith("iframe")):
                frames.append(fr)
                continue
        except Exception:
            pass
        if any(h in fr.url for h in vendor["script_hosts"]):
            frames.append(fr)
    return frames


def _widget_boxes(page, vendor: dict | None) -> list[dict]:
    sels = vendor["containers"] if vendor else signatures()["generic"]["selectors"]
    boxes = []
    for s in sels:
        try:
            for h in page.query_selector_all(s):
                if _visible(h):
                    b = h.bounding_box()
                    if b and b["width"] > 0 and b["height"] > 0:
                        boxes.append(b)
        except Exception:
            continue
    return boxes


def _union(boxes: list[dict]) -> dict | None:
    if not boxes:
        return None
    x0 = max(0.0, min(b["x"] for b in boxes))
    y0 = max(0.0, min(b["y"] for b in boxes))
    x1 = min(VIEWPORT["width"], max(b["x"] + b["width"] for b in boxes))
    y1 = min(VIEWPORT["height"], max(b["y"] + b["height"] for b in boxes))
    if x1 <= x0 or y1 <= y0:
        return None
    return {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}


_IMAGE_JS = """root => { const out = [];
  const all = [root, ...root.querySelectorAll('*')];
  for (const e of all) { const s = getComputedStyle(e);
    const isImg = ['IMG','PICTURE','VIDEO','CANVAS'].includes(e.tagName) || (s.backgroundImage && s.backgroundImage.startsWith('url('));
    if (!isImg) continue; const r = e.getBoundingClientRect(); if (r.width > 0 && r.height > 0) out.push([r.x, r.y, r.width, r.height]); }
  return out; }"""


def _image_boxes(page, frames, vendor: dict | None) -> list[dict]:
    """Every image-like element inside the widget, in page coordinates: avatars are personal data and get masked."""
    boxes = []
    sels = vendor["containers"] if vendor else signatures()["generic"]["selectors"]
    for s in sels:
        try:
            for h in page.query_selector_all(s):
                if h.evaluate("e => e.tagName") != "IFRAME":
                    boxes += [{"x": x, "y": y, "width": w, "height": hh} for x, y, w, hh in h.evaluate(_IMAGE_JS)]
        except Exception:
            continue
    for fr in frames[1:]:
        try:
            off = fr.frame_element().bounding_box() or {"x": 0, "y": 0}
            for x, y, w, hh in fr.evaluate("() => (" + _IMAGE_JS + ")(document.documentElement)"):
                boxes.append({"x": off["x"] + x, "y": off["y"] + y, "width": w, "height": hh})
        except Exception:
            continue
    return boxes


def _screenshot(page, frames, vendor, out_path: Path, ev: Evidence) -> bool:
    clip = _union(_widget_boxes(page, vendor))
    if clip is None:
        ev.put("screenshot", "missing: no visible widget area")
        return False
    share = (clip["width"] * clip["height"]) / (VIEWPORT["width"] * VIEWPORT["height"])
    ev.put("widget_box_in_viewport", {**{k: round(v) for k, v in clip.items()}, "viewport": VIEWPORT, "share": round(share, 3)})
    if share > MAX_WIDGET_SHARE:
        ev.put("screenshot", "missing: widget area covers most of the page, so it cannot be cropped to the widget")
        return False
    masks = _image_boxes(page, frames, vendor)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".raw.png")
    try:
        page.screenshot(path=str(tmp), clip=clip, timeout=10_000)
        img = Image.open(tmp).convert("RGB")
        sx, sy = img.width / clip["width"], img.height / clip["height"]
        draw = ImageDraw.Draw(img)
        masked = 0
        for m in masks:
            x0, y0 = (m["x"] - clip["x"]) * sx, (m["y"] - clip["y"]) * sy
            x1, y1 = x0 + m["width"] * sx, y0 + m["height"] * sy
            if x1 > 0 and y1 > 0 and x0 < img.width and y0 < img.height:
                draw.rectangle([x0, y0, x1, y1], fill=(0, 0, 0))
                masked += 1
        img.save(out_path)
        ev.put("screenshot", {"file": out_path.name, "images_masked": masked,
                              "note": "cropped to the widget; every image inside it blacked out (avatars are personal data)"})
        return True
    except Exception as e:
        out_path.unlink(missing_ok=True)
        ev.put("screenshot", f"missing: {type(e).__name__}")
        return False
    finally:
        tmp.unlink(missing_ok=True)  # the unmasked capture never survives


def _observe(page, target: Target, deadline: Deadline, ev: Evidence, evidence_dir: Path) -> tuple[Observation, str | None, str]:
    """Load, detect, open, read, screenshot. Returns (observation, error note, final URL)."""
    page.goto(target.url, wait_until="domcontentloaded", timeout=deadline.left_ms())
    try:
        page.wait_for_load_state("networkidle", timeout=deadline.left_ms(NETWORK_IDLE_CAP_S))
    except Exception:
        ev.put("network_idle", "not reached within cap; continued")
    page.wait_for_timeout(deadline.left_ms(LAZY_WIDGET_DELAY_S))
    final_url = page.url
    ev.put("final_url", final_url)
    if _host(final_url) != _host(target.url):
        raise _Redirected(final_url)

    sig = signatures()
    consent = _first_visible([page.main_frame], sig["consent_banners"]["selectors"]) is not None
    ev.put("consent_banner_visible", consent)
    vendor_id, hits, all_hits = detect_vendor(page)
    ev.put("vendor_signals", all_hits)
    obs = Observation(vendor_id=vendor_id, vendor_signals=hits, consent_banner=consent)
    if vendor_id is None:
        return obs, ("hidden behind consent banner" if consent else None), final_url

    vendor = None if vendor_id == "generic" else next(v for v in sig["vendors"] if v["id"] == vendor_id)
    frames = _widget_frames(page, vendor)

    launcher = _first_visible(frames, vendor["launcher"]) if vendor else None
    obs.launcher_text = _label(launcher) if launcher else None
    note = None
    if launcher is not None and not deadline.expired():
        before = page.url
        try:
            launcher.click(timeout=min(3000, deadline.left_ms()), no_wait_after=True)
            ev.put("launcher_clicked", True)
            page.wait_for_timeout(deadline.left_ms(AFTER_LAUNCH_DELAY_S))
        except Exception as e:
            ev.put("launcher_clicked", f"failed: {type(e).__name__}")
        if page.url != before:
            ev.put("launcher_navigated", page.url)
            return obs, "launcher navigated away; nothing read", final_url
        frames = _widget_frames(page, vendor)
    else:
        ev.put("launcher_clicked", False if vendor else "generic match: never clicked")

    if vendor:
        g = _first_visible(frames, vendor["greeting"])
        h = _first_visible(frames, vendor["header"]) if vendor["header"] else None
        obs.greeting_text = _text(g) if g else None
        obs.header_text = _text(h) if h else None
    widget_texts = []
    for fr in frames[1:]:
        try:
            widget_texts.append(fr.inner_text("body", timeout=2000))
        except Exception:
            pass
    for s in (vendor["containers"] if vendor else sig["generic"]["selectors"]):
        try:
            for el in page.query_selector_all(s):
                if el.evaluate("e => e.tagName") != "IFRAME" and _visible(el):
                    widget_texts.append(el.inner_text())
        except Exception:
            pass
    obs.widget_text = " ".join(" ".join(t.split()) for t in widget_texts if t)
    if vendor is not None and not _widget_boxes(page, vendor):
        note = "widget did not render"
    obs.screenshot_saved = _screenshot(page, frames, vendor, evidence_dir / "widget.png", ev)
    return obs, note, final_url


class _Redirected(Exception):
    pass


def scan_site(browser, target: Target, run_dir: Path, limiter: RateLimiter, *, timeout_s: float = SITE_TIMEOUT_S,
              robots_fetch=None, offline_hosts: set[str] | None = None, retries: int = 1) -> ScanRecord:
    """Scan one site. `robots_fetch` and `offline_hosts` exist for the offline test suite: with offline_hosts
    set, every request to any other host is aborted, so no test can reach the network."""
    evidence_dir = run_dir / "evidence" / target.domain
    started = datetime.now(timezone.utc)

    limiter.wait(target.domain)
    robots = check_robots(target.robots_url, target.url, fetch=robots_fetch)
    if not robots.allowed:
        status = Status.BLOCKED_BY_ROBOTS if robots.reachable else Status.FAILED
        return ScanRecord(domain=target.domain, country=target.country, scan_time_utc=started, status=status, error=robots.reason)

    last_error = "unknown error"
    for attempt in range(1 + retries):
        ev = Evidence({"control": CONTROL_ID, "scanner": f"art50-scan {__version__}", "user_agent": USER_AGENT,
                       "robots": robots.reason, "attempt": attempt + 1, "page_url": target.url})
        ctx = None
        try:
            ctx = browser.new_context(user_agent=USER_AGENT, viewport=VIEWPORT, service_workers="block", java_script_enabled=True)
            ctx.add_init_script(_NO_SUBMIT)
            if offline_hosts is not None:
                ctx.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in offline_hosts else route.abort())
            page = ctx.new_page()
            deadline = Deadline(timeout_s)
            limiter.wait(target.domain)
            obs, note, final_url = _observe(page, target, deadline, ev, evidence_dir)
            return _record(target, started, obs, note, final_url, ev, evidence_dir)
        except _Redirected as r:
            last_error = f"redirected to {_host(str(r))}; not scanned"
            break
        except Exception as e:
            last_error = f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}".strip()
        finally:
            if ctx is not None:
                ctx.close()
    for f in ("widget.png",):
        (evidence_dir / f).unlink(missing_ok=True)
    return ScanRecord(domain=target.domain, country=target.country, scan_time_utc=started, status=Status.FAILED,
                      error=last_error[:300])


def _record(target: Target, started: datetime, obs: Observation, note: str | None, final_url: str, ev: Evidence,
            evidence_dir: Path) -> ScanRecord:
    d = decide(obs)
    if obs.vendor_id is None:
        vendor_field = "unknown" if note == "hidden behind consent banner" else "none"
    else:
        vendor_field = obs.vendor_id
    shot = f"evidence/{target.domain}/widget.png" if obs.screenshot_saved else None
    sentence = None
    if d.disclosure is Disclosure.ABSENT and d.ai_likely is AiLikely.YES:
        sentence = finding_sentence(target.domain, obs.greeting_text or "")
    rec = ScanRecord(
        domain=target.domain, country=target.country, scan_time_utc=started, widget_vendor=vendor_field,
        ai_likely=d.ai_likely, ai_signal=d.ai_signal, greeting_text=obs.greeting_text, disclosure=d.disclosure,
        obvious_ai=d.obvious_ai, evidence_screenshot=shot, evidence_url=final_url, status=Status.OK, error=note,
        finding_sentence=sentence, disclosure_phrase=d.phrase.phrase if d.phrase else None, confidence=confidence(obs, d),
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)
    ev.put("decision", {"ai_likely": d.ai_likely.value, "ai_signal": d.ai_signal, "disclosure": d.disclosure.value,
                        "reason": d.reason, "obvious_ai": d.obvious_ai,
                        "phrase": d.phrase.__dict__ if d.phrase else None})
    ev.put("raw", {"greeting": obs.greeting_text, "header": obs.header_text, "launcher": obs.launcher_text})
    ev.put("scan_time_utc", started.isoformat())
    (evidence_dir / "page_url.txt").write_text(final_url + "\n", encoding="utf-8")
    (evidence_dir / "evidence.json").write_text(json.dumps(ev.signals, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec
