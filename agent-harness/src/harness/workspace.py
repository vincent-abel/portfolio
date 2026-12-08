"""Confines every path a model names to one project root."""

from __future__ import annotations

import os
from pathlib import Path


class PathError(ValueError):
    """A path the model gave points outside the workspace or into a forbidden place."""


class Workspace:
    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise PathError(f"workspace root is not a directory: {self.root}")

    def resolve(self, path: str) -> Path:
        """The absolute path for `path`, or PathError when it leaves the root.

        Refused: NUL bytes, `..` escapes, absolute paths outside the root, any `.git`
        component, and symbolic links (on the path or on its nearest existing parent)
        that lead outside the root or into `.git`.
        """
        path = path or "."
        if "\0" in path:
            raise PathError("path contains a NUL byte")
        given = Path(path)
        lexical = Path(os.path.normpath(given if given.is_absolute() else self.root / given))
        if not lexical.is_relative_to(self.root):
            raise PathError(f"path escapes the project root: {path}{self._note()}")
        self._check_no_git(lexical, path)

        probe = lexical
        while not os.path.lexists(probe) and probe != probe.parent:
            probe = probe.parent
        try:
            real = probe.resolve(strict=True)
        except (FileNotFoundError, RuntimeError) as e:
            raise PathError(f"path resolves through a dangling or looping link: {path}") from e
        if not real.is_relative_to(self.root):
            raise PathError(f"path escapes the project root through a link: {path}{self._note()}")
        self._check_no_git(real, path)
        return lexical

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix() if path != self.root else "."

    def _check_no_git(self, absolute: Path, given: str) -> None:
        parts = absolute.relative_to(self.root).parts
        if any(p.lower() == ".git" for p in parts):
            raise PathError(f"the .git folder is off limits: {given}")

    def _note(self) -> str:
        # Tells the model the root it really has, so it can correct the path.
        return f" (the project root is {self.root}; use a path relative to it)"
