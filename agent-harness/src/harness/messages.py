"""The conversation as the harness keeps it, independent of any provider's wire format."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    """A tool the model asked to run; `arguments` is the JSON text the model wrote."""

    id: str
    name: str
    arguments: str


@dataclass
class Message:
    role: str  # "system", "user", "assistant" or "tool"
    content: str = ""
    tool_call_id: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_failed: bool = False
    # An assistant turn's blocks in the provider's own shape (thinking signatures included),
    # sent back unchanged on the next request so the provider can verify them.
    provider_blocks: Any = None


@dataclass
class ChatResponse:
    text: str = ""
    reasoning: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    provider_blocks: Any = None

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


def assistant_turns(messages: list[Message]) -> int:
    """How many assistant turns the conversation holds."""
    return sum(1 for m in messages if m.role == "assistant")
