"""Splits the reasoning that local models write inline (`<think>…</think>`) from the answer."""

from __future__ import annotations

from dataclasses import dataclass

_PAIRS = (
    ("<think>", "</think>"),
    ("<thinking>", "</thinking>"),
    ("<reason>", "</reason>"),
    ("<reasoning>", "</reasoning>"),
)


@dataclass(frozen=True)
class ParsedReply:
    thinking: str
    answer: str


def parse_think_tags(text: str) -> ParsedReply:
    """Every tagged block goes to `thinking`; an unclosed tag runs to the end of the text."""
    thinking: list[str] = []
    answer: list[str] = []
    rest = text or ""
    while True:
        lower = rest.lower()
        found = [(lower.find(o), o, c) for o, c in _PAIRS if lower.find(o) >= 0]
        if not found:
            if rest.strip():
                answer.append(rest.strip())
            break
        at, open_tag, close_tag = min(found)
        if rest[:at].strip():
            answer.append(rest[:at].strip())
        body_start = at + len(open_tag)
        end = lower.find(close_tag, body_start)
        if end < 0:
            thinking.append(rest[body_start:].strip())
            break
        thinking.append(rest[body_start:end].strip())
        rest = rest[end + len(close_tag) :]
    return ParsedReply("\n".join(t for t in thinking if t), "\n".join(answer))


def merge_thinking(a: str, b: str) -> str:
    a, b = a.strip(), b.strip()
    return f"{a}\n{b}" if a and b else a or b
