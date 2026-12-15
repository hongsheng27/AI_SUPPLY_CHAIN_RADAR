"""The provider-neutral shape of an agent conversation.

The agent loop (10.27) builds a conversation out of these types and hands it to
LLMProvider.complete_turn one turn at a time. Each provider translates them into
its own request format, so the loop never sees a Messages API block and a
scripted provider can stand in for a real one in tests.

The conversation only ever grows at the end. Nothing here changes a message
once it is in the list: the types are frozen, and a provider that caches the
start of the request relies on that start staying byte for byte the same.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    """One tool the model asked to run, with the id its result must answer."""

    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class AssistantTurn:
    """What the model said in one turn.

    text joins the turn's text blocks; tool_calls lists the calls in the order
    the model made them. An empty tool_calls means the model ended the turn
    without asking for a tool, and the loop decides what that means.

    provider_content is the provider's own record of the turn, such as the
    Messages API blocks including thinking blocks, which the API needs back
    unchanged on the next request. Only the provider that made the turn reads
    it. A turn written by hand, as in a test script, leaves it None and the
    provider rebuilds the turn from text and tool_calls. It stays out of repr
    because it can hold the model's reasoning and quoted corpus text.
    """

    text: str
    tool_calls: list[ToolCall]
    stop_reason: str
    usage: dict[str, int]
    provider_content: list[dict[str, Any]] | None = field(default=None, repr=False)


@dataclass(frozen=True)
class ToolResult:
    """The answer to one ToolCall. is_error tells the model the tool failed,
    so it can correct its call instead of the loop giving up."""

    call_id: str
    content: str
    is_error: bool = False


@dataclass(frozen=True)
class UserMessage:
    """Text from our side: the task that opens the conversation."""

    text: str


@dataclass(frozen=True)
class ToolResults:
    """The results for every call of one assistant turn, in one message.

    The Messages API requires all of a turn's results in the single user
    message that follows it; results split across messages are refused.
    """

    results: list[ToolResult]


Message = UserMessage | AssistantTurn | ToolResults


class ConversationError(ValueError):
    """A conversation the Messages API would refuse.

    Its own class because it is a mistake in the loop that built the
    conversation, never something the model or the service did, and the loop
    must not record it as a provider failure.
    """


def check_conversation(conversation: list[Message]) -> None:
    """Refuse a conversation the Messages API would answer with a 400.

    Checked before any request is built, so a mistake in the loop shows up
    as a clear error in a scripted test instead of a paid call that fails:

    - it holds only UserMessage, AssistantTurn and ToolResults;
    - it opens with our message, and it is not the model's turn to have
      spoken last;
    - every turn with tool calls is followed by one ToolResults answering
      exactly those calls, no more and no fewer;
    - a ToolResults answers the turn right before it, never a later or an
      earlier one.
    """

    if not conversation:
        raise ConversationError("A conversation needs at least the opening message.")

    for position, message in enumerate(conversation):
        if not isinstance(message, (UserMessage, AssistantTurn, ToolResults)):
            raise ConversationError(
                f"Position {position} holds a {type(message).__name__}; a "
                "conversation holds only UserMessage, AssistantTurn and ToolResults."
            )

    if not isinstance(conversation[0], UserMessage):
        raise ConversationError("A conversation opens with a UserMessage.")

    if isinstance(conversation[-1], AssistantTurn):
        raise ConversationError(
            "A conversation cannot end with an assistant turn: the model would be "
            "asked to continue its own turn."
        )

    for position, message in enumerate(conversation):
        if not isinstance(message, ToolResults):
            continue

        before = conversation[position - 1]
        if not isinstance(before, AssistantTurn) or not before.tool_calls:
            raise ConversationError(
                f"The ToolResults at position {position} does not follow a turn "
                "with tool calls; a turn's results all go in the one message "
                "right after it."
            )

    for position, message in enumerate(conversation):
        if not isinstance(message, AssistantTurn) or not message.tool_calls:
            continue

        after = conversation[position + 1]
        called = [call.id for call in message.tool_calls]
        answered = (
            [result.call_id for result in after.results]
            if isinstance(after, ToolResults)
            else []
        )

        if sorted(called) != sorted(answered):
            raise ConversationError(
                f"The turn at position {position} called {called}, but the next "
                f"message answers {answered}. Every call is answered exactly once, "
                "in the message right after the turn."
            )
