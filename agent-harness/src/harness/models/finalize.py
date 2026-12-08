"""Turns a local model's raw text into a structured response."""

from __future__ import annotations

from typing import Any

from harness.messages import ChatResponse
from harness.think import merge_thinking, parse_think_tags
from harness.toolxml import parse_inline_tool_calls


def finalize_response(response: ChatResponse, tools: list[dict[str, Any]]) -> ChatResponse:
    """Moves inline reasoning to `reasoning` and recovers inline tool calls from the text."""
    parsed = parse_think_tags(response.text)
    text, reasoning = parsed.answer, merge_thinking(response.reasoning, parsed.thinking)
    calls = list(response.tool_calls)
    if not calls:
        text, calls = parse_inline_tool_calls(text, {t["name"] for t in tools})
    return ChatResponse(text, reasoning, calls, response.provider_blocks)
