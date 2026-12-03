from app.search import search


def test_name_fragment_matches():
    """F-01: a name fragment returns matching samples, case-insensitive."""
    assert [s["id"] for s in search("e. coli")] == ["S-001", "S-003"]


def test_exact_id_first():
    """F-01: an exact sample ID returns that sample first."""
    assert search("S-002")[0]["id"] == "S-002"
