"""The agent loop: model step, policy check, tool run, repeat until a plain answer."""

from __future__ import annotations

from collections.abc import Callable

from harness.hooks import HookBus
from harness.messages import ChatResponse, Message
from harness.models import ModelAdapter
from harness.policy import Policy
from harness.think import merge_thinking
from harness.tools import Permission, ToolRegistry, ToolResult

RULES = (
    "You are a coding assistant with tools. Use tools when needed.",
    "Plan briefly first (goal, files, steps, check), then act. Not for simple questions.",
    "Change an existing file by replacing its exact text; never overwrite it with partial content.",
)
_LABELS = {
    Permission.ALLOWED: "runs freely",
    Permission.REVIEW: "user reviews the change",
    Permission.RESTRICTED: "user must allow",
    Permission.APPROVAL_REQUIRED: "user must approve",
}


class StepLimitReached(RuntimeError):
    pass


class Agent:
    def __init__(
        self,
        model: ModelAdapter,
        registry: ToolRegistry,
        policy: Policy,
        hooks: HookBus | None = None,
        max_steps: int = 40,
    ) -> None:
        self.model = model
        self.registry = registry
        self.policy = policy
        self.hooks = hooks or HookBus()
        self.max_steps = max_steps
        self.messages: list[Message] = [Message("system", self.system_prompt())]
        self.thinking = ""
        self.on_thinking: Callable[[str], None] | None = None

    def system_prompt(self) -> str:
        lines = [*RULES, "Available tools:"]
        for name in self.registry.names():
            tool = self.registry.get(name)
            label = (
                "deferred: load it with tool_search"
                if self.registry.is_hidden(name)
                else _LABELS[tool.permission]
            )
            lines.append(f" - {name} [{label}]: {tool.description}")
        return "\n".join(lines)

    def run(self, prompt: str) -> str:
        """Runs one user turn to its final answer."""
        self.thinking = ""
        self.messages.append(Message("user", prompt))
        for _ in range(self.max_steps):
            # The tool list is rebuilt each step: tool_search may have loaded a deferred tool.
            self.messages[0].content = self.system_prompt()
            response = self.model.chat(self.messages, self.registry.definitions())
            self._harvest_thinking(response)
            self.messages.append(
                Message(
                    "assistant",
                    response.text,
                    tool_calls=list(response.tool_calls),
                    provider_blocks=response.provider_blocks,
                )
            )
            if not response.has_tool_calls:
                return response.text
            for call in response.tool_calls:
                # Before the policy check, so a UI can show the proposal before asking.
                self.hooks.run("before_tool", call)
                decision = self.policy.check(call, self.registry)
                if decision.allowed:
                    result = self.registry.execute(call.name, call.arguments)
                else:
                    # A refusal goes back to the model as a failed result; the turn goes on.
                    result = ToolResult.fail(f"denied: {decision.reason}")
                self.hooks.run("after_tool", call, result)
                self.messages.append(_tool_message(call.id, result))
        raise StepLimitReached(f"no final answer after {self.max_steps} model steps")

    def _harvest_thinking(self, response: ChatResponse) -> None:
        chunk = response.reasoning.strip()
        if chunk:
            self.thinking = merge_thinking(self.thinking, chunk)
            if self.on_thinking is not None:
                self.on_thinking(chunk)


def _tool_message(call_id: str, result: ToolResult) -> Message:
    content = (
        result.output if result.success else f"error (exit {result.exit_code}): {result.output}"
    )
    return Message("tool", content, tool_call_id=call_id, tool_failed=not result.success)
