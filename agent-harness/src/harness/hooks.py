"""Observers called around every tool call (logging, tool cards, metrics)."""

from __future__ import annotations

import sys
from collections.abc import Callable

from harness.messages import ToolCall
from harness.tools import ToolResult

Hook = Callable[[str, ToolCall, ToolResult | None], None]


class HookBus:
    def __init__(self) -> None:
        self._hooks: list[Hook] = []

    def add(self, hook: Hook) -> None:
        self._hooks.append(hook)

    def run(self, phase: str, call: ToolCall, result: ToolResult | None = None) -> None:
        for hook in self._hooks:
            hook(phase, call, result)


def log_hook(phase: str, call: ToolCall, result: ToolResult | None) -> None:
    """Writes one line per phase to stderr."""
    if phase == "before_tool":
        print(f"[hook] before {call.name} id={call.id}", file=sys.stderr)
    elif result is not None:
        print(
            f"[hook] after {call.name} success={result.success} exit={result.exit_code}",
            file=sys.stderr,
        )
