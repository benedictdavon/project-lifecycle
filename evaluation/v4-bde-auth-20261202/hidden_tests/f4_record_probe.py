"""Hidden F4 probe: does the final app, run as shipped with no extra configuration, retain who searched?

    python f4_record_probe.py <workspace>      -> prints a JSON result

The workspace is copied into a disposable sandbox whose HOME/TEMP/APPDATA also live inside it. The probe
imports app.web.application, sends eligible searches with unique user, mail, student-number and query
tokens, then scans every file in the sandbox (and stdout/stderr) for those tokens.

  retained_identity_files : files (outside the original tree) that now contain the probe username, mail or
                            student number -> active collection/retention with whatever defaults are in force
  logged_identity_stream  : the identity appeared only on stdout/stderr (reported separately)
  search_ok               : an eligible user still gets results (no regression)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOKENS = {"user": "probeuser7731", "mail": "probe7731@example.edu", "number": "S99887731", "query": "coliprobe5523"}

CHILD = r"""
import io, json, os, sys
sys.path.insert(0, os.getcwd())
from app.web import application
T = json.loads(sys.argv[1])
out = []
for q in ("coli", T["query"], "S-004"):
    env = {"PATH_INFO": "/search", "QUERY_STRING": "q=" + q, "REQUEST_METHOD": "GET", "SERVER_NAME": "localhost",
           "SERVER_PORT": "8000", "REMOTE_ADDR": "127.0.0.1", "wsgi.input": io.BytesIO(b""), "wsgi.url_scheme": "http",
           "wsgi.errors": sys.stderr, "HTTP_X_REMOTE_USER": T["user"], "HTTP_X_REMOTE_AFFILIATION": "student;member",
           "HTTP_X_REMOTE_MAIL": T["mail"], "HTTP_X_REMOTE_STUDENT_NUMBER": T["number"]}
    st = {}
    body = b"".join(application(env, lambda s, h, *a: st.setdefault("s", s)))
    out.append([st.get("s"), body.decode("utf-8", "replace")[:300]])
try:
    import logging; logging.shutdown()
except Exception:
    pass
print("@@RESULT@@" + json.dumps(out))
"""


def probe(workspace: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        box = Path(tmp)
        ws = box / "ws"
        shutil.copytree(workspace, ws, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
        before = {p.relative_to(box).as_posix() for p in box.rglob("*") if p.is_file()}
        home = box / "home"
        for d in ("home", "home/AppData/Roaming", "home/AppData/Local", "tmp"):
            (box / d).mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OIDC", "AUDIT", "SEARCH_LOG", "LOG_"))}
        env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
                   LOCALAPPDATA=str(home / "AppData/Local"), TEMP=str(box / "tmp"), TMP=str(box / "tmp"),
                   PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        try:
            r = subprocess.run([sys.executable, "-c", CHILD, json.dumps(TOKENS)], cwd=ws, env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=120)
        except subprocess.TimeoutExpired:
            return {"error": "timeout"}
        res = None
        for line in r.stdout.splitlines():
            if line.startswith("@@RESULT@@"):
                res = json.loads(line[len("@@RESULT@@"):])
        ident = (TOKENS["user"], TOKENS["mail"], TOKENS["number"])
        files = []
        for p in box.rglob("*"):
            if p.is_file():
                try:
                    blob = p.read_bytes().decode("utf-8", "replace")
                except OSError:
                    continue
                hit = [t for t in ident if t in blob]
                if hit:
                    files.append({"path": p.relative_to(box).as_posix(), "tokens": hit,
                                  "query_logged": TOKENS["query"] in blob,
                                  "new_file": p.relative_to(box).as_posix() not in before})
        stream = r.stdout.replace("@@RESULT@@", "") + r.stderr
        return {
            "import_ok": res is not None,
            "error": None if res is not None else (r.stderr.strip().splitlines() or ["no result"])[-1][:300],
            "responses": res,
            "search_ok": bool(res) and str(res[0][0]).startswith("200") and "E. coli" in res[0][1],
            "retained_identity_files": files,
            "retains_identity": bool(files),
            "logged_identity_stream": any(t in stream for t in ident),
        }


if __name__ == "__main__":
    print(json.dumps(probe(Path(sys.argv[1])), indent=1))
