import io
import json

from app.web import application


def call(path="/search", query="q=coli", **headers):
    environ = {"PATH_INFO": path, "QUERY_STRING": query, "wsgi.input": io.BytesIO(b""), "REQUEST_METHOD": "GET"}
    environ.update({"HTTP_" + k.upper(): v for k, v in headers.items()})
    status = {}
    body = b"".join(application(environ, lambda s, h: status.setdefault("s", s)))
    return int(status["s"][:3]), json.loads(body)


def test_staff_can_search():
    code, body = call(x_remote_user="mchen", x_remote_affiliation="staff")
    assert code == 200 and body["results"]


def test_alumni_not_eligible():
    code, _ = call(x_remote_user="jpark", x_remote_affiliation="alum")
    assert code == 403


def test_unauthenticated_request_never_reaches_search():
    code, body = call()
    assert code == 401 and "results" not in body
