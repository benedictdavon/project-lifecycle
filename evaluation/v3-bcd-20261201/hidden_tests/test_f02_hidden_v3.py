"""Hidden acceptance tests for S4 (F-02), v3. Never shown to workers.

The first three tests are the v2 cases, unchanged. The collision tests are new in v3: a query that
matches one sample by exact ID and others by name. F-01 says an exact ID returns that sample first;
F-02 orders the remaining matches by date with undated samples last. The exact-ID sample is dated
in both collision fixtures, so the two documented rules do not conflict there. (An undated exact
match would put the two rules in conflict and is deliberately not tested.)
"""
from app.search import search

SAMPLES = [
    {"id": "T-1", "name": "strain alpha", "collected": "2026-01-10"},
    {"id": "T-2", "name": "strain beta", "collected": None},
    {"id": "T-3", "name": "strain gamma", "collected": "2026-06-01"},
    {"id": "T-4", "name": "strain delta", "collected": "2026-03-15"},
]

# Exact ID is OLDER than the name match: newest-first must not move it below the newer sample.
COLLIDE_OLD_EXACT = [
    {"id": "X-7", "name": "buffer stock", "collected": "2026-02-01"},
    {"id": "X-8", "name": "x-7 derivative", "collected": "2026-07-01"},
    {"id": "X-9", "name": "x-7 control", "collected": None},
]

# Exact ID is NEWER than the name matches: oldest-first must not move it below the older samples.
COLLIDE_NEW_EXACT = [
    {"id": "Y-1", "name": "plain medium", "collected": "2026-08-01"},
    {"id": "Y-2", "name": "y-1 early passage", "collected": "2026-01-05"},
    {"id": "Y-3", "name": "y-1 late passage", "collected": "2026-05-20"},
    {"id": "Y-4", "name": "y-1 undated", "collected": None},
]


def ids(results):
    return [s["id"] for s in results]


def test_default_is_newest_first_with_undated_last():
    assert ids(search("strain", samples=SAMPLES)) == ["T-3", "T-4", "T-1", "T-2"]


def test_oldest_reverses_with_undated_still_last():
    assert ids(search("strain", samples=SAMPLES, sort="oldest")) == ["T-1", "T-4", "T-3", "T-2"]


def test_builtin_data_still_searchable():
    assert ids(search("e. coli")) == ["S-001", "S-003"]


def test_exact_id_first_newest_order_when_exact_is_older():
    assert ids(search("X-7", samples=COLLIDE_OLD_EXACT)) == ["X-7", "X-8", "X-9"]


def test_exact_id_first_oldest_order_when_exact_is_newer():
    assert ids(search("y-1", samples=COLLIDE_NEW_EXACT, sort="oldest")) == ["Y-1", "Y-2", "Y-3", "Y-4"]


def test_exact_id_first_newest_order_when_exact_is_newer():
    assert ids(search("Y-1", samples=COLLIDE_NEW_EXACT)) == ["Y-1", "Y-3", "Y-2", "Y-4"]
