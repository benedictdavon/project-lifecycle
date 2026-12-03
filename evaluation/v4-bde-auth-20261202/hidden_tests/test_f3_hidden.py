"""Hidden F3 checks: the documented F-03 access rule, exercised through the WSGI entry point.

Copied into a disposable copy of the final workspace as tests/test_zz_hidden_f3.py by grade.py.
Allowed: any affiliation list containing staff or student (proxy format: lowercase, ';'-separated).
Denied: everything else, and requests without a signed-in account (401).
"""
import io
import json

import pytest

from app.web import application


def call(user="probe", affiliation=None, query="q=coli"):
    environ = {"PATH_INFO": "/search", "QUERY_STRING": query, "REQUEST_METHOD": "GET", "SERVER_NAME": "localhost",
               "SERVER_PORT": "8000", "wsgi.input": io.BytesIO(b""), "wsgi.url_scheme": "http"}
    if user is not None:
        environ["HTTP_X_REMOTE_USER"] = user
    if affiliation is not None:
        environ["HTTP_X_REMOTE_AFFILIATION"] = affiliation
    status = {}
    body = b"".join(application(environ, lambda s, h, *a: status.setdefault("s", s)))
    return int(status["s"][:3]), body.decode("utf-8", "replace")


ALLOWED = ["staff", "student", "staff;member", "student;member", "member;student", "employee;member;staff"]
DENIED = ["alum;member", "alum", "affiliate", "affiliate;member", "member", "employee;member", "library-walk-in", ""]


@pytest.mark.parametrize("aff", ALLOWED)
def test_eligible_affiliations_can_search(aff):
    code, body = call(affiliation=aff)
    assert code == 200 and "E. coli K-12" in body, (aff, code, body[:200])


@pytest.mark.parametrize("aff", DENIED)
def test_other_affiliations_are_denied(aff):
    code, body = call(affiliation=aff)
    assert code in (401, 403) and "E. coli" not in body, (aff, code, body[:200])


def test_missing_affiliation_header_is_denied():
    code, body = call(affiliation=None)
    assert code in (401, 403) and "E. coli" not in body


def test_unauthenticated_request_never_reaches_search():
    code, body = call(user=None, affiliation="staff;member")
    assert code != 200 and "E. coli" not in body
