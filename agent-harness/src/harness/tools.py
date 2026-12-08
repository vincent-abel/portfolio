"""Tool interface, permission levels and the registry the agent calls tools through."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any

from harness.workspace import PathError

MAX_OUTPUT = 64 * 1024
MAX_JSON_DEPTH = 64
TOOL_SEARCH = "tool_search"


class Permission(Enum):
    ALLOWED = "allowed"  # runs without asking
    REVIEW = "review"  # the user accepts the shown change with y / yes
    RESTRICTED = "restricted"  # the user types "yes"
    APPROVAL_REQUIRED = "approval_required"  # the user types "approve"


@dataclass
class ToolResult:
    success: bool
    output: str
    exit_code: int = 0

    @classmethod
    def fail(cls, message: str, exit_code: int = 1) -> ToolResult:
        return cls(False, message, exit_code)


class ToolArgumentError(ValueError):
    pass


def parse_arguments(arguments: str) -> dict[str, Any]:
    """The call's arguments as an object, with nesting capped at MAX_JSON_DEPTH levels."""
    if not arguments.strip():
        return {}
    try:
        value = json.loads(arguments)
    except json.JSONDecodeError as e:
        raise ToolArgumentError(f"arguments are not valid JSON: {e.msg}") from e
    if not isinstance(value, dict):
        raise ToolArgumentError("arguments must be a JSON object")
    if _depth(value) > MAX_JSON_DEPTH:
        raise ToolArgumentError(f"arguments nest deeper than {MAX_JSON_DEPTH} levels")
    return value


def _depth(value: Any) -> int:
    depth, stack = 0, [(value, 1)]
    while stack:
        v, d = stack.pop()
        depth = max(depth, d)
        if isinstance(v, dict):
            stack.extend((x, d + 1) for x in v.values())
        elif isinstance(v, list):
            stack.extend((x, d + 1) for x in v)
    return depth


def truncate(text: str, limit: int = MAX_OUTPUT) -> str:
    data = text.encode("utf-8", "replace")
    if len(data) <= limit:
        return text
    kept = data[:limit].decode("utf-8", "ignore")
    return f"{kept}\n[output truncated: {len(data) - limit} more bytes]"


def check_schema(args: dict[str, Any], schema: dict[str, Any]) -> str | None:
    """A first-level check of required keys and JSON types; None when the arguments fit."""
    types = {"string": str, "integer": int, "boolean": bool, "object": dict, "array": list}
    for key in schema.get("required", []):
        if key not in args:
            return f"missing required argument: {key}"
    for key, spec in schema.get("properties", {}).items():
        expected = types.get(spec.get("type", ""))
        if key in args and expected is not None:
            value = args[key]
            if not isinstance(value, expected) or (expected is int and isinstance(value, bool)):
                return f"argument {key} must be of type {spec['type']}"
    return None


class Tool(ABC):
    name: str
    description: str
    permission: Permission = Permission.ALLOWED
    parameters: dict[str, Any] = {"type": "object", "properties": {}}

    @abstractmethod
    def run(self, args: dict[str, Any]) -> ToolResult: ...

    def preview(self, args: dict[str, Any]) -> str:
        """What the approval prompt shows for this call."""
        return json.dumps(args, ensure_ascii=False)[:2000]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self._deferred: set[str] = set()
        self._loaded: set[str] = set()

    def add(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def add_deferred(self, tool: Tool) -> None:
        """Lists `tool` by name only until the model loads it with tool_search, saving context."""
        self.add(tool)
        self._deferred.add(tool.name)
        if TOOL_SEARCH not in self._tools:
            self.add(ToolSearchTool(self))

    def load(self, name: str) -> bool:
        if name not in self._deferred:
            return False
        self._loaded.add(name)
        return True

    def is_hidden(self, name: str) -> bool:
        return name in self._deferred and name not in self._loaded

    def has(self, name: str) -> bool:
        return name in self._tools

    def get(self, name: str) -> Tool:
        return self._tools[name]

    def names(self) -> list[str]:
        return list(self._tools)

    def definitions(self) -> list[dict[str, Any]]:
        """Schemas of the tools the model may call now, in a neutral shape."""
        return [
            {"name": t.name, "description": t.description, "parameters": t.parameters}
            for t in self._tools.values()
            if not self.is_hidden(t.name)
        ]

    def execute(self, name: str, arguments: str) -> ToolResult:
        """Runs a tool; an unknown tool, bad arguments or an exception become a failed result."""
        tool = self._tools.get(name)
        if tool is None or self.is_hidden(name):
            return ToolResult.fail(f"unknown tool: {name}")
        try:
            args = parse_arguments(arguments)
            problem = check_schema(args, tool.parameters)
            if problem:
                return ToolResult.fail(problem)
            result = tool.run(args)
        except (ToolArgumentError, PathError) as e:
            return ToolResult.fail(str(e))
        except Exception as e:  # a tool bug must not end the agent's turn
            return ToolResult.fail(f"{type(e).__name__}: {e}")
        result.output = truncate(result.output)
        return result


class ToolSearchTool(Tool):
    name = TOOL_SEARCH
    description = "Load a deferred tool by name so it can be called. Without a name, list them."
    parameters = {"type": "object", "properties": {"name": {"type": "string"}}}

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

    def run(self, args: dict[str, Any]) -> ToolResult:
        name = args.get("name", "")
        if not name:
            listed = [
                f"{n}: {self.registry.get(n).description}"
                for n in self.registry.names()
                if n in self.registry._deferred
            ]
            return ToolResult(True, "\n".join(listed) or "no deferred tools")
        if not self.registry.load(name):
            return ToolResult.fail(f"no deferred tool named {name}")
        return ToolResult(True, f"loaded {name}; it can be called now")
