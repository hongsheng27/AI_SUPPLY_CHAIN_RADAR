"""Long-context candidate selection, the 10.24 baseline (week-10.md §2.10).

One call per assumption is shown every pooled signal at once and returns the
ids that may support or weaken it. It is one more way to generate candidates,
measured against the oracle beside retrieval_v1. It does not judge: whatever
it selects would still be judged one pair at a time (§2.5), so its output is
ids only, with no direction, weight or reason.

The model is given what the judge is given about the assumption (the thesis
title, the description and the importance) and, for each signal, only the id,
company, node, type and summary. So a signal it leaves out is one it found
unrelated with less to go on than the judge had.
"""

import json
import re
from collections.abc import Iterable, Mapping

from pydantic import BaseModel, ConfigDict, Field

from backend.app.ai.prompts.rendering import render_prompt

SELECT_CANDIDATES_TOOL_NAME = "select_candidates"


class CandidateSelection(BaseModel):
    """What the tool returns. No field for a direction or a reason, so the
    model has nowhere to put a judgment."""

    model_config = ConfigDict(extra="forbid")

    signal_ids: list[int] = Field(
        description=(
            "The id of every listed signal that may support or may weaken the "
            "assumption, copied from the list. Empty when no signal may."
        )
    )


def build_select_candidates_tool() -> dict:
    return {
        "name": SELECT_CANDIDATES_TOOL_NAME,
        "description": (
            "Return the ids of the listed signals that may support or weaken "
            "one thesis assumption."
        ),
        "input_schema": CandidateSelection.model_json_schema(),
    }


# The columns of the listing, in order. The listing's first line names them.
LISTING_COLUMNS = ("id", "company", "supply_chain_node", "signal_type", "summary")

# Shown for a field the signal does not have, such as a signal with no company.
EMPTY_FIELD = "-"

_WHITESPACE = re.compile(r"\s+")


def listing_field(value: object) -> str:
    """One field on one line: any run of whitespace becomes one space, so a
    tab or a line break inside a summary cannot split a signal in two."""

    text = _WHITESPACE.sub(" ", str(value)).strip() if value is not None else ""

    return text or EMPTY_FIELD


def build_signal_listing(signals: Iterable[Mapping[str, object]]) -> str:
    """The signals, one tab-separated line each, after a line of column names.

    Each signal is a mapping with the LISTING_COLUMNS as keys. Tabs rather
    than JSON: the same 1,052 signals as compact JSON are about a quarter
    longer, and the length is paid on every call.
    """

    lines = ["\t".join(LISTING_COLUMNS)]
    lines.extend(
        "\t".join(listing_field(signal[column]) for column in LISTING_COLUMNS)
        for signal in signals
    )

    return "\n".join(lines)


# Recorded under this label. A changed text needs a new one (test_prompt_labels).
SELECT_CANDIDATES_PROMPT_VERSION = "v1-en"

# The signals come first and the assumption last. Long material before the
# question is the order long-context prompts are written in, and it puts
# everything the calls share (rules, signals, title) in front of the one part
# that changes, so the shared part can be cached across assumptions and runs.
SELECT_CANDIDATES_PROMPT_TEMPLATE = """You are the candidate selector of an AI infrastructure supply-chain research system.

Your task:
Read the extracted signals below, then select every signal that may support or may weaken the thesis assumption given after them.

What happens to your selection:
Each signal you select is later judged on its own against the assumption. A selected signal that turns out to be unrelated costs one extra check. A signal you leave out is never checked. So when a signal might bear on the assumption, select it.

How the signals are listed:
Each line inside <signals> is one signal: its id, company, supply-chain node, signal type and summary, separated by tabs. The first line names the columns. A dash means the field is empty.

Rules:
- Select a signal when it could be evidence for or against the assumption, even indirectly, for example news about a customer, supplier, product or industry trend that the thesis title or the assumption refers to.
- Leave a signal out only when it plainly has no bearing on the assumption.
- Use only the thesis title, assumption and signals provided. Do not use outside knowledge to add company relationships or facts that were not provided.
- Do not label a signal as support or weaken, do not rank the signals, and do not explain. Return ids only.
- Copy each id exactly as it appears in the id column. Do not invent ids, and list each id once.
- If no signal may support or weaken the assumption, return an empty list.
- Do not give buy, sell, target price or any other investment advice.
- Return the result only through the specified tool, matching its schema.

<signals>
{{ signal_listing }}
</signals>

<thesis_title>
{{ thesis_title }}
</thesis_title>

<assumption>
{{ assumption_json }}
</assumption>
"""


def build_select_candidates_prompt(
    *,
    thesis_title: str,
    assumption: dict,
    signal_listing: str,
    template: str | None = None,
) -> str:
    """Render the selection prompt.

    ``assumption`` is serialised as the judge's prompt serialises it, so both
    read the assumption in the same form. ``template`` defaults to the version
    authored here; passing a stored ``PromptVersion.prompt_text`` reruns that
    version instead.
    """

    return render_prompt(
        template or SELECT_CANDIDATES_PROMPT_TEMPLATE,
        {
            "signal_listing": signal_listing,
            "thesis_title": thesis_title,
            "assumption_json": json.dumps(assumption, ensure_ascii=False, indent=2),
        },
    )


# Everything before this marker is the same for every assumption of a thesis
# over one pool: the rules, the signals and the title.
SELECT_CANDIDATES_CACHE_BOUNDARY = "\n<assumption>\n"


def build_select_candidates_cache_prefix(
    *,
    thesis_title: str,
    signal_listing: str,
    template: str | None = None,
) -> str:
    """The head of the prompt that every call over this pool shares.

    Cut from the template, as the judge's prefix is, because the marker could
    also turn up inside a summary or a title but not inside the template's own
    text. Returns "" where nothing can be cached: a stored template without
    the marker, or one whose head needs the assumption.
    """

    resolved = template or SELECT_CANDIDATES_PROMPT_TEMPLATE
    occurrences = resolved.count(SELECT_CANDIDATES_CACHE_BOUNDARY)

    if occurrences == 0:
        return ""

    if occurrences > 1:
        raise ValueError(
            f"{SELECT_CANDIDATES_CACHE_BOUNDARY!r} occurs {occurrences} times in "
            "the template, so the cache boundary is ambiguous."
        )

    head = resolved[: resolved.index(SELECT_CANDIDATES_CACHE_BOUNDARY)]

    try:
        return render_prompt(
            head,
            {"signal_listing": signal_listing, "thesis_title": thesis_title},
        )
    except ValueError:
        # A head that needs the assumption, or lacks the signals or the title.
        # Caching is an optimisation, so the prompt is sent whole.
        return ""
