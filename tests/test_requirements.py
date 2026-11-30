"""Requirement checks by size and action (policy §1–§3)."""

from conftest import TEMPLATES, Repo


def test_small_build_passes_with_goal_and_gate(repo):
    """F-01: a small project only needs the gate and a goal."""
    result = repo.check("build")
    assert result.code == 0
    assert result.data["result"] == "pass"
    assert result.has("ok", "gate") and result.has("ok", "goal")


def test_missing_gate_blocks(repo):
    """F-01: AGENTS.md without the gate section is an error."""
    repo.agents(gate=False)
    result = repo.check("build")
    assert result.code == 1
    assert result.has("error", "gate")


def test_missing_agents_md_blocks(repo):
    """F-01: no AGENTS.md at all is an error."""
    (repo.path / "AGENTS.md").unlink()
    assert repo.check("build").has("error", "gate", "missing")


def test_tbd_goal_blocks(repo):
    """F-01: a placeholder goal does not count."""
    repo.agents(goal="TBD")
    result = repo.check("build")
    assert result.code == 1
    assert result.has("error", "goal", "Goal")


def test_medium_build_requires_product(repo):
    """F-01: medium projects need docs/product.md before building."""
    repo.toml("medium")
    result = repo.check("build")
    assert result.has("error", "product", "missing")
    repo.product((1, "planned"))
    assert repo.check("build").code == 0


def test_unfilled_template_is_not_substantive(repo):
    """F-01: copying the template without filling it in does not satisfy `product`."""
    repo.toml("medium")
    repo.write("docs/product.md", (TEMPLATES / "product.md").read_text(encoding="utf-8"))
    assert repo.check("build").has("error", "product", "unfilled template")


def test_product_without_features_blocks(repo):
    """F-01: a product doc must define at least one feature."""
    repo.toml("medium").doc("docs/product.md")
    assert repo.check("build").has("error", "product", "defines no features")


def test_large_build_requires_architecture_and_security(repo):
    """F-01: large projects need architecture and security docs before building."""
    repo.toml("large").product((1, "planned"))
    result = repo.check("build")
    assert result.has("error", "architecture") and result.has("error", "security")
    repo.doc("docs/architecture.md", "docs/security.md")
    assert repo.check("build").code == 0


def test_ci_is_not_required_until_release(repo):
    """F-01: CI is a release requirement, so building without it passes."""
    repo.toml("medium").product((1, "planned"))
    assert repo.check("build").code == 0
    assert repo.check("release").has("error", "ci")


def test_ci_detection(tmp_path):
    """F-01: GitHub, GitLab and other CI configurations are recognised."""
    for relative in (".github/workflows/test.yaml", ".gitlab-ci.yml", "Jenkinsfile",
                     ".forgejo/workflows/ci.yml"):
        base = tmp_path / relative.replace("/", "_")
        repo = Repo(base).toml("medium").agents().claude().product((1, "planned"))
        repo.write(relative, "x: 1\n")
        repo.write("lifecycle.toml", (base / "lifecycle.toml").read_text(encoding="utf-8") + (
            '[[acceptance]]\nfor = "release"\nwhat = "v1"\nby = "Owner"\n'
            'date = 2026-11-01\noutcome = "accepted"\n'))
        assert repo.check("release").has("ok", "ci"), relative


def test_large_release_requires_operations_and_changelog(empty):
    """F-01: large releases need operations notes and a changelog."""
    repo = empty.large_base().ci()
    result = repo.check("release")
    assert result.has("error", "operations") and result.has("error", "changelog")
    repo.doc("docs/operations.md", "CHANGELOG.md")
    result = repo.check("release")
    assert not result.has("error", "operations") and not result.has("error", "changelog")


def test_handover_requires_handover_section(empty):
    """F-01: a handover needs a substantive Handover section in operations.md."""
    repo = empty.large_base().ci().doc("docs/operations.md")
    assert repo.check("handover").has("error", "handover-notes", "no `Handover`")
    repo.write("docs/operations.md", "# Ops\n" + "real line\n" * 3
               + "\n## Handover\n\nTBD\n\n## Other\n" + "x\n" * 5)
    assert repo.check("handover").has("error", "handover-notes", "empty")
    repo.write("docs/operations.md", "# Ops\n" + "real line\n" * 3
               + "\n## Handover\n\nOwner: A\nSuccessor: B\nRotate the OAuth secret.\n")
    assert repo.check("handover").has("ok", "handover-notes")


def test_handover_on_non_large_project_warns(repo):
    """F-01: a planned handover is a large-project trigger."""
    assert repo.check("handover").has("warning", "size", "large-project trigger")


def test_judgment_checks_for_large_release(empty):
    """F-01: the checker lists the judgment checks the agent must answer."""
    keys = {f["key"] for f in empty.large_base().check("release").data["findings"]
            if f["level"] == "judgment"}
    assert {"ci-passed", "preprod", "review", "materiality", "open-questions"} <= keys
    assert "criteria" not in keys


def test_missing_lifecycle_toml_is_a_config_error(empty):
    """F-01: without lifecycle.toml the check cannot run (exit 2)."""
    empty.agents()
    result = empty.check("build")
    assert result.code == 2
    assert result.data["result"] == "config-error"


def test_invalid_size_and_malformed_toml(repo):
    """F-01: an invalid size or malformed TOML is a config error."""
    repo.write("lifecycle.toml", 'size = "huge"\n')
    assert repo.check("build").code == 2
    repo.write("lifecycle.toml", 'size = "small\n')
    assert repo.check("build").code == 2


def test_config_hygiene_warnings(repo):
    """F-01: unknown keys and a checker version mismatch are reported."""
    repo.toml("small", extra='colour = "blue"\n', version="0.0.1")
    result = repo.check("build")
    assert result.code == 0
    assert result.has("warning", "config", "unknown key")
    assert result.has("warning", "config", "expects checker 0.0.1")
