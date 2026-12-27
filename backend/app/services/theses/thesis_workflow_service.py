"""Creating a thesis and moving it through its statuses (week-10.md §2.4).

    draft     -> confirmed   the user has read the decomposition and accepts it
    draft     -> archived
    confirmed -> archived
    archived                 final

Only the user's request to the confirm route moves a thesis to confirmed. Nothing
the model returns can, or the model would be approving its own output. A
confirmed thesis never goes back to draft: to change it, archive it and start a
new one.

Every status change reads the row again under a lock before checking it, as the
decomposition does, so two requests cannot both pass the same check. The service
flushes and the caller commits.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.thesis import InvestmentThesis, ThesisAssumption
from backend.app.schemas.thesis import ThesisStatus

# Long enough to recognise the narrative, short enough to read as a title.
PLACEHOLDER_TITLE_LENGTH = 60

ALLOWED_TRANSITIONS: dict[ThesisStatus, frozenset[ThesisStatus]] = {
    ThesisStatus.DRAFT: frozenset({ThesisStatus.CONFIRMED, ThesisStatus.ARCHIVED}),
    ThesisStatus.CONFIRMED: frozenset({ThesisStatus.ARCHIVED}),
    ThesisStatus.ARCHIVED: frozenset(),
}

REFUSAL_HINTS = {
    ThesisStatus.CONFIRMED: (
        "A confirmed thesis can only be archived; to change it, archive it and "
        "start a new one."
    ),
    ThesisStatus.ARCHIVED: "An archived thesis is final.",
}


class ThesisTransitionError(RuntimeError):
    """The thesis cannot move to the requested status."""


def placeholder_title(narrative: str) -> str:
    """The start of the user's own words, until a decomposition writes a title.

    A plain cut, never a model call: a thesis needs a title from the moment it
    exists, and the placeholder should invent nothing. Line breaks and runs of
    spaces are collapsed, and the cut falls between words where it can.
    """

    text = " ".join(narrative.split())

    if len(text) <= PLACEHOLDER_TITLE_LENGTH:
        return text

    # One character is kept for the ellipsis that marks the cut.
    cut = text[: PLACEHOLDER_TITLE_LENGTH - 1]

    # A cut inside a word drops that word; text without spaces is cut as it is.
    if text[len(cut)] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]

    return cut + "…"


def create_draft_thesis(db: Session, *, raw_narrative: str) -> InvestmentThesis:
    thesis = InvestmentThesis(
        title=placeholder_title(raw_narrative),
        raw_narrative=raw_narrative,
        status=ThesisStatus.DRAFT.value,
    )
    db.add(thesis)
    db.flush()

    return thesis


def check_transition(
    db: Session,
    thesis: InvestmentThesis,
    target: ThesisStatus,
) -> None:
    """Lock the row, read it again, and refuse a move the table does not allow."""

    db.refresh(thesis, with_for_update=True)
    current = ThesisStatus(thesis.status)

    if target not in ALLOWED_TRANSITIONS[current]:
        message = f"Thesis {thesis.id} is {current} and cannot become {target}."
        hint = REFUSAL_HINTS.get(current)

        raise ThesisTransitionError(f"{message} {hint}" if hint else message)


def confirm_thesis(
    db: Session,
    thesis: InvestmentThesis,
    *,
    title: str | None = None,
) -> InvestmentThesis:
    """Draft to confirmed: the user accepts the decomposition, perhaps retitled.

    Refused while the thesis has no assumptions. There would be nothing to accept,
    and once confirmed the thesis could no longer be decomposed, so it could only
    be archived.
    """

    check_transition(db, thesis, ThesisStatus.CONFIRMED)

    has_assumption = db.scalar(
        select(ThesisAssumption.id)
        .where(ThesisAssumption.thesis_id == thesis.id)
        .limit(1)
    )

    if has_assumption is None:
        raise ThesisTransitionError(
            f"Thesis {thesis.id} has no assumptions to confirm. Decompose it first."
        )

    thesis.status = ThesisStatus.CONFIRMED.value

    if title is not None:
        thesis.title = title

    db.flush()

    return thesis


def archive_thesis(db: Session, thesis: InvestmentThesis) -> InvestmentThesis:
    """To archived, keeping every assumption and judgment as history."""

    check_transition(db, thesis, ThesisStatus.ARCHIVED)
    thesis.status = ThesisStatus.ARCHIVED.value
    db.flush()

    return thesis
