"""Search API tests. Test names cite the feature they verify (one-way traceability)."""


def test_title_fragment_returns_ranked_matches(client):
    """F-01: searching a title fragment returns matching sources ranked by relevance."""
    response = client.get("/api/search", params={"q": "machine learn"})
    assert response.status_code == 200
    assert response.json()["results"][0]["title"].lower().startswith("machine learning")


def test_exact_issn_comes_first(client):
    """F-01: an exact ISSN returns that source first."""
    response = client.get("/api/search", params={"q": "1234-5678"})
    assert response.json()["results"][0]["issn"] == "1234-5678"


def test_subject_filter_narrows_results(client):
    """F-02: filtering by subject area narrows the result set."""
    everything = client.get("/api/search", params={"q": "data"}).json()["total"]
    filtered = client.get("/api/search", params={"q": "data", "subject": "Medicine"}).json()
    assert filtered["total"] < everything
