import json
import sys

from harness.primitives import EditTool, RunTool, default_registry
from harness.tools import Permission, ToolRegistry, truncate
from harness.workspace import Workspace


def call(registry: ToolRegistry, tool: str, **args: object) -> tuple[bool, str]:
    r = registry.execute(tool, json.dumps(args))
    return r.success, r.output


def test_read_numbers_lines_and_lists_folders(ws: Workspace) -> None:
    reg = default_registry(ws)
    ok, out = call(reg, "read", path="src/app.py", offset=2, limit=1)
    assert ok and out == "     2\t    return 1"
    ok, out = call(reg, "read", path=".")
    assert ok and out == "src/"


def test_search_finds_matches_with_locations(ws: Workspace) -> None:
    ok, out = call(default_registry(ws), "search", pattern=r"return \d")
    assert ok and out == "src/app.py:2: return 1"


def test_edit_replaces_one_exact_match(ws: Workspace) -> None:
    reg = default_registry(ws)
    ok, out = call(reg, "edit", path="src/app.py", edits=[{"old_string": "1", "new_string": "2"}])
    assert ok, out
    assert (ws.root / "src/app.py").read_text() == "def main():\n    return 2\n"


def test_edit_refuses_missing_and_ambiguous_matches_and_changes_nothing(ws: Workspace) -> None:
    reg = default_registry(ws)
    (ws.root / "dup.txt").write_text("x\nx\n")
    ok, out = call(reg, "edit", path="dup.txt", edits=[{"old_string": "x", "new_string": "y"}])
    assert not ok and "matches 2 places" in out
    ok, out = call(reg, "edit", path="dup.txt", edits=[{"old_string": "z", "new_string": "y"}])
    assert not ok and "not found" in out
    assert (ws.root / "dup.txt").read_text() == "x\nx\n"


def test_edit_refuses_to_empty_a_file_or_delete_a_large_block(ws: Workspace) -> None:
    reg = default_registry(ws)
    text = (ws.root / "src/app.py").read_text()
    ok, out = call(reg, "edit", path="src/app.py", edits=[{"old_string": text, "new_string": ""}])
    assert not ok and "refusing to empty" in out
    big = "".join(f"line {i}\n" for i in range(30))
    (ws.root / "big.txt").write_text("keep\n" + big)
    ok, out = call(reg, "edit", path="big.txt", edits=[{"old_string": big, "new_string": ""}])
    assert not ok and "smaller chunks" in out


def test_edit_keeps_windows_line_endings(ws: Workspace) -> None:
    (ws.root / "crlf.txt").write_bytes(b"a\r\nb\r\n")
    ok, _ = call(
        default_registry(ws),
        "edit",
        path="crlf.txt",
        edits=[{"old_string": "a\nb", "new_string": "a\nc"}],
    )
    assert ok and (ws.root / "crlf.txt").read_bytes() == b"a\r\nc\r\n"


def test_edit_preview_is_a_unified_diff(ws: Workspace) -> None:
    diff = EditTool(ws).preview(
        {"path": "src/app.py", "edits": [{"old_string": "1", "new_string": "2"}]}
    )
    assert "-    return 1" in diff and "+    return 2" in diff


def test_write_refuses_to_blank_a_file(ws: Workspace) -> None:
    ok, out = call(default_registry(ws), "write", path="src/app.py", content="  \n")
    assert not ok and "with nothing" in out


def test_bad_arguments_are_failed_results_not_exceptions(ws: Workspace) -> None:
    reg = default_registry(ws)
    assert not reg.execute("read", "{not json").success
    assert reg.execute("read", "[1]").output == "arguments must be a JSON object"
    assert reg.execute("read", "{}").output == "missing required argument: path"
    assert reg.execute("read", '{"path": 3}').output == "argument path must be of type string"
    deep = "[" * 70 + "]" * 70
    assert "deeper" in reg.execute("read", '{"path": "a", "x": ' + deep + "}").output
    assert not reg.execute("read", '{"path": "../x"}').success


def test_run_is_deferred_until_tool_search_loads_it(ws: Workspace) -> None:
    reg = default_registry(ws)
    assert "run" not in [d["name"] for d in reg.definitions()]
    assert reg.execute("run", '{"argv": ["true"]}').output == "unknown tool: run"
    assert call(reg, "tool_search", name="run")[0]
    assert "run" in [d["name"] for d in reg.definitions()]
    assert reg.get("run").permission is Permission.APPROVAL_REQUIRED


def test_run_captures_output_exit_code_and_timeout(ws: Workspace) -> None:
    tool = RunTool(ws)
    r = tool.run({"argv": [sys.executable, "-c", "print('hi'); raise SystemExit(3)"]})
    assert (r.success, r.output.strip(), r.exit_code) == (False, "hi", 3)
    r = tool.run({"argv": [sys.executable, "-c", "import time; time.sleep(30)"], "timeout": 1})
    assert r.exit_code == 124 and "killed after 1 s" in r.output
    assert tool.run({"argv": ["no-such-program-xyz"]}).exit_code == 127


def test_truncate_caps_output_on_a_character_boundary() -> None:
    out = truncate("é" * 100, limit=11)
    assert out.startswith("ééééé\n[output truncated")
