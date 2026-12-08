"""Incremental decoder for server-sent events, fed with chunks of any size."""

from __future__ import annotations

from collections.abc import Iterator

MAX_LINE = 4 * 1024 * 1024


class SseError(ValueError):
    pass


class SseDecoder:
    def __init__(self, max_line: int = MAX_LINE) -> None:
        self.max_line = max_line
        self._line = bytearray()
        self._event = ""
        self._data: list[str] = []

    def feed(self, chunk: bytes) -> Iterator[tuple[str, str]]:
        """Yields (event, data) for each event the chunk completes."""
        for byte in chunk:
            if byte == 0x0D:  # \r
                continue
            if byte != 0x0A:  # \n
                if len(self._line) >= self.max_line:
                    raise SseError("the server sent an event line over the cap")
                self._line.append(byte)
                continue
            line = self._line.decode("utf-8", "replace")
            self._line.clear()
            if not line:
                if self._data or self._event:
                    yield self._event, "\n".join(self._data)
                self._event, self._data = "", []
            elif line.startswith(":"):
                continue  # comment / keep-alive
            elif line.startswith("event:"):
                self._event = line[6:].strip()
            elif line.startswith("data:"):
                value = line[5:]
                self._data.append(value[1:] if value.startswith(" ") else value)

    def finish(self) -> Iterator[tuple[str, str]]:
        """An event the stream ended in without its blank line."""
        if self._line:
            yield from self.feed(b"\n")
        if self._data:
            yield self._event, "\n".join(self._data)
        self._event, self._data = "", []
