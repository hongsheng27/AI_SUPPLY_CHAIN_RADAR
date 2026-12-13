"""Keep trial runs and official runs apart before any model call is made.

A run that writes results makes them current, whatever model produced them. So a
trial run must not write into the database the official results live in, and an
official run must use one of the models the results are reported for.

- dev (the default): any model, but only against the trial database.
- final: any database, but only with a model on the allow-list.

Only the database name is read from DATABASE_URL, so the password never reaches
an error message.
"""

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from backend.app.core.config import LLMRunMode

DEV_DATABASE = "ai_radar_dev"

FINAL_MODELS = frozenset(
    {
        "claude-sonnet-5",
        "deepseek-ai/DeepSeek-V4.1-Flash-1017",
    }
)


class RunModeError(RuntimeError):
    """The run mode does not allow this model or this database."""


def check_run_mode(
    *,
    run_mode: LLMRunMode,
    model: str,
    database_url: str | None,
) -> None:
    if run_mode == LLMRunMode.FINAL:
        if model not in FINAL_MODELS:
            allowed = ", ".join(sorted(FINAL_MODELS))
            raise RunModeError(
                f"LLM_RUN_MODE=final allows only these models: {allowed}; "
                f"this run would use {model!r}. Pick one of them, or set "
                "LLM_RUN_MODE=dev and point DATABASE_URL at "
                f"{DEV_DATABASE} for a trial run."
            )
        return

    database = database_name(database_url)

    if database != DEV_DATABASE:
        raise RunModeError(
            f"LLM_RUN_MODE=dev writes only to {DEV_DATABASE}, but DATABASE_URL "
            f"points at {database!r}. For a trial run, point DATABASE_URL at "
            f"{DEV_DATABASE}; for an official run, set LLM_RUN_MODE=final."
        )


def database_name(database_url: str | None) -> str:
    if not database_url:
        raise RunModeError(
            "DATABASE_URL is not set, so the run mode cannot tell where results "
            "would be written. Set it in .env."
        )

    try:
        database = make_url(database_url).database
    except ArgumentError:
        raise RunModeError(
            "DATABASE_URL could not be read as a database URL, so the run mode "
            "cannot tell where results would be written."
        ) from None

    if not database:
        raise RunModeError(
            "DATABASE_URL names no database, so the run mode cannot tell where "
            "results would be written."
        )

    return database
