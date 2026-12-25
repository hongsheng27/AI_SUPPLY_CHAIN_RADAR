"""What to tell a reader about an edge stored before today's schema."""

LEGACY_SOURCE_WARNING = "This legacy edge has no source_document_id."


def edge_schema_warning(
    relation_warning: str | None,
    source_document_id: int | None,
) -> str | None:
    warnings = [relation_warning]
    if source_document_id is None:
        warnings.append(LEGACY_SOURCE_WARNING)
    combined = " ".join(warning for warning in warnings if warning)
    return combined or None
