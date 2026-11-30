"""Consistency between the skill, the policy, the templates and the examples."""

import re

from conftest import GATE, ROOT, SKILL, checker

FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    block = FRONTMATTER.match(text).group(1)
    fields = dict(line.split(": ", 1) for line in block.splitlines())
    return text, fields


def test_frontmatter_is_portable():
    """F-08: name and description follow the Agent Skills limits."""
    text, fields = frontmatter()
    assert set(fields) == {"name", "description"}
    assert re.fullmatch(r"[a-z0-9-]{1,64}", fields["name"])
    assert fields["name"] == SKILL.name
    assert len(fields["description"]) <= 1024
    assert "<" not in fields["description"] and ">" not in fields["description"]
    assert not re.search(r"claude|anthropic", fields["name"])
    assert "lifecycle.toml" not in fields["description"]  # no "load on every task" trigger
    assert len(text.splitlines()) < 500


def test_policy_lists_every_requirement_key():
    """F-08: every key the checker knows is defined in the policy contract."""
    policy = (SKILL / "references" / "policy.md").read_text(encoding="utf-8")
    for key in list(checker.STRUCTURAL) + list(checker.JUDGMENT):
        assert f"| `{key}` |" in policy, key


def test_skill_references_exist():
    """F-08: files mentioned in SKILL.md exist."""
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for relative in set(re.findall(r"`((?:templates|references|scripts)/[\w./-]+)`", text)):
        assert (SKILL / relative).exists(), relative
    for name in ("adr-nygard.md", "adr-madr.md", "product.md", "questions.md",
                 "architecture.md", "security.md", "operations.md", "changelog.md"):
        assert (SKILL / "templates" / name).is_file(), name


def test_gate_blocks_match_the_template():
    """F-08: every AGENTS.md in this repo carries the current gate block verbatim."""
    paths = [ROOT / "AGENTS.md", *sorted((ROOT / "examples").glob("*/AGENTS.md")),
             *sorted((ROOT / "evals" / "scaffolds").glob("*/AGENTS.md"))]
    assert len(paths) >= 3
    for path in paths:
        assert GATE.strip() in path.read_text(encoding="utf-8"), path


def test_repo_checker_copy_is_current():
    """F-08: this repo's own scripts/lifecycle_check.py matches the skill's copy."""
    copy = (ROOT / "scripts" / "lifecycle_check.py").read_bytes()
    assert copy == (SKILL / "scripts" / "lifecycle_check.py").read_bytes()


def test_versions_agree():
    """F-08: checker, gate block and adopted examples agree on the version."""
    version = checker.VERSION
    assert f"project-lifecycle:start {version}" in GATE
    for path in [ROOT / "lifecycle.toml", *sorted((ROOT / "examples").glob("*/lifecycle.toml"))]:
        assert f'checker_version = "{version}"' in path.read_text(encoding="utf-8"), path
    assert f"## {version}" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_eval_cases_are_complete():
    """F-08: every eval case has a prompt, a case file and at least one grader."""
    cases = [p for p in (SKILL / "evals").iterdir() if p.is_dir()]
    assert len(cases) >= 8
    for case in cases:
        assert re.fullmatch(r"[a-z][a-z0-9-]*", case.name), case.name
        assert (case / "prompt.md").read_text(encoding="utf-8").startswith("---\n"), case
        assert f"name: {case.name}" in (case / "case.yaml").read_text(encoding="utf-8"), case
        graders = list((case / "graders").glob("*.md"))
        assert graders, case
        for grader in graders:
            assert grader.read_text(encoding="utf-8").startswith("---\ntype: llm\n"), grader
