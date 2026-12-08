"""A scripted model for deterministic tests and demos, with no network.

Script: {"turns": [{"text": "...", "toolCalls": [{"name": "read", "arguments": {...}}]},
                   {"raw": "<think>...</think> answer"}, {"fail": "server down"}]}

The turn is chosen by how many assistant messages the conversation holds, so a
resumed conversation continues at the right step. `raw` goes through the same
parsing as a local server's text (think tags, inline tool markup).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harness.messages import ChatResponse, Message, ToolCall, assistant_turns
from harness.models import ModelError
from harness.models.finalize import finalize_response


class FixtureModel:
    def __init__(self, script: dict[str, Any]) -> None:
        turns = script.get("turns") if isinstance(script, dict) else None
        if not isinstance(turns, list):
            raise ValueError("fixture script must be an object with a turns array")
        self.turns: list[dict[str, Any]] = turns

    @classmethod
    def from_file(cls, path: str | Path) -> FixtureModel:
        return cls(json.loads(Path(path).read_text("utf-8")))

    def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> ChatResponse:
        turn = assistant_turns(messages)
        if turn >= len(self.turns):
            return ChatResponse(text="Fixture script finished.")
        t = self.turns[turn]
        if "fail" in t:
            raise ModelError(str(t["fail"]))
        if "raw" in t:
            return finalize_response(ChatResponse(text=str(t["raw"])), tools)
        calls = [
            ToolCall(
                f"fx_{turn}_{i}",
                c["name"],
                c["arguments"]
                if isinstance(c.get("arguments"), str)
                else json.dumps(c.get("arguments", {})),
            )
            for i, c in enumerate(t.get("toolCalls", []))
        ]
        return ChatResponse(text=str(t.get("text", "")), tool_calls=calls)
