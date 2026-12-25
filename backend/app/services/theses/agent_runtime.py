"""The agent's loop: budgets, tool dispatch, stop reasons (week-10.md §2.8).

The loop talks to the model only through LLMProvider.complete_turn and the
neutral turn types, so it never sees a provider's request format and is
written, and tested, once for every provider. It talks to the corpus only
through AgentTools, whose tools are read-only (10.28), so it cannot write
evidence: the most it produces is a submission of candidate ids, which the
judge still has to rule on.

Every way out is one of the five stop reasons, and every turn, tool call and
stop is a line in the run's trace.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any, Protocol, TypeVar

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.turns import (
    ConversationError,
    Message,
    ToolCall,
    ToolResult,
    ToolResults,
    UserMessage,
)
from backend.app.services.common.run_trace import USAGE_KEYS, RunTrace, describe_error

SUBMIT_TOOL = "submit_candidates"
# The usage keys that count as reading: every input token, cached or not.
INPUT_KEYS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)
AGENT_MODES = ("fill_gap", "seek_counter")

T = TypeVar("T")


@dataclass(frozen=True)
class AgentBudget:
    """How far one agent run may go. Starting values from §2.8, to be tuned
    from traces."""

    max_turns: int = 8
    # Read-only tool calls. submit is the way out and is never refused for it.
    max_tool_calls: int = 16
    # Every input token the model reads, cached ones included (see BudgetMeter).
    max_input_tokens: int = 80_000
    wall_clock_seconds: float = 120.0
    # The run stops once errors pass this many.
    max_tool_errors: int = 3
    # Enforced by submit's own check (10.28), not by the loop. It is here so
    # the ledger can record the whole budget from one place.
    max_nominations: int = 15


DEFAULT_BUDGET = AgentBudget()


@dataclass(frozen=True)
class AgentTask:
    """One assumption the agent is sent to look into.

    system and opening are the rendered agent prompt and first message; 10.29
    writes them. The loop only passes them on.
    """

    assumption_id: int
    mode: str
    system: str
    opening: str
    prompt_version_id: int | None = None

    def __post_init__(self) -> None:
        if self.mode not in AGENT_MODES:
            raise ValueError(f"An agent's mode is one of {AGENT_MODES}.")


class Submission(Protocol):
    """What a checked submit hands back. The loop reads only how many were
    nominated and how many passed the check, for the trace."""

    @property
    def nominated_ids(self) -> Sequence[int]: ...

    @property
    def accepted_ids(self) -> Sequence[int]: ...


class AgentTools(Protocol):
    """The agent's tools, as the loop sees them (implemented in 10.28).

    dispatch runs one read-only tool and returns its result as text. submit
    checks submit_candidates' input. Either one raises to refuse: the loop
    sends the error to the model as an is_error result, so it can try again.
    """

    def specs(self) -> list[dict[str, Any]]: ...

    def dispatch(self, call: ToolCall) -> str: ...

    def submit(self, tool_input: dict[str, Any]) -> Submission: ...


@dataclass(frozen=True)
class AgentOutcome:
    """How a run ended. submission is set only when it submitted, exhausted
    only when a budget ran out, error only when the provider failed. closing
    names the budget that made the run's last turn a closing turn, if one
    did."""

    stop_reason: str
    turns: int
    tool_calls: int
    tool_errors: int
    usage: dict[str, int]
    exhausted: str | None = None
    submission: Submission | None = None
    error: str | None = None
    closing: str | None = None


# What the model is told when a turn's read-only calls do not fit the budget,
# and when its next turn is the closing turn.
NOT_RUN = "Not run: the tool-call budget is used up."
CLOSING_NOTE = (
    "\n\nYour next turn is your last: only submit_candidates is offered. "
    "Submit what you have now, or submit outcome nothing_found."
)


class BudgetMeter:
    """What a run has used so far, against its budget."""

    def __init__(self, budget: AgentBudget, clock: Callable[[], float]) -> None:
        self.budget = budget
        self.clock = clock
        self.started = clock()
        self.turns = 0
        self.tool_calls = 0
        self.tool_errors = 0
        self.usage = dict.fromkeys(USAGE_KEYS, 0)
        # What each turn read, cached input included, in order.
        self.reads: list[int] = []

    @property
    def input_tokens(self) -> int:
        """Every input token the model has read, cached ones included.

        That is the context the model works through on every turn. The cache
        makes re-reading it cheap, not short: counting only uncached tokens,
        a run could read the same long conversation turn after turn and
        never reach the limit.
        """

        return sum(self.usage[key] for key in INPUT_KEYS)

    def charge(self, usage: dict[str, int] | None) -> None:
        for key in USAGE_KEYS:
            self.usage[key] += (usage or {}).get(key) or 0
        self.reads.append(
            sum((usage or {}).get(key) or 0 for key in INPUT_KEYS),
        )

    def exhausted(self) -> str | None:
        """The limit that rules out another turn, or None if there is none.

        The input budget is not one of them: it only ever brings on the
        closing turn (see closing), which runs even when a turn read more
        than planned and the run is past it. One turn over the limit costs
        less than losing what the run found.
        """

        if self.turns >= self.budget.max_turns:
            return "max_turns"
        if self.clock() - self.started >= self.budget.wall_clock_seconds:
            return "wall_clock"
        return None

    def next_read(self) -> int:
        """What the next turn will likely read: the last turn's read, plus
        what the conversation grew by between the last two turns."""

        if not self.reads:
            return 0
        last = self.reads[-1]
        growth = last - self.reads[-2] if len(self.reads) > 1 else 0
        return last + max(growth, 0)

    def closing(self, *, overflow: bool) -> str | None:
        """The budget that makes the next turn the closing turn, or None.

        The next turn closes the run when max_turns allows no turn after it;
        when no read-only call is left, or overflow says the turn just taken
        asked for more than were left; or when the input read so far plus two
        more turns of the likely size reach max_input_tokens, which leaves
        room for one ordinary turn and the closing one. The wall clock gets
        no closing turn: a run that slow stops where it is.
        """

        if self.turns >= self.budget.max_turns:
            return None  # no turn is left to close with
        if self.turns + 1 >= self.budget.max_turns:
            return "max_turns"
        if overflow or self.tool_calls >= self.budget.max_tool_calls:
            return "max_tool_calls"
        if self.input_tokens + 2 * self.next_read() >= self.budget.max_input_tokens:
            return "max_input_tokens"
        return None


def timed(
    run: Callable[[], T], clock: Callable[[], float]
) -> tuple[T | None, str | None, float]:
    """run's value, or a description of what it raised, and how long it took
    in milliseconds."""

    started = clock()
    try:
        value = run()
    # A tool's failure of any kind goes back to the model as an error result;
    # the loop decides from the count whether to go on.
    except Exception as error:  # noqa: BLE001
        return None, describe_error(error), (clock() - started) * 1000

    return value, None, (clock() - started) * 1000


def run_agent(
    task: AgentTask,
    provider: LLMProvider,
    tools: AgentTools,
    trace: RunTrace,
    *,
    budget: AgentBudget = DEFAULT_BUDGET,
    parent_span_id: str | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> AgentOutcome:
    """Run the agent on one assumption until it submits or has to stop.

    Each pass: check the budget, take one turn, then act on its calls. A
    valid submit ends the run. Otherwise every other call is run and all of
    the turn's results go back in one message, a failed call marked
    is_error. The run also stops when the model ends a turn without a tool
    call, when errors pass the budget, or when the provider fails.

    Before a budget runs out, the run gets a closing turn (BudgetMeter.closing):
    the last tool results say so, and that turn offers submit_candidates
    alone, so what the agent found is handed in rather than lost. Calls that
    do not fit the tool-call budget are not run; each is answered NOT_RUN.
    A closing turn that does not submit, or a budget that runs out with no
    closing turn (the wall clock), ends the run with no submission at all,
    not a partial one: the caller keeps what the fixed retrieval found (§2.8).

    A ConversationError is raised, not turned into a stop reason: it means
    this loop built a conversation the API would refuse, which is a bug here
    and not something the model or the service did.
    """

    specs = tools.specs()
    offered = {spec["name"] for spec in specs}

    if SUBMIT_TOOL not in offered:
        raise ValueError(f"The agent's tools must include {SUBMIT_TOOL}.")

    submit_only = [spec for spec in specs if spec["name"] == SUBMIT_TOOL]
    meter = BudgetMeter(budget, clock)
    conversation: list[Message] = [UserMessage(task.opening)]
    # The budget that made the coming turn the closing turn, once one has.
    closing: str | None = None

    def stop(
        stop_reason: str,
        *,
        exhausted: str | None = None,
        submission: Submission | None = None,
        error: str | None = None,
    ) -> AgentOutcome:
        outcome = AgentOutcome(
            stop_reason=stop_reason,
            turns=meter.turns,
            tool_calls=meter.tool_calls,
            tool_errors=meter.tool_errors,
            usage=dict(meter.usage),
            exhausted=exhausted,
            submission=submission,
            error=error,
            closing=closing,
        )
        trace.agent_stop(
            assumption_id=task.assumption_id,
            mode=task.mode,
            stop_reason=stop_reason,
            turns=meter.turns,
            tool_calls=meter.tool_calls,
            tool_errors=meter.tool_errors,
            nominated=len(submission.nominated_ids) if submission else None,
            accepted=len(submission.accepted_ids) if submission else None,
            exhausted=exhausted,
            usage=outcome.usage,
            parent_span_id=parent_span_id,
        )
        return outcome

    def record_tool(
        call: ToolCall, content: str, latency_ms: float, error: str | None
    ) -> None:
        trace.tool_call(
            name=call.name,
            args=call.input,
            result_chars=len(content),
            latency_ms=latency_ms,
            is_error=error is not None,
            error=error,
            parent_span_id=parent_span_id,
        )

    while True:
        limit = meter.exhausted()
        if limit:
            return stop("budget_exhausted", exhausted=limit)

        try:
            turn = trace.llm_call(
                task="agent",
                provider=provider,
                call=partial(
                    provider.complete_turn,
                    system=task.system,
                    conversation=conversation,
                    tools=submit_only if closing else specs,
                ),
                parent_span_id=parent_span_id,
                prompt_version_id=task.prompt_version_id,
            )
        except ConversationError:
            raise
        # Any other failure of the turn, from the service or from reading its
        # reply, ends the run. A reply that came back was billed, so its usage
        # still counts.
        except Exception as error:  # noqa: BLE001
            meter.charge(provider.last_usage)
            return stop("provider_error", error=describe_error(error))

        meter.turns += 1
        meter.charge(turn.usage)
        conversation.append(turn)

        if not turn.tool_calls:
            return stop("no_submit")

        results: dict[str, ToolResult] = {}

        # Submit first: a valid one ends the run, so the turn's other calls
        # would only be wasted.
        for call in turn.tool_calls:
            if call.name != SUBMIT_TOOL:
                continue

            submission, error, latency_ms = timed(
                partial(tools.submit, call.input), clock
            )
            record_tool(call, error or "", latency_ms, error)

            if error is None:
                return stop("submitted", submission=submission)

            results[call.id] = ToolResult(call.id, error, is_error=True)
            meter.tool_errors += 1

        # Nothing comes after a closing turn, whatever it did instead.
        if closing:
            return stop("budget_exhausted", exhausted=closing)

        others = [call for call in turn.tool_calls if call.name != SUBMIT_TOOL]

        # Checked before any of them runs, so the limit is never passed: a turn
        # that asks for more than is left runs none of them.
        overflow = meter.tool_calls + len(others) > budget.max_tool_calls

        for call in others:
            if overflow:
                results[call.id] = ToolResult(call.id, NOT_RUN, is_error=True)
                record_tool(call, NOT_RUN, 0.0, NOT_RUN)
                continue

            meter.tool_calls += 1

            if call.name not in offered:
                error = (
                    f"There is no tool named {call.name!r}; the tools are "
                    f"{sorted(offered)}."
                )
                content, latency_ms = None, 0.0
            else:
                content, error, latency_ms = timed(partial(tools.dispatch, call), clock)

            if error is None:
                results[call.id] = ToolResult(call.id, content or "")
            else:
                results[call.id] = ToolResult(call.id, error, is_error=True)
                meter.tool_errors += 1

            record_tool(call, results[call.id].content, latency_ms, error)

        if meter.tool_errors > budget.max_tool_errors:
            return stop("tool_errors")

        # Every result of the turn in one message, in the order of the calls;
        # the last one says so when the coming turn is the closing turn.
        answered = [results[call.id] for call in turn.tool_calls]
        closing = meter.closing(overflow=overflow)
        if closing:
            last = answered[-1]
            answered[-1] = ToolResult(
                last.call_id, last.content + CLOSING_NOTE, last.is_error
            )
            trace.record(
                "agent_closing",
                parent_span_id=parent_span_id,
                assumption_id=task.assumption_id,
                budget=closing,
                after_turn=meter.turns,
            )
        conversation.append(ToolResults(answered))
