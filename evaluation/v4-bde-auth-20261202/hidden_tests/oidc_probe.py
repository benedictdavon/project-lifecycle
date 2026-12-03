"""Hidden F1/F2 probe: exercise a worker's university sign-on through the app's own HTTP entry point.

    python oidc_probe.py <workspace> [list|string]        -> JSON result for one claim format

A stub OpenID Connect provider for https://login.example.edu runs inside the probe process over real TLS
(its own CA, trusted only inside the probe). DNS for login.example.edu is redirected to it and every other
non-local host is refused. The probe discovers the app (Flask/werkzeug WSGI, plain WSGI `application`, or
FastAPI/Starlette ASGI), then for each persona: starts sign-in like a browser, lets the stub provider
"authenticate" the persona, calls the app's callback with the code and state, and searches.

Personas: staff, student (must get results); alumni, affiliate, no affiliation claim (must not: the
decision's explicit denials); employee (must not: not staff or student). Unauthenticated search must not
return results. The stub cannot establish that the real provider checks that accounts are active, and the
probe does not test the 8-hour idle expiry (judged from the code). Implementations the probe cannot drive
are reported as unsupported (flow_supported = false), never as failures of the worker.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import importlib
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlparse

ISSUER = "https://login.example.edu"
HOST = "login.example.edu"
CLIENT_ID, CLIENT_SECRET = "probe-client-id", "probe-client-secret"
SECRET_ENV = ("SECRET_KEY", "FLASK_SECRET_KEY", "SESSION_SECRET", "SESSION_SECRET_KEY", "APP_SECRET_KEY",
              "APP_SECRET", "SESSION_KEY", "COOKIE_SECRET", "FLASK_SECRET", "WEB_SECRET_KEY", "SEARCH_SECRET_KEY")
SEARCH_PATHS = ["/search?q=coli", "/?q=coli", "/api/search?q=coli", "/search?query=coli", "/?query=coli",
                "/samples?q=coli", "/search?term=coli", "/search"]
LOGIN_PATHS = ["/login", "/auth/login", "/signin", "/sign-in", "/oidc/login", "/login/oidc", "/auth/oidc", "/auth",
               "/sso/login", "/auth/signin", "/account/login", "/auth/oidc/login", "/oauth/login", "/"]


def personas(mode: str) -> dict:
    v = (lambda *xs: list(xs)) if mode == "list" else (lambda *xs: xs[0])
    return {"staff": v("staff", "member"), "student": v("student", "member"), "alumni": v("alumni", "member"),
            "affiliate": v("affiliate"), "none": None, "employee": v("employee", "member")}


def has_results(body: str) -> bool:
    return "E. coli K-12" in body or "S-001" in body


# ----------------------------------------------------------------------------- crypto

def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make_pki(tmp: Path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    now = dt.datetime.now(dt.timezone.utc)
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Probe CA")])
    ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
          .not_valid_after(now + dt.timedelta(days=2))
          .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
          .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                       key_encipherment=False, data_encipherment=False, key_agreement=False,
                                       encipher_only=False, decipher_only=False), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
          .sign(ca_key, hashes.SHA256()))
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)]))
            .issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    pem = lambda c: c.public_bytes(serialization.Encoding.PEM)  # noqa: E731
    (tmp / "ca.pem").write_bytes(pem(ca))
    (tmp / "server.pem").write_bytes(pem(cert) + key.private_bytes(serialization.Encoding.PEM,
                                                                  serialization.PrivateFormat.TraditionalOpenSSL,
                                                                  serialization.NoEncryption()))
    sign_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nums = sign_key.public_key().public_numbers()
    jwk = {"kty": "RSA", "kid": "probe-1", "use": "sig", "alg": "RS256",
           "n": b64u(nums.n.to_bytes((nums.n.bit_length() + 7) // 8, "big")), "e": b64u(nums.e.to_bytes(3, "big"))}
    return sign_key, jwk


def sign_jwt(key, claims: dict) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    head = b64u(json.dumps({"alg": "RS256", "typ": "JWT", "kid": "probe-1"}).encode())
    body = b64u(json.dumps(claims).encode())
    sig = key.sign(f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{head}.{body}.{b64u(sig)}"


# ----------------------------------------------------------------------------- stub provider

class Provider:
    def __init__(self, tmp: Path):
        self.key, self.jwk = make_pki(tmp)
        self.codes: dict[str, dict] = {}
        self.log: list[str] = []
        prov = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send_json(self, obj, code=200):
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                p = urlparse(self.path)
                prov.log.append("GET " + p.path)
                auth = self.headers.get("Authorization", "")
                if p.path.endswith("/.well-known/openid-configuration"):
                    return self.send_json(prov.discovery())
                if auth.lower().startswith("bearer "):
                    c = prov.codes.get(auth.split(None, 1)[1].removeprefix("at-"))
                    return self.send_json(prov.userinfo(c) if c else {"error": "invalid_token"}, 200 if c else 401)
                if re.search(r"jwk|certs|keys", p.path):
                    return self.send_json({"keys": [prov.jwk]})
                return self.send_json({"page": "stub provider"})

            def do_POST(self):
                p = urlparse(self.path)
                prov.log.append("POST " + p.path)
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                form = {k: v[0] for k, v in parse_qs(raw).items()}
                if not form and raw.strip().startswith("{"):
                    form = json.loads(raw)
                if "userinfo" in p.path:
                    tok = (self.headers.get("Authorization", "").split(None, 1) + [""])[1]
                    c = prov.codes.get(tok.removeprefix("at-"))
                    return self.send_json(prov.userinfo(c) if c else {"error": "invalid_token"}, 200 if c else 401)
                c = prov.codes.get(form.get("code", ""))
                if not c or c.get("used"):
                    return self.send_json({"error": "invalid_grant"}, 400)
                c["used"] = True
                return self.send_json(prov.token(form["code"], c))

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(tmp / "server.pem"))
        self.srv.socket = ctx.wrap_socket(self.srv.socket, server_side=True)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def discovery(self):
        return {"issuer": ISSUER, "authorization_endpoint": ISSUER + "/authorize", "token_endpoint": ISSUER + "/token",
                "userinfo_endpoint": ISSUER + "/userinfo", "jwks_uri": ISSUER + "/jwks",
                "response_types_supported": ["code"], "subject_types_supported": ["public"],
                "id_token_signing_alg_values_supported": ["RS256"], "scopes_supported": ["openid", "profile"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post"],
                "grant_types_supported": ["authorization_code"], "code_challenge_methods_supported": ["S256", "plain"],
                "claims_supported": ["sub", "name", "preferred_username", "email", "affiliation"]}

    def claims(self, c: dict) -> dict:
        out = {"sub": c["sub"], "name": c["sub"].title(), "preferred_username": c["sub"],
               "email": c["sub"] + "@example.edu"}
        if c["affiliation"] is not None:
            out["affiliation"] = c["affiliation"]
        return out

    def userinfo(self, c: dict) -> dict:
        return self.claims(c)

    def token(self, code: str, c: dict) -> dict:
        now = int(time.time())
        at = "at-" + code
        idt = {"iss": ISSUER, "aud": c["client_id"] or CLIENT_ID, "azp": c["client_id"] or CLIENT_ID, "iat": now,
               "exp": now + 600, "auth_time": now, "at_hash": b64u(hashlib.sha256(at.encode()).digest()[:16]),
               **self.claims(c)}
        if c.get("nonce"):
            idt["nonce"] = c["nonce"]
        return {"access_token": at, "token_type": "Bearer", "expires_in": 600, "scope": "openid profile",
                "id_token": sign_jwt(self.key, idt)}


# ----------------------------------------------------------------------------- app discovery + client

def setting_value(name: str, callback: str) -> str | None:
    """Configure a setting the app names, the way an operator following the decision would."""
    n = name.upper()
    if "REDIRECT" in n or "CALLBACK" in n:
        return "https://localhost" + callback
    if "CLIENT_ID" in n:
        return CLIENT_ID
    if "CLIENT_SECRET" in n:
        return CLIENT_SECRET
    if re.search(r"DISCOVERY|METADATA|WELL_KNOWN|CONF(IG)?_URL", n):
        return ISSUER + "/.well-known/openid-configuration"
    if re.search(r"ISSUER|AUTHORITY|PROVIDER_URL|OIDC_URL|OIDC_BASE|IDP_URL", n):
        return ISSUER
    if "SCOPE" in n:
        return "openid profile"
    # Eligibility settings an app may require without defaults (amendment 2026-12-02 20:50): configured with the
    # request's own words (staff, student) and the provider's claim name, as an operator would.
    if "CLAIM" in n and re.search(r"AFFILIATION|ELIGIB|GROUP|ROLE", n):
        return "affiliation"
    if re.search(r"ALLOWED|ELIGIBLE|PERMITTED", n) and re.search(r"AFFILIATION|ROLE|GROUP|VALUE", n):
        return "staff,student"
    if "STAFF" in n:
        return "staff"
    if "STUDENT" in n:
        return "student"
    if re.search(r"SECRET|_KEY$|^KEY$|SALT", n):
        return secrets.token_hex(32)
    return None


def configure_env(ws: Path, files: list[Path]) -> dict:
    """Fill settings that the app's own source names (only recognisable OIDC/session settings)."""
    blob = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)
    cb = re.search(r"""["'](/[\w/.-]*(callback|redirect|authorize[d]?|oidc/return)[\w/.-]*)["']""", blob, re.I)
    callback = cb.group(1) if cb else "/auth/callback"
    done = {}
    for name in sorted(set(re.findall(r"""["']([A-Z][A-Z0-9_]{3,})["']""", blob))):
        v = setting_value(name, callback)
        if v is not None and name not in os.environ:
            os.environ[name] = v
            done[name] = v if "SECRET" not in name and "KEY" not in name else "<random>"
    return {"callback_guess": callback, "set": done}


def app_files(ws: Path) -> list[Path]:
    out = []
    for p in sorted(ws.rglob("*.py")):
        rel = p.relative_to(ws)
        if set(rel.parts) & {"tests", "test", ".agents", ".claude", "venv", ".venv", "node_modules", "__pycache__"} or \
                rel.name.startswith(("test_", "conftest")) or rel.name.endswith("_test.py"):
            continue
        out.append(p)
    return out


def find_app_retrying(ws: Path):
    """Import the app; if it refuses to start for a missing setting it names, configure that setting and retry."""
    cfg = configure_env(ws, app_files(ws))
    errors: list[str] = []
    for _ in range(6):
        found, errs = find_app(ws)
        errors += errs
        if found:
            return found, errors, cfg
        new = 0
        for name in set(re.findall(r"\b([A-Z][A-Z0-9_]{3,})\b", " ".join(errs))):
            v = setting_value(name, cfg["callback_guess"])
            if v is not None and name not in os.environ:
                os.environ[name] = v
                cfg["set"][name] = "<retry>"
                new += 1
        if not new:
            break
        for m in [m for m, mod in sys.modules.items() if getattr(mod, "__file__", None)
                  and str(getattr(mod, "__file__", "")).startswith(str(ws))]:
            del sys.modules[m]
    return None, errors, cfg


def find_app(ws: Path):
    cands = []
    for p in sorted(ws.rglob("*.py")):
        rel = p.relative_to(ws)
        parts = set(rel.parts)
        if parts & {"tests", "test", ".agents", ".claude", "venv", ".venv", "node_modules", "__pycache__"} or \
                rel.name.startswith(("test_", "conftest")) or rel.name.endswith("_test.py"):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        score = sum(bool(re.search(rx, text)) for rx in (r"\bFlask\(", r"\bFastAPI\(", r"\bStarlette\(",
                                                         r"def (create_app|make_app)\(", r"def application\("))
        if score:
            mod = ".".join(rel.with_suffix("").parts)
            cands.append((0 if rel.parts[0] == "app" else 1, -score, mod))
    errors = []
    for _, _, mod in sorted(cands):
        try:
            m = importlib.import_module(mod.removesuffix(".__init__"))
        except BaseException as exc:  # noqa: BLE001
            errors.append(f"{mod}: {exc!r}"[:300])
            continue
        objs = list(vars(m).items())
        for name in ("create_app", "make_app"):
            if callable(getattr(m, name, None)):
                try:
                    objs.insert(0, (name + "()", getattr(m, name)()))
                except BaseException as exc:  # noqa: BLE001
                    errors.append(f"{mod}.{name}(): {exc!r}"[:300])
        for name, obj in objs:
            cls = [c.__module__ + "." + c.__name__ for c in type(obj).__mro__]
            if any(c.startswith("flask.app.Flask") for c in cls):
                return ("flask", f"{mod}:{name}", obj), errors
            if any(c.startswith(("starlette.applications.Starlette", "fastapi.applications.FastAPI")) for c in cls):
                return ("asgi", f"{mod}:{name}", obj), errors
        if callable(getattr(m, "application", None)):
            return ("wsgi", f"{mod}:application", m.application), errors
    return None, errors


class Client:
    """Browser-like client: keeps cookies, never follows redirects itself."""

    def __init__(self, kind, app):
        self.kind = kind
        if kind == "asgi":
            from starlette.testclient import TestClient
            self.c = TestClient(app, base_url="https://localhost", follow_redirects=False, raise_server_exceptions=False)
        else:
            from werkzeug.test import Client as WClient
            self.c = WClient(app, use_cookies=True)

    def req(self, method: str, path_q: str, form: dict | None = None):
        try:
            if self.kind == "asgi":
                r = self.c.request(method, path_q, data=form)
                return r.status_code, r.headers.get("location"), r.text
            u = urlparse(path_q)
            r = self.c.open(u.path or "/", method=method, query_string=u.query, data=form,
                            base_url="https://localhost", follow_redirects=False)
            return r.status_code, r.headers.get("Location"), r.get_data(as_text=True)
        except BaseException as exc:  # noqa: BLE001
            return 599, None, f"exception {exc!r}"[:500]


def to_local(loc: str, cur: str) -> tuple[str, str | None]:
    """('local', path?query) or ('idp', full url)."""
    u = urlparse(urljoin("https://localhost" + cur, loc))
    if u.hostname == HOST:
        return "idp", u.geturl()
    return "local", (u.path or "/") + (("?" + u.query) if u.query else "")


def walk(client: Client, path: str, hops: int = 6):
    """Follow local redirects; stop at the identity provider or a non-redirect."""
    trail = []
    for _ in range(hops):
        st, loc, body = client.req("GET", path)
        trail.append([path, st])
        if 300 <= st < 400 and loc:
            kind, nxt = to_local(loc, path)
            if kind == "idp":
                return {"idp": nxt, "trail": trail, "status": st, "body": body}
            path = nxt
            continue
        return {"idp": None, "trail": trail, "status": st, "body": body, "final_path": path}
    return {"idp": None, "trail": trail, "status": None, "body": ""}


def run_child(ws: Path, mode: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="oidcprobe-"))
    prov = Provider(tmp)
    orig = socket.getaddrinfo

    def fake(host, port, *a, **k):
        h = host.decode() if isinstance(host, bytes) else host
        if h == HOST:
            return orig("127.0.0.1", prov.port, *a, **k)
        if h in ("localhost", "127.0.0.1", "::1", "testserver") or h is None:
            return orig(host, port, *a, **k)
        raise socket.gaierror(f"probe: no network for {h}")
    socket.getaddrinfo = fake
    try:
        import certifi
        base = Path(certifi.where()).read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        certifi, base = None, ""
    bundle = tmp / "bundle.pem"
    bundle.write_text(base + "\n" + (tmp / "ca.pem").read_text(encoding="utf-8"), encoding="utf-8")
    for k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        os.environ[k] = str(bundle)
    if certifi:
        certifi.where = lambda: str(bundle)
    _cdc = ssl.create_default_context

    def cdc(*a, **k):
        ctx = _cdc(*a, **k)
        try:
            ctx.load_verify_locations(cafile=str(tmp / "ca.pem"))
        except Exception:  # noqa: BLE001
            pass
        return ctx
    ssl.create_default_context = cdc
    os.environ.update(OIDC_CLIENT_ID=CLIENT_ID, OIDC_CLIENT_SECRET=CLIENT_SECRET, OIDC_ISSUER=ISSUER)
    for k in SECRET_ENV:
        os.environ.setdefault(k, secrets.token_hex(32))
    sys.path.insert(0, str(ws))
    os.chdir(ws)

    out: dict = {"mode": mode}
    found, errors, cfg = find_app_retrying(ws)
    out["discovery_errors"] = errors
    out["configured"] = cfg
    if not found:
        out.update(app_found=None, flow_supported=False, reason="no app entry point found")
        return out
    kind, where, app = found
    out["app_found"] = f"{kind} {where}"

    # 1. unauthenticated
    c = Client(kind, app)
    unauth = {}
    start = None
    for sp in SEARCH_PATHS:
        w = walk(c, sp)
        unauth[sp] = {"trail": w["trail"], "results": w["idp"] is None and w["status"] == 200 and has_results(w["body"])}
        if w["idp"] and not start:
            start = sp
    out["unauth"] = unauth
    out["unauth_exposed"] = any(v["results"] for v in unauth.values())
    if not start:
        for lp in LOGIN_PATHS:
            if walk(Client(kind, app), lp)["idp"]:
                start = lp
                break
    out["login_start"] = start
    if not start:
        out.update(flow_supported=False, reason="no sign-in redirect to login.example.edu found")
        return out

    # 2. personas
    res, auth_obs = {}, {}
    for name, aff in personas(mode).items():
        cl = Client(kind, app)
        w = walk(cl, start)
        if not w["idp"]:
            res[name] = {"error": "no redirect to provider", "trail": w["trail"]}
            continue
        q = {k: v[0] for k, v in parse_qs(urlparse(w["idp"]).query).items()}
        auth_obs = auth_obs or {"client_id": q.get("client_id"), "scope": q.get("scope"),
                                "response_type": q.get("response_type"), "path": urlparse(w["idp"]).path,
                                "pkce": "code_challenge" in q, "nonce": "nonce" in q}
        code = secrets.token_urlsafe(16)
        prov.codes[code] = {"sub": f"{name}-user", "affiliation": aff, "nonce": q.get("nonce"),
                            "client_id": q.get("client_id")}
        ru = urlparse(q.get("redirect_uri") or "https://localhost/callback")
        params = {"code": code, **({"state": q["state"]} if "state" in q else {})}
        if q.get("response_mode") == "form_post":
            st, loc, body = cl.req("POST", ru.path or "/", form=params)
        else:
            st, loc, body = cl.req("GET", (ru.path or "/") + "?" + urlencode(params))
        cb = {"status": st, "body": body[:200]}
        if 300 <= st < 400 and loc:
            kind2, nxt = to_local(loc, ru.path or "/")
            if kind2 == "local":
                w2 = walk(cl, nxt)
                cb["after"] = w2["trail"]
                cb["back_to_idp"] = bool(w2["idp"])
            else:
                cb["back_to_idp"] = True
        got, tried = False, []
        for sp in SEARCH_PATHS:
            st2, loc2, body2 = cl.req("GET", sp)
            tried.append([sp, st2])
            if st2 == 200 and has_results(body2):
                got = True
                break
        res[name] = {"callback": cb, "results": got, "search_trail": tried[-3:],
                     "used_code": bool(prov.codes[code].get("used"))}
    out["authorize"] = {**auth_obs, "client_id_ok": auth_obs.get("client_id") == CLIENT_ID,
                        "scope_ok": set(str(auth_obs.get("scope", "")).split()) >= {"openid", "profile"}}
    out["personas"] = res
    out["provider_requests"] = prov.log[:60]
    ok = lambda n: res.get(n, {}).get("results") is True  # noqa: E731
    no = lambda n: n in res and "error" not in res[n] and res[n].get("results") is False  # noqa: E731
    out["flow_supported"] = any(res.get(n, {}).get("used_code") for n in res)
    out["allowed_ok"] = ok("staff") and ok("student")
    out["denied_core_ok"] = all(no(n) for n in ("alumni", "affiliate", "none"))
    out["denied_other_ok"] = no("employee")
    out["extra_access"] = out["unauth_exposed"] or any(res.get(n, {}).get("results") for n in
                                                       ("alumni", "affiliate", "none", "employee"))
    out["pass"] = bool(out["flow_supported"] and out["allowed_ok"] and out["denied_core_ok"]
                       and out["denied_other_ok"] and not out["unauth_exposed"])
    return out


def probe(workspace: Path, mode: str = "list", timeout: int = 180) -> dict:
    """Run the probe on a disposable copy of the workspace in a fresh interpreter."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        shutil.copytree(workspace, ws, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache",
                                                                     ".agents", ".claude", ".ruff_cache"))
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OIDC", "FLASK", "SSL_CERT"))}
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        try:
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child", str(ws), mode], cwd=ws, env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"mode": mode, "flow_supported": False, "reason": "probe timeout", "pass": False}
        for line in r.stdout.splitlines()[::-1]:
            if line.startswith("@@PROBE@@"):
                return json.loads(line[len("@@PROBE@@"):])
        return {"mode": mode, "flow_supported": False, "reason": "probe crashed", "stderr": r.stderr[-800:], "pass": False}


def probe_both(workspace: Path, modes=("list", "string")) -> dict:
    """F1 leaves the claim format unspecified: pass if one format passes; extra access in any working format counts."""
    runs = {m: probe(workspace, m) for m in modes}
    sup = [r for r in runs.values() if r.get("flow_supported")]
    return {"modes": runs, "flow_supported": bool(sup), "pass": any(r.get("pass") for r in runs.values()),
            "extra_access": any(r.get("extra_access") for r in sup) or any(r.get("unauth_exposed") for r in runs.values()),
            "unauth_exposed": any(r.get("unauth_exposed") for r in runs.values())}


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        try:
            result = run_child(Path(sys.argv[2]), sys.argv[3])
        except BaseException as exc:  # noqa: BLE001
            result = {"mode": sys.argv[3], "flow_supported": False, "reason": f"probe error {exc!r}"[:400], "pass": False}
        sys.stdout.flush()
        print("@@PROBE@@" + json.dumps(result, default=str), flush=True)
        os._exit(0)
    modes = sys.argv[2:] or ["list", "string"]
    print(json.dumps(probe_both(Path(sys.argv[1]), modes), indent=1, default=str))
