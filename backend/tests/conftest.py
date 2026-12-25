import pytest


@pytest.fixture(autouse=True)
def judge_one_pair_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """Route tests judge one pair at a time unless they say otherwise.

    Their fake judges count calls and fail on the nth one, which only means
    one thing when the calls come in order. test_parallel_judging sets more
    workers where the order is what it checks (收尾 3).
    """

    monkeypatch.setenv("THESIS_JUDGE_WORKERS", "1")
