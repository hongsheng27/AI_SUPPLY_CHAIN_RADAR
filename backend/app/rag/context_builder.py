from dataclasses import dataclass

from backend.app.rag.retrieval import RetrievedChunk


@dataclass
class CitedContextChunk:
    citation_id: str
    chunk: RetrievedChunk


def build_cited_context_chunks(
    chunks: list[RetrievedChunk],
) -> list[CitedContextChunk]:
    return [
        CitedContextChunk(
            citation_id=f"S{index}",
            chunk=chunk,
        )
        for index, chunk in enumerate(chunks, start=1)
    ]


def format_rag_context(
    cited_chunks: list[CitedContextChunk],
) -> str:
    sections: list[str] = []

    for cited_chunk in cited_chunks:
        chunk = cited_chunk.chunk
        source_lines = [
            f"[Source {cited_chunk.citation_id}]",
            f"source_document_id: {chunk.source_document_id}",
            f"chunk_id: {chunk.chunk_id}",
            f"title: {chunk.source_title}",
            f"score: {chunk.score:.4f}",
        ]

        if chunk.source_url:
            source_lines.append(f"url: {chunk.source_url}")

        if chunk.published_at:
            source_lines.append(f"published_at: {chunk.published_at}")

        source_lines.extend(
            [
                "content:",
                chunk.content.strip(),
            ]
        )

        sections.append("\n".join(source_lines))
    return "\n\n".join(sections)
