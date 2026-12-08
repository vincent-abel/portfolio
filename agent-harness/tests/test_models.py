import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS
from typing import Any

import pytest

from harness.messages import Message, ToolCall
from harness.models import ModelError
from harness.models.anthropic_client import AnthropicClient, to_anthropic
from harness.models.openai_compat import OpenAICompatClient, chat_url

TOOLS = [{"name": "read", "description": "Read a file", "parameters": {"type": "object"}}]


class FakeServer:
    """A loopback OpenAI-compatible server that streams the events it is given."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.status = 200
        self.requests: list[dict[str, Any]] = []
        self.headers: list[dict[str, str]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                fake.requests.append(json.loads(body))
                fake.headers.append(dict(self.headers))
                self.send_response(fake.status)
                if fake.status in (301, 302):
                    self.send_header("Location", "http://127.0.0.1:9/elsewhere")
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for event in fake.events:
                    self.wfile.write(f"data: {event}\n\n".encode())
                    self.wfile.flush()

            def log_message(self, *args: Any) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"


@pytest.fixture
def server() -> Iterator[FakeServer]:
    s = FakeServer()
    yield s
    s.httpd.shutdown()


def delta(**d: Any) -> str:
    return json.dumps({"choices": [{"delta": d}]})


def test_chat_url_forms() -> None:
    assert chat_url("https://h/v1/") == "https://h/v1/chat/completions"
    assert chat_url("https://h") == "https://h/v1/chat/completions"


def test_plain_http_only_on_loopback() -> None:
    with pytest.raises(ValueError, match="loopback"):
        OpenAICompatClient("http://llm.example.com/v1", "m")
    OpenAICompatClient("http://[::1]:8080/v1", "m")


def test_streamed_text_reasoning_and_tool_call_fragments(server: FakeServer) -> None:
    server.events = [
        delta(reasoning_content="think "),
        delta(content="Let me "),
        delta(content="read."),
        delta(
            tool_calls=[{"index": 0, "id": "c1", "function": {"name": "read", "arguments": '{"pa'}}]
        ),
        delta(tool_calls=[{"index": 0, "function": {"arguments": 'th": "a"}'}}]),
        "[DONE]",
    ]
    streamed: list[tuple[str, str]] = []
    client = OpenAICompatClient(
        server.url, "m", api_key="k", on_stream=lambda k, c: streamed.append((k, c))
    )
    history = [
        Message("user", "hi"),
        Message("assistant", "", tool_calls=[ToolCall("c0", "read", "{}")]),
        Message("tool", "out", tool_call_id="c0"),
    ]
    r = client.chat(history, TOOLS)
    assert (r.text, r.reasoning) == ("Let me read.", "think")
    assert r.tool_calls == [ToolCall("c1", "read", '{"path": "a"}')]
    assert ("content", "read.") in streamed
    sent = server.requests[0]
    assert sent["stream"] and sent["tools"][0]["function"]["name"] == "read"
    assert sent["messages"][2] == {"role": "tool", "content": "out", "tool_call_id": "c0"}
    assert server.headers[0]["Authorization"] == "Bearer k"


def test_inline_tool_markup_from_a_local_model_is_recovered(server: FakeServer) -> None:
    server.events = [
        delta(content='<think>hmm</think><tool_call>{"name": "read", "arguments": {}}</tool_call>')
    ]
    r = OpenAICompatClient(server.url, "m").chat([Message("user", "x")], TOOLS)
    assert r.reasoning == "hmm" and r.tool_calls[0].name == "read" and r.text == ""


def test_redirects_are_not_followed(server: FakeServer) -> None:
    server.status = 302
    with pytest.raises(ModelError, match="HTTP 302"):
        OpenAICompatClient(server.url, "m", api_key="k").chat([Message("user", "x")], [])
    assert len(server.requests) == 1


def test_server_errors_and_bad_events_are_model_errors(server: FakeServer) -> None:
    server.events = ["not json"]
    with pytest.raises(ModelError, match="not JSON"):
        OpenAICompatClient(server.url, "m").chat([Message("user", "x")], [])
    server.status = 500
    with pytest.raises(ModelError, match="HTTP 500"):
        OpenAICompatClient(server.url, "m").chat([Message("user", "x")], [])


# --- Anthropic adapter, against a stand-in for the SDK client ---------------------------


class FakeStream:
    def __init__(self, final: Any, events: list[Any], fail: Exception | None = None) -> None:
        self.final, self.events, self.fail = final, events, fail

    def __enter__(self) -> "FakeStream":
        return self

    def __exit__(self, *exc: Any) -> None:
        pass

    def __iter__(self) -> Iterator[Any]:
        if self.fail:
            raise self.fail
        return iter(self.events)

    def get_final_message(self) -> Any:
        return self.final


class FakeMessages:
    def __init__(self, streams: list[FakeStream]) -> None:
        self.streams = streams
        self.calls: list[dict[str, Any]] = []

    def stream(self, **params: Any) -> FakeStream:
        self.calls.append(params)
        return self.streams.pop(0)


def fake_client(*streams: FakeStream) -> Any:
    return NS(messages=FakeMessages(list(streams)))


def final(stop: str, *blocks: Any) -> Any:
    return NS(stop_reason=stop, content=list(blocks))


def test_history_maps_to_messages_api_shape() -> None:
    blocks = [
        {"type": "thinking", "thinking": "t", "signature": "sig"},
        {"type": "tool_use", "id": "a", "name": "read", "input": {}},
    ]
    system, wire = to_anthropic(
        [
            Message("system", "rules"),
            Message("user", "hi"),
            Message("assistant", "", provider_blocks=blocks),
            Message("tool", "one", tool_call_id="a"),
            Message("tool", "boom", tool_call_id="b", tool_failed=True),
        ]
    )
    assert system == "rules"
    assert wire[1] == {"role": "assistant", "content": blocks}, "blocks go back unchanged"
    assert [b["tool_use_id"] for b in wire[2]["content"]] == ["a", "b"]
    assert wire[2]["content"][1]["is_error"] is True


def test_a_streamed_step_becomes_a_neutral_response() -> None:
    text = NS(type="text", text="Reading.")
    think = NS(type="thinking", thinking="plan")
    use = NS(type="tool_use", id="tu1", name="read", input={"path": "a"})
    streamed: list[tuple[str, str]] = []
    events = [NS(type="content_block_delta", delta=NS(type="text_delta", text="Reading."))]
    client = fake_client(FakeStream(final("tool_use", think, text, use), events))
    adapter = AnthropicClient(client=client, on_stream=lambda k, c: streamed.append((k, c)))
    r = adapter.chat([Message("system", "rules"), Message("user", "go")], TOOLS)
    assert (r.text, r.reasoning) == ("Reading.", "plan")
    assert r.tool_calls == [ToolCall("tu1", "read", '{"path": "a"}')]
    assert r.provider_blocks == [think, text, use]
    sent = client.messages.calls[0]
    assert sent["model"] == "claude-opus-5-5" and sent["system"] == "rules"
    assert sent["thinking"]["type"] == "adaptive"
    assert sent["tools"][0]["eager_input_streaming"] is True
    assert streamed == [("content", "Reading.")]


def test_unparsable_tool_json_is_retried_then_given_up() -> None:
    ok = FakeStream(final("end_turn", NS(type="text", text="fine")), [])
    bad = lambda: FakeStream(None, [], ValueError("bad json"))  # noqa: E731
    assert (
        AnthropicClient(client=fake_client(bad(), ok)).chat([Message("user", "x")], []).text
        == "fine"
    )
    with pytest.raises(ModelError, match="not JSON"):
        AnthropicClient(client=fake_client(bad(), bad(), bad())).chat([Message("user", "x")], [])


def test_truncated_tool_call_is_an_error_and_refusal_is_an_answer() -> None:
    use = NS(type="tool_use", id="t", name="read", input={"pa": None})
    with pytest.raises(ModelError, match="max_tokens"):
        AnthropicClient(client=fake_client(FakeStream(final("max_tokens", use), []))).chat(
            [Message("user", "x")], []
        )
    r = AnthropicClient(client=fake_client(FakeStream(final("refusal"), []))).chat(
        [Message("user", "x")], []
    )
    assert r.text and not r.tool_calls


def test_a_paused_turn_is_sent_back_to_continue() -> None:
    first = final("pause_turn", NS(type="text", text="part"))
    client = fake_client(
        FakeStream(first, []), FakeStream(final("end_turn", NS(type="text", text="all")), [])
    )
    assert AnthropicClient(client=client).chat([Message("user", "x")], []).text == "all"
    assert client.messages.calls[1]["messages"][-1] == {
        "role": "assistant",
        "content": first.content,
    }
