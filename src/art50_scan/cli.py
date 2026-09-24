"""art50-scan --input domains.csv --out runs/<date>/ [--country NL] [--limit 50]

A run against more than 5 real domains needs --confirm-large-run: the product owner reviews a
5-domain dry run first (docs/ART50_SCAN.md, "Running it").
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DRY_RUN_MAX = 5


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="art50-scan", description="Read-only check: does a website's chat assistant say it is an AI in its first message?")
    ap.add_argument("--input", required=True, type=Path, help="CSV with a 'domain' column and an optional 'country' column")
    ap.add_argument("--out", required=True, type=Path, help="run directory, e.g. runs/2026-09-24/; an existing one is resumed")
    ap.add_argument("--country", help="only rows for this two-letter country; rows with no country are labelled with it")
    ap.add_argument("--limit", type=int, help="scan at most this many domains from the input")
    ap.add_argument("--confirm-large-run", action="store_true", help=f"required to scan more than {DRY_RUN_MAX} domains")
    args = ap.parse_args(argv)

    from art50_scan.runner import finished, read_domains, run

    domains = read_domains(args.input, country=args.country, limit=args.limit)
    todo = [d for d in domains if d.domain not in finished(args.out)]
    if len(todo) > DRY_RUN_MAX and not args.confirm_large_run:
        print(f"{len(todo)} domains to scan. More than {DRY_RUN_MAX} needs --confirm-large-run, after the dry run has been reviewed.",
              file=sys.stderr)
        return 2

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            counts = run(domains, args.out, browser)
        finally:
            browser.close()
    print(json.dumps(counts, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
