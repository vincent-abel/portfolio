"""`harness`: runs one prompt against a workspace, asking in the terminal before risky calls."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from harness.agent import Agent, StepLimitReached
from harness.hooks import HookBus, log_hook
from harness.models import ModelAdapter, ModelError
from harness.models.fixture import FixtureModel
from harness.policy import Policy
from harness.primitives import default_registry
from harness.webfetch import WebFetchTool
from harness.workspace import Workspace


def _ask(question: str) -> str | None:
    print(f"\n{question}", file=sys.stderr)
    try:
        return input("> ")
    except EOFError:
        return None


def _stream(kind: str, chunk: str) -> None:
    if kind == "content":
        sys.stderr.write(chunk)
        sys.stderr.flush()


def build_model(args: argparse.Namespace) -> ModelAdapter:
    if args.fixture:
        return FixtureModel.from_file(args.fixture)
    from harness.config import load_settings

    settings = load_settings(Path.cwd(), args.config)
    if settings.provider == "anthropic":
        from harness.models.anthropic_client import AnthropicClient

        return AnthropicClient(settings.anthropic_model, on_stream=_stream)
    from harness.models.openai_compat import OpenAICompatClient

    return OpenAICompatClient(
        settings.model_url,
        settings.model_name,
        api_key=os.environ.get("HARNESS_API_KEY"),
        on_stream=_stream,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harness", description=__doc__)
    parser.add_argument("prompt")
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="project root")
    parser.add_argument("--fixture", type=Path, help="scripted model, no network")
    parser.add_argument("--config", type=Path, help="settings file (default harness.local.json)")
    parser.add_argument("--verbose", action="store_true", help="log every tool call")
    args = parser.parse_args(argv)

    workspace = Workspace(args.workspace)
    registry = default_registry(workspace)
    registry.add_deferred(WebFetchTool())
    hooks = HookBus()
    if args.verbose:
        hooks.add(log_hook)
    agent = Agent(build_model(args), registry, Policy(ask=_ask), hooks)
    try:
        answer = agent.run(args.prompt)
    except (ModelError, StepLimitReached) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(answer)
    return 0
