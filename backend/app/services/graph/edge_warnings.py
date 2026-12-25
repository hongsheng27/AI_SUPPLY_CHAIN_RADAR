"""What to tell a reader about a link of the graph that is not fully backed."""

NO_SOURCE_NOTE = "Entered by hand; no source document is attached."


def edge_schema_warning(
    relation_warning: str | None,
    source_document_id: int | None,
) -> str | None:
    warnings = [relation_warning]
    if source_document_id is None:
        warnings.append(NO_SOURCE_NOTE)
    combined = " ".join(warning for warning in warnings if warning)
    return combined or None
