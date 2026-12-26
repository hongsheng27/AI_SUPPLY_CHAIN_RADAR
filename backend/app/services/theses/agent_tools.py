"""The agent's tools: three that read, one that ends the run (week-10.md §2.8).

This is the AgentTools that run_agent (10.27) drives. Every tool only reads:
nothing here adds, flushes or commits, so the agent cannot write evidence. The
most it can do is submit candidate ids, and submit checks each one in code
before anything downstream sees it:

- the signal exists and belongs to the current generation;
- it has not been judged for this assumption yet;
- a tool in this run actually showed it to the model.

The last rule means an id the model made up, or one a document's text told it
to nominate, is dropped even when it names a real signal. An id that fails is
dropped with its reason, and the rest go on. A submission whose shape is wrong
is refused instead, so the model can fix it (10.27).

Tool results are compact JSON text, cut to the lengths in §2.8, because every
turn re-reads the whole conversation.
"""

import json
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.providers.turns import ToolCall
from backend.app.models import (
    Company,
    CompanyNodeExposure,
    ExtractedSignal,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
)
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.hybrid import search_document_chunks_hybrid
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.schemas.ask import GraphContextKind
from backend.app.schemas.extracted_signal import SignalType
from backend.app.services.common.current_signals import current_extraction_run_ids
from backend.app.services.graph.company_context import (
    expand_graph_context,
    neighbour_kind,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import find_node_exact
from backend.app.services.theses.agent_runtime import DEFAULT_BUDGET, SUBMIT_TOOL
from backend.app.services.theses.thesis_service import existing_impact_ids

SEARCH_PASSAGES = "search_passages"
FIND_SIGNALS = "find_signals"
GRAPH_NEIGHBORS = "graph_neighbors"

SEARCH_TOP_K_DEFAULT = 5
SEARCH_TOP_K_MAX = 8
EXCERPT_CHARS = 400
SIGNAL_LIMIT_MAX = 20
SUMMARY_CHARS = 200
NEIGHBORS_MAX = 40
WHY_CHARS = 80
SEARCHED_CHARS = 300
MAX_PASSAGES = 5

OUTCOMES = ("nominated", "nothing_found")
SIGNAL_TYPES = tuple(signal_type.value for signal_type in SignalType)
DROP_REASONS = ("duplicate", "unknown", "not_current", "already_judged", "not_seen")

# (query, top_k) -> chunks. Injected so the tools can be tested without
# pgvector; hybrid_search builds the real one.
PassageSearch = Callable[[str, int], Sequence[RetrievedChunk]]


class ToolInputError(ValueError):
    """A tool call the model has to fix. The loop returns the message to the
    model as an is_error result."""


@dataclass(frozen=True)
class DroppedId:
    id: int
    reason: str


@dataclass(frozen=True)
class CheckedSubmission:
    """A submit that passed the shape check, with every id sorted into
    accepted or dropped.

    Only accepted_ids go on to the judge. why and searched are for the ledger
    and the trace: the judge never sees them (§2.8).
    """

    outcome: str
    # Every id the model sent, in its order, duplicates included.
    nominated_ids: tuple[int, ...]
    accepted_ids: tuple[int, ...]
    dropped: tuple[DroppedId, ...]
    # The first why given for each nominated id.
    whys: dict[int, str] = field(default_factory=dict)
    passages_without_signal: tuple[int, ...] = ()
    dropped_passages: tuple[DroppedId, ...] = ()
    searched: str = ""


def hybrid_search(db: Session, provider: EmbeddingProvider) -> PassageSearch:
    """The product's passage search, as the tools call it."""

    def search(query: str, top_k: int) -> Sequence[RetrievedChunk]:
        return search_document_chunks_hybrid(
            db=db, query=query, provider=provider, top_k=top_k
        )

    return search


def clip(text: str | None, limit: int) -> str:
    """Whitespace collapsed, and cut to at most limit characters."""

    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def as_int(value: object) -> int | None:
    """value as an integer, or None if it is not one.

    A string of digits counts, as out-of-range counts are pulled back in
    (bounded_int): some models quote numbers, and refusing would cost a turn
    and an error for nothing. bool is an int in Python, but true is not an id.
    """

    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value.strip()):
        return int(value)
    return None


def int_list(value: object) -> list[int] | None:
    """A list whose every item is an integer (as_int), or None."""

    if not isinstance(value, list):
        return None
    numbers: list[int] = []
    for item in value:
        number = as_int(item)
        if number is None:
            return None
        numbers.append(number)
    return numbers


def optional_text(tool_input: dict[str, Any], key: str) -> str | None:
    value = tool_input.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolInputError(f"{key} must be a string.")
    return value.strip() or None


def optional_int(tool_input: dict[str, Any], key: str) -> int | None:
    value = tool_input.get(key)
    if value is None:
        return None
    number = as_int(value)
    if number is None:
        raise ToolInputError(f"{key} must be an integer.")
    return number


def bounded_int(
    tool_input: dict[str, Any], key: str, *, default: int, maximum: int
) -> int:
    """A count the schema caps. Out of range is pulled back in, not refused:
    a refusal would cost a turn and an error for nothing."""

    value = optional_int(tool_input, key)
    if value is None:
        return default
    return min(max(value, 1), maximum)


def dumps(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


SPECS: list[dict[str, Any]] = [
    {
        "name": SEARCH_PASSAGES,
        "description": (
            "Search the corpus's passages by meaning and keywords. Returns up to "
            f"top_k passages (at most {SEARCH_TOP_K_MAX}), each with its chunk_id, "
            f"document, date and the first {EXCERPT_CHARS} characters."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "minimum": 1, "maximum": SEARCH_TOP_K_MAX},
            },
            "required": ["query"],
        },
    },
    {
        "name": FIND_SIGNALS,
        "description": (
            "List extracted signals that match every filter given; give at least "
            "one. company accepts a name, alias or ticker; node must be a graph "
            "node's exact name. Signals not yet judged for this assumption come "
            "first, and signals you were already shown come after the rest, so "
            "the same filters asked again return the next ones. Returns up to "
            f"limit signals (at most {SIGNAL_LIMIT_MAX}) and the total that "
            "matched. Only these signal_ids can be nominated."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "node": {"type": "string"},
                "signal_type": {"type": "string", "enum": list(SIGNAL_TYPES)},
                "source_document_id": {"type": "integer"},
                "limit": {"type": "integer", "minimum": 1, "maximum": SIGNAL_LIMIT_MAX},
            },
        },
    },
    {
        "name": GRAPH_NEIGHBORS,
        "description": (
            "Show the supply-chain graph around one company or one node (give "
            "exactly one): related nodes and companies, each with its relation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "node": {"type": "string"},
            },
        },
    },
    {
        "name": SUBMIT_TOOL,
        "description": (
            "End the search and hand in candidates. Nominate only signal_ids that "
            "find_signals showed you; why quotes the corpus in at most "
            f"{WHY_CHARS} characters. passages_without_signal lists chunk_ids "
            "from search_passages that bear on the assumption but have no signal. "
            "searched says what you tried. outcome is nothing_found when you "
            "nominate none."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nominations": {
                    "type": "array",
                    "maxItems": DEFAULT_BUDGET.max_nominations,
                    "items": {
                        "type": "object",
                        "properties": {
                            "signal_id": {"type": "integer"},
                            "why": {"type": "string", "maxLength": WHY_CHARS},
                        },
                        "required": ["signal_id", "why"],
                    },
                },
                "passages_without_signal": {
                    "type": "array",
                    "maxItems": MAX_PASSAGES,
                    "items": {"type": "integer"},
                },
                "searched": {"type": "string", "maxLength": SEARCHED_CHARS},
                "outcome": {"type": "string", "enum": list(OUTCOMES)},
            },
            "required": ["nominations", "searched", "outcome"],
        },
    },
]


class ThesisAgentTools:
    """The tools for one agent run on one assumption.

    Built per run: it remembers which signals and passages it has shown the
    model, and submit accepts only those.
    """

    def __init__(
        self,
        db: Session,
        *,
        thesis_id: int,
        assumption_id: int,
        search: PassageSearch,
        max_nominations: int = DEFAULT_BUDGET.max_nominations,
        judged_ids: Iterable[int] | None = None,
    ) -> None:
        self.db = db
        self.assumption_id = assumption_id
        self.search = search
        self.max_nominations = max_nominations
        # Read once: the agent writes nothing, so it cannot change during a run.
        # A caller whose round one wrote no ThesisImpact, such as an offline
        # run against the oracle, passes round one's candidates instead.
        if judged_ids is None:
            judged_ids = (
                signal_id
                for assumption, signal_id in existing_impact_ids(db, thesis_id)
                if assumption == assumption_id
            )
        self.judged_ids = frozenset(judged_ids)
        self.seen_signal_ids: set[int] = set()
        self.seen_chunk_ids: set[int] = set()
        self.resolver = CompanyResolver(db)
        self.handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            SEARCH_PASSAGES: self.search_passages,
            FIND_SIGNALS: self.find_signals,
            GRAPH_NEIGHBORS: self.graph_neighbors,
        }

    def specs(self) -> list[dict[str, Any]]:
        specs = json.loads(json.dumps(SPECS))
        nominations = specs[-1]["input_schema"]["properties"]["nominations"]
        nominations["maxItems"] = self.max_nominations
        return specs

    def dispatch(self, call: ToolCall) -> str:
        handler = self.handlers.get(call.name)
        if handler is None:
            raise ToolInputError(f"{call.name} is not a read-only tool.")
        if not isinstance(call.input, dict):
            raise ToolInputError("A tool's input is a JSON object.")
        return dumps(handler(call.input))

    # --- the three read-only tools -------------------------------------------

    def search_passages(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        query = optional_text(tool_input, "query")
        if query is None:
            raise ToolInputError("query is required.")
        top_k = bounded_int(
            tool_input, "top_k", default=SEARCH_TOP_K_DEFAULT, maximum=SEARCH_TOP_K_MAX
        )

        chunks = list(self.search(query, top_k))[:top_k]
        self.seen_chunk_ids.update(chunk.chunk_id for chunk in chunks)

        return {
            "passages": [
                {
                    "chunk_id": chunk.chunk_id,
                    "source_document_id": chunk.source_document_id,
                    "title": chunk.source_title,
                    "published_at": chunk.published_at,
                    "excerpt": clip(chunk.content, EXCERPT_CHARS),
                }
                for chunk in chunks
            ]
        }

    def find_signals(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        company_text = optional_text(tool_input, "company")
        node_text = optional_text(tool_input, "node")
        signal_type = optional_text(tool_input, "signal_type")
        document_id = optional_int(tool_input, "source_document_id")
        limit = bounded_int(
            tool_input, "limit", default=SIGNAL_LIMIT_MAX, maximum=SIGNAL_LIMIT_MAX
        )

        if (company_text, node_text, signal_type, document_id) == (None,) * 4:
            raise ToolInputError(
                "Give at least one of company, node, signal_type, source_document_id."
            )
        if signal_type is not None and signal_type not in SIGNAL_TYPES:
            raise ToolInputError(f"signal_type is one of: {', '.join(SIGNAL_TYPES)}.")

        statement = (
            select(
                ExtractedSignal.id,
                ExtractedSignal.company,
                ExtractedSignal.supply_chain_node,
                ExtractedSignal.signal_type,
                ExtractedSignal.sentiment,
                ExtractedSignal.summary,
                ExtractedSignal.time_horizon,
                ExtractedSignal.source_document_id,
                SourceDocument.title,
                SourceDocument.published_at,
            )
            .join(
                SourceDocument, SourceDocument.id == ExtractedSignal.source_document_id
            )
            .where(ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()))
        )
        matched: dict[str, str] = {}

        if company_text is not None:
            company = self.resolver.resolve(company_text)
            if company is None:
                return no_match(
                    "signals",
                    f"No company in the graph is called {company_text!r}. "
                    "Try another name or its ticker.",
                )
            matched["company"] = company.name
            statement = statement.where(ExtractedSignal.company_id == company.id)
        if node_text is not None:
            node = find_node_exact(self.db, node_text)
            if node is None:
                return no_match(
                    "signals",
                    f"No node is named exactly {node_text!r}. "
                    "graph_neighbors shows nodes' exact names.",
                )
            matched["node"] = node.name
            statement = statement.where(ExtractedSignal.node_id == node.id)
        if signal_type is not None:
            statement = statement.where(ExtractedSignal.signal_type == signal_type)
        if document_id is not None:
            statement = statement.where(
                ExtractedSignal.source_document_id == document_id
            )

        # Signals shown in an earlier call go after the rest, so a repeated
        # call pages on instead of returning the same signals again.
        rows = sorted(
            self.db.execute(statement).all(),
            key=lambda row: (
                row.id in self.judged_ids,
                row.id in self.seen_signal_ids,
                row.id,
            ),
        )
        shown = rows[:limit]
        self.seen_signal_ids.update(row.id for row in shown)

        return {
            "matched": matched,
            "total": len(rows),
            "signals": [
                {
                    "signal_id": row.id,
                    "company": row.company,
                    "node": row.supply_chain_node,
                    "type": row.signal_type,
                    "sentiment": row.sentiment,
                    "summary": clip(row.summary, SUMMARY_CHARS),
                    "time_horizon": row.time_horizon,
                    "source_document_id": row.source_document_id,
                    "source": row.title,
                    "published_at": row.published_at,
                    "already_judged": row.id in self.judged_ids,
                }
                for row in shown
            ],
        }

    def graph_neighbors(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        company_text = optional_text(tool_input, "company")
        node_text = optional_text(tool_input, "node")

        if (company_text is None) == (node_text is None):
            raise ToolInputError("Give exactly one of company or node.")

        if company_text is not None:
            company = self.resolver.resolve(company_text)
            if company is None:
                return no_match(
                    "neighbors",
                    f"No company in the graph is called {company_text!r}. "
                    "Try another name or its ticker.",
                )
            subject = {"company": company.name}
            neighbors = [
                {
                    "kind": item.kind.value,
                    "name": item.name,
                    "relation": item.relationship,
                }
                for item in expand_graph_context(self.db, company)
                if item.kind != GraphContextKind.DETECTED_COMPANY
            ]
        else:
            node = find_node_exact(self.db, node_text)
            if node is None:
                return no_match(
                    "neighbors",
                    f"No node is named exactly {node_text!r}. "
                    "A company's neighbors include its nodes' exact names.",
                )
            subject = {"node": node.name}
            neighbors = self.node_neighbors(node)

        return {
            "subject": subject,
            "total": len(neighbors),
            "neighbors": neighbors[:NEIGHBORS_MAX],
        }

    def node_neighbors(self, node: SupplyChainNode) -> list[dict[str, str]]:
        """The nodes linked to a node, each as its supplier, its customer or
        only related, then the companies exposed to it. Relations read from ->
        to, as expand_graph_context writes them."""

        arriving = self.db.execute(
            select(SupplyChainNode.name, SupplyChainNodeRelation.relation_type)
            .join(
                SupplyChainNodeRelation,
                SupplyChainNodeRelation.from_node_id == SupplyChainNode.id,
            )
            .where(SupplyChainNodeRelation.to_node_id == node.id)
            .order_by(SupplyChainNode.name)
        ).all()
        leaving = self.db.execute(
            select(SupplyChainNode.name, SupplyChainNodeRelation.relation_type)
            .join(
                SupplyChainNodeRelation,
                SupplyChainNodeRelation.to_node_id == SupplyChainNode.id,
            )
            .where(SupplyChainNodeRelation.from_node_id == node.id)
            .order_by(SupplyChainNode.name)
        ).all()
        companies = self.db.execute(
            select(Company.name, CompanyNodeExposure.exposure_type)
            .join(CompanyNodeExposure, CompanyNodeExposure.company_id == Company.id)
            .where(CompanyNodeExposure.node_id == node.id)
            .order_by(Company.name)
        ).all()

        return [
            *(
                {
                    "kind": neighbour_kind(relation, "from").value,
                    "name": name,
                    "relation": f"{name} -> {node.name} [{relation}]",
                }
                for name, relation in arriving
            ),
            *(
                {
                    "kind": neighbour_kind(relation, "to").value,
                    "name": name,
                    "relation": f"{node.name} -> {name} [{relation}]",
                }
                for name, relation in leaving
            ),
            *(
                {
                    "kind": "exposed_company",
                    "name": name,
                    "relation": f"{name} -> {node.name} [{exposure}]",
                }
                for name, exposure in companies
            ),
        ]

    # --- the way out ---------------------------------------------------------

    def submit(self, tool_input: dict[str, Any]) -> CheckedSubmission:
        """Check submit_candidates' input. Raises ToolInputError when its shape
        is wrong; otherwise sorts every id into accepted or dropped."""

        if not isinstance(tool_input, dict):
            raise ToolInputError("submit_candidates' input is a JSON object.")

        outcome = tool_input.get("outcome")
        if outcome not in OUTCOMES:
            raise ToolInputError(f"outcome is one of: {', '.join(OUTCOMES)}.")

        nominations = tool_input.get("nominations")
        if nominations is None:
            nominations = []
        if not isinstance(nominations, list):
            raise ToolInputError("nominations is a list.")
        if len(nominations) > self.max_nominations:
            raise ToolInputError(
                f"Nominate at most {self.max_nominations} signals; "
                f"this has {len(nominations)}. Keep the strongest."
            )
        signal_ids: list[int] = []
        for position, nomination in enumerate(nominations):
            signal_id = (
                as_int(nomination.get("signal_id"))
                if isinstance(nomination, dict)
                else None
            )
            if signal_id is None:
                raise ToolInputError(
                    f"nominations[{position}] needs an integer signal_id."
                )
            signal_ids.append(signal_id)

        passages = tool_input.get("passages_without_signal")
        if passages is None:
            passages = []
        chunk_ids = int_list(passages)
        if chunk_ids is None:
            raise ToolInputError("passages_without_signal is a list of chunk_ids.")
        if len(chunk_ids) > MAX_PASSAGES:
            raise ToolInputError(
                f"List at most {MAX_PASSAGES} passages_without_signal."
            )

        if outcome == "nominated" and not nominations:
            raise ToolInputError(
                "outcome is nominated, but there are no nominations. "
                "Nominate signals, or use nothing_found."
            )
        if outcome == "nothing_found" and nominations:
            raise ToolInputError(
                "outcome is nothing_found, but there are nominations. "
                "Use nominated, or remove them."
            )

        nominated_ids = tuple(signal_ids)
        whys: dict[int, str] = {}
        for signal_id, nomination in zip(signal_ids, nominations, strict=True):
            why = nomination.get("why")
            whys.setdefault(
                signal_id,
                clip(why if isinstance(why, str) else "", WHY_CHARS),
            )
        accepted, dropped = self.sort_nominations(nominated_ids)
        kept_passages, dropped_passages = sort_seen(chunk_ids, self.seen_chunk_ids)
        searched = tool_input.get("searched")

        return CheckedSubmission(
            outcome=outcome,
            nominated_ids=nominated_ids,
            accepted_ids=accepted,
            dropped=dropped,
            whys=whys,
            passages_without_signal=kept_passages,
            dropped_passages=dropped_passages,
            searched=clip(
                searched if isinstance(searched, str) else "", SEARCHED_CHARS
            ),
        )

    def sort_nominations(
        self, nominated_ids: tuple[int, ...]
    ) -> tuple[tuple[int, ...], tuple[DroppedId, ...]]:
        """Each id is checked against the database, not only against what was
        shown: the ledger then tells a made-up id (unknown) from a real one the
        model was never shown (not_seen)."""

        existing = set(
            self.db.scalars(
                select(ExtractedSignal.id).where(ExtractedSignal.id.in_(nominated_ids))
            )
        )
        current = set(
            self.db.scalars(
                select(ExtractedSignal.id).where(
                    ExtractedSignal.id.in_(nominated_ids),
                    ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()),
                )
            )
        )

        accepted: list[int] = []
        dropped: list[DroppedId] = []
        checked: set[int] = set()
        for signal_id in nominated_ids:
            if signal_id in checked:
                reason = "duplicate"
            elif signal_id not in existing:
                reason = "unknown"
            elif signal_id not in current:
                reason = "not_current"
            elif signal_id in self.judged_ids:
                reason = "already_judged"
            elif signal_id not in self.seen_signal_ids:
                reason = "not_seen"
            else:
                reason = None
            checked.add(signal_id)

            if reason is None:
                accepted.append(signal_id)
            else:
                dropped.append(DroppedId(signal_id, reason))

        return tuple(accepted), tuple(dropped)


def no_match(key: str, note: str) -> dict[str, Any]:
    """A name that resolves to nothing is an ordinary answer, not a tool
    error: trying another name is part of searching, and should not use up
    the run's error allowance."""

    return {"total": 0, key: [], "note": note}


def sort_seen(
    chunk_ids: list[int], seen: set[int]
) -> tuple[tuple[int, ...], tuple[DroppedId, ...]]:
    kept: list[int] = []
    dropped: list[DroppedId] = []
    checked: set[int] = set()
    for chunk_id in chunk_ids:
        if chunk_id in checked:
            dropped.append(DroppedId(chunk_id, "duplicate"))
        elif chunk_id not in seen:
            dropped.append(DroppedId(chunk_id, "not_seen"))
        else:
            kept.append(chunk_id)
        checked.add(chunk_id)
    return tuple(kept), tuple(dropped)
