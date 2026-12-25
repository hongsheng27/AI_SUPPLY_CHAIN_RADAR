from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Company, ExtractedSignal, SupplyChainNode
from backend.app.services.signals.extraction_run_service import (
    get_latest_successful_run_ids_by_source,
)


@dataclass(frozen=True)
class SignalGraphBackfillOutcome:
    provider_name: str
    latest_run_count: int
    inspected_signal_count: int
    company_update_count: int
    node_update_count: int
    company_unmapped_after_count: int
    node_unmapped_after_count: int
    ambiguous_company_signal_count: int
    applied: bool


def _build_unique_company_ids(
    companies: list[Company],
) -> tuple[dict[str, int], set[str]]:
    candidate_ids: dict[str, set[int]] = defaultdict(set)

    for company in companies:
        for label in (company.name, company.name_en, company.ticker):
            if label:
                candidate_ids[label].add(company.id)

    unique_ids = {
        label: next(iter(company_ids))
        for label, company_ids in candidate_ids.items()
        if len(company_ids) == 1
    }
    ambiguous_labels = {
        label for label, company_ids in candidate_ids.items() if len(company_ids) > 1
    }
    return unique_ids, ambiguous_labels


def _build_unique_node_ids(nodes: list[SupplyChainNode]) -> dict[str, int]:
    candidate_ids: dict[str, set[int]] = defaultdict(set)

    for node in nodes:
        candidate_ids[node.name].add(node.id)

    return {
        label: next(iter(node_ids))
        for label, node_ids in candidate_ids.items()
        if len(node_ids) == 1
    }


def backfill_latest_signal_graph_mapping(
    db: Session,
    *,
    provider_name: str,
    apply: bool = False,
) -> SignalGraphBackfillOutcome:
    latest_run_ids = list(
        get_latest_successful_run_ids_by_source(
            db,
            model_provider=provider_name,
        ).values()
    )

    if not latest_run_ids:
        return SignalGraphBackfillOutcome(
            provider_name=provider_name,
            latest_run_count=0,
            inspected_signal_count=0,
            company_update_count=0,
            node_update_count=0,
            company_unmapped_after_count=0,
            node_unmapped_after_count=0,
            ambiguous_company_signal_count=0,
            applied=apply,
        )

    companies = list(db.scalars(select(Company)).all())
    nodes = list(db.scalars(select(SupplyChainNode)).all())
    signals = list(
        db.scalars(
            select(ExtractedSignal)
            .where(ExtractedSignal.extraction_run_id.in_(latest_run_ids))
            .order_by(ExtractedSignal.id)
        ).all()
    )
    company_ids, ambiguous_company_labels = _build_unique_company_ids(companies)
    node_ids = _build_unique_node_ids(nodes)

    company_update_count = 0
    node_update_count = 0
    company_unmapped_after_count = 0
    node_unmapped_after_count = 0
    ambiguous_company_signal_count = 0

    for signal in signals:
        company_id = company_ids.get(signal.company) if signal.company else None
        node_id = (
            node_ids.get(signal.supply_chain_node) if signal.supply_chain_node else None
        )

        if signal.company_id is None:
            if signal.company in ambiguous_company_labels:
                ambiguous_company_signal_count += 1
            if company_id is None:
                company_unmapped_after_count += 1
            else:
                company_update_count += 1
                if apply:
                    signal.company_id = company_id

        if signal.node_id is None:
            if node_id is None:
                node_unmapped_after_count += 1
            else:
                node_update_count += 1
                if apply:
                    signal.node_id = node_id

    if apply:
        db.commit()

    return SignalGraphBackfillOutcome(
        provider_name=provider_name,
        latest_run_count=len(latest_run_ids),
        inspected_signal_count=len(signals),
        company_update_count=company_update_count,
        node_update_count=node_update_count,
        company_unmapped_after_count=company_unmapped_after_count,
        node_unmapped_after_count=node_unmapped_after_count,
        ambiguous_company_signal_count=ambiguous_company_signal_count,
        applied=apply,
    )
