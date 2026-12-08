import json

import pytest

from harness.sse import SseDecoder, SseError
from harness.think import parse_think_tags
from harness.toolxml import parse_inline_tool_calls


def test_think_tags_any_case_several_blocks_and_unclosed() -> None:
    r = parse_think_tags("<Think>a</Think> one <reasoning>b</reasoning> two <think>c")
    assert (r.thinking, r.answer) == ("a\nb\nc", "one\ntwo")
    assert parse_think_tags("plain").answer == "plain"


def test_inline_json_and_function_markup_for_offered_tools_only() -> None:
    text = (
        'Let me look. <tool_call>{"name": "read", "arguments": {"path": "a"}}</tool_call>'
        "<function=search><parameter=pattern>\nTODO\n</parameter></function>"
        '<tool_call>{"name": "delete_all", "arguments": {}}</tool_call>'
    )
    rest, calls = parse_inline_tool_calls(text, {"read", "search"})
    assert [(c.name, json.loads(c.arguments)) for c in calls] == [
        ("read", {"path": "a"}),
        ("search", {"pattern": "TODO"}),
    ]
    assert rest.startswith("Let me look.") and "delete_all" in rest


def test_sse_events_split_across_chunks_with_comments_and_crlf() -> None:
    d = SseDecoder()
    events = list(d.feed(b': keep-alive\r\nevent: delta\r\ndata: {"a":'))
    events += list(d.feed(b"1}\r\n\r\ndata: x\ndata: y\n\n"))
    events += list(d.feed(b"data: tail"))
    events += list(d.finish())
    assert events == [("delta", '{"a":1}'), ("", "x\ny"), ("", "tail")]


def test_sse_line_cap() -> None:
    with pytest.raises(SseError):
        list(SseDecoder(max_line=8).feed(b"data: 123456789"))
