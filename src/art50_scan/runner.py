"""A run: read domains, scan each once, write results as they finish, resume a partial run.

runs/<date>/
  results.jsonl       every record in full; the source of truth, and what a resumed run reads
  results.csv         the same rows in the spec's columns
  review_queue.csv    every row with disclosure = absent, highest confidence first; nothing leaves it
                      without a person checking the evidence
  evidence/<domain>/  widget.png (cropped, images masked), page_url.txt, evidence.json
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Callable, Iterable

from art50_scan.models import CSV_COLUMNS, REVIEW_COLUMNS, Disclosure, DomainInput, ScanRecord, Status
from art50_scan.politeness import RateLimiter
from art50_scan.scanner import Target, scan_site, target_for


def read_domains(path: Path, country: str | None = None, limit: int | None = None) -> list[DomainInput]:
    """Rows of `domain[,country]`. With --country, rows for other countries are skipped and rows without a
    country are labelled with it. Duplicates are dropped, first one kept."""
    out, seen = [], set()
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            if not row.get("domain"):
                continue
            d = DomainInput(domain=row["domain"], country=row.get("country") or None)
            if country:
                c = country.upper()
                if d.country not in (None, c):
                    continue
                d = DomainInput(domain=d.domain, country=c)
            if d.domain in seen:
                continue
            seen.add(d.domain)
            out.append(d)
            if limit and len(out) >= limit:
                break
    return out


def finished(run_dir: Path) -> dict[str, ScanRecord]:
    p = run_dir / "results.jsonl"
    if not p.exists():
        return {}
    done = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = ScanRecord.model_validate_json(line)
            done[r.domain] = r
    return done


def _row(r: ScanRecord, columns: list[str]) -> dict:
    d = json.loads(r.model_dump_json())
    d["obvious_ai"] = str(r.obvious_ai).lower()
    return {c: ("" if d.get(c) is None else d[c]) for c in columns}


def write_tables(run_dir: Path) -> tuple[int, int]:
    records = list(finished(run_dir).values())
    with (run_dir / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for r in records:
            w.writerow(_row(r, CSV_COLUMNS))
    queue = sorted((r for r in records if r.disclosure is Disclosure.ABSENT), key=lambda r: (-r.confidence, r.domain))
    with (run_dir / "review_queue.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
        w.writeheader()
        for r in queue:
            w.writerow(_row(r, REVIEW_COLUMNS))
    return len(records), len(queue)


def run(domains: Iterable[DomainInput], run_dir: Path, browser, *, target: Callable[[DomainInput], Target] | None = None,
        limiter: RateLimiter | None = None, log: Callable[[str], None] = print, **scan_kwargs) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    done = finished(run_dir)
    limiter = limiter or RateLimiter()
    target = target or (lambda d: target_for(d.domain, d.country))
    counts = {"scanned": 0, "skipped_finished": 0}
    with (run_dir / "results.jsonl").open("a", encoding="utf-8") as out:
        for d in domains:
            if d.domain in done:
                counts["skipped_finished"] += 1
                continue
            rec = scan_site(browser, target(d), run_dir, limiter, **scan_kwargs)
            out.write(rec.model_dump_json() + "\n")
            out.flush()
            counts["scanned"] += 1
            log(f"{rec.domain}: {rec.status.value} vendor={rec.widget_vendor or '-'} ai={rec.ai_likely.value} "
                f"disclosure={rec.disclosure.value}{' | ' + rec.error if rec.error else ''}")
    total, queued = write_tables(run_dir)
    records = finished(run_dir).values()
    counts.update(total=total, review_queue=queued,
                  consent_hidden=sum(1 for r in records if r.error == "hidden behind consent banner"),
                  failed=sum(1 for r in records if r.status is Status.FAILED),
                  blocked_by_robots=sum(1 for r in records if r.status is Status.BLOCKED_BY_ROBOTS))
    return counts
