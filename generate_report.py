#!/usr/bin/env python3
"""Cynify AI Usage Risk Audit -- local development CLI.

This is a dev-only tool for local QA and demos. Production report
generation must go through the worker/job interface (worker/main.py +
cynify_engine.jobs.run_report_job) via a real queue and the internal
HMAC-authenticated API (api/main.py) -- never this script. This CLI
doesn't reimplement any pipeline logic: it loads the same trusted
template / assessment snapshot / regulatory mapping JSON fixtures this
repo ships, builds one ReportJob by hand, and calls the exact same
run_report_job() a worker process calls, backed by a local-filesystem
storage instance instead of a real object store.

Usage:
    python generate_report.py --output report.pdf
    python generate_report.py --output report_fr.pdf --lang fr
    python generate_report.py --scoring-only --lang tr
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from cynify_engine.jobs import InMemoryJobStore, JobFailure, build_report_snapshot, run_report_job
from cynify_engine.models import (
    AssessmentSnapshot,
    AssessmentTemplate,
    RegulatoryMappingSnapshot,
    ReportJob,
    ReportJobStatus,
    ReportType,
    SUPPORTED_LOCALES,
)
from cynify_engine.narrative import NarrativeClient, NarrativeConfig
from cynify_engine.storage import LocalFilesystemStorage
from cynify_engine.telemetry import new_correlation_id, new_idempotency_key


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Dev-CLI convenience only: load KEY=VALUE lines from .env into the
    environment if they are not already set.

    Deliberately hand-rolled rather than adding a python-dotenv dependency for
    one dev script, and deliberately non-overriding so a real exported
    environment always wins. The worker and API never call this -- production
    credentials come from the process environment, not a file.
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cynify AI Usage Risk Audit -- local dev CLI (not for production use).")
    parser.add_argument("--template", default="assessment_template.json", help="Trusted template JSON (default: assessment_template.json)")
    parser.add_argument("--assessment", default="assessment.json", help="Client assessment snapshot JSON (default: assessment.json)")
    parser.add_argument("--regulatory-mapping", default="regulatory_mapping.json", help="Pre-resolved regulatory mapping JSON")
    parser.add_argument("--config", default="config.json", help="Branding/contact/model config JSON")
    parser.add_argument("--output", default=None, help="Path to write the generated PDF (required unless --scoring-only)")
    parser.add_argument("--lang", choices=SUPPORTED_LOCALES, default=None, help="Override config.json's language for this run")
    parser.add_argument(
        "--scoring-only", action="store_true",
        help="Build the deterministic snapshot (template load, scoring, findings, actions, regulatory "
        "mapping) and print a summary, without calling Claude or rendering a PDF. Safe to run with no "
        "API key and no network access.",
    )
    args = parser.parse_args()
    if not args.scoring_only and not args.output:
        parser.error("--output is required unless --scoring-only is set")
    return args


def _print_scoring_summary(template: AssessmentTemplate, assessment: AssessmentSnapshot, snapshot, language: str) -> None:
    total_questions = sum(len(c.questions) for c in template.categories)
    print(f"\nScoring complete: {total_questions} question(s) in template, {len(assessment.responses)} answered.")
    print(
        f"Overall maturity: {snapshot.score.overall_maturity:.1f}/100  "
        f"(coverage {snapshot.score.overall_coverage:.1f}%, "
        f"evidence confidence {snapshot.score.overall_evidence_confidence:.1f}%)"
    )
    print(f"Inherent exposure: {snapshot.score.inherent_exposure.value}   Regulatory exposure: {snapshot.score.regulatory_exposure.value}")
    for cat in template.categories:
        cs = snapshot.score.categories[cat.category_id]
        name = cat.name.get(language, cat.name.get("en", cat.category_id))
        print(
            f"  - {name}: {cs.maturity:.0f}/100 "
            f"({cs.answered_count} answered, {cs.not_assessed_count} not assessed, {cs.not_applicable_count} n/a)"
        )
    print(f"\n{len(snapshot.findings)} finding(s), {len(snapshot.actions)} action(s) derived.")


def main() -> None:
    _load_dotenv()
    args = parse_args()

    config = load_json(args.config)
    language = args.lang or config.get("language", "en")
    if language not in SUPPORTED_LOCALES:
        print(f"WARNING: language '{language}' not in {SUPPORTED_LOCALES}; defaulting to 'en'.", file=sys.stderr)
        language = "en"

    print(f"Loading trusted template from {args.template}...")
    template = AssessmentTemplate.model_validate(load_json(args.template))
    print(f"Loading assessment snapshot from {args.assessment}...")
    assessment = AssessmentSnapshot.model_validate(load_json(args.assessment))
    print(f"Loading regulatory mapping from {args.regulatory_mapping}...")
    regulatory_mapping = RegulatoryMappingSnapshot.model_validate(load_json(args.regulatory_mapping))

    thresholds = config.get("risk_thresholds")
    snapshot = build_report_snapshot(template, assessment, regulatory_mapping, config["brand"], language, thresholds)
    _print_scoring_summary(template, assessment, snapshot, language)

    if args.scoring_only:
        print("\n--scoring-only: stopping before any Claude call or PDF render.")
        return

    print(f"\nGenerating narrative via Claude (model={config.get('model', 'claude-sonnet-4-6')})...")
    correlation_id = new_correlation_id()
    job = ReportJob(
        job_id=f"job_dev_{correlation_id}",
        org_id=assessment.org_id,
        assessment_id=assessment.assessment_id,
        report_id=f"report_dev_{correlation_id}",
        report_type=ReportType.AI_USAGE_RISK_AUDIT,
        locale=language,
        idempotency_key=new_idempotency_key(),
        status=ReportJobStatus.QUEUED,
        correlation_id=correlation_id,
        created_at=snapshot.generated_at,
        updated_at=snapshot.generated_at,
    )
    job_store = InMemoryJobStore()
    job_store.claim(job)

    output_path = Path(args.output)
    storage = LocalFilesystemStorage(str(output_path.resolve().parent / ".cynify_storage"))
    narrative_client = NarrativeClient(config=NarrativeConfig(model=config.get("model", "claude-sonnet-4-6")))

    try:
        artifact = run_report_job(
            job, template, assessment, regulatory_mapping, config["brand"], config,
            storage, job_store, narrative_client, thresholds,
        )
    except JobFailure as e:
        print(f"\nReport generation FAILED: {e.error_code} (retryable={e.retryable})", file=sys.stderr)
        raise SystemExit(1) from e

    output_path.write_bytes(storage.read(artifact.storage_path))
    print(f"\nWrote {output_path} ({artifact.byte_size} bytes, {artifact.page_count} pages, sha256={artifact.sha256}).")


if __name__ == "__main__":
    main()
