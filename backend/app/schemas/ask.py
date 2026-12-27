from enum import StrEnum

from pydantic import BaseModel, Field


class AnswerConfidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class Citation(BaseModel):
    source_document_id: int
    chunk_id: int
    title: str
    url: str | None = None
    excerpt: str = Field(min_length=1)


class GraphContextKind(StrEnum):
    DETECTED_COMPANY = "detected_company"
    EXPOSED_NODE = "exposed_node"
    UPSTREAM_NODE = "upstream_node"
    DOWNSTREAM_NODE = "downstream_node"
    # Linked, by a link that does not say who supplies whom.
    RELATED_NODE = "related_node"
    PEER_COMPANY = "peer_company"


class GraphContextItem(BaseModel):
    kind: GraphContextKind
    name: str
    relationship: str


class RetrievedChunk(BaseModel):
    chunk_id: int
    source_document_id: int
    title: str
    score: float
    content_preview: str


class WhyThisAnswerTrace(BaseModel):
    detected_companies: list[str] = Field(default_factory=list)
    graph_context_used: list[str] = Field(default_factory=list)
    retrieved_sources: list[str] = Field(default_factory=list)
    chunks_used: list[int] = Field(default_factory=list)


class AskResponse(BaseModel):
    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: AnswerConfidence = AnswerConfidence.UNKNOWN
    missing_information: list[str] = Field(default_factory=list)
    graph_context_used: list[GraphContextItem] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    why_this_answer: WhyThisAnswerTrace


class AnswerCitation(BaseModel):
    # The model fills this in through the tool's schema, which carries the
    # description. With none, the field read as each citation's own id, and Flash
    # numbered its excerpts (S3-1, S3-die-size) instead of naming the source (R8).
    citation_id: str = Field(
        description=(
            "The id of the source the excerpt comes from, exactly as the retrieved "
            "context shows it, such as S1 or S2. Excerpts from the same source "
            "repeat that source's id."
        )
    )
    source_document_id: int
    chunk_id: int
    excerpt: str = Field(min_length=1)


class AnswerWithCitationsResult(BaseModel):
    answer: str = Field(min_length=1)
    citations: list[AnswerCitation] = Field(default_factory=list)
    confidence: AnswerConfidence = AnswerConfidence.UNKNOWN
    missing_information: list[str] = Field(default_factory=list)
