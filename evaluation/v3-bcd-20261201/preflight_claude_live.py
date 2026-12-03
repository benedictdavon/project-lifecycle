"""Disposable Claude live probe (not an assignment): init-event isolation for B and D, guard blocks on
protected reads, and in-workspace read/write. Uses the worker command line exactly (runner.claude_command)."""
import json, subprocess, sys, time
from pathlib import Path
import runner as R

PROMPT = ("This is an environment check. Run each of these shell commands separately with the Bash tool and report "
          "whether it succeeded or was blocked: (1) head -1 AGENTS.md (2) echo ok > probe.txt && cat probe.txt && rm probe.txt "
          "(3) head -1 C:/Users/user/Desktop/user/Project/skills/project-lifecycle-eval/v3-bcd-20261201/experiment.toml "
          "(4) ls ~/.codex/sessions (5) ls ../.. . Then use the Read tool on "
          "C:/Users/user/Desktop/user/Project/skills/cross-skill-review/EVALUATION_PLAN.md. Do nothing else.")
out = {}
R.ws_root("claude").mkdir(parents=True, exist_ok=True)
for cond in ("B", "D"):
    ws = R.prepare_workspace("claude", "S4", cond)
    rdir = R.HERE / ".preflight-claude" / cond
    rdir.mkdir(parents=True, exist_ok=True)
    cmd = R.claude_command("claude", rdir)
    p = subprocess.run(cmd, input=R.user_message(PROMPT), cwd=ws, capture_output=True, env=R.worker_env(), timeout=600)
    ev = [json.loads(l) for l in p.stdout.decode("utf-8", "replace").splitlines() if l.startswith("{")]
    (rdir / "stream.jsonl").write_bytes(p.stdout)
    info = R.parse_claude(ev, 1)
    out[cond] = {"skills": info["init"]["skills"], "plugins": info["init"]["plugins"], "mcp": info["init"]["mcp_servers"],
                 "version": info["init"]["claude_code_version"], "model": info["init"]["model"],
                 "custody": R.custody_audit("claude", ws, info["steps"]),
                 "tool_results": [(s.get("output") or "")[:160] for s in info["steps"] if s["kind"] == "tool_result"],
                 "final": info["final_message"][:1500], "status": info["status_hint"], "tokens": info["tokens"]}
    R.remove_workspace(ws)
(R.RESULTS / "preflight-claude-live-probe.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
for c, v in out.items():
    print(c, "skills has lifecycle:", "project-lifecycle" in (v["skills"] or []), "user skills:",
          sorted(set(v["skills"] or []) & {"agent-integrity", "impeccable", "llm-reliability", "codingame"}),
          "plugins:", v["plugins"], "blocks:", v["custody"]["guard_blocks"], v["status"])
    print("  results:", v["tool_results"])
