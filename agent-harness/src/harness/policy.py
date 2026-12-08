"""Decides whether a tool call may run, asking the user when its permission level requires it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from harness.messages import ToolCall
from harness.tools import Permission, Tool, ToolRegistry

Ask = Callable[[str], str | None]


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str = ""


Approver = Callable[[ToolCall, Tool, str], PolicyDecision]

# The word the user must type for each level: a stray "y" cannot approve a command.
_ACCEPTED = {
    Permission.REVIEW: ("y", "yes"),
    Permission.RESTRICTED: ("yes",),
    Permission.APPROVAL_REQUIRED: ("approve",),
}
_PROMPT = {
    Permission.REVIEW: "Accept this change? [y/n]",
    Permission.RESTRICTED: "RESTRICTED: type 'yes' to allow",
    Permission.APPROVAL_REQUIRED: "APPROVAL REQUIRED: type 'approve' to allow",
}


class Policy:
    """`approver`, when set, replaces the prompt (a daemon or a UI owns approvals).

    Without an approver, `ask` puts the question to the user; with neither, every call
    that needs consent is denied.
    """

    def __init__(self, ask: Ask | None = None, approver: Approver | None = None) -> None:
        self.ask = ask
        self.approver = approver

    def check(self, call: ToolCall, registry: ToolRegistry) -> PolicyDecision:
        if not registry.has(call.name) or registry.is_hidden(call.name):
            return PolicyDecision(False, f"unknown tool: {call.name}")
        tool = registry.get(call.name)
        preview = _preview(tool, call)
        if self.approver is not None:
            return self.approver(call, tool, preview)
        if tool.permission is Permission.ALLOWED:
            return PolicyDecision(True)
        if self.ask is None:
            return PolicyDecision(False, "no one is there to approve this call")
        answer = self.ask(f"{call.name}\n{preview}\n{_PROMPT[tool.permission]}")
        if answer is not None and answer.strip().lower() in _ACCEPTED[tool.permission]:
            return PolicyDecision(True)
        return PolicyDecision(False, "user rejected")


def _preview(tool: Tool, call: ToolCall) -> str:
    from harness.tools import ToolArgumentError, parse_arguments

    try:
        return tool.preview(parse_arguments(call.arguments))
    except ToolArgumentError as e:
        return f"(arguments cannot be read: {e})"
