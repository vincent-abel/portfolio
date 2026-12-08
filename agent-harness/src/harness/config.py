"""Settings: `harness.local.json` (git-ignored, real values), else the committed `harness.json`.

Environment variables override the file: HARNESS_PROVIDER, HARNESS_MODEL_URL,
HARNESS_MODEL_NAME. The OpenAI-compatible key comes only from HARNESS_API_KEY; Claude
credentials come from `ant auth login` or ANTHROPIC_API_KEY, read by the SDK.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    provider: str = "openai"  # "openai" (any OpenAI-compatible server) or "anthropic"
    model_url: str = "http://127.0.0.1:8080/v1"
    model_name: str = "local"
    anthropic_model: str = "claude-opus-5-5"
    source: str = "defaults"


def load_settings(folder: Path, explicit: Path | None = None) -> Settings:
    path = explicit
    if path is None:
        local, committed = folder / "harness.local.json", folder / "harness.json"
        if local.is_file():
            path = local
        elif committed.is_file():
            path = committed
            print(
                f"note: using {committed.name} (example values); copy it to harness.local.json "
                "and set your own",
                file=sys.stderr,
            )
    values = json.loads(path.read_text("utf-8")) if path else {}
    env = {
        "provider": os.environ.get("HARNESS_PROVIDER"),
        "model_url": os.environ.get("HARNESS_MODEL_URL"),
        "model_name": os.environ.get("HARNESS_MODEL_NAME"),
    }
    values.update({k: v for k, v in env.items() if v})
    known = {k: str(v) for k, v in values.items() if k in Settings.__dataclass_fields__}
    return Settings(**known, source=str(path) if path else "defaults")
