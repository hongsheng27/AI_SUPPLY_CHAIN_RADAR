from backend.app.schemas.extracted_signal import ExtractedSignalCreate


def is_grounded_in_source(
    *,
    source_text: str,
    evidence_text: str | None,
) -> bool:
    if evidence_text is None:
        return False

    return evidence_text in source_text


def filter_grounded_signals(
    *,
    source_text: str,
    signals: list[ExtractedSignalCreate],
) -> tuple[list[ExtractedSignalCreate], list[ExtractedSignalCreate]]:
    grounded: list[ExtractedSignalCreate] = []
    rejected: list[ExtractedSignalCreate] = []

    for signal in signals:
        if is_grounded_in_source(
            source_text=source_text,
            evidence_text=signal.evidence_text,
        ):
            grounded.append(signal)
        else:
            rejected.append(signal)

    return (grounded, rejected)
