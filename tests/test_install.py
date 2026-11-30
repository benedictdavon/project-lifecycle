"""install.py: copying the canonical skill into agent folders."""

import contextlib
import io

from conftest import installer


def run(*args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = installer.main(list(args))
    return code, buffer.getvalue()


def test_install_to_destination(tmp_path):
    """F-06: the skill is copied without its eval cases."""
    target = tmp_path / "skills" / "project-lifecycle"
    code, _ = run("--dest", str(target))
    assert code == 0
    assert (target / "SKILL.md").is_file()
    assert (target / "scripts" / "lifecycle_check.py").is_file()
    assert (target / "references" / "policy.md").is_file()
    assert not (target / "evals").exists()


def test_user_scope_installs_for_both_agents(tmp_path, monkeypatch):
    """F-06: user scope installs to ~/.claude/skills and ~/.agents/skills."""
    monkeypatch.setattr(installer.Path, "home", staticmethod(lambda: tmp_path))
    code, _ = run("--scope", "user")
    assert code == 0
    assert (tmp_path / ".claude/skills/project-lifecycle/SKILL.md").is_file()
    assert (tmp_path / ".agents/skills/project-lifecycle/SKILL.md").is_file()


def test_repo_scope_single_agent(tmp_path):
    """F-06: repo scope installs inside the given repository."""
    code, _ = run("--agent", "codex", "--scope", "repo", "--repo", str(tmp_path))
    assert code == 0
    assert (tmp_path / ".agents/skills/project-lifecycle/SKILL.md").is_file()
    assert not (tmp_path / ".claude").exists()


def test_existing_install_needs_force(tmp_path):
    """F-06: an existing install is kept unless --force is given."""
    target = tmp_path / "skill"
    run("--dest", str(target))
    (target / "marker.txt").write_text("old", encoding="utf-8")
    _, output = run("--dest", str(target))
    assert "skipped" in output and (target / "marker.txt").exists()
    run("--dest", str(target), "--force")
    assert not (target / "marker.txt").exists()
