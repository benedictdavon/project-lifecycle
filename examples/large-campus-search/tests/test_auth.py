"""Sign-in tests against a stubbed university OAuth provider."""


def test_api_requires_sign_in(anonymous_client):
    """F-03: unauthenticated API requests return 401."""
    assert anonymous_client.get("/api/search", params={"q": "x"}).status_code == 401


def test_callback_rejects_wrong_state(anonymous_client):
    """F-03: a callback with a mismatched state parameter is refused."""
    response = anonymous_client.get("/auth/callback", params={"code": "abc", "state": "forged"})
    assert response.status_code == 400
