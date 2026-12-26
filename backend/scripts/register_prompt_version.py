"""Record the prompts in prompt_versions, each under the label in its own module.

    .venv/bin/python -m backend.scripts.register_prompt_version --all
    .venv/bin/python -m backend.scripts.register_prompt_version --check
    .venv/bin/python -m backend.scripts.register_prompt_version \
        --task signal_extraction --version v1.1

Run --all on a new database, and again after a prompt has changed. A prompt that
is already recorded is left alone, so it is safe to repeat. --check only reports.

A run looks its prompt up here by the exact text and refuses to start without it.
So every result can say which prompt made it, and a recorded prompt can be run
again without checking out old code.

Two mistakes are refused, because both are silent:

    a label already recorded with different text -- rewriting it would change what
    every past run claims to have used
    text already recorded under a different label -- two labels for one prompt
    makes a comparison between them meaningless
"""

import argparse
import hashlib
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.decompose_thesis import (
    DECOMPOSE_THESIS_PROMPT_TEMPLATE,
    DECOMPOSE_THESIS_PROMPT_VERSION,
)
from backend.app.ai.prompts.extract_signal import (
    EXTRACT_SIGNAL_PROMPT_TEMPLATE,
    EXTRACT_SIGNAL_PROMPT_VERSION,
)
from backend.app.ai.prompts.map_thesis_impact import (
    THESIS_IMPACT_PROMPT_TEMPLATE,
    THESIS_IMPACT_PROMPT_VERSION,
)
from backend.app.ai.prompts.segment_document import (
    SEGMENT_DOCUMENT_PROMPT_TEMPLATE,
    SEGMENT_DOCUMENT_PROMPT_VERSION,
)
from backend.app.ai.prompts.select_candidates import (
    SELECT_CANDIDATES_PROMPT_TEMPLATE,
    SELECT_CANDIDATES_PROMPT_VERSION,
)
from backend.app.ai.prompts.thesis_agent import (
    THESIS_AGENT_PROMPT_TEMPLATE,
    THESIS_AGENT_PROMPT_VERSION,
)
from backend.app.core.database import SessionLocal
from backend.app.models.prompt_version import PromptVersion


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: str
    text: str


# By task_type, which is what a run looks its prompt up with. The name is only
# what the recorded rows call it.
TEMPLATES = {
    "signal_extraction": PromptTemplate(
        "extract_signals",
        EXTRACT_SIGNAL_PROMPT_VERSION,
        EXTRACT_SIGNAL_PROMPT_TEMPLATE,
    ),
    "document_segmentation": PromptTemplate(
        "segment_document",
        SEGMENT_DOCUMENT_PROMPT_VERSION,
        SEGMENT_DOCUMENT_PROMPT_TEMPLATE,
    ),
    "thesis_decomposition": PromptTemplate(
        "decompose_thesis",
        DECOMPOSE_THESIS_PROMPT_VERSION,
        DECOMPOSE_THESIS_PROMPT_TEMPLATE,
    ),
    "thesis_impact": PromptTemplate(
        "map_thesis_impact",
        THESIS_IMPACT_PROMPT_VERSION,
        THESIS_IMPACT_PROMPT_TEMPLATE,
    ),
    # The long-context baseline's (week-10.md §2.10): selects, never judges.
    "candidate_selection": PromptTemplate(
        "select_candidates",
        SELECT_CANDIDATES_PROMPT_VERSION,
        SELECT_CANDIDATES_PROMPT_TEMPLATE,
    ),
    "thesis_agent": PromptTemplate(
        "thesis_agent",
        THESIS_AGENT_PROMPT_VERSION,
        THESIS_AGENT_PROMPT_TEMPLATE,
    ),
}


def digest(text: str) -> str:
    # Of the exact text, as a run compares it: one space more is another prompt.
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def report_drift() -> int:
    """Compare every code template against what is recorded. Returns exit status."""

    drifted = 0

    with SessionLocal() as db:
        for task, prompt in TEMPLATES.items():
            rows = db.scalars(
                select(PromptVersion)
                .where(PromptVersion.task_type == task)
                .order_by(PromptVersion.id)
            ).all()

            print(
                f"{task}: {prompt.version} in the code, {len(prompt.text)} chars, "
                f"digest {digest(prompt.text)}"
            )

            for row in rows:
                mark = "  <- matches the code" if row.prompt_text == prompt.text else ""
                print(
                    f"  {row.version:<8} {len(row.prompt_text):>5} chars  "
                    f"{digest(row.prompt_text)}{mark}"
                )

            if not any(row.prompt_text == prompt.text for row in rows):
                print("  NOT RECORDED: runs will refuse to start. Run --all.")
                drifted += 1

    return 1 if drifted else 0


def record_prompt(db: Session, task: str, version: str) -> str:
    """Add one template under a label and say what happened. The caller commits."""

    prompt = TEMPLATES[task]
    rows = db.scalars(
        select(PromptVersion).where(PromptVersion.task_type == task)
    ).all()
    same_label = next((row for row in rows if row.version == version), None)
    same_text = next((row for row in rows if row.prompt_text == prompt.text), None)

    if same_label is not None:
        if same_label.prompt_text == prompt.text:
            return f"{task} {version}: already recorded"

        raise SystemExit(
            f"{task} {version} is already recorded with different text "
            f"({len(same_label.prompt_text)} chars against {len(prompt.text)}). "
            "Rewriting it would change what every run labelled that version claims "
            "to have used. Use a new label. Nothing was recorded."
        )

    if same_text is not None:
        raise SystemExit(
            f"This template is already recorded as {task} {same_text.version!r}. "
            f"Recording it again as {version!r} would make a comparison between the "
            "two labels meaningless. Nothing was recorded."
        )

    db.add(
        PromptVersion(
            name=prompt.name,
            task_type=task,
            version=version,
            prompt_text=prompt.text,
        )
    )

    return f"{task} {version}: recorded, {len(prompt.text)} chars"


def main() -> None:
    parser = argparse.ArgumentParser(description="Record the prompts.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--all",
        action="store_true",
        help="Record every prompt under the label in its module.",
    )
    action.add_argument("--task", choices=sorted(TEMPLATES))
    action.add_argument(
        "--check",
        action="store_true",
        help="Report whether each prompt is recorded, and exit non-zero if not.",
    )
    parser.add_argument("--version", help="With --task: the label to record it under.")
    args = parser.parse_args()

    if args.check:
        raise SystemExit(report_drift())

    if args.all:
        wanted = [(task, prompt.version) for task, prompt in TEMPLATES.items()]
    elif args.version:
        wanted = [(args.task, args.version)]
    else:
        parser.error("--task needs --version.")

    with SessionLocal() as db:
        # Committed once, at the end, so a refusal leaves nothing recorded.
        outcomes = [record_prompt(db, task, version) for task, version in wanted]
        db.commit()

    print("\n".join(outcomes))


if __name__ == "__main__":
    main()
