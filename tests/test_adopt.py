"""adopt.py: setting up new and existing repositories."""

import contextlib
import io

from conftest import GATE, SKILL, Repo, adopt, checker


def run(repo, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(io.StringIO()):
        code = adopt.main(["--repo", str(repo.path), *args])
    return code, buffer.getvalue()


NEW = ("--size", "small", "--goal", "Show my work", "--done-when", "Pages load")


def test_new_repo_passes_the_gate(empty):
    """F-05: adopting an empty folder produces a project that passes `build`."""
    code, _ = run(empty, *NEW)
    assert code == 0
    for name in ("lifecycle.toml", "AGENTS.md", "CLAUDE.md", "scripts/lifecycle_check.py"):
        assert (empty.path / name).is_file(), name
    assert (empty.path / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"
    copied = (empty.path / "scripts/lifecycle_check.py").read_bytes()
    assert copied == (SKILL / "scripts/lifecycle_check.py").read_bytes()
    assert empty.check("build").code == 0


def test_size_and_reason_are_required(empty):
    """F-05: a new lifecycle.toml needs a size, and a reason above small."""
    assert run(empty)[0] == 2
    assert run(empty, "--size", "medium")[0] == 2
    assert not (empty.path / "lifecycle.toml").exists()


def test_existing_content_is_preserved(empty):
    """F-05: existing AGENTS.md content stays; existing CLAUDE.md is never edited."""
    empty.write("AGENTS.md", "# Legacy app\n\nRun `make test`.\n")
    empty.write("CLAUDE.md", "My own notes\n")
    code, output = run(empty, "--size", "medium", "--reason", "Team uses it",
                       "--goal", "Track samples", "--done-when", "Samples are searchable")
    assert code == 0
    agents = (empty.path / "AGENTS.md").read_text(encoding="utf-8")
    assert agents.startswith("# Legacy app\n\nRun `make test`.")
    assert "Goal: Track samples" in agents and GATE.strip() in agents
    assert (empty.path / "CLAUDE.md").read_text(encoding="utf-8") == "My own notes\n"
    assert "does not import AGENTS.md" in output


def test_adopt_is_idempotent(empty):
    """F-05: running adopt twice changes nothing the second time."""
    run(empty, *NEW)
    before = {p: p.read_bytes() for p in empty.path.rglob("*") if p.is_file()}
    code, output = run(empty)
    assert code == 0 and "wrote" not in output and "copied" not in output
    after = {p: p.read_bytes() for p in empty.path.rglob("*") if p.is_file()}
    assert before == after


def test_update_refreshes_managed_parts_only(empty):
    """F-05: --update replaces the gate block, the checker copy and checker_version."""
    run(empty, *NEW)
    agents = empty.path / "AGENTS.md"
    old = agents.read_text(encoding="utf-8").replace("Bug fixes, refactors", "OLD WORDING")
    agents.write_text(old + "\n## Team notes\n\nKeep this.\n", encoding="utf-8")
    (empty.path / "scripts/lifecycle_check.py").write_text("# stale copy\n", encoding="utf-8")
    toml = empty.path / "lifecycle.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace(f'"{checker.VERSION}"', '"0.0.9"'), encoding="utf-8")
    code, _ = run(empty, "--update")
    assert code == 0
    text = agents.read_text(encoding="utf-8")
    assert "OLD WORDING" not in text and text.count("## Lifecycle gate") == 1
    assert "## Team notes\n\nKeep this." in text
    assert f'checker_version = "{checker.VERSION}"' in toml.read_text(encoding="utf-8")
    assert "stale copy" not in (empty.path / "scripts/lifecycle_check.py").read_text(encoding="utf-8")


def test_dry_run_writes_nothing(empty):
    """F-05: --dry-run reports the plan without touching files."""
    code, output = run(empty, *NEW, "--dry-run")
    assert code == 0 and "would write" in output
    assert not any(empty.path.iterdir())


def test_changed_checker_is_not_overwritten_without_update(empty):
    """F-05: a locally modified checker copy is reported, not replaced."""
    run(empty, *NEW)
    (empty.path / "scripts/lifecycle_check.py").write_text("# local edit\n", encoding="utf-8")
    _, output = run(empty)
    assert "run with --update" in output
    assert (empty.path / "scripts/lifecycle_check.py").read_text(encoding="utf-8") == "# local edit\n"


USER_TAIL = ("\n### Important team instructions\n\nNever modify the production configuration.\n"
             "\n# Deployment\n\nAdditional deployment instructions.\n")


def test_update_never_deletes_user_sections(empty):
    """F-05: content after the managed block survives --update, whatever its heading level."""
    run(empty, *NEW)
    agents = empty.path / "AGENTS.md"
    agents.write_text(agents.read_text(encoding="utf-8") + USER_TAIL, encoding="utf-8")
    code, _ = run(empty, "--update")
    text = agents.read_text(encoding="utf-8")
    assert code == 0
    assert "Never modify the production configuration." in text
    assert "Additional deployment instructions." in text


def test_unmarked_custom_gate_is_left_alone(empty):
    """F-05: a gate section without markers may hold the user's words, so adopt refuses."""
    original = "# P\n\nGoal: g\nDone when: d\n\n## Lifecycle gate\n\nOur own rules.\n" + USER_TAIL
    empty.write("AGENTS.md", original)
    empty.toml("small")
    code, output = run(empty, "--update")
    assert code == 1 and "CONFLICT" in output
    assert (empty.path / "AGENTS.md").read_text(encoding="utf-8") == original


def test_missing_end_marker_is_a_conflict(empty):
    """F-05: a start marker without an end marker is never guessed at."""
    run(empty, *NEW)
    agents = empty.path / "AGENTS.md"
    broken = agents.read_text(encoding="utf-8").replace(adopt.END_MARKER, "") + USER_TAIL
    agents.write_text(broken, encoding="utf-8")
    assert run(empty, "--update")[0] == 1
    assert agents.read_text(encoding="utf-8") == broken


def test_legacy_block_is_migrated_verbatim(empty):
    """F-05: the unmarked private draft v0.1.0 block is replaced only because its exact text is known."""
    legacy = adopt.LEGACY_BLOCKS[0]
    empty.write("AGENTS.md", f"# P\n\nGoal: g\nDone when: d\n\n{legacy}\n{USER_TAIL}")
    empty.toml("small")
    code, _ = run(empty, "--update")
    text = (empty.path / "AGENTS.md").read_text(encoding="utf-8")
    assert code == 0
    assert GATE.strip() in text and legacy not in text
    assert "Additional deployment instructions." in text


def test_goal_and_done_when_are_added_independently(empty):
    """F-05: --done-when is added even when a Goal line already exists, and vice versa."""
    empty.write("AGENTS.md", "# P\n\nGoal: Keep existing goal\n")
    run(empty, "--size", "small", "--done-when", "It works")
    text = (empty.path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Goal: Keep existing goal\nDone when: It works" in text
    assert text.count("Goal:") == 1
    other = Repo(empty.path / "other")
    other.write("AGENTS.md", "# Q\n\nDone when: Existing\n")
    run(other, "--size", "small", "--goal", "New goal")
    assert "Goal: New goal\nDone when: Existing" in (other.path / "AGENTS.md").read_text(encoding="utf-8")


def snapshot(path):
    return {p.relative_to(path).as_posix(): p.read_bytes()
            for p in sorted(path.rglob("*")) if p.is_file()}


def test_conflict_leaves_every_file_unchanged(empty):
    """F-05: a conflicting run writes nothing at all, not just nothing to AGENTS.md."""
    empty.write("AGENTS.md", "# P\n\n## Lifecycle gate\n\nOur own rules.\n")
    empty.write("lifecycle.toml", 'checker_version = "0.0.9"\nsize = "small"\n')
    empty.write("scripts/lifecycle_check.py", "# old copy\n")
    before = snapshot(empty.path)
    code, output = run(empty, "--update", "--goal", "My goal", "--done-when", "works")
    assert code == 1 and "Nothing was changed" in output
    assert "would write" in output and "wrote " not in output
    assert snapshot(empty.path) == before


def test_facts_are_inserted_outside_the_managed_block(empty):
    """F-05: on a marked repository missing both facts, --update keeps the supplied values."""
    run(empty, *NEW)
    agents = empty.path / "AGENTS.md"
    stripped = "\n".join(line for line in agents.read_text(encoding="utf-8").splitlines()
                         if not line.startswith(("Goal:", "Done when:")))
    agents.write_text(stripped + "\n", encoding="utf-8")
    code, _ = run(empty, "--update", "--goal", "New goal", "--done-when", "New done")
    text = agents.read_text(encoding="utf-8")
    assert code == 0
    assert "Goal: New goal\nDone when: New done" in text
    assert text.index("New goal") < text.index(adopt.START_RE.search(text).group(0))
    assert empty.check("build").code == 0
