"""R1b: what DeepInfra's Claude-compatible endpoint does with our requests.

    uv run python -m backend.scripts.probe_deepinfra          # the plan; no calls
    uv run python -m backend.scripts.probe_deepinfra --run    # calls DeepInfra

R1 connected DeepInfra assuming it honours Claude's request shape. Each check
settles one assumption with one or two calls to DeepSeek V4.1 Flash:

    auth              which header DeepInfra reads the key from. The provider
                      sends both X-Api-Key and Authorization: Bearer.
    forced            a forced tool choice returns the tool's input, through
                      DeepInfraProvider exactly as extraction calls it.
    cache             the same rules sent again are read from the cache, reported
                      as cache_read_input_tokens on the second call.
    reasoning         reasoning_effort="none" turns reasoning off, compared with
                      "high", on a question that invites it.
    forced+reasoning  a forced tool call still works with reasoning on, which
                      R4's third setup needs.
    multi-turn        a tool result sent back gets an answer, which Week 10's
                      agent needs.

The extraction calls use the real rules and tool with one invented paragraph, so
no corpus text is sent. Full responses go to outputs/probes/, which git ignores.

The first run found that DeepInfra refuses Claude's forced tool choice, because
it reads tool_choice as OpenAI's type. That also left the cache and
forced+reasoning checks unanswered. --follow-up runs only what was added for
that: each way of forcing the tool, on the full extraction request with its
cache markers, and then forcing with reasoning on.

    uv run python -m backend.scripts.probe_deepinfra --follow-up --run
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
from anthropic import Anthropic
from anthropic.types import Usage
from dotenv import load_dotenv
from pydantic import ValidationError

from backend.app.ai.prompts.extract_signal import (
    EXTRACT_SIGNAL_TOOL_NAME,
    build_extract_signal_prompt,
    build_extract_signal_tool,
    cacheable_prefix,
)
from backend.app.ai.providers.claude_provider import (
    cacheable,
    describe_blocks,
    repair_tool_input,
    user_content,
)
from backend.app.ai.providers.deepinfra_provider import DeepInfraProvider
from backend.app.schemas.extracted_signal import MultiSignalExtractionResult

ROOT_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT_DIR / "outputs" / "probes"

# Dollars per million tokens at list price. The discount on 2026-12-12 was about
# half, so every cost printed here is an upper bound.
PRICES = {"input": 0.20, "cached": 0.006, "output": 0.60}

# Invented, so no corpus text is sent. Written like a corpus paragraph so the
# model has something to extract.
SAMPLE_TEXT = (
    "Northwind Photonics said on its third-quarter call that shipments of 800G "
    "optical transceivers to two US cloud providers doubled from the previous "
    "quarter. It is adding a second production line in Penang, due to reach "
    "volume output in the second half of next year, and said laser chip supply "
    "remains its main constraint."
)
SAMPLE_METADATA = {
    "title": "Invented paragraph for the R1b probe",
    "source_name": "R1b probe",
    "source_type": "probe",
    "language": "en",
}

# Quick to answer, but worth thinking about, so reasoning shows up as extra
# output. The answer is 271.
REASONING_QUESTION = (
    "A train leaves at 09:47 and arrives at 14:18. How many minutes is the trip? "
    "Reply with the number only."
)
# More output than this for a three-digit answer means the model reasoned.
PLAIN_ANSWER_TOKENS = 40

LOOKUP_TOOL = {
    "name": "lookup_company",
    "description": "Look up what a company makes.",
    "input_schema": {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
}
LOOKUP_QUESTION = (
    "Use lookup_company to find out what Northwind Photonics makes, then answer in "
    "one sentence."
)
LOOKUP_RESULT = "Northwind Photonics makes 800G optical transceivers."

# Ways of forcing the extraction tool, tried in this order. OpenAI's forms go in
# extra_body, which the SDK writes over the request body as it is sent. The last
# entry forces nothing: whether Flash calls the tool unasked decides how much the
# "auto tool, check, retry" route would have to retry.
TOOL_CHOICE_FORMS: dict[str, dict[str, Any]] = {
    'Claude {"type": "any"}': {"tool_choice": {"type": "any"}},
    "OpenAI function": {
        "extra_body": {
            "tool_choice": {
                "type": "function",
                "function": {"name": EXTRACT_SIGNAL_TOOL_NAME},
            }
        }
    },
    'OpenAI "required"': {"extra_body": {"tool_choice": "required"}},
    "none given": {},
}


class Recorder:
    """Every call made, with its full response and cost, for the output file."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def response(self, check: str, label: str, response: Any) -> dict[str, Any]:
        usage = response.usage.to_dict(mode="json")
        call = {
            "check": check,
            "label": label,
            "usage": usage,
            "cost": cost_of(usage),
            "response": response.to_dict(mode="json"),
        }
        self.calls.append(call)
        return call

    def error(self, check: str, label: str, error: Exception | str) -> str:
        message = error if isinstance(error, str) else describe_error(error)
        self.calls.append({"check": check, "label": label, "error": message})
        return message

    def total_cost(self) -> float:
        return sum(call.get("cost", 0.0) for call in self.calls)


class KeepResponses:
    """Stands in for client.messages and keeps each response it passes on.

    generate_tool_input returns only the tool input, and the probe also needs the
    stop reason, the blocks and the usage.
    """

    def __init__(self, messages: Any) -> None:
        self.messages = messages
        self.responses: list[Any] = []

    def create(self, **kwargs: Any) -> Any:
        response = self.messages.create(**kwargs)
        self.responses.append(response)
        return response


def describe_error(error: Exception) -> str:
    status = getattr(error, "status_code", None)
    return f"{type(error).__name__}" + (f" {status}" if status else "") + f": {error}"


def cost_of(usage: dict[str, Any]) -> float:
    """Dollars at list price, counting cache writes as ordinary input."""

    uncached = (usage.get("input_tokens") or 0) + (
        usage.get("cache_creation_input_tokens") or 0
    )
    cached = usage.get("cache_read_input_tokens") or 0
    output = usage.get("output_tokens") or 0
    return (
        uncached * PRICES["input"]
        + cached * PRICES["cached"]
        + output * PRICES["output"]
    ) / 1_000_000


def text_of(response: Any) -> str:
    return "".join(block.text for block in response.content if block.type == "text")


def reasoned(response: Any) -> bool:
    """A thinking block, or far more output than one number needs."""

    has_thinking = any(
        block.type in ("thinking", "redacted_thinking") for block in response.content
    )
    return has_thinking or response.usage.output_tokens > PLAIN_ANSWER_TOKENS


def validate(raw: dict[str, Any]) -> str:
    try:
        result = MultiSignalExtractionResult.model_validate(raw)
    except ValidationError as error:
        return (
            f"tool input returned, but {error.error_count()} field(s) fail validation"
        )
    return f"tool input valid: {len(result.signals)} signal(s)"


def sample_prompt() -> str:
    return build_extract_signal_prompt(
        source_text=SAMPLE_TEXT,
        source_metadata=SAMPLE_METADATA,
    )


def usage_line(label: str, usage: dict[str, Any] | None) -> str:
    if not usage:
        return f"{label}: no response"

    line = (
        f"{label}: input {usage.get('input_tokens')}, "
        f"cache write {usage.get('cache_creation_input_tokens')}, "
        f"cache read {usage.get('cache_read_input_tokens')}, "
        f"output {usage.get('output_tokens')}"
    )
    # DeepInfra may report caching under its own names; show any it adds.
    extra = sorted(set(usage) - set(Usage.model_fields))
    return line + (f"; other fields: {', '.join(extra)}" if extra else "")


def extract_once(
    provider: DeepInfraProvider, recorder: Recorder, check: str, label: str
) -> dict[str, Any]:
    """One extraction exactly as the product makes it, through the provider."""

    client = provider.client
    keeper = KeepResponses(client.messages)
    provider.client = SimpleNamespace(messages=keeper)
    raw: dict[str, Any] | None = None
    failure: str | None = None

    try:
        raw = provider.generate_tool_input(
            prompt=sample_prompt(),
            tool=build_extract_signal_tool(),
            tool_name=EXTRACT_SIGNAL_TOOL_NAME,
            cache_prefix=cacheable_prefix(),
        )
    except (RuntimeError, anthropic.APIError) as error:
        failure = describe_error(error)
    finally:
        provider.client = client

    if not keeper.responses:
        return {"result": recorder.error(check, label, failure or "no response")}

    response = keeper.responses[-1]
    call = recorder.response(check, label, response)
    return {
        "stop_reason": response.stop_reason,
        "blocks": describe_blocks(response.content),
        "usage": call["usage"],
        "result": failure or validate(raw or {}),
    }


def check_auth(recorder: Recorder, client: Anthropic, model: str) -> list[str]:
    """Send the key in one header at a time."""

    findings = []
    clients = {
        "X-Api-Key": Anthropic(api_key=client.api_key, base_url=client.base_url),
        "Authorization: Bearer": Anthropic(
            auth_token=client.api_key, base_url=client.base_url
        ),
    }

    for header, single in clients.items():
        # The probe is only meaningful if exactly one header goes out.
        assert len(single.auth_headers) == 1, single.auth_headers.keys()

        try:
            response = single.messages.create(
                model=model,
                max_tokens=16,
                messages=[{"role": "user", "content": "Reply with OK."}],
                extra_body={"reasoning_effort": "none"},
            )
        except anthropic.APIStatusError as error:
            recorder.error("auth", header, error)
            findings.append(f"{header} alone: refused ({error.status_code})")
        else:
            recorder.response("auth", header, response)
            findings.append(f"{header} alone: accepted")

    return findings


def check_forced_and_cache(
    recorder: Recorder, provider: DeepInfraProvider
) -> tuple[list[str], list[str]]:
    """The first extraction answers the forced-tool question; repeats of it
    answer the cache question, since every one sends the same rules first."""

    first = extract_once(provider, recorder, "forced", "first call")
    forced = [
        f"stop_reason={first.get('stop_reason')}; {first.get('blocks', '')}",
        first["result"],
    ]

    cache = [usage_line("first", first.get("usage"))]
    # A cache may need a moment to become readable, so wait before each repeat
    # and stop at the first read.
    for label, wait_seconds in (("second", 3), ("third", 10)):
        time.sleep(wait_seconds)
        again = extract_once(provider, recorder, "cache", f"{label} call")
        cache.append(usage_line(label, again.get("usage")))
        if (again.get("usage") or {}).get("cache_read_input_tokens"):
            break

    return forced, cache


def ask_plain(
    recorder: Recorder, client: Anthropic, model: str, label: str, body: dict
) -> tuple[Any | None, str]:
    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            messages=[{"role": "user", "content": REASONING_QUESTION}],
            extra_body=body,
        )
    except anthropic.APIStatusError as error:
        return None, f"{label}: refused ({recorder.error('reasoning', label, error)})"

    recorder.response("reasoning", label, response)
    answer = "right" if "271" in text_of(response) else "wrong or missing"
    return response, (
        f"{label}: {describe_blocks(response.content)}; output {response.usage.output_tokens} "
        f"tokens; answer {answer}"
    )


def check_reasoning(
    recorder: Recorder, client: Anthropic, model: str
) -> tuple[list[str], dict | None]:
    """Whether reasoning_effort switches reasoning, and, when it does not, whether
    Claude's own thinking field does. Returns the setting that turns it on."""

    off, off_line = ask_plain(
        recorder, client, model, "reasoning_effort=none", {"reasoning_effort": "none"}
    )
    on, on_line = ask_plain(
        recorder, client, model, "reasoning_effort=high", {"reasoning_effort": "high"}
    )
    findings = [off_line, on_line]

    if off is not None and reasoned(off):
        _, line = ask_plain(
            recorder,
            client,
            model,
            "thinking disabled",
            {"thinking": {"type": "disabled"}},
        )
        findings.append(line)

    if on is not None and reasoned(on):
        return findings, {"reasoning_effort": "high"}

    enabled = {"thinking": {"type": "enabled", "budget_tokens": 2048}}
    response, line = ask_plain(recorder, client, model, "thinking enabled", enabled)
    findings.append(line)
    return findings, (enabled if response is not None and reasoned(response) else None)


def check_forced_with_reasoning(
    recorder: Recorder,
    client: Anthropic,
    provider: DeepInfraProvider,
    reasoning_on: dict | None,
) -> list[str]:
    """The extraction request ClaudeProvider builds, with reasoning turned on."""

    if reasoning_on is None:
        return ["skipped: no setting turned reasoning on"]

    try:
        response = client.messages.create(
            model=provider.model,
            max_tokens=provider.max_tokens,
            tools=[cacheable(build_extract_signal_tool())],
            tool_choice={"type": "tool", "name": EXTRACT_SIGNAL_TOOL_NAME},
            messages=[
                {
                    "role": "user",
                    "content": user_content(sample_prompt(), cacheable_prefix()),
                }
            ],
            extra_body=reasoning_on,
        )
    except anthropic.APIStatusError as error:
        message = recorder.error("forced+reasoning", "extraction", error)
        return [f"with {json.dumps(reasoning_on)}: refused ({message})"]

    recorder.response("forced+reasoning", "extraction", response)
    findings = [
        (
            f"with {json.dumps(reasoning_on)}: stop_reason={response.stop_reason}; "
            f"{describe_blocks(response.content)}; output {response.usage.output_tokens} tokens"
        )
    ]

    for block in response.content:
        if block.type == "tool_use" and block.name == EXTRACT_SIGNAL_TOOL_NAME:
            findings.append(validate(repair_tool_input(dict(block.input))))

    return findings


def check_multi_turn(recorder: Recorder, client: Anthropic, model: str) -> list[str]:
    """A tool call, its result sent back, and an answer that uses it."""

    messages: list[dict[str, Any]] = [{"role": "user", "content": LOOKUP_QUESTION}]
    options = {
        "model": model,
        "max_tokens": 1024,
        "tools": [LOOKUP_TOOL],
        "extra_body": {"reasoning_effort": "none"},
    }

    try:
        first = client.messages.create(messages=messages, **options)
    except anthropic.APIStatusError as error:
        message = recorder.error("multi-turn", "first turn", error)
        return [f"first turn refused ({message})"]

    recorder.response("multi-turn", "first turn", first)
    call = next((block for block in first.content if block.type == "tool_use"), None)

    if call is None:
        return [f"first turn: no tool call (stop_reason={first.stop_reason})"]

    messages += [
        {"role": "assistant", "content": first.content},
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": LOOKUP_RESULT,
                }
            ],
        },
    ]
    findings = [
        (
            f"first turn: called {call.name} with {json.dumps(call.input)}; "
            f"stop_reason={first.stop_reason}"
        )
    ]

    try:
        second = client.messages.create(messages=messages, **options)
    except anthropic.APIStatusError as error:
        message = recorder.error("multi-turn", "second turn", error)
        return [*findings, f"second turn refused ({message})"]

    recorder.response("multi-turn", "second turn", second)
    used = "transceiver" in text_of(second).lower()
    findings.append(
        f"second turn: stop_reason={second.stop_reason}; {describe_blocks(second.content)}; "
        + ("uses the tool result" if used else "does not mention the tool result")
    )
    return findings


def extraction_request(provider: DeepInfraProvider, **options: Any) -> dict[str, Any]:
    """The extraction request ClaudeProvider builds, cache markers included, with
    the tool choice left to the caller."""

    return {
        "model": provider.model,
        "max_tokens": provider.max_tokens,
        "tools": [cacheable(build_extract_signal_tool())],
        "messages": [
            {
                "role": "user",
                "content": user_content(sample_prompt(), cacheable_prefix()),
            }
        ],
        **options,
    }


def check_tool_choice_forms(
    recorder: Recorder, client: Anthropic, provider: DeepInfraProvider
) -> tuple[list[str], dict[str, Any] | None]:
    """Each way of forcing the tool. Every request repeats the same rules, so the
    usage lines also show whether later calls read them from the cache. Returns
    the first form that forced the tool."""

    findings = []
    working = None

    for label, options in TOOL_CHOICE_FORMS.items():
        try:
            response = client.messages.create(**extraction_request(provider, **options))
        except anthropic.APIStatusError as error:
            message = recorder.error("tool choice", label, error)
            findings.append(f"{label}: refused ({message})")
            continue

        call = recorder.response("tool choice", label, response)
        line = f"{label}: stop_reason={response.stop_reason}; {describe_blocks(response.content)}"

        for block in response.content:
            if block.type == "tool_use" and block.name == EXTRACT_SIGNAL_TOOL_NAME:
                line += f"; {validate(repair_tool_input(dict(block.input)))}"

        findings += [line, f"  {usage_line('usage', call['usage'])}"]

        if options and working is None and response.stop_reason == "tool_use":
            working = options

    return findings, working


def check_forced_with_thinking(
    recorder: Recorder,
    client: Anthropic,
    provider: DeepInfraProvider,
    force: dict[str, Any] | None,
) -> list[str]:
    """The working way of forcing the tool, with reasoning turned on through the
    thinking field, which the first run found to be the switch that works."""

    if force is None:
        return ["skipped: no way of forcing the tool worked"]

    thinking = {"type": "enabled", "budget_tokens": 2048}

    try:
        response = client.messages.create(
            **extraction_request(provider, **force, thinking=thinking)
        )
    except anthropic.APIStatusError as error:
        message = recorder.error("forced+thinking", "extraction", error)
        return [f"refused ({message})"]

    recorder.response("forced+thinking", "extraction", response)
    findings = [
        (
            f"stop_reason={response.stop_reason}; {describe_blocks(response.content)}; "
            f"output {response.usage.output_tokens} tokens"
        )
    ]

    for block in response.content:
        if block.type == "tool_use" and block.name == EXTRACT_SIGNAL_TOOL_NAME:
            findings.append(validate(repair_tool_input(dict(block.input))))

    return findings


def run_first(
    recorder: Recorder, client: Anthropic, provider: DeepInfraProvider
) -> dict[str, list[str]]:
    findings: dict[str, list[str]] = {}
    findings["auth"] = check_auth(recorder, client, provider.model)
    findings["forced"], findings["cache"] = check_forced_and_cache(recorder, provider)
    findings["reasoning"], reasoning_on = check_reasoning(
        recorder, client, provider.model
    )
    findings["forced+reasoning"] = check_forced_with_reasoning(
        recorder, client, provider, reasoning_on
    )
    findings["multi-turn"] = check_multi_turn(recorder, client, provider.model)
    return findings


def run_follow_up(
    recorder: Recorder, client: Anthropic, provider: DeepInfraProvider
) -> dict[str, list[str]]:
    findings: dict[str, list[str]] = {}
    findings["tool choice"], force = check_tool_choice_forms(recorder, client, provider)
    findings["forced+thinking"] = check_forced_with_thinking(
        recorder, client, provider, force
    )
    return findings


def estimate_tokens(text: str) -> int:
    """Rough: a CJK character is about one token, other text 3.5 characters."""

    cjk = sum(1 for char in text if "　" <= char <= "鿿" or char >= "＀")
    return round(cjk + (len(text) - cjk) / 3.5)


def extraction_input_tokens() -> int:
    return estimate_tokens(sample_prompt()) + estimate_tokens(
        json.dumps(build_extract_signal_tool(), ensure_ascii=False)
    )


def print_follow_up_plan() -> None:
    calls = len(TOOL_CHOICE_FORMS) + 1
    input_tokens = extraction_input_tokens()
    typical = calls * cost_of({"input_tokens": input_tokens, "output_tokens": 1000})
    ceiling = calls * cost_of({"input_tokens": input_tokens, "output_tokens": 16384})

    print("Planned follow-up calls to DeepSeek V4.1 Flash, at list price:\n")
    print(
        f"  {len(TOOL_CHOICE_FORMS)} ways of forcing the tool, then one with thinking"
    )
    print(f"  {calls} calls of about {input_tokens:,} input tokens each")
    print(f"\n  total: typical ${typical:.4f}, at most ${ceiling:.4f}")


def print_plan() -> None:
    extraction_input = extraction_input_tokens()
    # check, calls usually, calls at most, input tokens per call, typical output,
    # output ceiling
    plan = [
        ("auth", 2, 2, 20, 5, 16),
        ("forced", 1, 1, extraction_input, 600, 16384),
        ("cache", 1, 2, extraction_input, 600, 16384),
        ("reasoning", 2, 4, 40, 400, 4096),
        ("forced+reasoning", 1, 1, extraction_input, 2500, 16384),
        ("multi-turn", 2, 2, 300, 80, 1024),
    ]

    print("Planned calls to DeepSeek V4.1 Flash on DeepInfra, at list price:\n")
    header = f"{'check':<18}{'calls':>7}{'input/call':>12}{'typical $':>11}{'max $':>9}"
    print(f"  {header}")
    typical_total = ceiling_total = 0.0

    for check, usual, most, input_tokens, typical, ceiling in plan:
        typical_cost = usual * cost_of(
            {"input_tokens": input_tokens, "output_tokens": typical}
        )
        ceiling_cost = most * cost_of(
            {"input_tokens": input_tokens, "output_tokens": ceiling}
        )
        typical_total += typical_cost
        ceiling_total += ceiling_cost
        calls = f"{usual}" if usual == most else f"{usual}-{most}"
        print(
            f"  {check:<18}{calls:>7}{input_tokens:>12,}"
            f"{typical_cost:>11.4f}{ceiling_cost:>9.4f}"
        )

    print(f"\n  total: typical ${typical_total:.4f}, at most ${ceiling_total:.4f}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check what DeepInfra's Claude-compatible endpoint supports."
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Make the calls. Without it, only the plan and its cost are printed.",
    )
    parser.add_argument(
        "--follow-up",
        action="store_true",
        help="Only the checks added after the first run.",
    )
    args = parser.parse_args()

    if args.follow_up:
        print_follow_up_plan()
    else:
        print_plan()

    if not args.run:
        print("\nNothing was sent. Add --run to make these calls.")
        return

    load_dotenv(ROOT_DIR / ".env")
    provider = DeepInfraProvider()
    client = provider.client
    recorder = Recorder()
    run = run_follow_up if args.follow_up else run_first
    findings = run(recorder, client, provider)

    print()
    for check, lines in findings.items():
        print(check)
        for line in lines:
            print(f"  {line}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    name = "deepinfra-r1b-follow-up" if args.follow_up else "deepinfra-r1b"
    output = OUTPUT_DIR / f"{name}-{datetime.now(UTC):%Y%m%d-%H%M%SZ}.json"
    output.write_text(
        json.dumps(
            {
                "model": provider.model,
                "base_url": str(client.base_url),
                "findings": findings,
                "calls": recorder.calls,
                "total_cost_at_list_price": recorder.total_cost(),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"\n{len(recorder.calls)} calls, ${recorder.total_cost():.4f} at list price")
    print(f"Full responses: {output.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
