"""Do the graph's links help Ask find the right documents?
(docs/learning/week-12-ask-registration.md)

The questions in ask_links_eval_set.py each name a company the graph knows. Each
is searched once in three ways, all with the functions Ask or run_retrieval_eval
already use: hybrid search without the graph, the search Ask makes with the 9
links of before week 12, and the same search with today's 41. The registration
fixes the questions, the expected documents, both lists of links and the rule;
this script refuses to run when any of them differ.

    run      search every question three ways and write what was found
    score    the means, the counts of better and worse, and the registered rule

It wants a copy of the database and refuses the real ones. Both graph versions
have the same companies, names and company-step links: week 12's seeds run inside
a transaction that is rolled back, and the 9-link version differs only in the
links between steps. It needs query vectors and calls no language model.
"""

import argparse
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models import (
    Company,
    CompanyAlias,
    SupplyChainNode,
    SupplyChainNodeRelation,
)
from backend.app.rag.embeddings import build_embedding_provider
from backend.app.rag.lexical_index import build_lexical_index
from backend.app.services.ask.ask_service import plan_search
from backend.app.services.graph.entity_resolution import normalize_company_text
from backend.scripts.ask_links_eval_set import ASK_LINK_CASES, AskLinkCase
from backend.scripts.build_oracle import EVAL_DIR
from backend.scripts.compare_graph_links import (
    LINKS_SHA256,
    NEW_LINKS,
    OLD_LINKS,
    REAL_DATABASES,
    TestRefusedError,
    links_hash,
)
from backend.scripts.run_retrieval_eval import (
    DEFAULT_TOP_K,
    QueryEmbeddingCache,
    corpus_size,
    retrieve,
    retrieve_as_ask_does,
)
from backend.scripts.seed_company_aliases import ALIASES, listed_english_aliases
from backend.scripts.seed_supply_chain_graph import (
    COMPANIES,
    RELATIONS,
    seed_supply_chain_graph,
)

REGISTRATION = "docs/learning/week-12-ask-registration.md"
RESULT = EVAL_DIR / "ask-links-test.json"
VECTORS = EVAL_DIR / "ask-links-query-embeddings.json"

# The links between steps before week 12, as the seed had them.
OLD_RELATIONS = (
    ("AI Chip Demand", "Advanced Node", "depends_on"),
    ("AI Chip Demand", "HBM", "related_to"),
    ("CoWoS / Advanced Packaging", "ABF Substrate", "depends_on"),
    ("PCB Wet Process Equipment", "PCB / CCL", "upstream_of"),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "CoWoS / Advanced Packaging",
        "supplier_to",
    ),
    (
        "Semiconductor Packaging & Testing (OSAT)",
        "CoWoS / Advanced Packaging",
        "related_to",
    ),
    ("Passive Components / MLCC", "Power / Cooling", "supplier_to"),
    ("Power Semiconductors / Power IC", "Power / Cooling", "supplier_to"),
    ("Mature / Specialty Foundry", "Power Semiconductors / Power IC", "supplier_to"),
)

# sha256 of what the registration fixes, from links_hash() and cases_hash().
OLD_LINKS_SHA256 = "4066f24bc5c9e89c6cdf041f57119a215098da65c3165b148b110c5ef59b21f0"
CASES_SHA256 = "19335aa8fd71543f870b496ba2969c9d6204bc7e04ff856b3c61383879e3d4bd"

NO_GRAPH = "no_graph"
VERSIONS = (NO_GRAPH, OLD_LINKS, NEW_LINKS)

MIN_LEAD = Fraction(5, 100)
MAX_P = Fraction(5, 100)


def cases_hash(cases: Iterable[AskLinkCase] = ASK_LINK_CASES) -> str:
    text = json.dumps(
        [[case.id, case.question, sorted(case.expected)] for case in cases],
        ensure_ascii=False,
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_registered(database: str | None) -> None:
    if database in REAL_DATABASES:
        raise TestRefusedError(
            f"{database} is a real database. Use a copy with another name."
        )
    changed = [
        name
        for name, now, registered in (
            ("the questions or their documents", cases_hash(), CASES_SHA256),
            ("the 41 links", links_hash(), LINKS_SHA256),
            ("the 9 links", links_hash(OLD_RELATIONS), OLD_LINKS_SHA256),
        )
        if now != registered
    ]
    if changed:
        raise TestRefusedError(
            f"Not as registered ({REGISTRATION}): {', '.join(changed)}."
        )


# --- run ------------------------------------------------------------------------


def seed_names(db: Session) -> None:
    """The names of companies the product's own seed would add."""

    company_ids = dict(db.execute(select(Company.name, Company.id)).all())
    known = set(db.scalars(select(CompanyAlias.normalized_alias)))
    for alias in (*ALIASES, *listed_english_aliases()):
        normalized = normalize_company_text(alias.alias)
        if normalized in known:
            continue
        known.add(normalized)
        db.add(
            CompanyAlias(
                company_id=company_ids[alias.company],
                alias=alias.alias,
                normalized_alias=normalized,
                source=alias.source,
                note=alias.note,
            )
        )
    db.flush()


def put_links(db: Session, relations: Iterable[tuple[str, str, str]]) -> None:
    """These links between steps and no others."""

    node_ids = dict(db.execute(select(SupplyChainNode.name, SupplyChainNode.id)).all())
    db.execute(delete(SupplyChainNodeRelation))
    db.add_all(
        SupplyChainNodeRelation(
            from_node_id=node_ids[source],
            to_node_id=node_ids[target],
            relation_type=kind,
        )
        for source, target, kind in relations
    )
    db.flush()


@dataclass(frozen=True)
class Searches:
    """What a question makes Ask search for, and the companies it names."""

    companies: list[str]
    queries: list[str]


def graph_searches(
    db: Session, cases: Sequence[AskLinkCase] = ASK_LINK_CASES
) -> dict[str, dict[str, Searches]]:
    """Each graph version's searches. Leaves the database as it was."""

    searches: dict[str, dict[str, Searches]] = {}
    try:
        seed_supply_chain_graph(db)
        seed_names(db)
        companies = db.scalar(select(func.count(Company.id)))
        if companies != len(COMPANIES):
            raise TestRefusedError(
                f"The copy has {companies} companies, not {len(COMPANIES)}."
            )
        for version, relations in ((OLD_LINKS, OLD_RELATIONS), (NEW_LINKS, RELATIONS)):
            put_links(db, relations)
            searches[version] = {}
            for case in cases:
                plan = plan_search(db, case.question)
                if not plan.companies:
                    raise TestRefusedError(f"{case.id} names no company of the graph.")
                searches[version][case.id] = Searches(plan.companies, plan.queries)
    finally:
        db.rollback()
    return searches


def run(db: Session, result: Path, vectors: Path) -> None:
    if result.exists():
        raise TestRefusedError(f"{result} exists. The test runs once.")

    database = db.get_bind().url.database
    check_registered(database)
    searches = graph_searches(db)

    embeddings = QueryEmbeddingCache(vectors, build_embedding_provider())
    embeddings.warm(
        [case.question for case in ASK_LINK_CASES]
        + [
            query
            for version in searches.values()
            for search in version.values()
            for query in search.queries
        ]
    )

    lexical = build_lexical_index(db)
    rows = []
    for case in ASK_LINK_CASES:
        found = {
            NO_GRAPH: retrieve(
                db=db,
                config="hybrid",
                query=case.question,
                query_embedding=embeddings.embed_text(case.question),
                lexical=lexical,
                top_k=DEFAULT_TOP_K,
                fusion_overlaps=[],
            )
        }
        for version, by_case in searches.items():
            found[version] = retrieve_as_ask_does(
                db, by_case[case.id].queries, embeddings, DEFAULT_TOP_K
            )
        rows.append(
            {
                "id": case.id,
                "companies": searches[NEW_LINKS][case.id].companies,
                "same_searches": searches[OLD_LINKS][case.id].queries
                == searches[NEW_LINKS][case.id].queries,
                "expected": sorted(case.expected),
                "found": found,
            }
        )

    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(
        json.dumps(
            {
                "registration": REGISTRATION,
                "cases_sha256": cases_hash(),
                "database": database,
                "corpus": corpus_size(db),
                "top_k": DEFAULT_TOP_K,
                "queries_embedded": embeddings.api_calls,
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"{len(rows)} questions, {embeddings.api_calls} queries embedded: {result}")


# --- score ----------------------------------------------------------------------


def recall(found: Iterable[int], expected: Iterable[int]) -> Fraction:
    wanted = set(expected)
    return Fraction(len(wanted & set(found)), len(wanted))


def mean(values: Sequence[Fraction]) -> Fraction:
    return sum(values, Fraction(0)) / len(values)


def sign_test(better: int, worse: int) -> Fraction:
    """Two-sided and exact, over the questions that changed."""

    changed = better + worse
    if not changed:
        return Fraction(1)
    tail = sum(comb(changed, k) for k in range(min(better, worse) + 1))
    return min(Fraction(1), Fraction(2 * tail, 2**changed))


@dataclass(frozen=True)
class Comparison:
    better: int
    worse: int
    same: int
    lead: Fraction
    p: Fraction

    @property
    def verdict(self) -> str:
        """The registered rule."""

        if self.lead <= 0:
            return "lost"
        passed = self.lead >= MIN_LEAD and self.better > self.worse and self.p < MAX_P
        return "passed" if passed else "unclear"


def compare(ours: Sequence[Fraction], theirs: Sequence[Fraction]) -> Comparison:
    pairs = list(zip(ours, theirs, strict=True))
    better = sum(mine > other for mine, other in pairs)
    worse = sum(mine < other for mine, other in pairs)
    return Comparison(
        better=better,
        worse=worse,
        same=len(pairs) - better - worse,
        lead=mean(ours) - mean(theirs),
        p=sign_test(better, worse),
    )


def recalls(rows: Sequence[Mapping[str, Any]], version: str) -> list[Fraction]:
    return [recall(row["found"][version], row["expected"]) for row in rows]


def report(name: str, comparison: Comparison) -> str:
    return (
        f"{name}: {float(comparison.lead):+.3f}; better {comparison.better}, "
        f"worse {comparison.worse}, same {comparison.same}; "
        f"p {float(comparison.p):.3f}"
    )


def score(result: Path) -> None:
    data = json.loads(result.read_text(encoding="utf-8"))
    if data["cases_sha256"] != CASES_SHA256:
        raise TestRefusedError("The result is from other questions or documents.")
    rows = data["rows"]
    groups: list[tuple[str, Callable[[Mapping[str, Any]], bool]]] = [
        ("all", lambda row: True),
        ("one company", lambda row: len(row["companies"]) == 1),
        ("two or more", lambda row: len(row["companies"]) > 1),
    ]

    for name, belongs in groups:
        mine = [row for row in rows if belongs(row)]
        if not mine:
            continue
        by_version = {version: recalls(mine, version) for version in VERSIONS}
        print(f"\n{name}: {len(mine)} questions")
        for version in VERSIONS:
            print(f"  {version}: recall@5 {float(mean(by_version[version])):.3f}")
        for other in (NO_GRAPH, OLD_LINKS):
            comparison = compare(by_version[NEW_LINKS], by_version[other])
            print("  " + report(f"{NEW_LINKS} against {other}", comparison))
            if name == "all":
                print(f"    {comparison.verdict}")
        comparison = compare(by_version[OLD_LINKS], by_version[NO_GRAPH])
        print("  " + report(f"{OLD_LINKS} against {NO_GRAPH}", comparison))

    print("\nQuestions that changed")
    for row in rows:
        values = [
            recall(row["found"][version], row["expected"]) for version in VERSIONS
        ]
        if len(set(values)) > 1:
            shown = "  ".join(
                f"{version} {float(value):.2f}"
                for version, value in zip(VERSIONS, values, strict=True)
            )
            print(f"  {row['id']} ({len(row['companies'])} named): {shown}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Test the graph's links on Ask.")
    parser.add_argument("command", choices=("run", "score"))
    command = parser.parse_args(argv).command

    try:
        if command == "score":
            score(RESULT)
        else:
            with SessionLocal() as db:
                run(db, RESULT, VECTORS)
    except TestRefusedError as error:
        raise SystemExit(f"Refused: {error}") from None


if __name__ == "__main__":
    main()
