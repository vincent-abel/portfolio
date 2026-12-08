# agent-harness

A coding-agent harness in Python. The model proposes tool calls, the harness checks each one against a permission policy, runs the allowed calls inside a confined workspace, and feeds the results back until the model answers in plain text. The same loop drives a local OpenAI-compatible server (llama-server, vLLM) or Claude through the Anthropic SDK.

> This is a Python reimplementation of the harness of a private project of mine, written in another language. The design, the safety rules and the tests come from that code; the Python version is smaller (about 1,700 lines plus 700 lines of tests) and leaves out the parts listed at the end.

```
Agent.run(prompt)
  loop, at most max_steps times:
    model.chat(messages, tool schemas)  ──►  plain text  ──►  return the answer
        │ tool calls
        ▼
    for each call:
        hooks "before_tool"
        Policy.check ──► denied ─────────────────────┐
        │ allowed (asks the user when the level says) │
        ToolRegistry.execute  (inside the Workspace)  │
        hooks "after_tool"  ◄─────────────────────────┘
        tool message appended, success or error
```

## Files

| File | Role |
| --- | --- |
| [agent.py](src/harness/agent.py) | The loop, the system prompt with each tool's permission, and the step limit |
| [policy.py](src/harness/policy.py) | Permission check: unknown tools denied, a typed word per level, or an external approver |
| [tools.py](src/harness/tools.py) | `Tool`, `ToolResult`, the registry, deferred tools with `tool_search`, argument checks, output cap |
| [primitives.py](src/harness/primitives.py) | `read`, `search`, `edit`, `write`, `run` |
| [workspace.py](src/harness/workspace.py) | Path confinement to the project root |
| [webfetch.py](src/harness/webfetch.py) | `web_fetch` with URL checks, address pinning and an untrusted-content frame |
| [hooks.py](src/harness/hooks.py) | Observers before and after every tool call |
| [models/openai_compat.py](src/harness/models/openai_compat.py) | Streaming client for OpenAI-compatible servers, standard library only |
| [models/anthropic_client.py](src/harness/models/anthropic_client.py) | Claude through the official `anthropic` SDK |
| [models/fixture.py](src/harness/models/fixture.py) | A scripted model for tests and the demo |
| [sse.py](src/harness/sse.py), [think.py](src/harness/think.py), [toolxml.py](src/harness/toolxml.py) | Event-stream decoder, inline reasoning split, inline tool-call recovery |
| [config.py](src/harness/config.py), [cli.py](src/harness/cli.py) | Settings file and the `harness` command |

## How it works

**The model never acts directly.** Every call goes through `Policy.check` first. A tool the registry does not hold is denied without a prompt. Each tool declares a permission level, and each level accepts one word only:

| Level | Tools | The user types |
| --- | --- | --- |
| allowed | `read`, `search`, `tool_search` | nothing |
| review | `edit`, `write` (the prompt shows a unified diff) | `y` or `yes` |
| restricted | `web_fetch` (the prompt shows the URL and the stated purpose) | `yes` |
| approval required | `run` | `approve` |

A stray `y` therefore cannot approve a command. With no one to ask (no terminal, no approver), every call that needs consent is denied. An embedding program, such as a daemon with its own UI, passes an `approver` that replaces the prompt.

**A refusal is not a crash.** A denied call, a tool error or bad arguments go back to the model as a failed tool result (`error (exit 1): denied: user rejected`), and the turn goes on, so the model can change course. Hooks see each call before the policy check (a UI can show the proposal first) and see the result after.

**Paths cannot leave the project.** `Workspace.resolve` refuses NUL bytes, `..` escapes, absolute paths outside the root, any `.git` component (matched case-insensitively), and links that lead outside the root or into `.git`. It checks the nearest existing parent too, so a new file cannot be created through a link.

**Edits are exact and bounded.** `edit` replaces text that must match exactly once, and says how to fix the call when it does not. It refuses to empty a file or to delete more than 20 lines in one edit, keeps Windows line endings, and writes through a temporary file and a rename. `write` refuses to replace a non-empty file with blank content.

**Commands run without a shell.** `run` takes an argument list, starts the child in its own process group, kills the whole group on timeout (exit 124), and caps output at 64 KiB. It is a deferred tool: the model sees only its name until it loads it with `tool_search`, which keeps rarely used schemas out of the context.

**Fetched pages cannot reach the internal network.** `web_fetch` accepts http and https URLs of up to 2,048 bytes, without credentials, and refuses localhost names. Every resolved address must be public. The connection goes to the address that was checked, while TLS still verifies the certificate for the host name. A redirect is reported, not followed. The page comes back wrapped as untrusted data.

**Model replies are treated as untrusted input.** The OpenAI-compatible client:

- verifies TLS, and accepts plain HTTP only for a loopback server;
- never follows a redirect, so the API key cannot reach another origin;
- refuses event lines over 4 MiB, replies over 16 MiB and more than 128 tool calls.

The registry parses tool arguments with nesting capped at 64 levels, checks required keys and types, and turns any tool exception into a failed result. Local models that write reasoning as `<think>` blocks, or tool calls as `<tool_call>` or `<function=…>` text, are parsed back into structured fields. A recovered call counts only if its tool was offered.

**Claude through the SDK.** The Anthropic adapter makes one streamed Messages API request per step, with adaptive thinking:

- Assistant turns go back with their original blocks, thinking signatures included.
- Consecutive tool results are merged into one user message of `tool_result` blocks.
- Tools use eager input streaming, and the registry validates every input before it runs.
- If the SDK cannot parse a tool input at all, the step is asked again, at most twice.
- A tool call cut off by `max_tokens` is an error, never run. A refusal ends the turn with text.

## Use

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Run the scripted demo, with no model and no network. It finds a typo, shows the diff, waits for `y`, and fixes it:

```bash
cp -r fixtures/demo-project /tmp/demo
uv run harness "fix the typo" --workspace /tmp/demo --fixture fixtures/fix-typo.json --verbose
```

Against a real model, copy the example settings and set your server:

```bash
cp harness.json harness.local.json
```

`harness.local.json` is git-ignored. The committed `harness.json` holds example values, and the command says so when it falls back to it. `HARNESS_PROVIDER`, `HARNESS_MODEL_URL` and `HARNESS_MODEL_NAME` override the file. The key of an OpenAI-compatible server comes only from `HARNESS_API_KEY`.

For Claude, set `"provider": "anthropic"`, install the extra with `uv sync --extra anthropic`, and sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`). The default model is `claude-opus-5-5`.

```bash
uv run harness "add a test for greet()" --workspace ~/code/my-project
```

From Python:

```python
from harness import Agent, Policy, Workspace
from harness.models.openai_compat import OpenAICompatClient
from harness.primitives import default_registry

ws = Workspace("/home/user/project")
model = OpenAICompatClient("http://127.0.0.1:8080/v1", "local")
agent = Agent(model, default_registry(ws), Policy(ask=input))
print(agent.run("explain src/main.py"))
```

## Validation

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

69 tests, with no network. They cover:

- the loop: accepted, rejected and approver-decided calls, hook order, deferred loading, the step limit and the demo through the CLI;
- every path escape above;
- the edit guards;
- process-group timeouts;
- the streaming client, against a loopback server that sends fragmented tool calls, inline markup, errors and a redirect;
- the Anthropic adapter's message mapping, retries, pauses, truncation and refusals, against a stand-in for the SDK client;
- the URL and DNS checks.

The adapters are not tested against a live model in CI.

## Left out of this version

The original harness also has:

- sub-agents;
- prompt templates for local models;
- control-token neutralization of untrusted text;
- conversation compaction;
- tool cards for an IDE;
- web search;
- hosted-provider key scoping;
- Windows path rules.
