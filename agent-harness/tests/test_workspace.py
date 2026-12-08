import os
from pathlib import Path

import pytest

from harness.workspace import PathError, Workspace


def test_relative_and_absolute_paths_inside_the_root(ws: Workspace) -> None:
    assert ws.resolve("src/app.py") == ws.root / "src" / "app.py"
    assert ws.resolve(str(ws.root / "src")) == ws.root / "src"
    assert ws.resolve("") == ws.root
    assert ws.resolve("new/file.txt") == ws.root / "new" / "file.txt"


@pytest.mark.parametrize("bad", ["../outside", "src/../../x", "/etc/passwd", "a\0b"])
def test_escapes_are_refused(ws: Workspace, bad: str) -> None:
    with pytest.raises(PathError):
        ws.resolve(bad)


@pytest.mark.parametrize("bad", [".git/config", "src/.GIT/hooks", ".git"])
def test_git_folder_is_off_limits(ws: Workspace, bad: str) -> None:
    with pytest.raises(PathError, match=".git"):
        ws.resolve(bad)


def test_links_leaving_the_root_are_refused(ws: Workspace, tmp_path: Path) -> None:
    outside = tmp_path / "secret"
    outside.mkdir()
    os.symlink(outside, ws.root / "link")
    with pytest.raises(PathError, match="link"):
        ws.resolve("link/key.pem")


def test_a_link_into_git_is_refused(ws: Workspace) -> None:
    (ws.root / ".git").mkdir()
    os.symlink(ws.root / ".git", ws.root / "g")
    with pytest.raises(PathError, match=".git"):
        ws.resolve("g/config")


def test_a_link_inside_the_root_is_fine(ws: Workspace) -> None:
    os.symlink(ws.root / "src", ws.root / "alias")
    assert ws.resolve("alias/app.py") == ws.root / "alias" / "app.py"
