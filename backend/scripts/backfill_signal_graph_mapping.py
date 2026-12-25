import argparse

from backend.app.core.database import SessionLocal
from backend.app.services.signals.signal_graph_backfill_service import (
    SignalGraphBackfillOutcome,
    backfill_latest_signal_graph_mapping,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill null Company and SupplyChainNode foreign keys on signals "
            "from the latest successful extraction run per source."
        )
    )
    parser.add_argument(
        "--provider",
        default="ClaudeProvider",
        help="ExtractionRun.model_provider to inspect (default: ClaudeProvider).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist exact-match updates. Without this flag the command is read-only.",
    )
    return parser


def print_outcome(outcome: SignalGraphBackfillOutcome) -> None:
    mode = "APPLY" if outcome.applied else "DRY RUN"
    print(f"Signal graph mapping backfill: {mode}")
    print(f"Provider: {outcome.provider_name}")
    print(f"Latest successful runs: {outcome.latest_run_count}")
    print(f"Signals inspected: {outcome.inspected_signal_count}")
    print(f"Company IDs to update: {outcome.company_update_count}")
    print(f"Node IDs to update: {outcome.node_update_count}")
    print(f"Company IDs remaining unmapped: {outcome.company_unmapped_after_count}")
    print(f"Node IDs remaining unmapped: {outcome.node_unmapped_after_count}")
    print(
        "Signals with ambiguous exact company labels: "
        f"{outcome.ambiguous_company_signal_count}"
    )
    if not outcome.applied:
        print("No database rows were changed. Re-run with --apply to persist updates.")


def main() -> None:
    args = build_parser().parse_args()
    with SessionLocal() as db:
        outcome = backfill_latest_signal_graph_mapping(
            db,
            provider_name=args.provider,
            apply=args.apply,
        )
    print_outcome(outcome)


if __name__ == "__main__":
    main()
