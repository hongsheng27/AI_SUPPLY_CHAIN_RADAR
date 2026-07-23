from sqlalchemy import select

from backend.app.ai.prompts.extract_signal import (
    build_extract_signal_prompt_template,
)
from backend.app.core.database import SessionLocal
from backend.app.models.prompt_version import PromptVersion
from backend.app.schemas.prompt_version import PromptVersionCreate


EXTRACTION_PROMPT_V1 = PromptVersionCreate(
    name="extract_signals",
    version="v1",
    task_type="signal_extraction",
    prompt_text=build_extract_signal_prompt_template(),
)


def main() -> None:
    with SessionLocal.begin() as db:
        existing_prompt = db.scalar(
            select(PromptVersion).where(
                PromptVersion.name == EXTRACTION_PROMPT_V1.name,
                PromptVersion.version == EXTRACTION_PROMPT_V1.version,
            )
        )

        if existing_prompt is not None:
            print(
                "Skipped existing PromptVersion "
                f"id={existing_prompt.id} "
                f"name={existing_prompt.name} "
                f"version={existing_prompt.version}"
            )
            return

        prompt_version = PromptVersion(
            **EXTRACTION_PROMPT_V1.model_dump(mode="json"),
        )
        db.add(prompt_version)
        db.flush()

        print(
            "Created PromptVersion "
            f"id={prompt_version.id} "
            f"name={prompt_version.name} "
            f"version={prompt_version.version}"
        )


if __name__ == "__main__":
    main()
