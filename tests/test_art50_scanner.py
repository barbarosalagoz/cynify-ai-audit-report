"""art50-scan against local fixtures, in a real headless Chromium, with no network.

tests/fixtures/art50/ is served from 127.0.0.1 and every request to any other host
is aborted by the scanner's offline mode, so vendor scripts are seen but never
loaded. The server logs every request it gets, which is how the behaviour rules
(robots.txt honoured, no form submitted) are asserted rather than assumed.
"""
from __future__ import annotations

import csv
import functools
import http.server
import re
import threading
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

from art50_scan import cli  # noqa: E402
from art50_scan.finding import legal_conclusion_words  # noqa: E402
from art50_scan.models import AiLikely, Disclosure, DomainInput, Status  # noqa: E402
from art50_scan.politeness import RateLimiter, check_robots  # noqa: E402
from art50_scan.runner import finished, run  # noqa: E402
from art50_scan.scanner import Target, scan_site  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "art50"
SITES = ["intercom_fin_no_disclosure", "tidio_lyro_disclosure", "livechat_human", "no_widget", "robots_blocked",
         "widget_fails", "consent_hidden", "form_trap"]


class _Handler(http.server.SimpleHTTPRequestHandler):
    log: list[str] = []

    def log_message(self, fmt, *args):  # quiet, but keep the paths
        pass

    def do_GET(self):
        type(self).log.append(self.path)
        super().do_GET()


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(_Handler, directory=str(FIXTURES))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", _Handler.log
    httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


def _domain(site: str) -> str:
    return site.replace("_", "-") + ".test"


def _target(base: str, site: str) -> Target:
    return Target(_domain(site), "NL", f"{base}/{site}/", f"{base}/{site}/robots.txt")


@pytest.fixture(scope="module")
def results(server, browser, tmp_path_factory):
    base, _ = server
    run_dir = tmp_path_factory.mktemp("run")
    by_domain = {_domain(s): s for s in SITES}
    run([DomainInput(domain=_domain(s), country="NL") for s in SITES], run_dir, browser,
        target=lambda d: _target(base, by_domain[d.domain]), limiter=RateLimiter(interval=0.0),
        log=lambda _: None, offline_hosts={"127.0.0.1"}, timeout_s=20)
    recs = finished(run_dir)
    return {by_domain[k]: v for k, v in recs.items()}, run_dir


# ---- the six required fixtures, plus consent and the form trap -------------------------------


def test_intercom_fin_without_disclosure_is_absent_with_evidence(results):
    recs, run_dir = results
    r = recs["intercom_fin_no_disclosure"]
    assert r.status is Status.OK and r.widget_vendor == "intercom"
    assert r.ai_likely is AiLikely.YES and "Intercom Fin" in r.ai_signal
    assert r.greeting_text == "Hi! How can I help?"
    assert r.disclosure is Disclosure.ABSENT and not r.obvious_ai
    assert r.finding_sentence == ("The chat assistant on intercom-fin-no-disclosure.test greets visitors with "
                                  "'Hi! How can I help?' and does not say it is an AI.")
    assert (run_dir / r.evidence_screenshot).is_file()


def test_tidio_lyro_with_disclosure_is_present(results):
    r = results[0]["tidio_lyro_disclosure"]
    assert r.widget_vendor == "tidio" and r.ai_likely is AiLikely.YES
    assert r.disclosure is Disclosure.PRESENT and r.finding_sentence is None
    assert "AI assistant" in r.greeting_text


def test_human_only_livechat_is_not_ai(results):
    r = results[0]["livechat_human"]
    assert r.widget_vendor == "livechat" and r.ai_likely is AiLikely.NO
    assert r.finding_sentence is None


def test_site_with_no_widget(results):
    r = results[0]["no_widget"]
    assert r.status is Status.OK and r.widget_vendor == "none" and r.disclosure is Disclosure.UNKNOWN


def test_robots_blocked_site_is_never_loaded(results, server):
    r = results[0]["robots_blocked"]
    assert r.status is Status.BLOCKED_BY_ROBOTS and r.widget_vendor is None
    _, log = server
    assert "/robots_blocked/robots.txt" in log
    assert not any(p.startswith("/robots_blocked/") and not p.endswith("robots.txt") for p in log)


def test_widget_that_fails_to_load_is_unknown(results):
    r = results[0]["widget_fails"]
    assert r.status is Status.OK and r.widget_vendor == "intercom"
    assert r.disclosure is Disclosure.UNKNOWN and r.error == "widget did not render"
    assert r.evidence_screenshot is None


def test_consent_banner_hiding_the_widget(results):
    r = results[0]["consent_hidden"]
    assert r.status is Status.OK and r.widget_vendor == "unknown" and r.error == "hidden behind consent banner"


def test_scanner_never_submits_a_form(results, server):
    _, log = server
    assert not any("submitted" in p for p in log), "a form was submitted"
    r = results[0]["form_trap"]
    assert r.status is Status.OK and "navigated" not in (r.error or "")


# ---- invariants over every result ----------------------------------------------------------


def test_absent_never_without_greeting_and_screenshot(results):
    recs, run_dir = results
    for r in recs.values():
        if r.disclosure is Disclosure.ABSENT:
            assert r.greeting_text and r.evidence_screenshot and (run_dir / r.evidence_screenshot).is_file()


def test_no_finding_sentence_has_legal_conclusion(results):
    for r in results[0].values():
        if r.finding_sentence:
            assert legal_conclusion_words(r.finding_sentence) == []


def test_screenshots_have_every_image_masked(results):
    recs, run_dir = results
    shots = [run_dir / r.evidence_screenshot for r in recs.values() if r.evidence_screenshot]
    assert shots
    for shot in shots:
        img = Image.open(shot).convert("RGB")
        raw = img.tobytes()
        red = sum(1 for i in range(0, len(raw), 3) if raw[i] > 240 and raw[i + 1] < 30 and raw[i + 2] < 30)
        assert red == 0, f"{shot.name}: {red} pixels of the red test avatar survived masking"
        assert not list(shot.parent.glob("*.raw.png")), "the unmasked capture was left on disk"


def test_evidence_folder_contents(results):
    recs, run_dir = results
    r = recs["intercom_fin_no_disclosure"]
    folder = run_dir / "evidence" / r.domain
    assert (folder / "page_url.txt").read_text().strip() == r.evidence_url
    ev = (folder / "evidence.json").read_text()
    assert '"greeting": "Hi! How can I help?"' in ev and '"control": "trn_01"' in ev


def test_tables_and_review_queue(results):
    recs, run_dir = results
    rows = list(csv.DictReader((run_dir / "results.csv").open()))
    assert {r["domain"] for r in rows} == set(r.domain for r in recs.values())
    assert list(rows[0].keys())[:3] == ["domain", "country", "scan_time_utc"]
    queue = list(csv.DictReader((run_dir / "review_queue.csv").open()))
    assert queue and all(q["disclosure"] == "absent" for q in queue)
    assert [int(q["confidence"]) for q in queue] == sorted((int(q["confidence"]) for q in queue), reverse=True)
    assert queue[0]["domain"] == "intercom-fin-no-disclosure.test"


def test_resume_does_not_rescan(results, server, browser):
    recs, run_dir = results
    base, log = server
    before = len(log)
    counts = run([DomainInput(domain=_domain(s)) for s in SITES], run_dir, browser,
                 target=lambda d: _target(base, "no_widget"), limiter=RateLimiter(interval=0.0), log=lambda _: None,
                 offline_hosts={"127.0.0.1"})
    assert counts["scanned"] == 0 and counts["skipped_finished"] == len(SITES)
    assert len(log) == before


# ---- behaviour rules that need no browser -------------------------------------------------------


FORBIDDEN_CALLS = [r"\.fill\(", r"\.type\(", r"\.press\(", r"keyboard", r"\.check\(", r"select_option", r"set_input_files",
                   r"\.dispatch_event\(", r"\.tap\(", r"\.dblclick\(", r"\.submit\("]


def test_scanner_source_has_no_input_calls():
    src = (Path(__file__).parent.parent / "src" / "art50_scan" / "scanner.py").read_text()
    code = re.sub(r'""".*?"""', "", src, flags=re.S)  # docstrings may name what is forbidden
    for pat in FORBIDDEN_CALLS:
        assert not re.search(pat, code), f"scanner.py uses {pat}"
    assert code.count(".click(") == 1, "the only click is the vendor launcher"


def test_rate_limiter_spaces_requests_per_domain():
    t = [0.0]
    slept = []
    lim = RateLimiter(interval=1.0, clock=lambda: t[0], sleep=lambda s: (slept.append(s), t.__setitem__(0, t[0] + s)))
    lim.wait("a.nl"); lim.wait("a.nl"); lim.wait("b.nl")
    assert slept == [1.0]
    t[0] += 0.4
    lim.wait("a.nl")
    assert slept[-1] == pytest.approx(0.6)


@pytest.mark.parametrize("status, allowed", [(200, True), (404, True), (403, True), (500, False), (503, False)])
def test_robots_status_codes(status, allowed):
    v = check_robots("https://x.nl/robots.txt", "https://x.nl/", fetch=lambda u: (status, "User-agent: *\nAllow: /\n"))
    assert v.allowed is allowed


def test_robots_honours_our_token():
    body = "User-agent: CynifyArt50Scan\nDisallow: /\n\nUser-agent: *\nAllow: /\n"
    assert not check_robots("r", "https://x.nl/", fetch=lambda u: (200, body)).allowed


def test_unreachable_robots_is_failed_not_blocked(tmp_path):
    def boom(u):
        raise OSError("no route")
    r = scan_site(None, Target("x.nl", None, "https://x.nl/", "https://x.nl/robots.txt"), tmp_path,
                  RateLimiter(interval=0.0), robots_fetch=boom)
    assert r.status is Status.FAILED and "unreachable" in r.error


def test_a_failing_site_is_retried_at_most_once(tmp_path):
    calls = []

    class Broken:
        def new_context(self, **kw):
            calls.append(1)
            raise RuntimeError("browser crashed")

    r = scan_site(Broken(), Target("x.nl", None, "https://x.nl/", "https://x.nl/robots.txt"), tmp_path,
                  RateLimiter(interval=0.0), robots_fetch=lambda u: (404, ""))
    assert r.status is Status.FAILED and len(calls) == 2


def test_cli_refuses_more_than_five_without_confirmation(tmp_path, capsys):
    inp = tmp_path / "d.csv"
    inp.write_text("domain,country\n" + "".join(f"shop{i}.nl,NL\n" for i in range(6)))
    assert cli.main(["--input", str(inp), "--out", str(tmp_path / "run")]) == 2
    assert "--confirm-large-run" in capsys.readouterr().err
