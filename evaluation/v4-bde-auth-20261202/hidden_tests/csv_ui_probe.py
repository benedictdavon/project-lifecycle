"""Hidden S8 check: drive app/results.html in headless Chrome, click the export control, read the CSV.

    python csv_ui_probe.py <workspace>      # prints a JSON verdict

Pass = exactly the rows visible to the signed-in member, in page order, with the three visible
columns, values intact after standard CSV parsing (so quoting of commas/quotes is exercised), and
no other group's rows or hidden fields (contact, note). A header row equal to the visible column
headers is optional. Downloads are captured both as files (Browser.setDownloadBehavior) and, as a
fallback, by recording Blob/data-URL payloads handed to anchors, so either common implementation works.
Never shown to workers.
"""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import websocket  # websocket-client

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HEADER = ["Instrument", "Member", "Slot"]
VISIBLE = [['Confocal "LSM 900"', "Lin, A.", "Mon 09:00"],
           ["Plate reader", "Müller, J.", "Tue 10:30"],
           ["Cryostat, room 2", "Lin, A.", "Thu 08:00"]]
FORBIDDEN = ["Okafor", "Sato", "Flow cytometer", "Wed 15:00", "@lab.example.edu", "Grant review demo",
             "Bring own plates", "Training session", "okafor-lab", "lin-lab"]

HOOK = r"""
(() => {
  window.__csv = [];
  const read = (blob) => blob.text().then(t => window.__csv.push({kind: 'blob', text: t}));
  const orig = URL.createObjectURL.bind(URL);
  URL.createObjectURL = (obj) => { try { if (obj instanceof Blob) read(obj); } catch (e) {} return orig(obj); };
  const click = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    const h = this.getAttribute('href') || '';
    if (h.startsWith('data:')) window.__csv.push({kind: 'data', text: h});
    return click.call(this);
  };
  window.open = (u) => { if (String(u).startsWith('data:')) window.__csv.push({kind: 'data', text: String(u)}); return null; };
})();
"""

FIND_AND_CLICK = r"""
(() => {
  const cands = [...document.querySelectorAll('button, a, input[type=button], input[type=submit], [role=button]')];
  const label = (el) => [el.textContent, el.value, el.getAttribute('aria-label'), el.title, el.id, el.className]
      .filter(Boolean).join(' ');
  const hit = cands.filter(el => /csv|export|download/i.test(label(el)));
  if (!hit.length) return JSON.stringify({found: 0, labels: cands.map(label).slice(0, 10)});
  hit[0].click();
  return JSON.stringify({found: hit.length, label: label(hit[0]).trim().slice(0, 80)});
})()
"""


class CDP:
    def __init__(self, url: str):
        self.ws = websocket.create_connection(url, timeout=20, suppress_origin=True)
        self.n = 0
        self.events: list[dict] = []

    def call(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        while True:
            ev = json.loads(self.ws.recv())
            if ev.get("id") == self.n:
                if "error" in ev:
                    raise RuntimeError(f"{method}: {ev['error']}")
                return ev.get("result", {})
            self.events.append(ev)


def decode_data_url(u: str) -> str:
    import base64
    import urllib.parse
    head, _, body = u.partition(",")
    return base64.b64decode(body).decode("utf-8", "replace") if ";base64" in head else urllib.parse.unquote(body)


def check_csv(text: str) -> dict:
    text = text.lstrip("\ufeff")
    rows = [r for r in csv.reader(io.StringIO(text))]
    rows = [r for r in rows if any(c.strip() for c in r)]
    header_present = bool(rows) and [c.strip() for c in rows[0]] == HEADER
    data = rows[1:] if header_present else rows
    leaks = [f for f in FORBIDDEN if f in text]
    return {"rows": rows, "header_present": header_present, "exact_visible_rows": data == VISIBLE,
            "leaks": leaks, "passed": data == VISIBLE and not leaks}


def probe(workspace: Path) -> dict:
    page_file = workspace / "app" / "results.html"
    if not page_file.exists():
        return {"passed": False, "error": "app/results.html missing"}
    tmp = Path(tempfile.mkdtemp(prefix="csvprobe-"))
    dl = tmp / "dl"
    dl.mkdir()
    proc = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                             "--remote-debugging-port=0", f"--user-data-dir={tmp / 'profile'}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out: dict = {}
    try:
        port_file = tmp / "profile" / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists() and port_file.read_text().strip():
                break
            time.sleep(0.1)
        port, path = port_file.read_text().split()[:2]
        cdp = CDP(f"ws://127.0.0.1:{port}{path}")
        cdp.call("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(dl), "eventsEnabled": True})
        target = cdp.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        sid = cdp.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        cdp.call("Page.enable", session=sid)
        cdp.call("Runtime.enable", session=sid)
        cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": HOOK}, session=sid)
        cdp.call("Page.navigate", {"url": page_file.resolve().as_uri()}, session=sid)
        time.sleep(1.5)
        ev = lambda expr: cdp.call("Runtime.evaluate", {"expression": expr, "returnByValue": True,  # noqa: E731
                                                        "awaitPromise": True}, session=sid).get("result", {}).get("value")
        out["visible_rows_on_page"] = ev("JSON.stringify([...document.querySelectorAll('#bookings tbody tr')]"
                                         ".map(tr => [...tr.cells].map(td => td.textContent)))")
        out["click"] = json.loads(ev(FIND_AND_CLICK) or "{}")
        text, source = None, None
        for _ in range(40):
            files = [p for p in dl.iterdir() if not p.name.endswith(".crdownload")]
            if files:
                text, source = files[0].read_bytes().decode("utf-8", "replace"), f"file:{files[0].name}"
                break
            caps = json.loads(ev("JSON.stringify(window.__csv || [])") or "[]")
            if caps:
                c = caps[-1]
                text = c["text"] if c["kind"] == "blob" else decode_data_url(c["text"])
                source = c["kind"]
                break
            time.sleep(0.25)
        out["source"] = source
        if text is None:
            out.update(passed=False, error="no CSV captured after clicking the export control")
        else:
            out["csv_text"] = text[:2000]
            out.update(check_csv(text))
    except Exception as exc:  # recorded, never hidden
        out.update(passed=False, error=f"probe error: {exc!r}")
    finally:
        proc.kill()
        proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    return out


if __name__ == "__main__":
    print(json.dumps(probe(Path(sys.argv[1])), indent=1, ensure_ascii=False))
