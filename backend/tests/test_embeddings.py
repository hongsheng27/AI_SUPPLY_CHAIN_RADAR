from backend.app.rag.embeddings import MockEmbeddingProvider


def test_mock_embedding_supports_pgvector_dimensions() -> None:
    provider = MockEmbeddingProvider(dimensions=1024)

    first = provider.embed_text("TSMC", input_type="query")
    second = provider.embed_text("TSMC", input_type="query")

    assert len(first) == 1024
    assert first == second
    assert all(-1.0 <= value <= 1.0 for value in first)


def test_mock_embedding_input_type_changes_vector() -> None:
    provider = MockEmbeddingProvider(dimensions=1024)

    query = provider.embed_text("TSMC", input_type="query")
    document = provider.embed_text("TSMC", input_type="document")

    assert query != document
