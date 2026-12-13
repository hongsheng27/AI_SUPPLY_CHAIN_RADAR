"""The run mode: trial runs write only to the trial database, official runs use
only the models the results are reported for.

Nothing here calls a model or connects to a database: the guard reads only the
database name out of DATABASE_URL, and the providers are built with test keys.
"""

import pytest
from fastapi import HTTPException

from backend.app.ai.providers.claude_provider import ClaudeProvider
from backend.app.ai.providers.deepinfra_provider import DeepInfraProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.ai.providers.run_guard import (
    DEV_DATABASE,
    FINAL_MODELS,
    RunModeError,
    check_run_mode,
)
from backend.app.api.dependencies import (
    get_llm_provider,
    get_read_only_llm_provider,
)
from backend.app.core.config import LLMRunMode

SONNET = "claude-sonnet-5"
FLASH = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
OTHER_MODEL = "claude-haiku-5-5"
PASSWORD = "not-a-real-password"


def url(database: str) -> str:
    return f"postgresql+psycopg://ai_radar:{PASSWORD}@localhost:5432/{database}"


DEV_URL = url(DEV_DATABASE)
OFFICIAL_URL = url("ai_radar")


def use_run_environment(
    monkeypatch: pytest.MonkeyPatch,
    *,
    provider: str,
    database_url: str,
    run_mode: str | None = None,
    model: str | None = None,
) -> None:
    """Test keys and the given settings, with nothing left over from the real .env."""

    for name in (
        "LLM_RUN_MODE",
        "ANTHROPIC_MODEL",
        "DEEPINFRA_MODEL",
        "DEEPINFRA_BASE_URL",
        "DEEPINFRA_THINKING_BUDGET",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")
    monkeypatch.setenv("DEEPINFRA_API_KEY", "deepinfra-test-key")
    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv("DATABASE_URL", database_url)

    if run_mode is not None:
        monkeypatch.setenv("LLM_RUN_MODE", run_mode)

    if model is not None:
        variable = "ANTHROPIC_MODEL" if provider == "claude" else "DEEPINFRA_MODEL"
        monkeypatch.setenv(variable, model)


# The rule itself.


def test_the_allow_list_is_the_two_models_the_results_are_reported_for() -> None:
    assert FINAL_MODELS == {SONNET, FLASH}


@pytest.mark.parametrize("model", [SONNET, FLASH, OTHER_MODEL])
def test_a_trial_run_may_use_any_model_on_the_trial_database(model: str) -> None:
    check_run_mode(run_mode=LLMRunMode.DEV, model=model, database_url=DEV_URL)


@pytest.mark.parametrize("database", ["ai_radar", "ai_radar_en"])
def test_a_trial_run_is_refused_on_any_other_database(database: str) -> None:
    with pytest.raises(RunModeError) as refused:
        check_run_mode(
            run_mode=LLMRunMode.DEV,
            model=FLASH,
            database_url=url(database),
        )

    message = str(refused.value)
    assert f"points at {database!r}" in message
    assert "point DATABASE_URL at ai_radar_dev" in message
    assert "set LLM_RUN_MODE=final" in message
    assert PASSWORD not in message


@pytest.mark.parametrize("model", [SONNET, FLASH])
@pytest.mark.parametrize("database_url", [OFFICIAL_URL, DEV_URL])
def test_an_official_run_may_use_an_allowed_model_on_any_database(
    model: str,
    database_url: str,
) -> None:
    check_run_mode(
        run_mode=LLMRunMode.FINAL,
        model=model,
        database_url=database_url,
    )


def test_an_official_run_is_refused_for_a_model_off_the_list() -> None:
    with pytest.raises(RunModeError) as refused:
        check_run_mode(
            run_mode=LLMRunMode.FINAL,
            model=OTHER_MODEL,
            database_url=OFFICIAL_URL,
        )

    message = str(refused.value)
    assert repr(OTHER_MODEL) in message
    assert SONNET in message and FLASH in message


@pytest.mark.parametrize(
    ("database_url", "reason"),
    [
        (None, "DATABASE_URL is not set"),
        ("", "DATABASE_URL is not set"),
        ("not a url", "could not be read"),
        ("postgresql+psycopg://ai_radar@localhost:5432", "names no database"),
    ],
)
def test_a_trial_run_is_refused_when_the_database_cannot_be_told(
    database_url: str | None,
    reason: str,
) -> None:
    with pytest.raises(RunModeError, match=reason):
        check_run_mode(
            run_mode=LLMRunMode.DEV,
            model=FLASH,
            database_url=database_url,
        )


# Where the rule is applied.


def test_the_run_mode_is_dev_unless_set(monkeypatch: pytest.MonkeyPatch) -> None:
    use_run_environment(monkeypatch, provider="deepinfra", database_url=OFFICIAL_URL)

    with pytest.raises(RunModeError, match="LLM_RUN_MODE=dev"):
        build_llm_provider()


def test_an_unknown_run_mode_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    use_run_environment(
        monkeypatch,
        provider="deepinfra",
        database_url=DEV_URL,
        run_mode="trial",
    )

    with pytest.raises(ValueError, match="'trial' is not a valid LLMRunMode"):
        build_llm_provider()


@pytest.mark.parametrize("run_mode", ["dev", "final"])
def test_the_mock_provider_is_never_refused(
    monkeypatch: pytest.MonkeyPatch,
    run_mode: str,
) -> None:
    use_run_environment(
        monkeypatch,
        provider="mock",
        database_url=OFFICIAL_URL,
        run_mode=run_mode,
    )

    assert isinstance(build_llm_provider(), MockProvider)


@pytest.mark.parametrize(
    ("provider", "provider_class"),
    [("claude", ClaudeProvider), ("deepinfra", DeepInfraProvider)],
)
def test_the_factory_checks_the_model_it_built(
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    provider_class: type,
) -> None:
    use_run_environment(
        monkeypatch,
        provider=provider,
        database_url=DEV_URL,
    )
    assert isinstance(build_llm_provider(), provider_class)

    use_run_environment(
        monkeypatch,
        provider=provider,
        database_url=OFFICIAL_URL,
        run_mode="final",
        model=OTHER_MODEL,
    )
    with pytest.raises(RunModeError, match=repr(OTHER_MODEL)):
        build_llm_provider()


def test_a_read_only_caller_is_not_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    use_run_environment(monkeypatch, provider="claude", database_url=OFFICIAL_URL)

    assert isinstance(build_llm_provider(read_only=True), ClaudeProvider)
    assert isinstance(get_read_only_llm_provider(), ClaudeProvider)


def test_the_api_turns_a_refusal_into_a_409_that_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    use_run_environment(monkeypatch, provider="claude", database_url=OFFICIAL_URL)

    with pytest.raises(HTTPException) as refused:
        get_llm_provider()

    assert refused.value.status_code == 409
    assert "point DATABASE_URL at ai_radar_dev" in str(refused.value.detail)
