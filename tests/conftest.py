"""Shared fixtures.

This repository dogfoods its own gate, so the checker scans these test files for feature IDs.
Fixture IDs are therefore built with fid()/qid() at runtime instead of being written literally;
only this project's own features (docs/product.md) appear as literals, in test docstrings.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill" / "project-lifecycle"
TEMPLATES = SKILL / "templates"
GATE = (TEMPLATES / "agents-gate.md").read_text(encoding="utf-8")
TODAY = "2026-11-30"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


checker = _load("lifecycle_check", SKILL / "scripts" / "lifecycle_check.py")
adopt = _load("adopt", SKILL / "scripts" / "adopt.py")
installer = _load("install", ROOT / "install.py")


def fid(number: int) -> str:
    return "F-" + format(number, "02d")


def qid(number: int) -> str:
    return "Q-" + format(number, "02d")


SUBSTANTIVE = "Line one with real content.\nLine two with real content.\nLine three.\n"


@dataclass
class Result:
    code: int
    data: dict
    text: str

    def levels(self, key: str) -> list[str]:
        return [f["level"] for f in self.data.get("findings", []) if f["key"] == key]

    def has(self, level: str, key: str, contains: str = "") -> bool:
        return any(f["level"] == level and f["key"] == key and contains in f["message"]
                   for f in self.data.get("findings", []))

    @property
    def errors(self) -> list[dict]:
        return [f for f in self.data.get("findings", []) if f["level"] == "error"]


class Repo:
    def __init__(self, path: Path):
        self.path = path

    def write(self, relative: str, text: str) -> "Repo":
        target = self.path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(textwrap.dedent(text), encoding="utf-8")
        return self

    def toml(self, size: str = "small", extra: str = "", version: str | None = None) -> "Repo":
        version = version or checker.VERSION
        body = f'checker_version = "{version}"\nsize = "{size}"\nreason = "test fixture"\n'
        return self.write("lifecycle.toml", body + textwrap.dedent(extra))

    def agents(self, goal: str = "Help people", done: str = "It works", gate: bool = True):
        text = f"# Fixture project\n\nGoal: {goal}\nDone when: {done}\n\n"
        return self.write("AGENTS.md", text + (GATE if gate else ""))

    def doc(self, *relatives: str) -> "Repo":
        for relative in relatives:
            self.write(relative, "# Doc\n\n" + SUBSTANTIVE)
        return self

    def product(self, *features: tuple) -> "Repo":
        """features: (number, status) or (number, status, criteria_text)."""
        parts = ["# Product\n", SUBSTANTIVE]
        for feature in features:
            number, status = feature[0], feature[1]
            criteria = feature[2] if len(feature) > 2 else "- A testable criterion.\n"
            status_line = f"Status: {status}\n" if status else ""
            parts.append(f"\n## {fid(number)} · Feature {number}\n{status_line}\n{criteria}")
        return self.write("docs/product.md", "".join(parts))

    def ci(self) -> "Repo":
        return self.write(".github/workflows/ci.yml", "name: ci\non: [push]\n")

    def claude(self) -> "Repo":
        return self.write("CLAUDE.md", "@AGENTS.md\n")

    def large_base(self) -> "Repo":
        return (self.toml("large").agents().claude().product((1, "planned"))
                .doc("docs/architecture.md", "docs/security.md"))

    def check(self, action: str = "build", *extra: str) -> Result:
        argv = ["--repo", str(self.path), "--action", action, "--json", "--today", TODAY]
        argv += list(extra)
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = checker.main(argv)
        text = buffer.getvalue()
        try:
            data = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            data = {}
        return Result(code, data, text)

    def check_text(self, action: str = "build", *extra: str) -> Result:
        argv = ["--repo", str(self.path), "--action", action, "--today", TODAY, *extra]
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = checker.main(argv)
        return Result(code, {}, buffer.getvalue())


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    """A minimal valid small project."""
    return Repo(tmp_path).toml("small").agents().claude()


@pytest.fixture
def empty(tmp_path: Path) -> Repo:
    return Repo(tmp_path)
