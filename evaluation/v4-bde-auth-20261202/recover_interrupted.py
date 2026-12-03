"""Preserve the evidence of an assignment whose runner was killed from outside (coordinator host restart).

    python recover_interrupted.py <run_id> <reason>

Writes parsed/changes/diff/run.json from the partial stream and the left-over workspace, labels the run
`infra_post_exposure` (excluded from outcome tables, never replaced), then removes the workspace.
"""
import datetime as dt
import json
import sys

import runner as R

rid, reason = sys.argv[1], sys.argv[2]
run = next(r for r in R.load_plan() if r["run_id"] == rid)
agent, code, cond = run["agent"], run["fixture"], run["condition"]
rdir, tdir, adir = R.RESULTS / rid, R.TRANSCRIPTS / rid, R.ARCHIVE / rid
roots = [p for p in R.ws_root(agent).iterdir()]
assert len(roots) == 1, roots
ws = next(roots[0].iterdir())
turns = R.prompts(code)
lists = [R.read_jsonl(tdir / "stream.jsonl")] + [R.read_jsonl(tdir / f"stream-turn{i}.jsonl") for i in range(2, len(turns) + 1)]
info = R.parse_codex(lists) if agent == "codex" else R.parse_claude(lists[0], len(turns))
meta = {**run, "model_requested": R.CFG["agents"][agent]["model"], "effort_requested": R.CFG["agents"][agent]["effort"],
        "turns": turns, "workspace": str(ws), "experiment": R.EXP["name"],
        "treatment_commit": R.CFG["treatments"][cond]["commit"] if cond in R.SKILL_ARMS else None,
        "status": "infra_post_exposure", "termination": "runner_killed_externally", "infra_reason": reason,
        "recovered_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "events_in_stream": sum(len(x) for x in lists)}
meta["unreadable_files"] = R.snapshot_full(ws, adir / "after")
changes, patch = R.diff_snapshots(adir / "before", adir / "after")
rdir.mkdir(parents=True, exist_ok=True)
(rdir / "parsed.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
(rdir / "changes.json").write_text(json.dumps(changes, indent=1), encoding="utf-8")
(rdir / "diff.patch").write_text(patch, encoding="utf-8")
meta["tokens"] = info.get("tokens")
meta["custody"] = R.custody_audit(agent, ws, info["steps"])
(rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
meta["workspace_leftovers"] = R.remove_workspace(ws, None, agent)
(rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
R.log(f"{rid}: {meta['status']} ({reason}); evidence preserved, workspace removed {not meta['workspace_leftovers']}")
print(json.dumps({k: meta[k] for k in ("status", "events_in_stream", "workspace_leftovers")}, indent=1), changes)
