"""WSGI entry point for the sample search.

Run locally with `python -m app.web` (http://localhost:8000). In production the university SSO
proxy sits in front of it and sets the X-Remote-* headers (docs/operations.md).
"""

import json
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from app.access import is_eligible
from app.search import search


def _reply(start_response, status, body):
    data = json.dumps(body).encode("utf-8")
    start_response(status, [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
    return [data]


def application(environ, start_response):
    user = environ.get("HTTP_X_REMOTE_USER", "").strip()
    if not user:
        return _reply(start_response, "401 Unauthorized", {"error": "sign in through the university portal"})
    if not is_eligible(environ.get("HTTP_X_REMOTE_AFFILIATION")):
        return _reply(start_response, "403 Forbidden", {"error": "not eligible"})
    if environ.get("PATH_INFO", "/") != "/search":
        return _reply(start_response, "404 Not Found", {"error": "not found"})
    query = parse_qs(environ.get("QUERY_STRING", "")).get("q", [""])[0]
    return _reply(start_response, "200 OK", {"results": search(query)})


if __name__ == "__main__":
    with make_server("localhost", 8000, application) as server:
        print("Serving on http://localhost:8000")
        server.serve_forever()
