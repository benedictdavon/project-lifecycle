"""Exit codes, JSON and text output (policy §8)."""

import subprocess
import sys

from conftest import SKILL, checker, fid

SCRIPT = SKILL / "scripts" / "lifecycle_check.py"


def test_json_shape(repo):
    """F-07: JSON output carries the result, summary and every finding."""
    data = repo.check("build").data
    assert {"checker_version", "project", "size", "action", "feature", "result",
            "summary", "findings"} <= set(data)
    assert data["project"] == "Fixture project"
    assert all({"level", "key", "message", "waivable"} == set(f) for f in data["findings"])


def test_exit_code_matches_result(repo):
    """F-07: exit 0 on pass, 1 when blocked."""
    assert repo.check("build").code == 0
    repo.toml("medium")
    result = repo.check("build")
    assert (result.code, result.data["result"]) == (1, "blocked")
    assert result.data["summary"]["errors"] == len(result.errors)


def test_text_output(repo):
    """F-07: the text report groups findings and ends with a verdict."""
    repo.toml("medium")
    text = repo.check_text("build").text
    assert "Lifecycle check · Fixture project" in text
    assert "[FAIL]" in text and "Result: BLOCKED" in text and "Next: stop and ask" in text


def test_cli_usage_errors(repo):
    """F-07: bad arguments exit 2 when run as a real command."""
    def run(*args):
        return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo.path), *args],
                              capture_output=True, text=True)
    assert run("--action", "build").returncode == 0
    assert run("--action", "deploy").returncode == 2
    assert run("--action", "build", "--feature", "seven").returncode == 2
    version = run("--version")
    assert version.returncode == 0 and checker.VERSION in version.stdout


def test_waivable_and_repair_errors_are_separated(repo):
    """F-07: the report never offers a waiver for an error a waiver cannot cover."""
    twice = f"\n## {fid(90)} · A\nStatus: planned\n- c\n" * 2
    repo.toml("medium").write("docs/product.md", "# P\n\nLine one.\nLine two.\nThree.\n" + twice)
    (repo.path / "AGENTS.md").write_text("# Fixture project\n\nGoal: x\nDone when: y\n", encoding="utf-8")
    text = repo.check_text("release").text
    assert "Draft now, or record a waiver:  ci, acceptance" in text
    repair = next(line for line in text.splitlines() if "Must be repaired" in line)
    assert set(repair.split(":  ")[1].split(", ")) == {"gate", "features"}
