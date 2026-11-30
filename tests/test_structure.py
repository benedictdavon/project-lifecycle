"""Document structure and one-way traceability (policy §7)."""

import os

from conftest import fid, qid


def medium(repo, *features):
    return repo.toml("medium").product(*features)


def test_duplicate_feature_ids_are_errors(repo):
    """F-04: a feature ID defined twice is an error."""
    medium(repo, (1, "planned"), (1, "planned"))
    assert repo.check("build").has("error", "features", "more than once")


def test_feature_status_rules(repo):
    """F-04: an invalid status is an error; a missing one is a warning."""
    medium(repo, (1, "done"))
    assert repo.check("build").has("error", "features", "invalid status")
    medium(repo, (1, None))
    assert repo.check("build").has("warning", "features", "no `Status:`")


def test_feature_without_criteria_warns(repo):
    """F-04: a planned or implemented feature with no criteria is flagged."""
    medium(repo, (1, "planned", ""))
    assert repo.check("build").has("warning", "features", "no acceptance criteria")
    medium(repo, (1, "retired", ""))
    assert not repo.check("build").has("warning", "features", "no acceptance criteria")


def test_implemented_feature_without_test_warns(repo):
    """F-04: implemented features with no test reference are an advisory warning only."""
    medium(repo, (1, "implemented"), (2, "planned"), (3, "retired"))
    result = repo.check("build")
    assert result.code == 0
    assert result.has("warning", "traceability", f"{fid(1)} is implemented")
    assert not result.has("warning", "traceability", fid(2))
    assert not result.has("warning", "traceability", fid(3))
    repo.write("tests/test_one.py", f'def test_it():\n    """{fid(1)}: works."""\n')
    assert not repo.check("build").has("warning", "traceability")


def test_reference_to_undefined_feature_is_a_warning(repo):
    """F-04: text that looks like an undefined feature ID warns but never blocks."""
    medium(repo, (1, "planned"))
    repo.write("tests/test_x.py", f"# covers {fid(7)}\n")
    repo.write("tests/fixture.txt", f"catalog number {fid(99)}\n")
    result = repo.check("build")
    assert result.code == 0
    assert result.has("warning", "traceability", f"mention {fid(7)}")
    assert result.has("warning", "traceability", f"mention {fid(99)}")


def test_test_file_detection(repo):
    """F-04: test files are found by folder or by name, in many languages."""
    medium(repo, (1, "implemented"), (2, "implemented"), (3, "implemented"))
    repo.write("src/widget.spec.ts", f"it('{fid(1)}: renders', () => {{}})\n")
    repo.write("pkg/search_test.go", f"// {fid(2)}\n")
    repo.write("frontend/e2e/flow.feature", f"Scenario: {fid(3)} sign in\n")
    assert not repo.check("build").has("warning", "traceability")


def test_skipped_and_excluded_paths(repo):
    """F-04: dependencies, hidden folders and `exclude` paths are not scanned."""
    medium(repo, (1, "planned"))
    for path in ("node_modules/pkg/tests/t.py", ".cache/tests/t.py", "examples/demo/tests/t.py"):
        repo.write(path, f"# {fid(42)}\n")
    result = repo.check("build")
    assert result.has("warning", "traceability", fid(42))  # examples/ is still scanned
    assert "node_modules" not in str(result.data) and ".cache" not in str(result.data)
    repo.toml("medium", extra='exclude = ["examples"]\n')
    assert not repo.check("build").has("warning", "traceability")


def test_feature_argument_must_exist(repo):
    """F-04: --feature must name a defined feature."""
    medium(repo, (1, "planned"))
    assert repo.check("build", "--feature", fid(5)).has("error", "features", "not defined")


def test_questions(repo):
    """F-04: duplicate questions error, incomplete resolutions warn, open ones are listed."""
    repo.write("docs/questions.md",
               f"# Q\n\n## {qid(1)} · Hosting?\nStatus: open\n\n"
               f"## {qid(2)} · Name?\nStatus: resolved\n\n"
               f"## {qid(3)} · Licence?\nStatus: resolved\nResolved: 2026-11-01\nAnswer: Yes.\n")
    result = repo.check("build")
    assert result.has("info", "questions", f"open: {qid(1)}")
    assert result.has("warning", "questions", f"{qid(2)} is resolved")
    assert not result.has("warning", "questions", qid(3))
    repo.write("docs/questions.md", f"## {qid(1)} · A\nStatus: open\n## {qid(1)} · B\n")
    assert repo.check("build").has("error", "questions", "more than once")


def test_decision_records(repo):
    """F-04: ADR numbering, naming, status and superseded links are checked."""
    adr = "# {n}. Title\n\n{status}\n\n## Context\n\nText.\n"
    repo.write("docs/decisions/0001-first.md", adr.format(n=1, status="Status: accepted"))
    repo.write("docs/decisions/0002-second.md",
               adr.format(n=2, status="## Status\n\nSuperseded by ADR-0009"))
    repo.write("docs/decisions/0003-third.md", adr.format(n=3, status="Status: maybe"))
    repo.write("docs/decisions/0003-dupe.md", adr.format(n=3, status="Status: accepted"))
    repo.write("docs/decisions/notes.md", "loose file\n")
    result = repo.check("build")
    assert result.has("error", "decisions", "used twice")
    assert result.has("warning", "decisions", "superseded by a missing ADR 0009")
    assert result.has("warning", "decisions", "notes.md should be named")
    assert not result.has("warning", "decisions", "ADR 0001")


def test_claude_md_checks(repo):
    """F-04: CLAUDE.md must exist and import AGENTS.md (or be a symlink)."""
    (repo.path / "CLAUDE.md").unlink()
    assert repo.check("build").has("warning", "claude", "missing")
    repo.write("CLAUDE.md", "Some notes\n")
    assert repo.check("build").has("warning", "claude", "does not import")
    (repo.path / "CLAUDE.md").unlink()
    try:
        os.symlink("AGENTS.md", repo.path / "CLAUDE.md")
    except OSError:  # Windows without symlink rights
        return
    assert not repo.check("build").levels("claude")


def test_unreserved_feature_id_explains_how_to_reserve_it(repo):
    """F-04: an undefined --feature stays a repair error, and says how to reserve the ID."""
    medium(repo, (1, "implemented"))
    result = repo.check("build", "--feature", fid(7))
    assert result.has("error", "features", "reserve its ID there first")
    medium(repo, (1, "implemented"), (7, "planned"))
    assert repo.check("build", "--feature", fid(7)).code == 0
