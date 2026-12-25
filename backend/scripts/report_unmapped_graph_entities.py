import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.services.signals.extraction_run_service import (
    get_latest_successful_run_ids_by_source,
)

DEFAULT_OUTPUT_PATH = Path("outputs/graph/unmapped-entities.md")


@dataclass(frozen=True)
class SignalAuditRow:
    signal_id: int
    source_id: int
    source_title: str
    extraction_run_id: int
    signal_type: str
    extracted_company: str | None
    canonical_company: str | None
    extracted_node: str | None
    canonical_node: str | None
    summary: str
    evidence_text: str | None


def normalize_label(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = " ".join(value.split())
    return normalized or None


def markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def inline_code(value: str | None) -> str:
    if value is None:
        return "`null`"

    return f"`{value.replace('`', 'ˋ')}`"


def preview(value: str | None, max_length: int = 280) -> str:
    if value is None:
        return "—"

    normalized = " ".join(value.split())
    if len(normalized) <= max_length:
        return normalized

    return normalized[:max_length].rstrip() + "…"


def load_latest_production_rows(
    *,
    provider_name: str,
) -> tuple[list[SignalAuditRow], int]:
    with SessionLocal() as db:
        latest_run_ids_by_source = get_latest_successful_run_ids_by_source(
            db,
            model_provider=provider_name,
        )
        latest_run_ids = list(latest_run_ids_by_source.values())

        if not latest_run_ids:
            return [], 0

        statement = (
            select(
                ExtractedSignal,
                SourceDocument.title.label("source_title"),
                Company.name.label("canonical_company"),
                SupplyChainNode.name.label("canonical_node"),
            )
            .join(
                SourceDocument,
                SourceDocument.id == ExtractedSignal.source_document_id,
            )
            .join(
                ExtractionRun,
                ExtractionRun.id == ExtractedSignal.extraction_run_id,
            )
            .outerjoin(Company, Company.id == ExtractedSignal.company_id)
            .outerjoin(
                SupplyChainNode,
                SupplyChainNode.id == ExtractedSignal.node_id,
            )
            .where(ExtractedSignal.extraction_run_id.in_(latest_run_ids))
            .order_by(
                ExtractedSignal.source_document_id,
                ExtractedSignal.id,
            )
        )
        rows = db.execute(statement).all()

        audit_rows = [
            SignalAuditRow(
                signal_id=signal.id,
                source_id=signal.source_document_id,
                source_title=source_title,
                extraction_run_id=signal.extraction_run_id,
                signal_type=signal.signal_type,
                extracted_company=normalize_label(signal.company),
                canonical_company=canonical_company,
                extracted_node=normalize_label(signal.supply_chain_node),
                canonical_node=canonical_node,
                summary=signal.summary,
                evidence_text=signal.evidence_text,
            )
            for signal, source_title, canonical_company, canonical_node in rows
            if signal.extraction_run_id is not None
        ]

    return audit_rows, len(latest_run_ids)


def group_unmapped_labels(
    rows: list[SignalAuditRow],
    *,
    entity_kind: str,
) -> dict[str, list[SignalAuditRow]]:
    groups: dict[str, list[SignalAuditRow]] = defaultdict(list)

    for row in rows:
        if entity_kind == "company":
            label = row.extracted_company
            is_unmapped = row.canonical_company is None
        else:
            label = row.extracted_node
            is_unmapped = row.canonical_node is None

        if is_unmapped and label is not None:
            groups[label].append(row)

    return dict(groups)


def sorted_groups(
    groups: dict[str, list[SignalAuditRow]],
) -> list[tuple[str, list[SignalAuditRow]]]:
    return sorted(
        groups.items(),
        key=lambda item: (-len(item[1]), item[0].casefold()),
    )


def render_group_summary(
    groups: dict[str, list[SignalAuditRow]],
) -> list[str]:
    lines = [
        "| Observed label | Signals | Sources | Source IDs | Run IDs |",
        "|---|---:|---:|---|---|",
    ]

    for label, group_rows in sorted_groups(groups):
        source_ids = sorted({row.source_id for row in group_rows})
        run_ids = sorted({row.extraction_run_id for row in group_rows})
        lines.append(
            "| "
            + " | ".join(
                [
                    markdown_cell(label),
                    str(len(group_rows)),
                    str(len(source_ids)),
                    ", ".join(f"#{source_id}" for source_id in source_ids),
                    ", ".join(f"#{run_id}" for run_id in run_ids),
                ]
            )
            + " |"
        )

    if not groups:
        lines.append("| — | 0 | 0 | — | — |")

    return lines


def render_group_details(
    groups: dict[str, list[SignalAuditRow]],
    *,
    entity_kind: str,
) -> list[str]:
    lines: list[str] = []

    for index, (label, group_rows) in enumerate(sorted_groups(groups), start=1):
        source_ids = sorted({row.source_id for row in group_rows})
        lines.extend(
            [
                f"### {index}. {inline_code(label)}",
                "",
                f"- Candidate kind: `{entity_kind}`",
                f"- Signal occurrences: {len(group_rows)}",
                "- Source documents: "
                + ", ".join(f"Source #{source_id}" for source_id in source_ids),
                "- Review status: `unreviewed`",
                "",
            ]
        )

        for row in group_rows:
            lines.extend(
                [
                    (
                        f"- Signal #{row.signal_id} · Source #{row.source_id} · "
                        f"Run #{row.extraction_run_id} · `{row.signal_type}`"
                    ),
                    f"  - Source title: {row.source_title}",
                    f"  - Extracted company: {inline_code(row.extracted_company)}",
                    f"  - Canonical company: {inline_code(row.canonical_company)}",
                    f"  - Extracted node: {inline_code(row.extracted_node)}",
                    f"  - Canonical node: {inline_code(row.canonical_node)}",
                    f"  - Summary: {preview(row.summary)}",
                    f"  - Evidence preview: {preview(row.evidence_text)}",
                ]
            )

        lines.append("")

    if not groups:
        lines.extend(["No labeled unmapped candidates.", ""])

    return lines


def render_report(
    *,
    rows: list[SignalAuditRow],
    provider_name: str,
    latest_run_count: int,
) -> str:
    company_groups = group_unmapped_labels(rows, entity_kind="company")
    node_groups = group_unmapped_labels(rows, entity_kind="node")
    unlabeled_company_count = sum(
        row.canonical_company is None and row.extracted_company is None for row in rows
    )
    unlabeled_node_count = sum(
        row.canonical_node is None and row.extracted_node is None for row in rows
    )
    unmapped_company_signal_count = sum(len(group) for group in company_groups.values())
    unmapped_node_signal_count = sum(len(group) for group in node_groups.values())
    both_unmapped_count = sum(
        row.canonical_company is None
        and row.extracted_company is not None
        and row.canonical_node is None
        and row.extracted_node is not None
        for row in rows
    )
    represented_source_ids = sorted({row.source_id for row in rows})

    lines = [
        "# Unmapped Company / Node Report",
        "",
        f"Generated: {datetime.now(UTC).isoformat()}",
        f"Production provider filter: `{provider_name}`",
        "",
        "## Scope and safety",
        "",
        "- Database access was read-only.",
        (
            "- Only signals from the latest successful run for this provider per "
            "SourceDocument are included."
        ),
        (
            "- Mock runs and older successful retries are excluded to avoid "
            "double counting."
        ),
        "- This report proposes nothing and changes no canonical graph record.",
        (
            "- Evidence previews are local audit context from persisted "
            "SourceDocuments; this generated file stays under git-ignored "
            "`outputs/`."
        ),
        "",
        "## Summary",
        "",
        f"- Latest successful provider runs inspected: {latest_run_count}",
        f"- Runs with persisted signals represented: {len(represented_source_ids)}",
        f"- Persisted signals inspected: {len(rows)}",
        f"- Unmapped company labels: {len(company_groups)}",
        f"- Signals carrying an unmapped company label: {unmapped_company_signal_count}",
        (
            "- Signals with neither mapped company nor extracted company label: "
            f"{unlabeled_company_count}"
        ),
        f"- Unmapped node labels: {len(node_groups)}",
        f"- Signals carrying an unmapped node label: {unmapped_node_signal_count}",
        (
            "- Signals with neither mapped node nor extracted node label: "
            f"{unlabeled_node_count}"
        ),
        (
            "- Signals with both a labeled unmapped company and node: "
            f"{both_unmapped_count}"
        ),
        "",
        "## Unmapped company label summary",
        "",
        *render_group_summary(company_groups),
        "",
        "## Unmapped node label summary",
        "",
        *render_group_summary(node_groups),
        "",
        "## Unmapped company evidence",
        "",
        *render_group_details(company_groups, entity_kind="company"),
        "## Unmapped node evidence",
        "",
        *render_group_details(node_groups, entity_kind="node"),
    ]

    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a read-only Markdown audit of labeled unmapped companies "
            "and supply-chain nodes from latest successful extraction runs."
        )
    )
    parser.add_argument(
        "--provider",
        default="ClaudeProvider",
        help="ExtractionRun.model_provider to inspect. Default: ClaudeProvider.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Markdown output path. Default: {DEFAULT_OUTPUT_PATH}.",
    )
    args = parser.parse_args()

    rows, latest_run_count = load_latest_production_rows(
        provider_name=args.provider,
    )
    report = render_report(
        rows=rows,
        provider_name=args.provider,
        latest_run_count=latest_run_count,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"Wrote {args.output}")
    print(f"signals={len(rows)} latest_runs={latest_run_count}")


if __name__ == "__main__":
    main()
