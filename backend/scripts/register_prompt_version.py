"""Record a prompt template in the database under a label.

    .venv/bin/python -m backend.scripts.register_prompt_version --check
    .venv/bin/python -m backend.scripts.register_prompt_version \
        --task signal_extraction --version v1.1
    .venv/bin/python -m backend.scripts.register_prompt_version \
        --task document_segmentation --version v1

A stored version is executable, not a note: a run pins one and the prompt is
rendered from the stored text, so an old measurement can be repeated without
checking out old code. That only works if what is stored is what actually ran.

It had drifted. The row labelled signal_extraction v1 held 1,556 characters while
the code template had grown to 1,915 -- metadata fields added and the allowed node
list gone from ten entries to seventeen. So the 333 signals in the database were
produced by a template the database does not contain, and replaying "version 1"
would have run a different prompt than the one being replayed.

Two refusals, because both mistakes are silent:

    a label already recorded with different text -- rewriting it would change what
    every past run claims to have used
    text already recorded under a different label -- two labels for one prompt
    makes a comparison between them meaningless
"""

import argparse
import hashlib

from sqlalchemy import select

from backend.app.ai.prompts.decompose_thesis import DECOMPOSE_THESIS_PROMPT_TEMPLATE
from backend.app.ai.prompts.extract_signal import EXTRACT_SIGNAL_PROMPT_TEMPLATE
from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.prompts.segment_document import SEGMENT_DOCUMENT_PROMPT_TEMPLATE
from backend.app.ai.prompts.select_candidates import SELECT_CANDIDATES_PROMPT_TEMPLATE
from backend.app.ai.prompts.thesis_agent import THESIS_AGENT_PROMPT_TEMPLATE
from backend.app.core.database import SessionLocal
from backend.app.models.prompt_version import PromptVersion

# name is what the existing rows use to identify the prompt; task_type is what
# callers select on. Both are required, so both are stated per template.
TEMPLATES = {
    "signal_extraction": ("extract_signals", EXTRACT_SIGNAL_PROMPT_TEMPLATE),
    "document_segmentation": ("segment_document", SEGMENT_DOCUMENT_PROMPT_TEMPLATE),
    # Week 10's two AI tasks, recorded side by side (week-10.md §2.3). The judge
    # has run since Week 7 without a recorded version.
    "thesis_decomposition": ("decompose_thesis", DECOMPOSE_THESIS_PROMPT_TEMPLATE),
    "thesis_impact": ("map_thesis_impact", THESIS_IMPACT_PROMPT_TEMPLATE),
    # 10.24's long-context baseline (week-10.md §2.10): selects, never judges.
    "candidate_selection": ("select_candidates", SELECT_CANDIDATES_PROMPT_TEMPLATE),
    "thesis_agent": ("thesis_agent", THESIS_AGENT_PROMPT_TEMPLATE),
}


def digest(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:12]


def report_drift() -> int:
    """Compare every code template against what is recorded. Returns exit status."""

    drifted = 0

    with SessionLocal() as db:
        for task, (_, template) in TEMPLATES.items():
            rows = db.scalars(
                select(PromptVersion)
                .where(PromptVersion.task_type == task)
                .order_by(PromptVersion.id)
            ).all()
            matching = [
                row
                for row in rows
                if digest(row.prompt_text or "") == digest(template)
            ]

            print(f"{task}: template {len(template)} chars, digest {digest(template)}")

            for row in rows:
                mark = "  <- matches the code" if row in matching else ""
                print(
                    f"  {row.version:<8} {len(row.prompt_text or ''):>5} chars  "
                    f"{digest(row.prompt_text or '')}{mark}"
                )

            if not rows:
                print("  nothing recorded")
                drifted += 1
            elif not matching:
                print(
                    "  DRIFT: no recorded version holds the current template, so a "
                    "run cannot state which prompt it used"
                )
                drifted += 1

    return 1 if drifted else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Record a prompt template.")
    parser.add_argument("--task", choices=sorted(TEMPLATES))
    parser.add_argument("--version")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report whether each code template is recorded, and exit non-zero if not.",
    )
    args = parser.parse_args()

    if args.check:
        raise SystemExit(report_drift())

    if not args.task or not args.version:
        raise SystemExit("--task and --version are required unless --check is passed.")

    name, template = TEMPLATES[args.task]

    with SessionLocal() as db:
        same_label = db.scalar(
            select(PromptVersion).where(
                PromptVersion.task_type == args.task,
                PromptVersion.version == args.version,
            )
        )

        if same_label is not None:
            if digest(same_label.prompt_text or "") == digest(template):
                print(f"{args.task} {args.version} already holds this template.")
                return

            raise SystemExit(
                f"{args.task} {args.version} is already recorded with different "
                f"text ({len(same_label.prompt_text or '')} chars against "
                f"{len(template)}). Rewriting it would change what every run "
                "labelled that version claims to have used. Use a new label."
            )

        same_text = [
            row
            for row in db.scalars(
                select(PromptVersion).where(PromptVersion.task_type == args.task)
            ).all()
            if digest(row.prompt_text or "") == digest(template)
        ]

        if same_text:
            raise SystemExit(
                f"This template is already recorded as {args.task} "
                f"{same_text[0].version!r}. Recording it twice would make a "
                "comparison between the two labels meaningless."
            )

        db.add(
            PromptVersion(
                name=name,
                task_type=args.task,
                version=args.version,
                prompt_text=template,
            )
        )
        db.commit()

    print(
        f"recorded {args.task} {args.version}: {len(template)} chars, "
        f"digest {digest(template)}"
    )


if __name__ == "__main__":
    main()
