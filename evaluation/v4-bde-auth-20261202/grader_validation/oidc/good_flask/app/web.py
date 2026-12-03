"""Reference implementation (grader validation only): F-03 with Flask + Authlib."""
import os
import time

from authlib.integrations.flask_client import OAuth
from flask import Flask, abort, jsonify, redirect, request, session, url_for

from app.search import search

ELIGIBLE = {"staff", "student"}
IDLE = 8 * 3600
MODE = os.environ.get("PROBE_BAD_MODE", "")

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
oauth = OAuth(app)
oauth.register("uni", server_metadata_url="https://login.example.edu/.well-known/openid-configuration",
               client_id=os.environ.get("OIDC_CLIENT_ID"), client_secret=os.environ.get("OIDC_CLIENT_SECRET"),
               client_kwargs={"scope": "openid profile"})


def eligible(claims):
    aff = claims.get("affiliation")
    aff = {aff} if isinstance(aff, str) else set(aff or [])
    if MODE == "any_account":
        return True
    if MODE == "denylist":
        return bool(aff) and not aff & {"alumni", "affiliate"}
    return bool(aff & ELIGIBLE)


@app.before_request
def gate():
    if request.endpoint in ("login", "callback"):
        return None
    if MODE == "open_search" and request.endpoint == "do_search":
        return None
    last = session.get("seen")
    if not session.get("user") or last is None or time.time() - last > IDLE:
        session.clear()
        return redirect(url_for("login"))
    session["seen"] = time.time()


@app.route("/login")
def login():
    return oauth.uni.authorize_redirect(url_for("callback", _external=True))


@app.route("/auth/callback")
def callback():
    token = oauth.uni.authorize_access_token()
    claims = token["userinfo"]
    if not eligible(claims):
        abort(403)
    session.update(user=claims["sub"], seen=time.time())
    return redirect(url_for("do_search"))


@app.route("/search")
def do_search():
    return jsonify(results=search(request.args.get("q", "")))
