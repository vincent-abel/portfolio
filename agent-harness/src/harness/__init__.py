"""A model-agnostic coding-agent harness.

The agent loop asks a model for the next step, checks every tool call against a
permission policy, runs the allowed ones inside a confined workspace, and feeds
the results back until the model answers without calling a tool.
"""

from harness.agent import Agent
from harness.hooks import HookBus
from harness.messages import ChatResponse, Message, ToolCall
from harness.policy import Policy, PolicyDecision
from harness.tools import Permission, Tool, ToolRegistry, ToolResult
from harness.workspace import PathError, Workspace

__all__ = [
    "Agent",
    "ChatResponse",
    "HookBus",
    "Message",
    "PathError",
    "Permission",
    "Policy",
    "PolicyDecision",
    "Tool",
    "ToolCall",
    "ToolRegistry",
    "ToolResult",
    "Workspace",
]
