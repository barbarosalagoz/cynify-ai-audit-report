#!/usr/bin/env python3
"""Cynify AI Usage Risk Audit — report generator.

Usage:
    python generate_report.py --input client_answers.json --config config.json --output report.pdf

Reads a completed audit questionnaire, scores it against a weighted rubric,
asks Claude to write the narrative sections, and renders a branded PDF.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.charts import generate_charts
from src.claude_client import ClaudeReportGenerator, build_prompt
from src.pdf_builder import build_pdf
from src.scoring import load_json, risk_level, score_categories, total_question_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a Cynify AI Usage Risk Audit PDF report.")
    parser.add_argument("--input", required=True, help="Path to the completed client_answers.json")
    parser.add_argument("--config", required=True, help="Path to config.json (language, model, branding)")
    parser.add_argument("--output", required=True, help="Path to write the generated PDF")
    parser.add_argument("--weights", default=None, help="Path to weights.json (default: value in config.json, or ./weights.json)")
    parser.add_argument(
        "--lang",
        choices=("en", "tr", "fr"),
        default=None,
        help="Override config.json's language for this run (e.g. --lang fr). "
        "Lets you generate all three languages from one config.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Write the exact system+user prompt that would be sent to Claude into "
        "debug_prompt.txt, then exit WITHOUT calling the API or building the PDF. "
        "Use this to verify the payload before spending API credits.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print(f"Loading config from {args.config}...")
    config = load_json(args.config)

    language = args.lang or config.get("language", "en")
    if language not in ("en", "tr", "fr"):
        print(f"WARNING: language '{language}' is not one of en/tr/fr. Defaulting to 'en'.", file=sys.stderr)
        language = "en"
    config["language"] = language
    if args.lang:
        print(f"  Language overridden by --lang: {language}")

    weights_path = args.weights or config.get("weights_path", "weights.json")
    print(f"Loading scoring rubric from {weights_path}...")
    weights = load_json(weights_path)

    print(f"Loading client answers from {args.input}...")
    answers_data = load_json(args.input)
    client_name = answers_data.get("client_name", "Client")
    audit_date = answers_data.get("audit_date", "")

    print("Scoring questionnaire against rubric...")
    scoring_result = score_categories(weights, answers_data, language=language)
    overall_score = scoring_result["overall_score"]
    overall_risk = risk_level(overall_score, config["risk_thresholds"])
    print(f"  Overall score: {overall_score:.1f}/100 ({overall_risk} risk)")

    not_assessed_total = sum(len(c["not_assessed"]) for c in scoring_result["categories"].values())
    if not_assessed_total:
        print(f"  {not_assessed_total} question(s) had no answer and were flagged as 'not assessed'.")

    for cat_id, cat in scoring_result["categories"].items():
        print(f"    - {cat['name']}: {cat['score']:.1f}/100")

    total_questions = total_question_count(scoring_result)
    if total_questions == 0:
        raise RuntimeError(
            "Scoring matched zero questions across all categories, so the prompt sent to "
            "Claude would be empty. This almost always means the category or question IDs "
            f"in '{args.input}' don't match the ones in '{weights_path}'. Check that each "
            "category object's \"id\" (in the answers file) matches a category key in "
            "weights.json, and that each answer's \"question_id\" matches a question key "
            "within that category. Run with --debug to inspect the exact prompt without "
            "calling the API."
        )
    print(f"  {total_questions} question(s) accounted for across {len(scoring_result['categories'])} categories.")

    if args.debug:
        system, user = build_prompt(config, client_name, audit_date, scoring_result)
        debug_path = Path("debug_prompt.txt")
        with debug_path.open("w", encoding="utf-8") as f:
            f.write("=" * 88 + "\n")
            f.write("SYSTEM PROMPT\n")
            f.write("=" * 88 + "\n")
            f.write(system + "\n\n")
            f.write("=" * 88 + "\n")
            f.write("USER PROMPT (this is the exact scored questionnaire payload)\n")
            f.write("=" * 88 + "\n")
            f.write(user + "\n")
        print(
            f"[debug] Wrote the exact prompt ({len(system) + len(user)} chars total) to "
            f"{debug_path.resolve()}. No API call was made. Re-run without --debug once "
            "you've verified it."
        )
        return

    print(f"Calling Claude ({config.get('model')}) for gap analysis and action plan...")
    generator = ClaudeReportGenerator(config)
    ai_result = generator.generate(client_name, audit_date, scoring_result)
    print("  Received analysis from Claude.")

    tmp_dir = tempfile.mkdtemp(prefix="cynify_report_")
    try:
        print("Rendering charts...")
        chart_paths = generate_charts(
            scoring_result,
            config["brand"],
            tmp_dir,
        )

        print(f"Building PDF report at {args.output}...")
        build_pdf(
            output_path=args.output,
            config=config,
            client_name=client_name,
            audit_date=audit_date,
            scoring_result=scoring_result,
            ai_result=ai_result,
            chart_paths=chart_paths,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    print(f"Done. Report written to {args.output}")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 — top-level CLI guard, must not crash with a raw traceback
        print(f"ERROR: Unexpected failure: {e}", file=sys.stderr)
        sys.exit(1)
