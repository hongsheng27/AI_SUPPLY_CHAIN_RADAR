from backend.app.schemas.extracted_signal import ExtractedSignalCreate


SALIENCE_PRIORITY = {
    "high": 3,
    "medium": 2,
    "low": 1,
    "unknown": 0,
}

EVIDENCE_LEVEL_PRIORITY = {
    "primary": 4,
    "secondary": 3,
    "tertiary": 2,
    "weak": 1,
    "unknown": 0,
}

CONFIDENCE_LEVEL_PRIORITY = {
    "high": 3,
    "medium": 2,
    "low": 1,
    "unknown": 0,
}


def build_dedupe_key(
    signal: ExtractedSignalCreate,
) -> tuple[str | None, str | None, str]:
    return (
        signal.company,
        signal.supply_chain_node,
        signal.signal_type.value,
    )


def signal_priority(
    signal: ExtractedSignalCreate,
) -> tuple[int, int, int]:
    return (
        SALIENCE_PRIORITY[signal.salience.value],
        EVIDENCE_LEVEL_PRIORITY[signal.evidence_level.value],
        CONFIDENCE_LEVEL_PRIORITY[signal.confidence_level.value],
    )


def dedupe_signals(
    signals: list[ExtractedSignalCreate],
) -> list[ExtractedSignalCreate]:
    best_by_key: dict[
        tuple[str | None, str | None, str],
        ExtractedSignalCreate,
    ] = {}

    for signal in signals:
        key = build_dedupe_key(signal)
        current = best_by_key.get(key)

        if current is None:
            best_by_key[key] = signal
            continue

        if signal_priority(signal) > signal_priority(current):
            best_by_key[key] = signal

    return list(best_by_key.values())
