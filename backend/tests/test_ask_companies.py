"""The companies a question names, and what Ask searches for because of them.

Everything runs on an in-memory database with a small graph. The embedding
service and pgvector are one fake; the word index is the real one. Nothing here
calls a model.
"""

from collections.abc import Generator
from itertools import permutations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import Base
from backend.app.models import (
    Company,
    CompanyAlias,
    CompanyNodeExposure,
    DocumentChunk,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
)
from backend.app.rag import hybrid, lexical_index
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.lexical import reciprocal_rank_fusion
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.schemas.ask import AskResponse, GraphContextKind
from backend.app.services.ask.ask_service import (
    SearchPlan,
    answer_question,
    plan_search,
)
from backend.app.services.graph.company_context import expand_graph_context
from backend.app.services.graph.entity_resolution import resolve_company
from backend.scripts import run_retrieval_eval

HBM = "HBM"
ABF = "ABF Substrate"
COWOS = "CoWoS / Advanced Packaging"
AI_CHIPS = "AI Chip Demand"
EQUIPMENT = "Semiconductor & Advanced Packaging Equipment"

# Rows of the real graph: one starts at the customer, one says nothing about who
# supplies whom, and one starts at the supplier.
LINKS = (
    (COWOS, "depends_on", ABF),
    (AI_CHIPS, "related_to", HBM),
    (EQUIPMENT, "supplier_to", COWOS),
)

# Stored name, English name, ticker, alias, nodes.
COMPANIES = (
    ("Micron", "Micron Technology, Inc.", "MU", None, (HBM,)),
    ("欣興", "Unimicron Technology", "3037", "Unimicron", (ABF,)),
    ("南電", "Nan Ya PCB", "8046", None, (ABF,)),
    ("AT&S", "AT&S Austria Technologie & Systemtechnik AG", "ATS", None, (ABF,)),
    ("ASE", "ASE Technology Holding", "3711", None, (COWOS,)),
    ("Wiwynn", None, "6669", None, ()),
)

# One passage per document, so passage n is document n. Only the last one shares
# a word with anything searched below: the name of a node.
PASSAGES = ("Alpha.", "Beta.", "Gamma.", "CoWoS lead times.")

ONE_COMPANY = "Is Unimicron close to full capacity?"
TWO_ON_ONE_NODE = "Is Unimicron or Nan Ya PCB closer to full capacity?"
TWO_ON_TWO_NODES = "Does Micron or ASE gain more from AI servers?"
NO_COMPANY = "What limits substrate supply?"


def with_nodes(question: str, *nodes: str) -> str:
    lines = "\n".join(f"- {node}" for node in nodes)
    return f"{question}\n\nRelated supply-chain context:\n{lines}"


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            Company.__table__,
            CompanyAlias.__table__,
            CompanyNodeExposure.__table__,
            SupplyChainNode.__table__,
            SupplyChainNodeRelation.__table__,
            SourceDocument.__table__,
            DocumentChunk.__table__,
        ],
    )
    # The word index is kept per process, so another test's must not answer here.
    monkeypatch.setattr(lexical_index, "_cached", None)

    with Session(engine) as session:
        nodes = {
            name: SupplyChainNode(name=name)
            for name in (HBM, ABF, COWOS, AI_CHIPS, EQUIPMENT)
        }
        session.add_all(nodes.values())
        session.flush()

        for from_node, relation_type, to_node in LINKS:
            session.add(
                SupplyChainNodeRelation(
                    from_node_id=nodes[from_node].id,
                    to_node_id=nodes[to_node].id,
                    relation_type=relation_type,
                )
            )

        for name, name_en, ticker, alias, exposed_to in COMPANIES:
            company = Company(name=name, name_en=name_en, ticker=ticker)
            session.add(company)
            session.flush()

            if alias is not None:
                session.add(
                    CompanyAlias(
                        company_id=company.id,
                        alias=alias,
                        normalized_alias=alias.casefold(),
                        source="test",
                    )
                )

            for node in exposed_to:
                session.add(
                    CompanyNodeExposure(
                        company_id=company.id,
                        node_id=nodes[node].id,
                        exposure_type="exposed_to",
                    )
                )

        for number, passage in enumerate(PASSAGES, start=1):
            session.add(
                SourceDocument(
                    id=number, title="t", source_type="note", raw_text=passage
                )
            )
            session.add(
                DocumentChunk(
                    id=number,
                    source_document_id=number,
                    content=passage,
                    chunk_index=0,
                )
            )

        session.flush()
        yield session

    engine.dispose()


class FakeSearch(EmbeddingProvider):
    """The embedding service and pgvector in one, keeping what each was asked.

    A text's vector is its place in the request, which is how the dense search
    knows whose ranking to return.
    """

    def __init__(self) -> None:
        self.dense_rankings: dict[str, list[int]] = {}
        self.requests: list[tuple[list[str], str | None]] = []
        self.searched: list[str] = []

    def embed_text(self, text: str, *, input_type=None) -> list[float]:
        raise AssertionError("Ask embeds all the texts of a question together.")

    def embed_texts(self, texts: list[str], *, input_type=None) -> list[list[float]]:
        self.requests.append((texts, input_type))
        return [[float(place)] for place in range(len(texts))]

    def dense_search(self, *, db, query_embedding, top_k) -> list[RetrievedChunk]:
        texts, _ = self.requests[-1]
        query = texts[int(query_embedding[0])]
        self.searched.append(query)

        return [
            RetrievedChunk(
                chunk_id=number,
                source_document_id=number,
                source_title="t",
                source_url=None,
                published_at=None,
                chunk_index=0,
                content=PASSAGES[number - 1],
                score=0.5,
            )
            for number in self.dense_rankings.get(query, [])
        ][:top_k]


class FakeModel(LLMProvider):
    prompt = ""

    def generate_tool_input(self, *, prompt, tool, tool_name, cache_prefix=None):
        self.prompt = prompt
        return {"answer": "An answer.", "citations": []}


@pytest.fixture
def search(monkeypatch: pytest.MonkeyPatch) -> FakeSearch:
    fake = FakeSearch()
    monkeypatch.setattr(
        hybrid, "search_document_chunks_by_embedding", fake.dense_search
    )
    return fake


def ask(
    db: Session,
    search: FakeSearch,
    question: str,
    model: LLMProvider | None = None,
) -> AskResponse:
    return answer_question(
        db=db,
        question=question,
        embedding_provider=search,
        llm_provider=model or FakeModel(),
    )


# --- which companies ------------------------------------------------------------


@pytest.mark.parametrize(
    ("question", "companies"),
    [
        # Each of these used to name a company it does not mention.
        ("Is Unimicron short of substrates?", ["Unimicron Technology"]),  # Micron
        ("How much HBM goes into one AI server?", []),  # MU, Micron's ticker
        ("Why did substrate prices increase?", []),  # ASE
        ("Do OSATs get any CoWoS work?", []),  # ATS, AT&S's ticker
    ],
)
def test_a_name_inside_another_word_is_not_a_company(
    db: Session, question: str, companies: list[str]
) -> None:
    assert plan_search(db, question).companies == companies


def test_every_company_is_found_once_in_order_of_mention(db: Session) -> None:
    plan = plan_search(db, "Compare Unimicron, MU and ASE, then Unimicron again.")

    assert plan.companies == [
        "Unimicron Technology",
        "Micron Technology, Inc.",
        "ASE Technology Holding",
    ]


# --- what is searched for -------------------------------------------------------


def test_each_company_adds_a_search_for_its_nodes_and_their_neighbours(
    db: Session,
) -> None:
    # A node that is only related counts as a neighbour too, as for Micron here.
    assert plan_search(db, TWO_ON_TWO_NODES).queries == [
        TWO_ON_TWO_NODES,
        with_nodes(TWO_ON_TWO_NODES, HBM, AI_CHIPS),
        with_nodes(TWO_ON_TWO_NODES, COWOS, EQUIPMENT, ABF),
    ]


def test_companies_on_the_same_nodes_share_one_search(db: Session) -> None:
    plan = plan_search(db, TWO_ON_ONE_NODE)

    assert plan.companies == ["Unimicron Technology", "Nan Ya PCB"]
    # AT&S is on that node too, but a peer is not searched for.
    assert plan.queries == [TWO_ON_ONE_NODE, with_nodes(TWO_ON_ONE_NODE, ABF, COWOS)]


def test_a_company_without_nodes_adds_no_search(db: Session) -> None:
    question = "What does Wiwynn build?"
    plan = plan_search(db, question)

    # It has no English name either, so it goes by the stored one.
    assert plan.companies == ["Wiwynn"]
    assert plan.queries == [question]


def test_a_question_that_names_no_company_is_searched_as_it_is(db: Session) -> None:
    assert plan_search(db, NO_COMPANY) == SearchPlan(
        companies=[], graph_context=[], queries=[NO_COMPANY]
    )


# --- how it is searched ---------------------------------------------------------


def test_all_the_searches_of_a_question_are_embedded_in_one_request(
    db: Session, search: FakeSearch
) -> None:
    ask(db, search, TWO_ON_TWO_NODES)

    queries = plan_search(db, TWO_ON_TWO_NODES).queries
    assert len(queries) == 3
    assert search.requests == [(queries, "query")]
    assert search.searched == queries


def test_a_question_that_names_no_company_makes_one_search(
    db: Session, search: FakeSearch
) -> None:
    search.dense_rankings = {NO_COMPANY: [2, 1]}

    response = ask(db, search, NO_COMPANY)

    assert search.requests == [([NO_COMPANY], "query")]
    assert search.searched == [NO_COMPANY]
    # No passage shares a word with it, so there is nothing to fuse and the
    # dense passages keep their similarity.
    assert [(c.chunk_id, c.score) for c in response.retrieved_chunks] == [
        (2, 0.5),
        (1, 0.5),
    ]


def test_the_plain_questions_own_ranking_always_takes_part(
    db: Session, search: FakeSearch
) -> None:
    plain, company = plan_search(db, ONE_COMPANY).queries
    search.dense_rankings = {plain: [1], company: [2, 3]}

    found = ask(db, search, ONE_COMPANY).why_this_answer.chunks_used

    # Passage 1 comes only from the plain question. Passage 4 comes only from
    # the word index, which the node name CoWoS reaches.
    assert sorted(found) == [1, 2, 3, 4]


def test_the_order_of_the_rankings_does_not_break_a_tie() -> None:
    # Items 1 and 2 hold the same three ranks: 1, 2 and 7. Added up one by one,
    # the votes round differently in some orders and put item 2 first.
    rankings = [[1, 2], [3, 1, 4, 5, 6, 7, 2], [2, 3, 4, 5, 6, 7, 1]]

    for ordered in permutations(rankings):
        assert reciprocal_rank_fusion(list(ordered))[:2] == [1, 2]


# --- what the model and the page are given --------------------------------------


def test_the_context_covers_every_company_and_repeats_nothing(
    db: Session, search: FakeSearch
) -> None:
    model = FakeModel()
    response = ask(db, search, TWO_ON_ONE_NODE, model)
    context = response.graph_context_used
    trace = response.why_this_answer

    assert trace.detected_companies == ["Unimicron Technology", "Nan Ya PCB"]
    # The node they share has one customer, listed once.
    assert [
        item.name for item in context if item.kind == GraphContextKind.DOWNSTREAM_NODE
    ] == [COWOS]
    # Peers are not searched for, but they are still shown.
    assert (
        "AT&S Austria Technologie & Systemtechnik AG shares ABF Substrate "
        "with Unimicron Technology [exposed_to]"
    ) in trace.graph_context_used

    for lines in (
        [item.model_dump_json() for item in context],
        trace.graph_context_used,
        [line for line in model.prompt.splitlines() if line.startswith("- detected")],
    ):
        assert lines and len(lines) == len(set(lines))

    assert "Nan Ya PCB -> ABF Substrate [exposed_to]" in model.prompt
    assert "欣興" not in model.prompt and "南電" not in model.prompt


def test_the_type_of_a_link_decides_which_side_a_neighbour_is_on(db: Session) -> None:
    def kinds(question: str) -> dict[str, str]:
        context = plan_search(db, question).graph_context
        return {item.name: item.kind for item in context}

    # CoWoS depends_on ABF Substrate. ASE works in CoWoS, so ABF Substrate supplies
    # it. Unimicron works in ABF Substrate, so CoWoS is its customer.
    assert kinds("Is ASE busy?")[ABF] == "upstream_node"
    assert kinds("Is Unimicron busy?")[COWOS] == "downstream_node"
    # AI Chip Demand related_to HBM, where Micron works.
    assert kinds("Is Micron busy?")[AI_CHIPS] == "related_node"


def test_names_are_english_for_ask_and_as_stored_for_the_agent(db: Session) -> None:
    unimicron = resolve_company(db, "Unimicron")

    assert expand_graph_context(db, unimicron, english_names=True)[1].relationship == (
        "Unimicron Technology -> ABF Substrate [exposed_to]"
    )
    assert expand_graph_context(db, unimicron)[1].relationship == (
        "欣興 -> ABF Substrate [exposed_to]"
    )


# --- the evaluation -------------------------------------------------------------


def test_the_eval_finds_the_documents_ask_retrieves(
    db: Session, search: FakeSearch
) -> None:
    plain, company = plan_search(db, ONE_COMPANY).queries
    search.dense_rankings = {plain: [3, 1], company: [2, 3]}

    answered = ask(db, search, ONE_COMPANY).retrieved_chunks
    measured = run_retrieval_eval.retrieve_as_ask_does(
        db, [plain, company], search, top_k=5
    )

    assert measured == [chunk.source_document_id for chunk in answered]


@pytest.mark.parametrize("option", [["--config", "dense"], ["--tokenizer", "bigram"]])
def test_the_eval_refuses_the_graph_on_a_setup_ask_does_not_run(
    monkeypatch: pytest.MonkeyPatch, option: list[str]
) -> None:
    arguments = ["run_retrieval_eval", "--config", "hybrid", "--graph", *option]
    monkeypatch.setattr("sys.argv", arguments)

    with pytest.raises(SystemExit):
        run_retrieval_eval.main()
