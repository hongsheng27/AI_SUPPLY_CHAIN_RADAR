"""One JSONL line per model call, pair or candidate plan in a run (week-10.md §2.9).

Each line carries the fields of an OpenTelemetry span (trace_id, span_id,
parent_span_id, ts), so moving to OTel later is a mechanical conversion. The
trace id is the PipelineRun id, and a run's lines go to one file, named when
the run opens and kept in its ledger.

Prompts are not written, but an error or a reason can quote corpus text, so a
trace file lives under outputs/, which git ignores, and is never committed.
"""

import json
import re
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from backend.app.ai.pricing import estimate_cost_usd
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import ROOT_DIR

TRACE_DIR = ROOT_DIR / "outputs" / "traces"

# The fields every line starts with. A caller's own field may not reuse one,
# or it would silently replace what ties the line to its run.
SPAN_FIELDS = ("event", "trace_id", "span_id", "parent_span_id", "ts")

PAIR_OUTCOMES = ("judged", "skipped_existing", "failed")

# Why an agent run ended (week-10.md §2.8), in the ledger and on agent_stop.
AGENT_STOP_REASONS = (
    "submitted",
    "budget_exhausted",
    "no_submit",
    "tool_errors",
    "provider_error",
)

# A tool's arguments are the model's own input, such as a search query; the
# start shows what it asked for.
TOOL_ARGS_CHARS = 300

# An error can quote the prompt or the model's reply; the start says enough.
ERROR_CHARS = 500

USAGE_KEYS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)

T = TypeVar("T")


def database_label(database: str | None) -> str:
    """The folder name for a database's traces: its name, or a SQLite file's
    stem, kept to characters that are safe in a path."""

    if not database or database == ":memory:":
        return "memory"

    name = Path(database).stem if "/" in database or "." in database else database

    return re.sub(r"[^A-Za-z0-9_-]", "_", name) or "memory"


def trace_folder(database: str | None, directory: Path = TRACE_DIR) -> Path:
    """Each database's traces apart: run ids start at 1 in every database."""

    return directory / database_label(database)


def trace_path(
    run_id: int,
    database: str | None,
    directory: Path = TRACE_DIR,
    *,
    token: str | None = None,
) -> Path:
    """A new file for a run.

    The token keeps a run off an older run's file with the same id, which a
    database rebuilt under the same name would otherwise reach, since it numbers
    its runs from 1 again. A run's later steps find the file in its ledger.
    """

    token = token if token is not None else uuid.uuid4().hex[:8]

    return trace_folder(database, directory) / f"run-{run_id}-{token}.jsonl"


def find_trace_files(
    run_id: int,
    database: str | None,
    directory: Path = TRACE_DIR,
) -> list[Path]:
    """The trace files of every run with this id in this database's folder."""

    return sorted(trace_folder(database, directory).glob(f"run-{run_id}-*.jsonl"))


def new_span_id() -> str:
    return uuid.uuid4().hex[:16]


def utc_timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def describe_error(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"[:ERROR_CHARS]


class RunTrace:
    """Appends a run's events to its file, one JSON object per line.

    The file is opened for each line, not held open, so a run that stops
    halfway leaves every line it wrote, and a later step of the same run (a
    new request, in the step API) appends to the same file.
    """

    def __init__(
        self,
        path: Path,
        *,
        trace_id: int | str,
        span_id_factory: Callable[[], str] = new_span_id,
        clock: Callable[[], str] = utc_timestamp,
        timer: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.path = path
        self.trace_id = trace_id
        self._new_span_id = span_id_factory
        self._clock = clock
        self._timer = timer
        # A step judges several pairs at once, each thread recording its own
        # call; a line is written whole before the next starts.
        self._line_lock = threading.Lock()

    @classmethod
    def for_run(
        cls,
        run_id: int,
        database: str | None,
        directory: Path = TRACE_DIR,
    ) -> "RunTrace":
        """A new file for a run that is opening."""

        return cls(trace_path(run_id, database, directory), trace_id=run_id)

    def record(
        self,
        event: str,
        *,
        parent_span_id: str | None = None,
        **fields: object,
    ) -> str:
        """Write one line and return its span id, for children to point at."""

        clashing = sorted(set(fields) & set(SPAN_FIELDS))
        if clashing:
            raise ValueError(f"{clashing} are span fields, not event fields.")

        span_id = self._new_span_id()
        line = {
            "event": event,
            "trace_id": self.trace_id,
            "span_id": span_id,
            "parent_span_id": parent_span_id,
            "ts": self._clock(),
            **fields,
        }

        with self._line_lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(line, ensure_ascii=False) + "\n")

        return span_id

    def llm_call(
        self,
        *,
        task: str,
        provider: LLMProvider,
        call: Callable[[], T],
        parent_span_id: str | None = None,
        prompt_version_id: int | None = None,
    ) -> T:
        """Run one call that uses the provider, and record it either way.

        call may do more than reach the provider, such as validate the reply,
        and the line covers all of it. A call that came back and then failed
        was still billed, so a failure is recorded with whatever usage the
        provider reported. The usage is cleared first, so a call that failed
        before reaching the provider cannot report the call before it.
        """

        provider.last_usage = None
        if hasattr(provider, "last_stop_reason"):
            provider.last_stop_reason = None

        started = self._timer()
        try:
            result = call()
        except Exception as error:
            self._record_llm_call(
                task=task,
                provider=provider,
                latency_ms=(self._timer() - started) * 1000,
                parent_span_id=parent_span_id,
                prompt_version_id=prompt_version_id,
                error=describe_error(error),
            )
            raise

        self._record_llm_call(
            task=task,
            provider=provider,
            latency_ms=(self._timer() - started) * 1000,
            parent_span_id=parent_span_id,
            prompt_version_id=prompt_version_id,
            error=None,
        )

        return result

    def _record_llm_call(
        self,
        *,
        task: str,
        provider: LLMProvider,
        latency_ms: float,
        parent_span_id: str | None,
        prompt_version_id: int | None,
        error: str | None,
    ) -> None:
        model = getattr(provider, "model", None)
        usage = provider.last_usage

        fields: dict[str, object] = {
            "task": task,
            "model": model or type(provider).__name__,
            "prompt_version_id": prompt_version_id,
            **{key: (usage or {}).get(key) for key in USAGE_KEYS},
            "latency_ms": round(latency_ms, 1),
            "stop_reason": getattr(provider, "last_stop_reason", None),
            "est_cost_usd": estimate_cost_usd(model, usage),
            "ok": error is None,
        }
        if error is not None:
            fields["error"] = error

        self.record("llm_call", parent_span_id=parent_span_id, **fields)

    def pair(
        self,
        *,
        assumption_id: int,
        signal_id: int,
        outcome: str,
        impact: str | None = None,
        parent_span_id: str | None = None,
    ) -> str:
        """What happened to one (assumption, signal) pair in this run."""

        if outcome not in PAIR_OUTCOMES:
            raise ValueError(f"A pair's outcome is one of {PAIR_OUTCOMES}.")

        return self.record(
            "pair",
            parent_span_id=parent_span_id,
            assumption_id=assumption_id,
            signal_id=signal_id,
            outcome=outcome,
            impact=impact,
        )

    def candidates(
        self,
        *,
        assumption_id: int,
        strategy: str,
        channel_counts: dict[str, int],
        dropped_count: int,
        parent_span_id: str | None = None,
    ) -> str:
        """An assumption's candidate plan: how many each channel found."""

        return self.record(
            "candidates",
            parent_span_id=parent_span_id,
            assumption_id=assumption_id,
            strategy=strategy,
            channel_counts=channel_counts,
            dropped_count=dropped_count,
        )

    def tool_call(
        self,
        *,
        name: str,
        args: dict[str, object],
        result_chars: int,
        latency_ms: float,
        is_error: bool,
        error: str | None = None,
        parent_span_id: str | None = None,
    ) -> str:
        """One tool call the agent made: what it asked and how much came back.

        The result itself is not written, only its length: it can be a page
        of corpus excerpts. An error is written, since it says what to fix.
        """

        fields: dict[str, object] = {
            "name": name,
            "args": json.dumps(args, ensure_ascii=False, sort_keys=True)[
                :TOOL_ARGS_CHARS
            ],
            "result_chars": result_chars,
            "latency_ms": round(latency_ms, 1),
            "is_error": is_error,
        }
        if error is not None:
            fields["error"] = error[:ERROR_CHARS]

        return self.record("tool_call", parent_span_id=parent_span_id, **fields)

    def agent_stop(
        self,
        *,
        assumption_id: int,
        mode: str,
        stop_reason: str,
        turns: int,
        tool_calls: int,
        tool_errors: int,
        nominated: int | None,
        accepted: int | None,
        exhausted: str | None = None,
        usage: dict[str, int] | None = None,
        parent_span_id: str | None = None,
    ) -> str:
        """How one agent run ended, with what it used along the way.

        nominated and accepted are None unless it submitted. exhausted names
        the budget that ran out, when that is why it stopped.
        """

        if stop_reason not in AGENT_STOP_REASONS:
            raise ValueError(f"An agent's stop reason is one of {AGENT_STOP_REASONS}.")

        return self.record(
            "agent_stop",
            parent_span_id=parent_span_id,
            assumption_id=assumption_id,
            mode=mode,
            stop_reason=stop_reason,
            exhausted=exhausted,
            turns=turns,
            tool_calls=tool_calls,
            tool_errors=tool_errors,
            nominated=nominated,
            accepted=accepted,
            **{key: (usage or {}).get(key) for key in USAGE_KEYS},
        )
