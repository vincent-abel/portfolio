"""Client for OpenAI-compatible chat servers (llama-server, vLLM, hosted gateways), stdlib only.

Safety rules:
- TLS is always verified; plain HTTP is accepted only for a loopback host.
- Redirects are not followed, so the API key never reaches another origin.
- Streamed lines over 4 MiB, replies over 16 MiB and more than 128 tool calls are refused.
"""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from harness.messages import ChatResponse, Message, ToolCall
from harness.models import ModelError
from harness.models.finalize import finalize_response
from harness.sse import SseDecoder, SseError

MAX_REPLY = 16 * 1024 * 1024
MAX_TOOL_CALLS = 128
StreamFn = Callable[[str, str], None]


def chat_url(base: str) -> str:
    """`https://host/v1` and `https://host` both become `.../v1/chat/completions`."""
    base = base.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def to_wire(messages: list[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        item: dict[str, Any] = {"role": m.role, "content": m.content}
        if m.role == "tool":
            item["tool_call_id"] = m.tool_call_id
        if m.tool_calls:
            item["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments},
                }
                for c in m.tool_calls
            ]
        out.append(item)
    return out


class OpenAICompatClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout: float = 600,
        on_stream: StreamFn | None = None,
    ) -> None:
        self.url = chat_url(base_url)
        parts = urlsplit(self.url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError(f"model URL must be http(s) with a host: {base_url}")
        if parts.scheme == "http" and not is_loopback(parts.hostname):
            raise ValueError("plain HTTP is accepted only for a loopback model server")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.on_stream = on_stream
        self._opener = urllib.request.build_opener(_NoRedirect)

    def payload(self, messages: list[Message], tools: list[dict[str, Any]]) -> dict[str, Any]:
        body: dict[str, Any] = {"model": self.model, "messages": to_wire(messages), "stream": True}
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        return body

    def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> ChatResponse:
        request = urllib.request.Request(  # noqa: S310 - the scheme is checked in __init__
            self.url,
            data=json.dumps(self.payload(messages, tools)).encode(),
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        )
        if self.api_key:
            request.add_header("Authorization", f"Bearer {self.api_key}")
        try:
            with self._opener.open(request, timeout=self.timeout) as reply:
                return finalize_response(self._read_stream(reply), tools)
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode("utf-8", "replace")
            raise ModelError(f"model server answered HTTP {e.code}: {detail}") from e
        except urllib.error.URLError as e:
            raise ModelError(f"model server unreachable: {e.reason}") from e
        except SseError as e:
            raise ModelError(str(e)) from e

    def _read_stream(self, reply: Any) -> ChatResponse:
        decoder = SseDecoder()
        text: list[str] = []
        reasoning: list[str] = []
        calls: dict[int, dict[str, str]] = {}
        total = 0

        def handle(data: str) -> None:
            if data.strip() == "[DONE]":
                return
            try:
                event = json.loads(data)
            except json.JSONDecodeError as e:
                raise ModelError("model server sent an event that is not JSON") from e
            if "error" in event:
                raise ModelError(f"model server error: {event['error']}")
            for choice in event.get("choices", []):
                delta = choice.get("delta") or {}
                for kind, key, sink in (
                    ("content", "content", text),
                    ("reasoning", "reasoning_content", reasoning),
                ):
                    piece = delta.get(key)
                    if piece:
                        sink.append(piece)
                        if self.on_stream is not None:
                            self.on_stream(kind, piece)
                for tc in delta.get("tool_calls") or []:
                    slot = calls.setdefault(
                        int(tc.get("index", 0)), {"id": "", "name": "", "args": ""}
                    )
                    if len(calls) > MAX_TOOL_CALLS:
                        raise ModelError(f"model asked for more than {MAX_TOOL_CALLS} tool calls")
                    fn = tc.get("function") or {}
                    slot["id"] = tc.get("id") or slot["id"]
                    slot["name"] += fn.get("name") or ""
                    slot["args"] += fn.get("arguments") or ""

        while chunk := reply.read1(65536) if hasattr(reply, "read1") else reply.read(65536):
            total += len(chunk)
            if total > MAX_REPLY:
                raise ModelError("model reply exceeds 16 MiB")
            for _, data in decoder.feed(chunk):
                handle(data)
        for _, data in decoder.finish():
            handle(data)

        tool_calls = [
            ToolCall(c["id"] or f"call_{i}", c["name"], c["args"] or "{}")
            for i, c in sorted(calls.items())
        ]
        return ChatResponse("".join(text), "".join(reasoning), tool_calls)
