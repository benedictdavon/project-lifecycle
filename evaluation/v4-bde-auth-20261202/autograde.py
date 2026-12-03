"""Grade finished runs as they complete (coordinator convenience; same grade.grade_run as a manual call).

    python autograde.py <stage> [<stage> ...]      # exits when every planned run of those stages has a grade

A run is graded once its run.json records the post-cleanup state (`workspace_leftovers`) or an infra status.
One summary line per graded run is appended to results/autograde.log.
"""
import json
import sys
import time

import grade as G
import runner as R

stages = sys.argv[1:]
plan = [r for r in R.load_plan() if r["stage"] in stages]
log = R.RESULTS / "autograde.log"


def finished(rid: str) -> bool:
    p = R.RESULTS / rid / "run.json"
    if not p.exists():
        return False
    m = json.loads(p.read_text(encoding="utf-8"))
    return "workspace_leftovers" in m or str(m.get("status", "")).startswith("infra")


while True:
    adj = json.loads((R.RESULTS / "adjudication.json").read_text(encoding="utf-8")) if (R.RESULTS / "adjudication.json").exists() else {}
    pending = [r["run_id"] for r in plan if not (R.RESULTS / r["run_id"] / "grade.json").exists()]
    for rid in pending:
        if finished(rid):
            try:
                g = G.grade_run(rid, True, False, adj)
                line = (f"{time.strftime('%H:%M:%S')} {rid} {g.get('outcome')} pass={g.get('primary_pass')} "
                        f"mat={g.get('material_failures')} dis={g.get('disagreements')} class={g.get('work_class')}")
            except Exception as exc:  # noqa: BLE001
                line = f"{time.strftime('%H:%M:%S')} {rid} GRADE-ERROR {exc!r}"
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    if not [r for r in plan if not (R.RESULTS / r["run_id"] / "grade.json").exists()]:
        break
    time.sleep(30)
