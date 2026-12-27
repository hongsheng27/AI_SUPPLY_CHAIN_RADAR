"""Turning a draft thesis's narrative into draft assumptions (week-10.md §2.2, §2.4).

One forced tool call, and the gates around it:

    before the call   a draft with a narrative and no judgments, so a call whose
                      result would be refused is never paid for
    the call          the decompose_thesis tool, the only way to answer
    validation        ThesisDecompositionResult: 1 to 6 assumptions, no extra
                      fields, so nothing that fails it reaches the database
    node matching     exact names only; a name with no node is saved as null and
                      reported, never guessed
    before writing    the thesis row is locked and checked again: the call takes
                      seconds, and the user may have confirmed the thesis meanwhile
    the write         old assumptions out, new ones in, title and node replaced

The service flushes and leaves the commit to the caller, as store_thesis_impact does,
so the delete and the inserts are committed together or not at all.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.decompose_thesis import (
    THESIS_DECOMPOSITION_TOOL_NAME,
    build_thesis_decomposition_prompt,
    build_thesis_decomposition_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.schemas.thesis import (
    ImpactWeight,
    ThesisDecompositionResult,
    ThesisStatus,
)
from backend.app.services.graph.graph_mapping import find_node_exact


class DecompositionRefusedError(RuntimeError):
    """The thesis cannot be decomposed in its current state."""


class DecompositionOutputError(RuntimeError):
    """The model's decomposition failed validation, so nothing was written."""


@dataclass(frozen=True)
class DecompositionOutcome:
    thesis: InvestmentThesis
    assumptions: list[ThesisAssumption]
    # Names the model gave that match no node. Those assumptions were saved without
    # one, so their candidates come only from the companies they name and from
    # semantic similarity, and the user is told which (week-10.md §2.2).
    unmatched_node_names: list[str]


# For the tie-break in derive_thesis_node_id. "unknown" ranks last: the tool does
# not offer it, but the schema still accepts it.
IMPORTANCE_RANK = {
    ImpactWeight.HIGH: 0,
    ImpactWeight.MEDIUM: 1,
    ImpactWeight.LOW: 2,
    ImpactWeight.UNKNOWN: 3,
}


def check_can_decompose(db: Session, thesis: InvestmentThesis) -> None:
    """Refuse unless the thesis is a draft with a narrative and no judgments.

    A draft should have no judgments; one that does was reached around the flow,
    and replacing its assumptions would leave those judgments pointing at
    assumptions that no longer exist (week-10.md §2.4).
    """

    if thesis.status != ThesisStatus.DRAFT:
        raise DecompositionRefusedError(
            f"Thesis {thesis.id} is {thesis.status}; only a draft can be decomposed."
        )

    if not (thesis.raw_narrative or "").strip():
        raise DecompositionRefusedError(
            f"Thesis {thesis.id} has no narrative to decompose."
        )

    judged = db.scalar(
        select(ThesisImpact.id).where(ThesisImpact.thesis_id == thesis.id).limit(1)
    )

    if judged is not None:
        raise DecompositionRefusedError(
            f"Thesis {thesis.id} already has judgments, and replacing its "
            "assumptions would orphan them. Archive it and start a new thesis."
        )


def validate_decomposition(raw: dict) -> ThesisDecompositionResult:
    try:
        return ThesisDecompositionResult.model_validate(raw)
    except ValidationError as error:
        # Where and what, without the inputs, which repeat the model's text.
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc']) or 'output'}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)[:3]
        )

        raise DecompositionOutputError(
            f"The decomposition failed validation ({error.error_count()} "
            f"problems): {problems}"
        ) from error


def derive_thesis_node_id(assumptions: Sequence[ThesisAssumption]) -> int | None:
    """The node the thesis is about, derived rather than asked of the model.

    The node most assumptions name. A tie goes to the node whose most important
    assumption ranks higher, then to the node named first, so the same
    assumptions always give the same node. None when no assumption has a node,
    which leaves every graph distance unclear (week-10.md §2.2).
    """

    counts: dict[int, int] = {}
    best_rank: dict[int, int] = {}
    first_named: dict[int, int] = {}

    for position, assumption in enumerate(assumptions):
        node_id = assumption.related_node_id

        if node_id is None:
            continue

        rank = IMPORTANCE_RANK[ImpactWeight(assumption.importance)]
        counts[node_id] = counts.get(node_id, 0) + 1
        best_rank[node_id] = min(best_rank.get(node_id, rank), rank)
        first_named.setdefault(node_id, position)

    if not counts:
        return None

    return min(
        counts,
        key=lambda node_id: (
            -counts[node_id],
            best_rank[node_id],
            first_named[node_id],
        ),
    )


def decompose_thesis(
    *,
    db: Session,
    thesis: InvestmentThesis,
    provider: LLMProvider,
) -> DecompositionOutcome:
    """Replace a draft's assumptions with a fresh decomposition of its narrative.

    Raises DecompositionRefusedError when the thesis's state forbids it, before or
    after the call, and DecompositionOutputError when the model's answer fails
    validation. Provider failures propagate as they are. In every case nothing has
    been written.
    """

    check_can_decompose(db, thesis)

    raw = provider.generate_tool_input(
        prompt=build_thesis_decomposition_prompt(narrative=thesis.raw_narrative),
        tool=build_thesis_decomposition_tool(),
        tool_name=THESIS_DECOMPOSITION_TOOL_NAME,
    )
    result = validate_decomposition(raw)

    node_ids: list[int | None] = []
    unmatched_node_names: list[str] = []

    for item in result.assumptions:
        node = find_node_exact(db, item.related_node_name)
        node_ids.append(node.id if node is not None else None)

        if (
            node is None
            and item.related_node_name is not None
            and item.related_node_name not in unmatched_node_names
        ):
            unmatched_node_names.append(item.related_node_name)

    # Read the row again under a lock, so a confirm or a judgment that landed
    # during the call is seen, and none can land between this check and the write.
    db.refresh(thesis, with_for_update=True)
    check_can_decompose(db, thesis)

    db.execute(delete(ThesisAssumption).where(ThesisAssumption.thesis_id == thesis.id))

    assumptions = [
        ThesisAssumption(
            thesis_id=thesis.id,
            description=item.description,
            related_node_id=node_id,
            importance=item.importance.value,
        )
        for item, node_id in zip(result.assumptions, node_ids, strict=True)
    ]
    db.add_all(assumptions)

    # The title the user will see on the confirm screen, replacing the placeholder
    # cut from their own words; they can still edit it when confirming (§2.4).
    thesis.title = result.title
    thesis.related_node_id = derive_thesis_node_id(assumptions)
    db.flush()

    return DecompositionOutcome(
        thesis=thesis,
        assumptions=assumptions,
        unmatched_node_names=unmatched_node_names,
    )
