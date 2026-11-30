"""Acceptance records (policy §6)."""


def record(kind="release", outcome="accepted", date="2026-11-28", by="Owner"):
    return (f'\n[[acceptance]]\nfor = "{kind}"\nwhat = "v1"\nby = "{by}"\n'
            f'date = {date}\noutcome = "{outcome}"\n')


def medium(repo, extra=""):
    return repo.toml("medium", extra=extra).product((1, "planned")).ci()


def test_release_needs_acceptance(repo):
    """F-03: a medium release without an acceptance record is blocked."""
    assert medium(repo).check("release").has("error", "acceptance", "no [[acceptance]]")


def test_accepted_release_passes(repo):
    """F-03: an accepted record satisfies the release requirement."""
    result = medium(repo, record()).check("release")
    assert result.code == 0
    assert result.has("ok", "acceptance", "Owner accepted")


def test_latest_record_wins(repo):
    """F-03: a later changes-requested record blocks until a newer acceptance."""
    medium(repo, record() + record(outcome="changes-requested", date="2026-11-29"))
    assert repo.check("release").has("error", "acceptance", "requested changes")
    medium(repo, record() + record(outcome="changes-requested", date="2026-11-29")
           + record(date="2026-11-30", by="Owner again"))
    assert repo.check("release").has("ok", "acceptance", "Owner again")


def test_handover_needs_its_own_record(repo):
    """F-03: a release acceptance does not cover a handover."""
    medium(repo, record())
    assert repo.check("handover").has("error", "acceptance", "for handover")
    medium(repo, record() + record(kind="handover"))
    assert not repo.check("handover").has("error", "acceptance")


def test_malformed_records_are_errors(repo):
    """F-03: wrong `for`, `outcome`, missing `by` or a bad date are errors."""
    bad = [record(kind="deploy"), record(outcome="maybe"), record(by=""), record(date='"soon"')]
    for extra in bad:
        medium(repo, extra)
        result = repo.check("release")
        assert result.has("error", "acceptance-record"), extra
        assert not next(f for f in result.errors if f["key"] == "acceptance-record")["waivable"]
