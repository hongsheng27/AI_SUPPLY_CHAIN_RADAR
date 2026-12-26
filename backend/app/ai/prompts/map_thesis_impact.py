import json

from backend.app.ai.prompts.rendering import render_prompt
from backend.app.schemas.thesis import ThesisImpactMappingResult

THESIS_IMPACT_TOOL_NAME = "map_thesis_impact"


def build_thesis_impact_tool() -> dict:
    return {
        "name": THESIS_IMPACT_TOOL_NAME,
        "description": (
            "Map one extracted signal to one thesis assumption as "
            "support, weaken, neutral, or unclear."
        ),
        "input_schema": ThesisImpactMappingResult.model_json_schema(),
    }


# Recorded under this label. A changed text needs a new one (test_prompt_labels).
THESIS_IMPACT_PROMPT_VERSION = "v1-en"

# A module-level template rather than an f-string inside the function, so it can
# be recorded as a PromptVersion and a stored version rerun (see rendering.py).
# Kept byte for byte as the f-string produced it, the two-space indent and the
# trailing spaces included: it is the text R6 tried on Flash, and tidying it would
# be a prompt change that needs its own version.
THESIS_IMPACT_PROMPT_TEMPLATE = """You are the evidence mapper of an AI infrastructure supply-chain research system.

  Your task:
  Judge the impact of one ExtractedSignal on one ThesisAssumption.

  Judge only the relationship between this one signal and this one assumption.
  Do not combine other signals, and do not produce an overall thesis verdict.

  impact definitions:
  - support: the signal provides evidence consistent with the assumption, giving it more support.
  - weaken: the signal provides evidence contrary to the assumption, or clearly weakens it.
  - neutral: the signal relates to the assumption but neither clearly supports nor weakens it.
  - unclear: the information is insufficient or the relationship is ambiguous, so the direction cannot be judged reliably.

  impact_weight definitions:
  - high: the signal clearly affects a core assumption, and the evidence is strong, direct or highly relevant.
  - medium: the signal relates to the assumption, but more indirectly, or not enough to form strong evidence on its own.
  - low: mainly background information, a weaker relationship or limited evidence quality.
  - unknown: the importance of this signal to the assumption cannot be judged.

  confidence_level means:
  your confidence that this signal-to-assumption mapping is correct.
  It is not the confidence_level of the ExtractedSignal extraction itself.

  Rules:
  - Use only the thesis title, assumption and signal provided.
  - Do not use outside knowledge to add company relationships or facts that were not provided.
  - Do not classify "no evidence" as weaken.
  - If the signal is only relevant background, use neutral.
  - If the relationship between the signal and the assumption cannot be confirmed, use unclear.
  - impact_weight is the importance of this signal to this thesis assumption,
    not the signal's own salience.
  - evidence_directness is how directly the evidence bears on the signal's own company or node;
    it does not mean the evidence is direct for the thesis assumption.
  - reason must explain why this one signal is support, weaken, neutral or unclear.
  - reason must not claim that the overall thesis holds, fails or is proven.
  - Do not output thesis_id, assumption_id, signal_id or graph_distance.
  - Do not give buy, sell, target price or any other investment advice.
  - Return the result only through the specified tool, matching its schema.

  <thesis_title>
  {{ thesis_title }}
  </thesis_title>

  <assumption>
  {{ assumption_json }}
  </assumption>

  <signal>
  {{ signal_json }}
  </signal>
  """


def build_thesis_impact_prompt(
    *,
    thesis_title: str,
    assumption: dict,
    signal: dict,
    template: str | None = None,
) -> str:
    """Render the judge prompt.

    ``template`` defaults to the version authored here; passing a stored
    ``PromptVersion.prompt_text`` reruns that version instead.
    """

    return render_prompt(
        template or THESIS_IMPACT_PROMPT_TEMPLATE,
        {
            "thesis_title": thesis_title,
            "assumption_json": json.dumps(assumption, ensure_ascii=False, indent=2),
            "signal_json": json.dumps(signal, ensure_ascii=False, indent=2),
        },
    )


# Everything before this marker is the same on every call for one assumption: the
# rules, the thesis title and the assumption. Only the signal comes after it.
THESIS_IMPACT_CACHE_BOUNDARY = "\n  <signal>\n"


def build_thesis_impact_cache_prefix(
    *,
    thesis_title: str,
    assumption: dict,
    template: str | None = None,
) -> str:
    """The head of the judge prompt that one assumption's calls share.

    A batch judges one assumption against up to 80 signals, so all but the
    signal repeats on each call. Cut from the template rather than from the
    rendered prompt: the marker could also turn up inside a title or an
    assumption someone typed, but not inside the template's own text, which is
    checked below. Rendering the head alone gives the same characters as the
    start of the full prompt, since no placeholder spans the cut.

    Returns "" where nothing can be cached, as cacheable_prefix in
    extract_signal does: a stored template without the marker, or one whose
    head holds something other than the title and the assumption.
    """

    resolved = template or THESIS_IMPACT_PROMPT_TEMPLATE
    occurrences = resolved.count(THESIS_IMPACT_CACHE_BOUNDARY)

    if occurrences == 0:
        return ""

    if occurrences > 1:
        raise ValueError(
            f"{THESIS_IMPACT_CACHE_BOUNDARY!r} occurs {occurrences} times in the "
            "template, so the cache boundary is ambiguous."
        )

    head = resolved[: resolved.index(THESIS_IMPACT_CACHE_BOUNDARY)]

    try:
        return render_prompt(
            head,
            {
                "thesis_title": thesis_title,
                # Serialised exactly as build_thesis_impact_prompt does, or the
                # head would not match the prompt and would be sent uncached.
                "assumption_json": json.dumps(assumption, ensure_ascii=False, indent=2),
            },
        )
    except ValueError:
        # render_prompt refuses a head that needs the signal, or lacks the title
        # or the assumption. Caching is an optimisation, so send it whole.
        return ""
