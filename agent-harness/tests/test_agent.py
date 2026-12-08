import json
from pathlib import Path
from typing import Any

import pytest

from harness.agent import Agent, StepLimitReached
from harness.hooks import HookBus
from harness.messages import ChatResponse, Message, ToolCall
from harness.models import ModelError
from harness.models.fixture import FixtureModel
from harness.policy import Policy, PolicyDecision
from harness.primitives import default_registry
from harness.tools import ToolResult
from harness.workspace import Workspace

FIXTURES = Path(__file__).parent.parent / "fixtures"


def edit_script(text: str = "done") -> FixtureModel:
    return FixtureModel(
        {
            "turns": [
                {
                    "toolCalls": [
                        {
                            "name": "edit",
                            "arguments": {
                                "path": "src/app.py",
                                "edits": [{"old_string": "return 1", "new_string": "return 2"}],
                            },
                        }
                    ]
                },
                {"text": text},
            ]
        }
    )


def test_an_accepted_edit_runs_and_the_loop_ends_on_a_plain_answer(ws: Workspace) -> None:
    asked: list[str] = []
    agent = Agent(edit_script(), default_registry(ws), Policy(ask=lambda q: asked.append(q) or "y"))
    assert agent.run("bump it") == "done"
    assert "return 2" in (ws.root / "src/app.py").read_text()
    assert "-    return 1" in asked[0], "the question shows the diff"
    assert [m.role for m in agent.messages] == ["system", "user", "assistant", "tool", "assistant"]


def test_a_rejected_call_goes_back_to_the_model_and_the_turn_continues(ws: Workspace) -> None:
    agent = Agent(edit_script(), default_registry(ws), Policy(ask=lambda q: "n"))
    assert agent.run("bump it") == "done"
    assert "return 1" in (ws.root / "src/app.py").read_text()
    tool_msg = agent.messages[3]
    assert tool_msg.tool_failed and tool_msg.content == "error (exit 1): denied: user rejected"


def test_without_anyone_to_ask_consent_calls_are_denied(ws: Workspace) -> None:
    agent = Agent(edit_script(), default_registry(ws), Policy())
    agent.run("bump it")
    assert "no one is there to approve" in agent.messages[3].content


def test_commands_need_the_word_approve_not_yes(ws: Workspace) -> None:
    reg = default_registry(ws)
    reg.load("run")
    call = ToolCall("1", "run", json.dumps({"argv": ["true"]}))
    assert not Policy(ask=lambda q: "yes").check(call, reg).allowed
    assert Policy(ask=lambda q: "approve").check(call, reg).allowed


def test_an_approver_replaces_the_prompt(ws: Workspace) -> None:
    seen: list[str] = []

    def approver(call: ToolCall, tool: Any, preview: str) -> PolicyDecision:
        seen.append(tool.name)
        return PolicyDecision(False, "blocked by the daemon")

    agent = Agent(edit_script(), default_registry(ws), Policy(ask=lambda q: "y", approver=approver))
    agent.run("bump it")
    assert seen == ["edit"] and "blocked by the daemon" in agent.messages[3].content


def test_unknown_tools_are_denied_before_any_prompt(ws: Workspace) -> None:
    model = FixtureModel({"turns": [{"toolCalls": [{"name": "rm_rf"}]}, {"text": "ok"}]})
    agent = Agent(model, default_registry(ws), Policy(ask=lambda q: pytest.fail("asked")))
    agent.run("x")
    assert agent.messages[3].content == "error (exit 1): denied: unknown tool: rm_rf"


def test_hooks_see_the_call_before_the_policy_and_the_result_after(ws: Workspace) -> None:
    events: list[str] = []
    hooks = HookBus()
    hooks.add(
        lambda phase, call, result: events.append(
            f"{phase}:{call.name}:{result and result.success}"
        )
    )
    agent = Agent(
        edit_script(),
        default_registry(ws),
        Policy(ask=lambda q: events.append("ask") or "y"),
        hooks,
    )
    agent.run("x")
    assert events == ["before_tool:edit:None", "ask", "after_tool:edit:True"]


def test_tool_search_makes_a_deferred_tool_callable_in_the_same_turn(ws: Workspace) -> None:
    model = FixtureModel(
        {
            "turns": [
                {"toolCalls": [{"name": "tool_search", "arguments": {"name": "run"}}]},
                {"toolCalls": [{"name": "run", "arguments": {"argv": ["echo", "hi"]}}]},
                {"text": "ran"},
            ]
        }
    )
    agent = Agent(model, default_registry(ws), Policy(ask=lambda q: "approve"))
    assert "run [deferred" in agent.messages[0].content
    agent.run("x")
    assert agent.messages[-2].content.strip() == "hi"
    assert "run [user must approve]" in agent.messages[0].content


def test_step_limit_stops_a_model_that_never_answers(ws: Workspace) -> None:
    class Looping:
        def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> ChatResponse:
            return ChatResponse(tool_calls=[ToolCall("x", "read", '{"path": "."}')])

    with pytest.raises(StepLimitReached):
        Agent(Looping(), default_registry(ws), Policy(), max_steps=3).run("x")


def test_raw_output_is_split_into_thinking_and_inline_tool_calls(ws: Workspace) -> None:
    call = {"name": "read", "arguments": {"path": "src/app.py"}}
    raw = f"<think>look first</think><tool_call>{json.dumps(call)}</tool_call>"
    model = FixtureModel({"turns": [{"raw": raw}, {"raw": "<think>ok</think>It returns 1."}]})
    thoughts: list[str] = []
    agent = Agent(model, default_registry(ws), Policy())
    agent.on_thinking = thoughts.append
    assert agent.run("what does main return?") == "It returns 1."
    assert thoughts == ["look first", "ok"]
    assert "return 1" in agent.messages[3].content


def test_model_failures_surface_as_model_errors(ws: Workspace) -> None:
    agent = Agent(
        FixtureModel({"turns": [{"fail": "server down"}]}), default_registry(ws), Policy()
    )
    with pytest.raises(ModelError, match="server down"):
        agent.run("x")


def test_the_demo_fixture_fixes_the_typo(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "greet.py").write_text((FIXTURES / "demo-project" / "greet.py").read_text())
    agent = Agent(
        FixtureModel.from_file(FIXTURES / "fix-typo.json"),
        default_registry(Workspace(root)),
        Policy(ask=lambda q: "y"),
    )
    assert agent.run("fix the typo").startswith("Fixed the typo")
    assert '"Hello, "' in (root / "greet.py").read_text()


def test_tool_result_helper() -> None:
    assert ToolResult.fail("x") == ToolResult(False, "x", 1)
