"""The built-in tools: read, search, edit, write and run, all inside one workspace."""

from __future__ import annotations

import difflib
import os
import re
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from harness.tools import Permission, Tool, ToolRegistry, ToolResult, truncate
from harness.workspace import PathError, Workspace

MAX_READ = 256 * 1024
MAX_DELETED_LINES = 20
MAX_MATCHES = 200


class ReadTool(Tool):
    name = "read"
    description = "Read a text file (optionally a line range) or list a directory."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "offset": {"type": "integer", "description": "first line, from 1"},
            "limit": {"type": "integer", "description": "number of lines"},
        },
        "required": ["path"],
    }

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws

    def run(self, args: dict[str, Any]) -> ToolResult:
        path = self.ws.resolve(args["path"])
        if path.is_dir():
            entries = sorted(
                p.name + ("/" if p.is_dir() else "") for p in path.iterdir() if p.name != ".git"
            )
            return ToolResult(True, "\n".join(entries))
        if not path.is_file():
            return ToolResult.fail(f"not found: {args['path']}")
        data = path.read_bytes()[: MAX_READ + 1]
        if b"\0" in data[:8192]:
            return ToolResult.fail(f"binary file: {args['path']}")
        text = data[:MAX_READ].decode("utf-8", "replace")
        lines = text.splitlines()
        start = max(int(args.get("offset", 1)), 1) - 1
        count = int(args.get("limit", len(lines)))
        numbered = [
            f"{i + 1:>6}\t{line}" for i, line in enumerate(lines[start : start + count], start)
        ]
        note = (
            f"\n[file over {MAX_READ} bytes; read the rest by line range]"
            if len(data) > MAX_READ
            else ""
        )
        return ToolResult(True, "\n".join(numbered) + note)


class SearchTool(Tool):
    name = "search"
    description = "Search the workspace's text files for a regular expression."
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {"type": "string"},
            "path": {"type": "string", "description": "folder or file to search, default the root"},
        },
        "required": ["pattern"],
    }

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws

    def run(self, args: dict[str, Any]) -> ToolResult:
        try:
            rx = re.compile(args["pattern"])
        except re.error as e:
            return ToolResult.fail(f"invalid pattern: {e}")
        base = self.ws.resolve(args.get("path", "."))
        files = [base] if base.is_file() else sorted(self._walk(base))
        hits: list[str] = []
        for f in files:
            try:
                text = f.read_text("utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{self.ws.relative(f)}:{n}: {line.strip()[:300]}")
                    if len(hits) >= MAX_MATCHES:
                        return ToolResult(True, "\n".join(hits) + "\n[more matches not shown]")
        return ToolResult(True, "\n".join(hits) or "no matches")

    def _walk(self, base: Path) -> list[Path]:
        found: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(base):  # does not follow links
            dirnames[:] = [d for d in dirnames if d != ".git"]
            found.extend(Path(dirpath) / name for name in filenames)
        return [p for p in found if not p.is_symlink()]


def _diff(rel: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            f"a/{rel}",
            f"b/{rel}",
        )
    )


def _write_atomic(path: Path, text: str) -> None:
    """Writes beside the target, then renames over it: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".harness-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if path.exists():
            os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


class EditTool(Tool):
    name = "edit"
    description = (
        "Change an existing file by replacing exact text. Each old_string must match exactly "
        "once; copy it from the file with enough context to be unique."
    )
    permission = Permission.REVIEW
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "edits": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "old_string": {"type": "string"},
                        "new_string": {"type": "string"},
                    },
                    "required": ["old_string", "new_string"],
                },
            },
        },
        "required": ["path", "edits"],
    }

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws

    def apply(self, args: dict[str, Any]) -> tuple[Path, str, str]:
        """The file and its text before and after the edits; ValueError explains a refusal."""
        rel = args["path"]
        path = self.ws.resolve(rel)
        if not path.is_file():
            raise ValueError(f"not found: {rel}")
        raw = path.read_bytes().decode("utf-8")  # keeps \r\n, unlike read_text
        crlf = "\r\n" in raw and raw.count("\r\n") == raw.count("\n")
        before = text = raw.replace("\r\n", "\n")
        for i, edit in enumerate(args["edits"], 1):
            if not isinstance(edit, dict) or not isinstance(edit.get("old_string"), str):
                raise ValueError(f"edit {i} needs old_string and new_string")
            old = edit["old_string"].replace("\r\n", "\n")
            new = str(edit.get("new_string", "")).replace("\r\n", "\n")
            if not old:
                raise ValueError(f"edit {i}: old_string is empty")
            count = text.count(old)
            if count == 0:
                raise ValueError(
                    f"edit {i}: old_string not found in {rel} (after the edits before it); "
                    f"nothing was changed. Read {rel} and copy old_string exactly from it."
                )
            if count > 1:
                raise ValueError(
                    f"edit {i}: old_string matches {count} places in {rel}; include more "
                    "surrounding lines to make it unique. Nothing was changed."
                )
            if not new.strip() and old.count("\n") + 1 > MAX_DELETED_LINES:
                raise ValueError(
                    f"edit {i}: refusing to delete {old.count(chr(10)) + 1} lines in one edit; "
                    "delete in smaller chunks"
                )
            text = text.replace(old, new, 1)
        if before.strip() and not text.strip():
            raise ValueError(f"refusing to empty {rel}")
        return path, before, text.replace("\n", "\r\n") if crlf else text

    def preview(self, args: dict[str, Any]) -> str:
        try:
            path, before, after = self.apply(args)
        except (ValueError, PathError, OSError) as e:
            return f"(the edit would fail: {e})"
        return _diff(self.ws.relative(path), before, after.replace("\r\n", "\n"))

    def run(self, args: dict[str, Any]) -> ToolResult:
        try:
            path, before, after = self.apply(args)
        except ValueError as e:
            return ToolResult.fail(str(e))
        _write_atomic(path, after)
        n = len(args["edits"])
        return ToolResult(
            True, f"edited {args['path']}" + (f" ({n} replacements)" if n > 1 else "")
        )


class WriteTool(Tool):
    name = "write"
    description = "Create a file, or replace a file's whole content. Prefer edit for changes."
    permission = Permission.REVIEW
    parameters = {
        "type": "object",
        "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"],
    }

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws

    def preview(self, args: dict[str, Any]) -> str:
        try:
            path = self.ws.resolve(args.get("path", ""))
            before = path.read_text("utf-8") if path.is_file() else ""
        except (PathError, OSError, UnicodeDecodeError) as e:
            return f"(the write would fail: {e})"
        return _diff(self.ws.relative(path), before, str(args.get("content", "")))

    def run(self, args: dict[str, Any]) -> ToolResult:
        path = self.ws.resolve(args["path"])
        if path.is_dir():
            return ToolResult.fail(f"is a directory: {args['path']}")
        if (
            path.is_file()
            and path.read_text("utf-8", "replace").strip()
            and not args["content"].strip()
        ):
            return ToolResult.fail(f"refusing to replace the non-empty {args['path']} with nothing")
        _write_atomic(path, args["content"])
        return ToolResult(True, f"wrote {args['path']}")


class RunTool(Tool):
    name = "run"
    description = (
        "Run a program in the workspace, given as an argument list (no shell). "
        "Each call needs the user's approval."
    )
    permission = Permission.APPROVAL_REQUIRED
    parameters = {
        "type": "object",
        "properties": {
            "argv": {"type": "array", "items": {"type": "string"}},
            "cwd": {"type": "string", "description": "folder in the workspace, default the root"},
            "timeout": {"type": "integer", "description": "seconds, default 120, at most 600"},
        },
        "required": ["argv"],
    }

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws

    def preview(self, args: dict[str, Any]) -> str:
        argv = args.get("argv", [])
        shown = " ".join(str(a) for a in argv) if isinstance(argv, list) else str(argv)
        return f"$ {shown}  (in {args.get('cwd', '.')})"

    def run(self, args: dict[str, Any]) -> ToolResult:
        argv = args["argv"]
        if not argv or not all(isinstance(a, str) for a in argv):
            return ToolResult.fail("argv must be a non-empty list of strings")
        cwd = self.ws.resolve(args.get("cwd", "."))
        timeout = min(max(int(args.get("timeout", 120)), 1), 600)
        try:
            # A new session makes the child a process-group leader, so a timeout
            # kills everything it started, not just the first process.
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as e:
            return ToolResult.fail(f"cannot start {argv[0]}: {e.strerror}", 127)
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            out, _ = proc.communicate()
            text = truncate(out.decode("utf-8", "replace"))
            return ToolResult(False, f"{text}\n[killed after {timeout} s]", 124)
        text = truncate(out.decode("utf-8", "replace"))
        return ToolResult(proc.returncode == 0, text, proc.returncode)


def default_registry(ws: Workspace) -> ToolRegistry:
    """read, search, edit and write always listed; run deferred until the model loads it."""
    registry = ToolRegistry()
    for tool in (ReadTool(ws), SearchTool(ws), EditTool(ws), WriteTool(ws)):
        registry.add(tool)
    registry.add_deferred(RunTool(ws))
    return registry
