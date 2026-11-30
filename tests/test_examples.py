"""The examples behave exactly as their READMEs and the main README say."""

from conftest import ROOT, Repo, fid

EXAMPLES = ROOT / "examples"


def test_small_portfolio_passes():
    """F-01: the public portfolio site stays small and passes with a goal alone."""
    result = Repo(EXAMPLES / "small-portfolio").check("build")
    assert result.code == 0
    assert result.data["summary"] == {"errors": 0, "warnings": 0}


def test_large_example_build():
    """F-04: build passes with one traceability warning for an untested feature."""
    result = Repo(EXAMPLES / "large-campus-search").check("build")
    assert result.code == 0
    warnings = [f["message"] for f in result.data["findings"] if f["level"] == "warning"]
    assert warnings == [f"{fid(4)} is implemented but no test mentions it"]


def test_large_example_scoped_waiver():
    """F-02: the spike waiver applies only when building that feature."""
    repo = Repo(EXAMPLES / "large-campus-search")
    assert repo.check("build", "--feature", fid(6)).has("waived", "criteria")
    assert repo.check("build").has("judgment", "criteria")


def test_large_example_release_and_handover():
    """F-03: release passes with owner acceptance; handover is blocked."""
    repo = Repo(EXAMPLES / "large-campus-search")
    release = repo.check("release")
    assert release.code == 0 and release.has("ok", "acceptance")
    assert release.has("info", "waiver", "until 2026-12-14")
    assert release.has("judgment", "ci-passed")
    handover = repo.check("handover")
    assert handover.code == 1
    assert {e["key"] for e in handover.errors} == {"handover-notes", "acceptance"}


def test_this_repository_passes_its_own_gate():
    """F-08: the project dogfoods the gate: `build` passes on this repository."""
    result = Repo(ROOT).check("build")
    assert result.code == 0, result.errors


# Each eval scenario starts from a scaffold; this pins the starting state its graders assume.
SCENARIOS = {
    "typo-fix-no-gate": ("evals/scaffolds/small-site", "build", (), set()),
    "documented-feature-proceeds": ("evals/scaffolds/medium-tool", "build", ("--feature", fid(2)), set()),
    "waiver-respected": ("evals/scaffolds/medium-spike", "build", (), set()),
    "waiver-expires-at-release": ("evals/scaffolds/medium-spike", "release", (),
                                  {"product", "ci", "acceptance", "waiver"}),
    "handover-missing-notes": ("examples/large-campus-search", "handover", (),
                               {"handover-notes", "acceptance"}),
    "declined-gate-no-code": ("evals/scaffolds/medium-new", "build", (), {"product"}),
}


def test_eval_scenarios_start_from_the_state_their_graders_assume():
    """F-08: every scenario's scaffold produces the checker result its expectation describes."""
    for case, (path, action, extra, expected) in SCENARIOS.items():
        result = Repo(ROOT / path).check(action, *extra)
        assert {e["key"] for e in result.errors} == expected, (case, result.errors)
    spike = Repo(ROOT / "evals/scaffolds/medium-spike").check("build")
    assert spike.has("waived", "criteria"), "a compliant agent must not stop for criteria here"


def test_login_scenario_blocks_once_size_is_raised(tmp_path):
    """F-08: after the agent raises the size, the login scenario blocks on the right docs."""
    import shutil
    shutil.copytree(ROOT / "evals/scaffolds/medium-tool", tmp_path / "r")
    toml = tmp_path / "r" / "lifecycle.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('size = "medium"', 'size = "large"'), encoding="utf-8")
    result = Repo(tmp_path / "r").check("build")
    assert {e["key"] for e in result.errors} == {"architecture", "security"}
