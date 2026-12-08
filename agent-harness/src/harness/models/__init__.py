"""Model adapters: everything the agent loop needs from a model is `chat`."""

from __future__ import annotations

from typing import Any, Protocol

from harness.messages import ChatResponse, Message


class ModelAdapter(Protocol):
    def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> ChatResponse:
        """The model's next step for `messages`, with `tools` (neutral schemas) on offer."""
        ...


class ModelError(RuntimeError):
    """The model server failed or answered something the harness refuses to use."""
