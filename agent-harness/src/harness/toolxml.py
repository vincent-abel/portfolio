"""Recovers tool calls that local models write as text instead of structured calls.

Two shapes are recognised, and only for tools that were offered:
    <tool_call>{"name": "read", "arguments": {"path": "a.py"}}</tool_call>
    <function=read><parameter=path>a.py</parameter></function>
"""

from __future__ import annotations

import json
import re
from typing import Any

from harness.messages import ToolCall

_JSON_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)
_FUNC_CALL = re.compile(r"<function=([\w.-]+)>(.*?)</function>", re.S)
_PARAM = re.compile(r"<parameter=([\w.-]+)>\n?(.*?)\n?</parameter>", re.S)


def parse_inline_tool_calls(text: str, offered: set[str]) -> tuple[str, list[ToolCall]]:
    """The text without the recovered markup, and the calls in the order written."""
    found: list[tuple[int, ToolCall]] = []
    spans: list[tuple[int, int]] = []

    for m in _JSON_CALL.finditer(text):
        try:
            obj = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("name") in offered:
            args = obj.get("arguments", {})
            arguments = args if isinstance(args, str) else json.dumps(args)
            found.append((m.start(), ToolCall("", obj["name"], arguments)))
            spans.append(m.span())

    for m in _FUNC_CALL.finditer(text):
        if m.group(1) not in offered:
            continue
        params: dict[str, Any] = {}
        for p in _PARAM.finditer(m.group(2)):
            params[p.group(1)] = _value(p.group(2))
        found.append((m.start(), ToolCall("", m.group(1), json.dumps(params))))
        spans.append(m.span())

    if not found:
        return text, []
    found.sort(key=lambda item: item[0])
    calls = [ToolCall(f"inline_{i}", c.name, c.arguments) for i, (_, c) in enumerate(found)]
    kept, last = [], 0
    for start, end in sorted(spans):
        kept.append(text[last:start])
        last = end
    kept.append(text[last:])
    return "".join(kept).strip(), calls


def _value(raw: str) -> Any:
    """A parameter's JSON value when it is one (lists, numbers), else the text."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    return value if isinstance(value, list | dict | int | float | bool) else raw
