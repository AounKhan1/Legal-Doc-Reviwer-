#!/usr/bin/env python3
"""
CLI for the Multi-Agent Legal Document Reviewer.

Usage:
    python cli.py contracts/nda_template.md
    python cli.py contracts/nda_template.md --out reports/nda_template_report.md
    python cli.py contracts/*.md --out-dir reports/
"""
import argparse
import os
import sys
import glob
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.ingestion import load_document
from src.graph import build_graph
from src.report import generate_report
from src.llm import MOCK_MODE


def process_file(path: str, out_dir: str):
    print(f"\n=== Reviewing: {path} ===")
    if MOCK_MODE:
        print("  (running in MOCK MODE — set GROQ_API_KEY in .env for real LLM analysis)")

    state = load_document(path)
    app = build_graph()
    final_state = app.invoke(state)

    report_md = generate_report(final_state)
    base = os.path.splitext(os.path.basename(path))[0]

    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, f"{base}_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    transcript_path = os.path.join("transcripts", f"{base}_debate.json")
    os.makedirs("transcripts", exist_ok=True)
    with open(transcript_path, "w", encoding="utf-8") as f:
        json.dump(final_state.get("debate_log", []), f, indent=2)

    print(f"  Report saved to:     {report_path}")
    print(f"  Debate log saved to: {transcript_path}")
    print(f"  Overall risk score:  {final_state.get('overall_risk_score')}/5")
    return report_path


def main():
    parser = argparse.ArgumentParser(description="Multi-Agent Legal Document Reviewer")
    parser.add_argument("files", nargs="+", help="Contract file(s) to review (globs allowed)")
    parser.add_argument("--out-dir", default="reports", help="Directory to write reports to")
    args = parser.parse_args()

    paths = []
    for pattern in args.files:
        matched = glob.glob(pattern)
        paths.extend(matched if matched else [pattern])

    if not paths:
        print("No matching files found.")
        sys.exit(1)

    for path in paths:
        process_file(path, args.out_dir)


if __name__ == "__main__":
    main()
