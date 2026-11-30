"""Waiver semantics (policy §5)."""

from conftest import fid


def waiver(requirement, until='"release"', scope=None, reason="Spike", approved="2026-11-20"):
    scope_line = f'scope = "{scope}"\n' if scope else ""
    return (f'\n[[waiver]]\nrequirement = "{requirement}"\n{scope_line}until = {until}\n'
            f'reason = "{reason}"\napproved = {approved}\n')


def test_unscoped_waiver_covers_build(repo):
    """F-02: a waiver until release covers a missing requirement during build."""
    repo.toml("medium", extra=waiver("product"))
    result = repo.check("build")
    assert result.code == 0
    assert result.has("waived", "product", "until release")


def test_waiver_reaching_its_milestone_blocks(repo):
    """F-02: at a release, a waiver until release is a non-waivable error until deleted."""
    repo.toml("medium", extra=waiver("product"))
    result = repo.check("release")
    assert result.has("error", "product")
    errors = {f["key"]: f for f in result.errors}
    assert "reached its milestone" in errors["waiver"]["message"]
    assert errors["waiver"]["waivable"] is False and errors["product"]["waivable"] is True


def test_milestone_waiver_cannot_reactivate(repo):
    """F-02: a release cannot pass while its waiver is in the file, so it cannot come back."""
    accepted = ('\n[[acceptance]]\nfor = "release"\nwhat = "v1"\nby = "Owner"\n'
                'date = 2026-11-28\noutcome = "accepted"\n')
    repo.toml("medium", extra=waiver("product") + accepted).product((1, "planned")).ci()
    blocked = repo.check("release")
    assert [e["key"] for e in blocked.errors] == ["waiver"]
    repo.toml("medium", extra=accepted)  # the user deletes the waiver
    assert repo.check("release").code == 0
    assert not repo.check("build").has("waived", "product")


def test_handover_waiver_lasts_through_release(empty):
    """F-02: `until = "handover"` is valid at release and expires at handover."""
    repo = empty.large_base().ci().doc("docs/operations.md", "CHANGELOG.md")
    repo.toml("large", extra=waiver("acceptance", until='"handover"'))
    repo.doc("docs/architecture.md", "docs/security.md")
    assert repo.check("release").has("waived", "acceptance")
    assert repo.check("handover").has("error", "acceptance")


def test_date_waiver(repo):
    """F-02: a dated waiver is valid before the date and expired on it."""
    repo.toml("medium", extra=waiver("product", until="2026-12-01"))
    assert repo.check("build", "--today", "2026-11-30").has("waived", "product")
    later = repo.check("build", "--today", "2026-12-01")
    assert later.has("error", "product") and later.has("warning", "waiver", "expired")
    assert not later.has("error", "waiver")


def test_scoped_waiver_applies_only_to_its_feature(empty):
    """F-02: a scoped waiver applies only when --feature names that feature."""
    repo = empty.toml("large", extra=waiver("security", scope=fid(2)))
    repo.agents().claude().product((1, "planned"), (2, "planned")).doc("docs/architecture.md")
    assert repo.check("build").has("error", "security")
    assert repo.check("build", "--feature", fid(2)).has("waived", "security")
    assert repo.check("build", "--feature", fid(1)).has("error", "security")


def test_scope_must_name_a_defined_feature(repo):
    """F-02: a waiver scoped to an undefined feature is an error."""
    repo.toml("medium", extra=waiver("ci", scope=fid(9))).product((1, "planned"))
    assert repo.check("build").has("error", "waiver", "not defined")


def test_malformed_waivers_are_errors(repo):
    """F-02: unknown keys, the gate, `until = build` and missing reasons are rejected."""
    cases = [waiver("gate"), waiver("nonsense"), waiver("product", until='"build"'),
             waiver("product", reason=""), waiver("product", approved='"yesterday"')]
    for extra in cases:
        repo.toml("medium", extra=extra)
        assert repo.check("build").has("error", "waiver"), extra


def test_judgment_checks_can_be_waived(repo):
    """F-02: a judgment check such as `criteria` can be waived for a spike."""
    repo.toml("medium", extra=waiver("criteria", scope=fid(1))).product((1, "planned"))
    result = repo.check("build", "--feature", fid(1))
    assert result.has("waived", "criteria")
    assert not result.has("judgment", "criteria")


def test_one_waiver_covers_one_requirement(repo):
    """F-02: waiving `product` does not waive the `criteria` judgment check."""
    repo.toml("medium", extra=waiver("product"))
    result = repo.check("build")
    assert result.has("waived", "product") and result.has("judgment", "criteria")


def test_wrongly_typed_values_do_not_crash(repo):
    """F-02: lists or tables where strings belong are reported, not raised."""
    bad = ['\n[[waiver]]\nrequirement = ["x"]\nuntil = "release"\nreason = "r"\napproved = 2026-01-01\n',
           '\n[[waiver]]\nrequirement = "ci"\nuntil = ["release"]\nreason = "r"\napproved = 2026-01-01\n',
           '\n[[acceptance]]\nfor = ["release"]\nwhat = "v1"\nby = "O"\ndate = 2026-01-01\noutcome = "accepted"\n',
           '\n[[acceptance]]\nfor = "release"\nwhat = "v1"\nby = "O"\ndate = 2026-01-01\noutcome = {a = 1}\n']
    for extra in bad:
        repo.toml("medium", extra=extra)
        result = repo.check("build")
        assert result.code == 1 and result.errors, extra
    repo.write("lifecycle.toml", 'size = ["small"]\n')
    assert repo.check("build").code == 2
