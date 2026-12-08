import shutil
from pathlib import Path

import pytest

from harness.cli import main

FIXTURES = Path(__file__).parent.parent / "fixtures"


def test_cli_runs_the_demo_with_a_scripted_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "demo"
    shutil.copytree(FIXTURES / "demo-project", project)
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    code = main(
        ["fix the typo", "--workspace", str(project), "--fixture", str(FIXTURES / "fix-typo.json")]
    )
    out = capsys.readouterr()
    assert code == 0 and out.out.startswith("Fixed the typo")
    assert '+    return "Hello, " + name' in out.err, "the diff was shown before asking"
    assert '"Hello, "' in (project / "greet.py").read_text()
