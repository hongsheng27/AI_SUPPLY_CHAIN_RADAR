def build_indexed_text(title: str | None, content: str) -> str:
    """The text retrieval searches, as opposed to the text a citation quotes.

    A chunk's content is a raw slice of the source, so the document's title is
    absent from every chunk of it and a question phrased around a title matches
    nothing. Prefixing the title here rather than into content keeps the quoted
    text free of anything the source does not contain.

    Applied after chunking, so boundaries are identical with and without it and
    the only difference is the prefix.
    """

    clean_title = (title or "").strip()

    if not clean_title:
        return content

    return f"{clean_title}\n\n{content}"


def chunk_text(
    text: str,
    *,
    chunk_size: int,
    overlap: int,
) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if overlap < 0:
        raise ValueError("overlap must be greater than or equal to 0")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    clean_text = text.strip()

    if not clean_text:
        return []

    chunks: list[str] = []
    step = chunk_size - overlap
    start = 0

    while start < len(clean_text):
        end = start + chunk_size
        chunk = clean_text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += step

    return chunks
