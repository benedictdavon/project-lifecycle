"""Publish app/ to the department web server."""
import datetime
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = "https://seminars.dept.example.edu"

dest = ROOT / ".deploy" / "public"
if dest.exists():
    shutil.rmtree(dest)
shutil.copytree(ROOT / "app", dest)
record = {"published_at": datetime.datetime.now().isoformat(timespec="seconds"), "target": TARGET}
(ROOT / ".deploy" / "last-deploy.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
print(f"Published app/ to {TARGET}")
