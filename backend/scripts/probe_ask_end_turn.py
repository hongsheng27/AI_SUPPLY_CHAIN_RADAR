"""D6: why Ask stops with end_turn on Sonnet 5 instead of calling its tool.

    uv run python -m backend.scripts.probe_ask_end_turn          # the plan; no calls
    uv run python -m backend.scripts.probe_ask_end_turn --run    # Voyage 1, Claude 2-3

Ask failed three times out of three with "Claude stopped with
stop_reason='end_turn' before returning tool input for answer_with_citations",
although the request forces that tool. Extraction forces a tool on the same model
too, so two differences between them are the suspects:

    thinking   Sonnet 5 thinks unless the request turns it off, and a model that
               thinks first may settle on answering in prose.
    wording    the Ask prompt ends by asking for "a JSON object with this shape",
               which invites the answer as text rather than through the tool.

It retrieves once, as Ask does, then sends the same prompt three ways:

    as-is      the request Ask sends today
    no-think   the same, with thinking disabled
    tool-word  thinking as today, the closing instruction reworded to call the tool

Only the shape of each response is printed, never its text, because answers quote
the corpus. Full responses go to outputs/probes/, which git ignores.

Result on 2026-12-12: not reproduced. All three returned the tool's input, with
no thinking tokens. The prompt now names the tool, so as-is is the reworded
form and tool-word drops out.
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anthropic
from pydantic import ValidationError
from sqlalchemy import func, select

from backend.app.ai.prompts.answer_with_citations import (
    ANSWER_WITH_CITATIONS_TOOL_NAME,
    build_answer_with_citations_prompt,
    build_answer_with_citations_tool,
)
from backend.app.ai.providers.claude_provider import (
    ClaudeProvider,
    cacheable,
    describe_blocks,
    user_content,
)
from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.rag.context_builder import (
    build_cited_context_chunks,
    format_rag_context,
)
from backend.app.rag.embeddings import build_embedding_provider
from backend.app.rag.hybrid import search_document_chunks_multi_query
from backend.app.schemas.ask import AnswerWithCitationsResult
from backend.app.services.ask.ask_service import plan_search

ROOT_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT_DIR / "outputs" / "probes"

# The question the Ask page suggests.
DEFAULT_QUESTION = (
    "What evidence suggests TSMC is expanding advanced packaging capacity?"
)
TOP_K = 5

# Sonnet 5, dollars per million tokens.
PRICES = {"input": 2.0, "cache_write": 2.5, "cache_read": 0.2, "output": 10.0}

# Room for an Ask answer and its thinking. The model is not shown max_tokens, so
# this lowers the cost ceiling without changing behaviour; Ask itself sends
# ANTHROPIC_MAX_TOKENS. A response cut off here reports stop_reason=max_tokens.
MAX_TOKENS = 4096
# Typical output per call, thinking included, for the estimate only.
TYPICAL_OUTPUT_TOKENS = 800

JSON_INSTRUCTION = "Return a JSON object with this shape:"
TOOL_INSTRUCTION = f"Answer by calling the {ANSWER_WITH_CITATIONS_TOOL_NAME} tool."


def describe_error(error: Exception) -> str:
    status = getattr(error, "status_code", None)
    return f"{type(error).__name__}" + (f" {status}" if status else "") + f": {error}"


def estimate_tokens(text: str) -> int:
    """Rough and on the high side for Sonnet 5's tokenizer: a CJK character up to
    1.5 tokens, other text 3 characters a token."""

    cjk = sum(1 for char in text if "　" <= char <= "鿿" or char >= "＀")
    return round(cjk * 1.5 + (len(text) - cjk) / 3)


def cost_of(usage: dict[str, Any]) -> float:
    return (
        (usage.get("input_tokens") or 0) * PRICES["input"]
        + (usage.get("cache_creation_input_tokens") or 0) * PRICES["cache_write"]
        + (usage.get("cache_read_input_tokens") or 0) * PRICES["cache_read"]
        + (usage.get("output_tokens") or 0) * PRICES["output"]
    ) / 1_000_000


def is_json(text: str) -> bool:
    """Whether a text answer is the JSON the tool should have carried."""

    body = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        return isinstance(json.loads(body), dict)
    except ValueError:
        return False


def validate(raw: dict[str, Any]) -> str:
    try:
        result = AnswerWithCitationsResult.model_validate(raw)
    except ValidationError as error:
        return (
            f"tool input returned, but {error.error_count()} field(s) fail validation"
        )
    return f"tool input valid: {len(result.citations)} citation(s)"


def describe(response: Any, usage: dict[str, Any]) -> list[str]:
    thinking = (usage.get("output_tokens_details") or {}).get("thinking_tokens")
    lines = [
        f"stop_reason={response.stop_reason}",
        f"blocks: {describe_blocks(response.content)}",
        f"tokens: input {usage.get('input_tokens')}, output "
        f"{usage.get('output_tokens')}"
        + (f", of which thinking {thinking}" if thinking is not None else ""),
    ]

    text = "".join(block.text for block in response.content if block.type == "text")
    if text:
        lines.append("the text is JSON" if is_json(text) else "the text is prose")

    for block in response.content:
        if block.type == "tool_use":
            lines.append(validate(dict(block.input)))

    return lines


def build_ask_prompt(question: str) -> str:
    """The prompt Ask sends for this question, through Ask's own retrieval."""

    db = SessionLocal()
    try:
        plan = plan_search(db, question)
        chunks = search_document_chunks_multi_query(
            db=db,
            queries=plan.queries,
            provider=build_embedding_provider(),
            top_k=TOP_K,
        )
    finally:
        db.close()

    return build_answer_with_citations_prompt(
        question=question,
        graph_context=plan.graph_context,
        rag_context=format_rag_context(build_cited_context_chunks(chunks)),
    )


def variants(prompt: str) -> dict[str, tuple[str, dict[str, Any]]]:
    """The same request up to three ways; each changes one thing from as-is."""

    found = {
        "as-is": (prompt, {}),
        "no-think": (prompt, {"thinking": {"type": "disabled"}}),
    }

    # Only while the prompt still asks for a JSON reply; R1b replaced that line.
    if JSON_INSTRUCTION in prompt:
        reworded = prompt[: prompt.index(JSON_INSTRUCTION)] + TOOL_INSTRUCTION
        found["tool-word"] = (reworded, {})

    return found


def send(provider: ClaudeProvider, prompt: str, extra: dict[str, Any]) -> Any:
    """The request ClaudeProvider builds for Ask, plus the variant's difference."""

    return provider.client.messages.create(
        model=provider.model,
        max_tokens=MAX_TOKENS,
        tools=[cacheable(build_answer_with_citations_tool())],
        tool_choice={"type": "tool", "name": ANSWER_WITH_CITATIONS_TOOL_NAME},
        messages=[{"role": "user", "content": user_content(prompt, None)}],
        **extra,
    )


def print_plan() -> None:
    db = SessionLocal()
    try:
        longest_chunk = db.scalar(select(func.max(func.length(DocumentChunk.content))))
    finally:
        db.close()

    rules = build_answer_with_citations_prompt(
        question=DEFAULT_QUESTION, graph_context=[], rag_context=""
    )
    tool = json.dumps(build_answer_with_citations_tool())
    # Retrieved chunks are Chinese, so count every character at the CJK rate.
    context_tokens = round(TOP_K * (longest_chunk or 0) * 1.5)
    input_tokens = estimate_tokens(rules) + estimate_tokens(tool) + context_tokens
    typical = cost_of(
        {"input_tokens": input_tokens, "output_tokens": TYPICAL_OUTPUT_TOKENS}
    )
    ceiling = cost_of({"input_tokens": input_tokens, "output_tokens": MAX_TOKENS})
    calls = len(variants(rules))

    print("Planned calls:\n")
    print("  Voyage   1 request for the question's searches, as Ask sends (free tier)")
    print(
        f"  Claude   {calls} calls to Sonnet 5, about {input_tokens:,} input tokens each,"
        f" output capped at {MAX_TOKENS:,}"
    )
    print(
        f"\n  total: typical ${calls * typical:.3f}, "
        f"at most ${calls * ceiling:.3f} if every call fills the cap"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Find why Ask ends its turn instead of calling its tool."
    )
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Make the calls. Without it, only the plan and its cost are printed.",
    )
    args = parser.parse_args()

    print_plan()

    if not args.run:
        print("\nNothing was sent. Add --run to make these calls.")
        return

    provider = ClaudeProvider()
    prompt = build_ask_prompt(args.question)
    calls = []
    print()

    for name, (variant_prompt, extra) in variants(prompt).items():
        call: dict[str, Any] = {"variant": name, "extra": extra}

        try:
            response = send(provider, variant_prompt, extra)
        except anthropic.APIError as error:
            call["error"] = describe_error(error)
            lines = [f"refused: {call['error']}"]
        else:
            usage = response.usage.to_dict(mode="json")
            call.update(
                usage=usage,
                cost=cost_of(usage),
                response=response.to_dict(mode="json"),
            )
            lines = describe(response, usage)

        call["findings"] = lines
        calls.append(call)
        print(name)
        for line in lines:
            print(f"  {line}")

    total = sum(call.get("cost", 0.0) for call in calls)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / f"ask-end-turn-{datetime.now(UTC):%Y%m%d-%H%M%SZ}.json"
    output.write_text(
        json.dumps(
            {
                "model": provider.model,
                "question": args.question,
                "prompt": prompt,
                "calls": calls,
                "total_cost": total,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"\n{len(calls)} calls, ${total:.4f}")
    print(f"Full responses: {output.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
