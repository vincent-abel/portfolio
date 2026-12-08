"""Claude through the official Anthropic SDK (`pip install agent-harness[anthropic]`).

The harness keeps its own loop (policy, hooks, confined tools), so this adapter does one
streamed Messages API request per step and maps it to the neutral ChatResponse:
- assistant turns are sent back with their original blocks, thinking signatures included;
- consecutive tool results become one user message of `tool_result` blocks;
- tools use eager input streaming, so their inputs are checked by the registry
  (`check_schema`) before anything runs, and unparsable JSON re-issues the step;
- a turn cut off by `max_tokens` while writing a tool call is an error, never a run.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from harness.messages import ChatResponse, Message, ToolCall
from harness.models import ModelError

DEFAULT_MODEL = "claude-opus-5-5"
StreamFn = Callable[[str, str], None]


def to_anthropic(messages: list[Message]) -> tuple[str, list[dict[str, Any]]]:
    """The system prompt and the Messages API conversation for `messages`."""
    system = "\n\n".join(m.content for m in messages if m.role == "system")
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "system":
            continue
        if m.role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m.tool_call_id,
                "content": m.content,
                "is_error": m.tool_failed,
            }
            last = out[-1] if out else None
            if last and last["role"] == "user" and isinstance(last["content"], list):
                last["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif m.role == "assistant":
            if m.provider_blocks is not None:
                out.append({"role": "assistant", "content": m.provider_blocks})
                continue
            content: list[dict[str, Any]] = (
                [{"type": "text", "text": m.content}] if m.content else []
            )
            content += [
                {
                    "type": "tool_use",
                    "id": c.id,
                    "name": c.name,
                    "input": json.loads(c.arguments or "{}"),
                }
                for c in m.tool_calls
            ]
            out.append({"role": "assistant", "content": content})
        else:
            out.append({"role": "user", "content": m.content})
    return system, out


def to_anthropic_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["parameters"],
            "eager_input_streaming": True,
        }
        for t in tools
    ]


class AnthropicClient:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 64000,
        client: Any = None,
        on_stream: StreamFn | None = None,
    ) -> None:
        if client is None:
            import anthropic

            # No key argument: the SDK finds `ant auth login` credentials or ANTHROPIC_API_KEY.
            client = anthropic.Anthropic(max_retries=4)
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.on_stream = on_stream

    def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> ChatResponse:
        system, wire = to_anthropic(messages)
        json_retries = 0
        while True:
            try:
                response = self._stream(system, wire, to_anthropic_tools(tools))
            except ValueError:
                # Tool input JSON the SDK could not parse at all: no tool_use id to answer,
                # so the step is asked again, a bounded number of times.
                json_retries += 1
                if json_retries > 2:
                    raise ModelError("the model kept sending tool input that is not JSON") from None
                continue
            if response.stop_reason == "pause_turn":
                wire = [*wire, {"role": "assistant", "content": response.content}]
                continue
            return self._convert(response)

    def _stream(self, system: str, wire: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Any:
        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": wire,
            "thinking": {"type": "adaptive", "display": "summarized"},
        }
        if system:
            params["system"] = system
        if tools:
            params["tools"] = tools
        with self.client.messages.stream(**params) as stream:
            for event in stream:
                if self.on_stream is None or event.type != "content_block_delta":
                    continue
                if event.delta.type == "text_delta":
                    self.on_stream("content", event.delta.text)
                elif event.delta.type == "thinking_delta":
                    self.on_stream("reasoning", event.delta.thinking)
            return stream.get_final_message()

    def _convert(self, response: Any) -> ChatResponse:
        text, reasoning, calls = [], [], []
        for block in response.content:
            if block.type == "text":
                text.append(block.text)
            elif block.type == "thinking":
                reasoning.append(block.thinking)
            elif block.type == "tool_use":
                calls.append(ToolCall(block.id, block.name, json.dumps(block.input)))
        if response.stop_reason == "refusal":
            return ChatResponse(
                "".join(text) or "[the model declined this request]", "\n".join(reasoning)
            )
        if response.stop_reason == "max_tokens" and calls:
            raise ModelError("a tool call was cut off by max_tokens; raise max_tokens and retry")
        return ChatResponse("".join(text), "\n".join(reasoning), calls, list(response.content))
