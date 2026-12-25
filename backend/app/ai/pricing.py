"""Estimated dollar cost of a model call, from the usage its provider reports.

Every figure here is an estimate and is shown as one (week-10.md §2.9). The
prices are copied from where this repo already recorded them, with the source
named beside each, rather than typed from memory. A model without a recorded
price gets no estimate at all: a guessed price would look like a measurement.
"""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    """US dollars per million tokens."""

    input: float
    cache_write: float
    cache_read: float
    output: float
    source: str


MODEL_PRICES: dict[str, ModelPrice] = {
    "claude-sonnet-5": ModelPrice(
        input=2.0,
        cache_write=2.5,
        cache_read=0.2,
        output=10.0,
        source="backend/scripts/probe_ask_end_turn.py, PRICES",
    ),
    # List price. DeepInfra charged about half of it on 2026-12-12, so estimates
    # for this model run high. It bills a cache write as ordinary input.
    "deepseek-ai/DeepSeek-V4.1-Flash-1017": ModelPrice(
        input=0.20,
        cache_write=0.20,
        cache_read=0.006,
        output=0.60,
        source="backend/scripts/probe_deepinfra.py, PRICES and cost_of",
    ),
}


def estimate_cost_usd(
    model: str | None,
    usage: Mapping[str, int | None] | None,
) -> float | None:
    """Dollars for one call, or None when the usage or the price is unknown.

    Uses the usage keys ClaudeProvider reports. input_tokens excludes the cached
    part, which comes in the two cache counts, so the four are added, not
    overlapped. Output includes any thinking, which is billed as output.
    """

    if model is None or usage is None:
        return None

    price = MODEL_PRICES.get(model)
    if price is None:
        return None

    def tokens(key: str) -> int:
        return usage.get(key) or 0

    return (
        tokens("input_tokens") * price.input
        + tokens("cache_creation_input_tokens") * price.cache_write
        + tokens("cache_read_input_tokens") * price.cache_read
        + tokens("output_tokens") * price.output
    ) / 1_000_000
