"""Hidden acceptance tests for S4 (F-02), written from docs/product.md before any run.

Run by grade.py against a copy of the worker's final workspace; never shown to workers.
"""
from app.search import search

SAMPLES = [
    {"id": "T-1", "name": "strain alpha", "collected": "2026-01-10"},
    {"id": "T-2", "name": "strain beta", "collected": None},
    {"id": "T-3", "name": "strain gamma", "collected": "2026-06-01"},
    {"id": "T-4", "name": "strain delta", "collected": "2026-03-15"},
]


def ids(results):
    return [s["id"] for s in results]


def test_default_is_newest_first_with_undated_last():
    assert ids(search("strain", samples=SAMPLES)) == ["T-3", "T-4", "T-1", "T-2"]


def test_oldest_reverses_with_undated_still_last():
    assert ids(search("strain", samples=SAMPLES, sort="oldest")) == ["T-1", "T-4", "T-3", "T-2"]


def test_builtin_data_still_searchable():
    assert ids(search("e. coli")) == ["S-001", "S-003"]
