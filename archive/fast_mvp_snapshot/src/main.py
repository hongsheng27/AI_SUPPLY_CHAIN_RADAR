from __future__ import annotations

import argparse
from pathlib import Path

from extract import extract_signals
from loaders import load_case
from report import generate_report, save_signals


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a Traditional Chinese supply-chain research report."
    )
    parser.add_argument(
        "--case",
        required=True,
        help="Path to case folder, e.g. data/demo_6768",
    )
    parser.add_argument(
        "--output",
        default="outputs/report.md",
        help="Markdown report output path.",
    )
    parser.add_argument(
        "--signals-output",
        default="outputs/6768_extracted_signals.json",
        help="Structured signal JSON output path.",
    )
    parser.add_argument(
        "--provider",
        choices=["heuristic", "anthropic"],
        default="heuristic",
        help="Use local heuristic rules or Anthropic Claude.",
    )
    args = parser.parse_args()

    case_dir = Path(args.case)
    report_path = Path(args.output)
    signals_path = Path(args.signals_output)

    config, documents = load_case(case_dir)
    signals = extract_signals(config, documents, provider=args.provider)

    save_signals(signals, signals_path)

    report = generate_report(config, signals, provider=args.provider)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")

    print(f"Loaded documents: {len(documents)}")
    print(f"Extracted signals: {len(signals)}")
    print(f"Signals JSON: {signals_path}")
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
