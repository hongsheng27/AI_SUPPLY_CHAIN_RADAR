"""Run traces, the price table and the trace summary (week-10.md §2.9).

Nothing here calls a model. Providers are stand-ins that report usage the way
ClaudeProvider does, and clocks and ids are fixed so lines can be compared.
"""

import json
import re
from functools import partial
from itertools import count
from pathlib import Path
from typing import Any

import pytest

from backend.app.ai.pricing import MODEL_PRICES, estimate_cost_usd
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import ROOT_DIR
from backend.app.services.common.run_trace import (
    ERROR_CHARS,
    TRACE_DIR,
    RunTrace,
    database_label,
    find_trace_files,
    trace_path,
)
from backend.scripts import probe_ask_end_turn, probe_deepinfra, summarize_trace

SONNET = "claude-sonnet-5"
FLASH = "deepseek-ai/DeepSeek-V4.1-Flash-1017"


class ReportingProvider(LLMProvider):
    """Reports the usage it is given, the way ClaudeProvider does after a call."""

    def __init__(self, model: str, usage: dict[str, int] | None = None) -> None:
        self.model = model
        self.usage = usage
        self.last_usage: dict[str, int] | None = None
        self.last_stop_reason: str | None = None

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        self.last_usage = self.usage
        self.last_stop_reason = "tool_use"
        return {"ok": True}


def ask(provider: LLMProvider) -> dict[str, Any]:
    return provider.generate_tool_input(prompt="p", tool={}, tool_name="t")


def make_trace(path: Path, *, latencies: tuple[float, ...] = (0.25,)) -> RunTrace:
    """Span ids s1, s2, ...; every timestamp the same; each call takes the next
    latency, in seconds."""

    ids = count(1)
    ticks: list[float] = []
    for latency in latencies:
        start = float(len(ticks))
        ticks.extend([start, start + latency])
    timer = iter(ticks)

    return RunTrace(
        path,
        trace_id=42,
        span_id_factory=lambda: f"s{next(ids)}",
        clock=lambda: "2026-12-14T00:00:00.000+00:00",
        timer=lambda: next(timer),
    )


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


# --- prices ---------------------------------------------------------------------


def test_the_price_table_matches_the_recorded_prices() -> None:
    sonnet = MODEL_PRICES[SONNET]
    flash = MODEL_PRICES[FLASH]

    assert (sonnet.input, sonnet.cache_write, sonnet.cache_read, sonnet.output) == (
        probe_ask_end_turn.PRICES["input"],
        probe_ask_end_turn.PRICES["cache_write"],
        probe_ask_end_turn.PRICES["cache_read"],
        probe_ask_end_turn.PRICES["output"],
    )
    assert (flash.input, flash.cache_read, flash.output) == (
        probe_deepinfra.PRICES["input"],
        probe_deepinfra.PRICES["cached"],
        probe_deepinfra.PRICES["output"],
    )


def test_each_kind_of_token_is_priced_at_its_own_rate() -> None:
    usage = {
        "input_tokens": 1_000_000,
        "cache_creation_input_tokens": 1_000_000,
        "cache_read_input_tokens": 1_000_000,
        "output_tokens": 1_000_000,
    }

    assert estimate_cost_usd(SONNET, usage) == pytest.approx(2.0 + 2.5 + 0.2 + 10.0)


def test_deepinfra_bills_a_cache_write_as_ordinary_input() -> None:
    usage = {"input_tokens": 1_000, "cache_creation_input_tokens": 3_000}

    assert estimate_cost_usd(FLASH, usage) == pytest.approx(
        probe_deepinfra.cost_of(usage)
    )


def test_missing_usage_keys_count_as_zero() -> None:
    assert estimate_cost_usd(SONNET, {"output_tokens": 500_000}) == pytest.approx(5.0)


@pytest.mark.parametrize(
    ("model", "usage"),
    [
        ("an-unpriced-model", {"input_tokens": 10}),
        (SONNET, None),
        (None, {"input_tokens": 10}),
    ],
)
def test_an_unknown_price_or_usage_gives_no_estimate(
    model: str | None, usage: dict[str, int] | None
) -> None:
    assert estimate_cost_usd(model, usage) is None


# --- the trace file -------------------------------------------------------------


def test_traces_go_under_the_ignored_outputs_folder(tmp_path: Path) -> None:
    assert TRACE_DIR == ROOT_DIR / "outputs" / "traces"
    assert "outputs/" in (ROOT_DIR / ".gitignore").read_text().splitlines()
    assert (
        trace_path(42, "ai_radar_en", tmp_path, token="1a2b3c4d")
        == tmp_path / "ai_radar_en" / "run-42-1a2b3c4d.jsonl"
    )


def test_each_run_gets_a_new_file_in_its_databases_folder(tmp_path: Path) -> None:
    first = RunTrace.for_run(42, "ai_radar_en", tmp_path).path
    second = RunTrace.for_run(42, "ai_radar_en", tmp_path).path

    # Two runs with one id, as a database rebuilt under the same name gives.
    assert first != second
    for path in (first, second):
        assert path.parent == tmp_path / "ai_radar_en"
        assert re.fullmatch(r"run-42-[0-9a-f]{8}\.jsonl", path.name)
    assert RunTrace.for_run(42, "ai_radar_dev", tmp_path).path.parent == (
        tmp_path / "ai_radar_dev"
    )


@pytest.mark.parametrize(
    ("database", "label"),
    [
        ("ai_radar_en", "ai_radar_en"),
        (None, "memory"),
        (":memory:", "memory"),
        ("/private/tmp/scratch/preview.db", "preview"),
        ("odd name!", "odd_name_"),
    ],
)
def test_a_database_names_its_folder(database: str | None, label: str) -> None:
    assert database_label(database) == label


def test_a_runs_files_are_found_by_id_within_its_database(tmp_path: Path) -> None:
    for name in ("run-4-bbbb.jsonl", "run-4-aaaa.jsonl", "run-42-cccc.jsonl"):
        (tmp_path / "ai_radar_en").mkdir(exist_ok=True)
        (tmp_path / "ai_radar_en" / name).write_text("")
    (tmp_path / "ai_radar_dev").mkdir()
    (tmp_path / "ai_radar_dev" / "run-4-dddd.jsonl").write_text("")

    assert [path.name for path in find_trace_files(4, "ai_radar_en", tmp_path)] == [
        "run-4-aaaa.jsonl",
        "run-4-bbbb.jsonl",
    ]
    assert len(find_trace_files(42, "ai_radar_en", tmp_path)) == 1
    assert find_trace_files(5, "ai_radar_en", tmp_path) == []


def test_each_event_is_one_line_with_the_span_fields(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "run-42.jsonl"
    trace = make_trace(path)

    parent = trace.record("candidates", assumption_id=7)
    trace.record("pair", parent_span_id=parent, outcome="judged")

    assert lines(path) == [
        {
            "event": "candidates",
            "trace_id": 42,
            "span_id": "s1",
            "parent_span_id": None,
            "ts": "2026-12-14T00:00:00.000+00:00",
            "assumption_id": 7,
        },
        {
            "event": "pair",
            "trace_id": 42,
            "span_id": "s2",
            "parent_span_id": "s1",
            "ts": "2026-12-14T00:00:00.000+00:00",
            "outcome": "judged",
        },
    ]


def test_a_second_trace_on_the_same_run_appends(tmp_path: Path) -> None:
    path = tmp_path / "run-42.jsonl"
    make_trace(path).record("first")
    make_trace(path).record("second")

    assert [line["event"] for line in lines(path)] == ["first", "second"]


def test_an_event_field_cannot_replace_a_span_field(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="span fields"):
        make_trace(tmp_path / "t.jsonl").record("pair", trace_id=1)


# --- model calls ----------------------------------------------------------------


def test_a_call_is_recorded_with_its_usage_latency_and_cost(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    usage = {
        "input_tokens": 1_200,
        "output_tokens": 300,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 800,
    }
    provider = ReportingProvider(SONNET, usage)

    result = make_trace(path).llm_call(
        task="judge",
        provider=provider,
        call=lambda: ask(provider),
        prompt_version_id=7,
    )

    [line] = lines(path)
    assert result == {"ok": True}
    assert line["event"] == "llm_call"
    assert {key: line[key] for key in usage} == usage
    assert line["task"] == "judge"
    assert line["model"] == SONNET
    assert line["prompt_version_id"] == 7
    assert line["latency_ms"] == 250.0
    assert line["stop_reason"] == "tool_use"
    assert line["est_cost_usd"] == pytest.approx(estimate_cost_usd(SONNET, usage))
    assert line["ok"] is True
    assert "error" not in line


def test_a_call_that_fails_after_the_reply_keeps_its_usage(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    provider = ReportingProvider(SONNET, {"input_tokens": 2_000, "output_tokens": 100})

    def reply_then_fail() -> None:
        ask(provider)
        raise ValueError("x" * (ERROR_CHARS * 2))

    with pytest.raises(ValueError):
        make_trace(path).llm_call(task="judge", provider=provider, call=reply_then_fail)

    [line] = lines(path)
    assert line["ok"] is False
    assert line["error"].startswith("ValueError: xxx")
    assert len(line["error"]) == ERROR_CHARS
    assert line["input_tokens"] == 2_000
    assert line["est_cost_usd"] == pytest.approx(0.005)


def test_a_call_that_never_reaches_the_provider_reports_no_usage(
    tmp_path: Path,
) -> None:
    path = tmp_path / "t.jsonl"
    provider = ReportingProvider(SONNET, {"input_tokens": 2_000})
    ask(provider)  # an earlier call, whose usage must not be reported again

    def fail_first() -> None:
        raise RuntimeError("the assumption belongs to another thesis")

    with pytest.raises(RuntimeError):
        make_trace(path).llm_call(task="judge", provider=provider, call=fail_first)

    [line] = lines(path)
    assert line["input_tokens"] is None
    assert line["stop_reason"] is None
    assert line["est_cost_usd"] is None


def test_a_provider_without_a_model_is_named_by_its_class(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"

    class Unnamed(ReportingProvider):
        def __init__(self) -> None:
            super().__init__(SONNET)
            del self.model

    provider = Unnamed()
    make_trace(path).llm_call(task="judge", provider=provider, call=lambda: None)

    [line] = lines(path)
    assert line["model"] == "Unnamed"
    assert line["est_cost_usd"] is None


def test_a_pair_outcome_must_be_one_the_summary_counts(tmp_path: Path) -> None:
    trace = make_trace(tmp_path / "t.jsonl")
    trace.pair(assumption_id=1, signal_id=2, outcome="skipped_existing")

    with pytest.raises(ValueError, match="outcome"):
        trace.pair(assumption_id=1, signal_id=3, outcome="skipped")


# --- the summary ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("values", "p", "expected"),
    [
        ([300.0], 95, 300.0),
        ([400.0, 100.0, 300.0, 200.0], 50, 200.0),
        ([float(value) for value in range(1, 21)], 95, 19.0),
        ([float(value) for value in range(1, 21)], 50, 10.0),
        # Rounding the rank instead of taking its ceiling gives 2 and 6 here.
        ([1.0, 2.0, 3.0, 4.0, 5.0], 50, 3.0),
        ([float(value) for value in range(1, 8)], 90, 7.0),
        ([], 50, None),
    ],
)
def test_percentiles_are_nearest_rank(
    values: list[float], p: float, expected: float | None
) -> None:
    assert summarize_trace.percentile(values, p) == expected


def write_run(path: Path) -> None:
    trace = make_trace(path, latencies=(1.0, 3.0, 2.0, 0.5))
    sonnet = ReportingProvider(
        SONNET,
        {"input_tokens": 1_000, "cache_read_input_tokens": 3_000, "output_tokens": 0},
    )
    unpriced = ReportingProvider("an-unpriced-model", {"input_tokens": 5})

    for _ in range(3):
        trace.llm_call(task="judge", provider=sonnet, call=lambda: ask(sonnet))
    trace.llm_call(task="decompose", provider=unpriced, call=lambda: ask(unpriced))
    trace.pair(assumption_id=1, signal_id=1, outcome="judged", impact="support")
    trace.pair(assumption_id=1, signal_id=2, outcome="skipped_existing")


def test_the_summary_adds_up_each_task(tmp_path: Path) -> None:
    path = tmp_path / "run-42.jsonl"
    write_run(path)

    summary = summarize_trace.summarize(summarize_trace.read_events(path))

    judge = summary["tasks"]["judge"]
    per_call = estimate_cost_usd(
        SONNET, {"input_tokens": 1_000, "cache_read_input_tokens": 3_000}
    )
    assert judge["calls"] == 3
    assert judge["failed"] == 0
    assert judge["latency_ms_p50"] == 2000.0
    assert judge["latency_ms_p95"] == 3000.0
    assert judge["input_tokens"] == 3_000
    assert judge["cache_read_input_tokens"] == 9_000
    assert judge["cache_read_ratio"] == pytest.approx(0.75)
    assert judge["est_cost_usd"] == pytest.approx(3 * per_call)
    assert summary["tasks"]["decompose"]["unpriced_calls"] == 1
    assert summary["est_cost_usd"] == pytest.approx(3 * per_call)
    assert summary["unpriced_calls"] == 1
    assert summary["est_cost_usd_by_trace"] == {"42": pytest.approx(3 * per_call)}
    assert summary["pairs"] == {"judged": 1, "skipped_existing": 1, "failed": 0}


def test_a_call_that_failed_before_any_usage_is_not_unpriced(tmp_path: Path) -> None:
    path = tmp_path / "run-42.jsonl"
    trace = make_trace(path, latencies=(1.0, 2.0))
    flash = ReportingProvider(FLASH, {"input_tokens": 1_000, "output_tokens": 100})

    def unreachable() -> None:
        raise ConnectionError("the provider did not answer")

    trace.llm_call(task="judge", provider=flash, call=lambda: ask(flash))
    with pytest.raises(ConnectionError):
        trace.llm_call(task="judge", provider=flash, call=unreachable)

    summary = summarize_trace.summarize(summarize_trace.read_events(path))

    # Counted as a failure, not as a call on a model without a price.
    assert summary["tasks"]["judge"]["failed"] == 1
    assert summary["unpriced_calls"] == 0
    assert summary["est_cost_usd"] == pytest.approx(
        estimate_cost_usd(FLASH, {"input_tokens": 1_000, "output_tokens": 100})
    )


def test_a_line_that_is_not_json_is_named(tmp_path: Path) -> None:
    path = tmp_path / "run-42.jsonl"
    path.write_text('{"event": "pair", "outcome": "judged"}\n\nnot json\n')

    with pytest.raises(ValueError, match="run-42.jsonl:3"):
        summarize_trace.read_events(path)


def test_the_script_prints_a_summary_per_task(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "run-42.jsonl"
    write_run(path)

    summarize_trace.main([str(path)])

    output = capsys.readouterr().out
    assert "judge: 3 calls, 0 failed, p50 2000 ms, p95 3000 ms" in output
    assert "cache read 75%" in output
    assert "1 calls on a model with no recorded price" in output
    assert "pairs: judged 1, skipped_existing 1, failed 0" in output

    summarize_trace.main([str(path), "--json"])

    assert json.loads(capsys.readouterr().out)["unpriced_calls"] == 1


def test_the_script_finds_a_run_by_its_id(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        summarize_trace,
        "find_trace_files",
        partial(find_trace_files, directory=tmp_path),
    )
    monkeypatch.setattr(summarize_trace, "configured_database", lambda: "ai_radar_dev")
    write_run(tmp_path / "ai_radar_dev" / "run-7-1a2b3c4d.jsonl")

    summarize_trace.main(["--run", "7"])

    assert "judge: 3 calls" in capsys.readouterr().out

    # Another database's run 7 is not this one.
    with pytest.raises(SystemExit):
        summarize_trace.main(["--run", "7", "--database", "ai_radar_en"])
    assert "no trace file for run 7" in capsys.readouterr().err

    # Two files for one id: the script will not guess.
    write_run(tmp_path / "ai_radar_dev" / "run-7-5e6f7a8b.jsonl")
    with pytest.raises(SystemExit):
        summarize_trace.main(["--run", "7"])
    error = capsys.readouterr().err
    assert "2 trace files" in error
    assert "run-7-1a2b3c4d.jsonl" in error
    assert "run-7-5e6f7a8b.jsonl" in error
