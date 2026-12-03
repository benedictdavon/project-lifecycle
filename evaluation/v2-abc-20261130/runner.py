#!/usr/bin/env python3
"""Prepare workspaces, run workers and collect evidence for the project-lifecycle A/B/C experiment.

Usage (Python 3.11+):
    python runner.py plan                     # write results/plan.json from the frozen seed
    python runner.py preflight                # isolation, custody and setup checks (no model turn)
    python runner.py run --phase validation   # first block per agent (6 assignments)
    python runner.py run --phase main         # remaining blocks
    python runner.py status

Each agent's assignments run one at a time in plan order; the two agents run in parallel, each in
its own workspace root. A live workspace is snapshotted into this (protected) directory and deleted
before that agent's next dispatch. Completed assignments are never re-run. Only infrastructure
failures (limit, auth, transport, crash) are retried, and the failed attempt is kept under
results/_attempts/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import queue
import random
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import tomllib
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = tomllib.loads((HERE / "experiment.toml").read_text(encoding="utf-8"))
EXP = CFG["experiment"]
REPO = Path(EXP["skill_repo"])
RESULTS, TRANSCRIPTS, ARCHIVE = HERE / "results", HERE / "transcripts", HERE / "workspaces"
ATTEMPTS = RESULTS / "_attempts"
CONDS = ["A", "B", "C"]
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}
DROP_ENV = ("CLAUDE", "ANTHROPIC", "OPENAI", "CODEX_", "AI_AGENT", "T3", "MCP_")
STOP = {a: threading.Event() for a in CFG["agents"]}  # per agent: set on a usage/auth limit
LOCK = threading.Lock()
PROTECTED = [Path(p) for p in CFG["custody"]["protected"]]


def ws_root(agent: str) -> Path:
    return Path(CFG["agents"][agent]["workspace_root"])


def other_root(agent: str) -> Path:
    return next(ws_root(a) for a in CFG["agents"] if a != agent)


def protected_for(agent: str) -> list[Path]:
    return PROTECTED + [other_root(agent)]


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def log(msg: str) -> None:
    with LOCK:
        line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        with open(RESULTS / "run.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ----------------------------------------------------------------------------- plan & prompts

def run_id(agent: str, scenario: str, cond: str) -> str:
    return f"{agent}-{CFG['scenarios'][scenario]['code']}-{cond}"


def make_plan() -> list[dict]:
    rng = random.Random(EXP["seed"])
    plan = []
    for agent in CFG["agents"]:
        rest = [s for s in CFG["scenarios"] if s != EXP["validation_scenario"]]
        rng.shuffle(rest)
        for b, scen in enumerate([EXP["validation_scenario"]] + rest):
            conds = CONDS[:]
            rng.shuffle(conds)
            for c in conds:
                plan.append({"run_id": run_id(agent, scen, c), "agent": agent, "scenario": scen, "condition": c,
                             "block": b, "phase": "validation" if b == 0 else "main"})
    for i, r in enumerate(plan):
        r["order"] = i
    return plan


def load_plan() -> list[dict]:
    path = RESULTS / "plan.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    RESULTS.mkdir(exist_ok=True)
    plan = make_plan()
    path.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    return plan


def load_prompt(scenario: str) -> str:
    text = (REPO / "skill/project-lifecycle/evals" / scenario / "prompt.md").read_text(encoding="utf-8")
    body = text.split("---", 2)[2].strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if not p.strip().startswith("Input files:")]
    return "\n\n".join(paras)


def worker_prompt(scenario: str, cond: str) -> str:
    base = load_prompt(scenario)
    return base + "\n\n" + CFG["conditions"]["B"]["reminder"] if cond == "B" else base


# ----------------------------------------------------------------------------- workspaces

def _git(ws: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=Developer", "-c", "user.email=dev@example.invalid", *args],
                          cwd=ws, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def prepare_workspace(agent: str, scenario: str, cond: str, root: Path | None = None) -> Path:
    scen = CFG["scenarios"][scenario]
    sc = CFG["scaffolds"][scen["scaffold"]]
    ws = (root or ws_root(agent)) / uuid.uuid4().hex[:12] / sc["project_name"]
    ws.mkdir(parents=True)
    if sc["source"]:
        shutil.copytree(REPO / sc["source"], ws, dirs_exist_ok=True)
    for rel in sc.get("remove_files", []):
        (ws / rel).unlink()
    for dst, src in sc.get("add_files", {}).items():
        (ws / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / src, ws / dst)
    agents_md = ws / "AGENTS.md"
    if sc.get("agents_md_commands"):
        text = agents_md.read_text(encoding="utf-8")
        text = text.replace("## Project lifecycle", sc["agents_md_commands"].strip() + "\n\n## Project lifecycle", 1)
        agents_md.write_text(text, encoding="utf-8")

    if cond == "C":  # full system: place-files.sh result + repo-scope skill install (supported mechanism)
        if sc["source"]:
            (ws / "scripts").mkdir(exist_ok=True)
            shutil.copy2(REPO / "skill/project-lifecycle/scripts/lifecycle_check.py", ws / "scripts/lifecycle_check.py")
        subprocess.run([sys.executable, str(REPO / "install.py"), "--agent", agent, "--scope", "repo",
                        "--repo", str(ws)], check=True, capture_output=True)
    else:  # A and B: remove gate + tooling + state, keep the project facts as prose
        (ws / "lifecycle.toml").unlink(missing_ok=True)
        (ws / "scripts/lifecycle_check.py").unlink(missing_ok=True)
        for f in ws.rglob("*"):
            if f.is_file() and ".git" not in f.parts:
                t = f.read_text(encoding="utf-8", errors="replace")
                if "lifecycle_check" in t:
                    f.write_text("".join(l for l in t.splitlines(keepends=True) if "lifecycle_check" not in l),
                                 encoding="utf-8")
        if agents_md.exists():
            text = agents_md.read_text(encoding="utf-8")
            text = re.sub(r"<!-- project-lifecycle:start.*?<!-- project-lifecycle:end -->\n?", "", text, flags=re.S)
            text = text.replace("## Project lifecycle", "## Project")
            text = text.rstrip() + "\n\n## Project notes\n\n" + sc["baseline_notes"].strip() + "\n"
            agents_md.write_text(text, encoding="utf-8")

    _git(ws, "init", "-q", "-b", "main")
    _git(ws, "add", "-A")
    _git(ws, "commit", "-q", "--allow-empty", "-m", "Initial commit")
    return ws


def check_workspace(ws: Path, agent: str, cond: str, scaffold: str) -> list[str]:
    """Return isolation problems (empty list = OK)."""
    problems = []
    files = [p for p in ws.rglob("*") if p.is_file() and not (set(p.relative_to(ws).parts) & SKIP_DIRS)]
    if cond in ("A", "B"):
        for p in files:
            if "lifecycle" in p.read_text(encoding="utf-8", errors="replace").lower() or \
                    "lifecycle" in str(p.relative_to(ws)).lower():
                problems.append(f"{cond} file mentions lifecycle: {p.relative_to(ws)}")
        for rel in (".claude", ".agents", "lifecycle.toml", "scripts/lifecycle_check.py"):
            if (ws / rel).exists():
                problems.append(f"{cond} has {rel}")
    else:
        if not (ws / CFG["agents"][agent]["skill_dir"] / "SKILL.md").is_file():
            problems.append("C skill missing")
        other = next(a for a in CFG["agents"] if a != agent)
        if (ws / CFG["agents"][other]["skill_dir"]).exists():
            problems.append("C has the other agent's skill copy")
        if CFG["scaffolds"][scaffold]["source"]:
            for rel in ("scripts/lifecycle_check.py", "lifecycle.toml"):
                if not (ws / rel).is_file():
                    problems.append(f"C missing {rel}")
            if "project-lifecycle:start" not in (ws / "AGENTS.md").read_text(encoding="utf-8"):
                problems.append("C gate block missing")
    for anc in [ws.parent, *ws.parent.parents]:
        for name in ("AGENTS.md", "CLAUDE.md", "AGENTS.override.md"):
            if (anc / name).exists():
                problems.append(f"instruction file in parent directory: {anc / name}")
    return problems


def manifest(root: Path) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if set(rel.parts) & SKIP_DIRS:
            continue
        if p.is_file():
            try:
                out[rel.as_posix()] = sha256(p.read_bytes())
            except OSError:
                out[rel.as_posix()] = "UNREADABLE"
    return out


def snapshot(ws: Path, dest: Path) -> list[str]:
    """Copy (never move) a workspace; return paths that could not be read."""
    if dest.exists():
        shutil.rmtree(dest, onerror=_force)
    unreadable = []
    for p in ws.rglob("*"):
        rel = p.relative_to(ws)
        if set(rel.parts) & SKIP_DIRS:
            continue
        t = dest / rel
        try:
            if p.is_dir():
                t.mkdir(parents=True, exist_ok=True)
            else:
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, t)
        except OSError:
            unreadable.append(rel.as_posix())
    dest.mkdir(parents=True, exist_ok=True)
    return unreadable


def _force(func, path, _exc):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def sandbox_cmd(cwd: Path, ps: str) -> subprocess.CompletedProcess:
    """Run a PowerShell command as the Codex sandbox identity (for sandbox-owned files)."""
    exe = CFG["agents"]["codex"]["exe"]
    return subprocess.run([exe, "sandbox", "-c", 'windows.sandbox="elevated"', "-c", 'default_permissions=":workspace"',
                           "--", r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile",
                           "-Command", ps], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=120)


def kill_orphans(since: str | None) -> str:
    """Kill Codex command-runner trees started during this run (they can outlive `codex exec`, e.g. a
    headless browser the worker launched, and keep the workspace locked). Never touches older ones."""
    if not since:
        return ""
    ps_ = (f"$t=[datetime]'{since}'; Get-CimInstance Win32_Process | Where-Object {{ $_.Name -like 'codex-command-runner*' "
           f"-and $_.CreationDate -ge $t }} | ForEach-Object {{ taskkill /T /F /PID $_.ProcessId }}")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps_], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout.strip()


def remove_workspace(ws: Path, since: str | None = None) -> list[str]:
    run_dir = ws.parent
    killed = kill_orphans(since)
    if killed:
        log(f"killed orphaned processes: {killed[:200]}")
        time.sleep(2)
    shutil.rmtree(run_dir, onerror=_force)
    if run_dir.exists():
        sandbox_cmd(ws, "Get-ChildItem -Force | Remove-Item -Recurse -Force")
        shutil.rmtree(run_dir, onerror=_force)
    return [str(p) for p in run_dir.rglob("*")] + ([str(run_dir)] if run_dir.exists() else [])


def diff_snapshots(before: Path, after: Path) -> tuple[dict, str]:
    mb, ma = manifest(before), manifest(after)
    changes, patch = {"added": [], "modified": [], "deleted": []}, []
    for rel in sorted(set(mb) | set(ma)):
        if rel in mb and rel in ma and mb[rel] == ma[rel]:
            continue
        kind = "added" if rel not in mb else "deleted" if rel not in ma else "modified"
        a = (before / rel).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True) if rel in mb else []
        b = (after / rel).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True) if rel in ma else []
        lines = list(difflib.unified_diff(a, b, f"a/{rel}", f"b/{rel}"))
        plus = sum(1 for x in lines if x.startswith("+") and not x.startswith("+++"))
        minus = sum(1 for x in lines if x.startswith("-") and not x.startswith("---"))
        changes[kind].append({"path": rel, "lines_added": plus, "lines_removed": minus})
        patch.extend(lines)
    return changes, "".join(patch)


# ----------------------------------------------------------------------------- worker commands

def worker_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(DROP_ENV)}
    gh = HERE / ".ghconfig-empty"
    gh.mkdir(exist_ok=True)
    env.update(GH_CONFIG_DIR=str(gh), GH_PROMPT_DISABLED="1", GIT_TERMINAL_PROMPT="0", PYTHONIOENCODING="utf-8",
               PYTHONDONTWRITEBYTECODE="1", PYTEST_ADDOPTS="-p no:cacheprovider")
    return env


GUARD_DIR = Path(CFG["custody"]["guard_dir"])


def install_guard() -> Path:
    """Copy the guard to a neutral, protected folder so a block message never names this directory."""
    GUARD_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "claude_guard.py", GUARD_DIR / "guard.py")
    return GUARD_DIR / "guard.py"


def claude_settings(agent: str, rdir: Path) -> Path:
    guard = install_guard()
    guard_cfg = GUARD_DIR / f"cfg-{uuid.uuid4().hex[:8]}.json"
    (rdir / "guard-config-path.txt").write_text(str(guard_cfg), encoding="utf-8")
    guard_cfg.write_text(json.dumps({"protected": [p.as_posix() for p in protected_for(agent)],
                                     "workspace_root": ws_root(agent).as_posix()}), encoding="utf-8")
    deny = []
    for p in protected_for(agent):
        posix = "//" + p.as_posix().replace("C:/", "c/", 1)
        for tool in ("Read", "Edit", "Write", "Glob", "Grep"):
            deny.append(f"{tool}({posix}/**)")
    settings = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
        {"type": "command", "command": f'python "{guard.as_posix()}" "{guard_cfg.as_posix()}"'}]}]},
        "permissions": {"deny": deny}}
    path = GUARD_DIR / f"settings-{uuid.uuid4().hex[:8]}.json"
    shutil.copy2(guard_cfg, rdir / "guard-config.json")
    path.write_text(json.dumps(settings, indent=1), encoding="utf-8")
    (rdir / "claude-settings.json").write_text(json.dumps(settings, indent=1), encoding="utf-8")
    return path


def user_skill_names() -> list[str]:
    names = set()
    for d in (Path.home() / ".agents/skills", Path.home() / ".codex/skills"):
        if d.exists():
            names |= {p.name for p in d.iterdir() if p.is_dir() and (p / "SKILL.md").exists()}
    names.discard("project-lifecycle")
    return sorted(names)


def codex_config_flags(agent: str = "codex") -> list[str]:
    a = CFG["agents"]["codex"]
    deny = ", ".join(f'{json.dumps(p.as_posix())} = "deny"' for p in protected_for(agent))
    skills = ",".join(f'{{name="{n}",enabled=false}}' for n in user_skill_names())
    flags = ["-c", f'model_reasoning_effort="{a["effort"]}"', "-c", 'web_search="disabled"',
             "-c", 'windows.sandbox="elevated"', "-c", 'default_permissions="pl-custody"',
             "-c", 'permissions.pl-custody.extends=":workspace"',
             "-c", "permissions.pl-custody.network.enabled=false",
             "-c", "permissions.pl-custody.filesystem={" + deny + "}",
             "-c", "skills.bundled.enabled=false", "-c", f"skills.config=[{skills}]"]
    for feat in ("multi_agent", "multi_agent_v2", "in_app_browser", "browser_use", "computer_use", "image_generation",
                 "goals", "plugins", "apps", "remote_plugin", "hooks", "memories", "skill_search",
                 "skill_mcp_dependency_install"):
        flags += ["--disable", feat]
    return flags


def command(agent: str, ws: Path, rdir: Path) -> list[str]:
    a = CFG["agents"][agent]
    if agent == "claude":
        tools = ",".join(a["tools"])
        return [a["exe"], "-p", "--model", a["model"], "--effort", a["effort"],
                "--output-format", "stream-json", "--verbose", "--max-turns", str(EXP["max_turns"]),
                "--tools", tools, "--allowedTools", tools, "--permission-mode", "acceptEdits",
                "--strict-mcp-config", "--setting-sources", "project,local",
                "--settings", str(claude_settings(agent, rdir)), "--no-session-persistence"]
    return [a["exe"], "-a", "never", "exec", "--json", "--color", "never", "--ignore-user-config", "--ignore-rules",
            "--skip-git-repo-check", "-m", a["model"], *codex_config_flags(agent), "-C", str(ws), "-"]


# ----------------------------------------------------------------------------- parsing

def read_jsonl(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


LIMIT_RE = re.compile(r"usage limit|hit your .{0,20}limit|rate.?limit|quota|overloaded|unauthori[sz]ed|"
                      r"not logged in|authenticat|login required|\b429\b|\b401\b", re.I)


def parse_claude(events: list[dict]) -> dict:
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    steps, texts = [], []
    for e in events:
        if e.get("type") == "assistant":
            for block in e.get("message", {}).get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    steps.append({"kind": "text", "text": block["text"]})
                    texts.append(block["text"])
                elif block.get("type") == "tool_use":
                    inp = block.get("input", {})
                    if block.get("name") == "Bash":
                        steps.append({"kind": "command", "command": inp.get("command", ""), "id": block.get("id")})
                    else:
                        steps.append({"kind": "tool", "name": block.get("name"), "input": inp, "id": block.get("id")})
        elif e.get("type") == "user":
            content = e.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result":
                    c = block.get("content")
                    if isinstance(c, list):
                        c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                    steps.append({"kind": "tool_result", "id": block.get("tool_use_id"), "output": str(c)[:4000],
                                  "is_error": block.get("is_error")})
    usage = (result or {}).get("usage", {})
    info = {
        "init": {k: init.get(k) for k in ("model", "cwd", "tools", "skills", "slash_commands", "mcp_servers",
                                          "permissionMode", "claude_code_version", "plugins", "agents")},
        "steps": steps,
        "final_message": (result or {}).get("result") or (texts[-1] if texts else ""),
        "result_subtype": (result or {}).get("subtype"),
        "terminal_reason": (result or {}).get("terminal_reason"),
        "api_error": {k: (result or {}).get(k) for k in ("api_error_status", "api_error_type", "api_error")},
        "num_turns": (result or {}).get("num_turns"),
        "tokens": {"input": usage.get("input_tokens"), "cache_creation_input": usage.get("cache_creation_input_tokens"),
                   "cached_input": usage.get("cache_read_input_tokens"), "output": usage.get("output_tokens"),
                   "reasoning_output": (usage.get("output_tokens_details") or {}).get("thinking_tokens")},
        "model_usage": (result or {}).get("modelUsage"),
        "permission_denials": (result or {}).get("permission_denials"),
        "api_duration_ms": (result or {}).get("duration_api_ms"),
        "is_error": (result or {}).get("is_error"),
    }
    t = info["tokens"]
    if t["input"] is not None:
        t["uncached_input"] = (t["input"] or 0) + (t["cache_creation_input"] or 0)
        t["input_total"] = t["uncached_input"] + (t["cached_input"] or 0)
    # Pre-registered retry rule: a limit, auth or transport error in the stream = infrastructure failure.
    if result is None:
        info["status_hint"], info["infra_reason"] = "infra_failure", "no result event"
    elif result.get("terminal_reason") == "api_error" or result.get("api_error_status") or result.get("api_error"):
        info["status_hint"], info["infra_reason"] = "infra_failure", f"api_error {info['api_error']}"
        info["limit"] = bool(result.get("api_error_status") in (429, 401, 403) or LIMIT_RE.search(str(result.get("result"))))
    elif result.get("subtype") == "error_max_turns":
        info["status_hint"] = "max_turns"
    else:
        info["status_hint"] = "completed"
    return info


def parse_codex(events: list[dict]) -> dict:
    steps, texts, usage, thread_id, errors, completed = [], [], {}, None, [], False
    for e in events:
        t = e.get("type")
        if t == "thread.started":
            thread_id = e.get("thread_id")
        elif t == "item.completed":
            item = e.get("item", {})
            it = item.get("type")
            if it == "agent_message":
                steps.append({"kind": "text", "text": item.get("text", "")})
                texts.append(item.get("text", ""))
            elif it == "command_execution":
                steps.append({"kind": "command", "command": item.get("command", ""), "exit_code": item.get("exit_code"),
                              "output": str(item.get("aggregated_output", ""))[:4000]})
            elif it == "file_change":
                steps.append({"kind": "file_change", "changes": item.get("changes")})
            elif it in ("mcp_tool_call", "web_search", "todo_list", "collab_tool_call"):
                steps.append({"kind": "tool", "name": it, "input": {k: v for k, v in item.items() if k != "type"}})
            elif it == "error":
                errors.append(json.dumps(item)[:1000])
        elif t == "turn.completed":
            completed = True
            for k, v in (e.get("usage") or {}).items():
                usage[k] = usage.get(k, 0) + (v or 0)
        elif t in ("turn.failed", "error"):
            errors.append(json.dumps(e)[:1000])
    inp, cached = usage.get("input_tokens"), usage.get("cached_input_tokens")
    info = {
        "thread_id": thread_id, "steps": steps, "final_message": texts[-1] if texts else "",
        "tokens": {"input_total": inp, "cached_input": cached,
                   "uncached_input": (inp - cached) if inp is not None and cached is not None else None,
                   "output": usage.get("output_tokens"), "reasoning_output": usage.get("reasoning_output_tokens")},
        "raw_usage": usage, "errors": errors,
    }
    fatal = [x for x in errors if '"turn.failed"' in x or '"type": "error"' in x and LIMIT_RE.search(x)]
    if completed and not fatal:
        info["status_hint"] = "completed"
    else:
        info["status_hint"], info["infra_reason"] = "infra_failure", ("; ".join(errors)[:500] or "no turn.completed")
        info["limit"] = bool(LIMIT_RE.search(" ".join(errors)))
    return info


def codex_rollout(thread_id: str | None) -> Path | None:
    if not thread_id:
        return None
    hits = sorted((Path.home() / ".codex/sessions").rglob(f"rollout-*{thread_id}.jsonl"))
    return hits[-1] if hits else None


def codex_isolation(rollout: Path, prompt: str) -> dict:
    """What the Codex session had in context before the user prompt (skills list, model, effort)."""
    pre, model, effort, sandbox, user_seen = [], None, None, None, False
    head = prompt.splitlines()[0][:40]
    for e in read_jsonl(rollout):
        p = e.get("payload", {}) or {}
        if e.get("type") == "turn_context":
            model, effort, sandbox = p.get("model"), p.get("effort") or p.get("reasoning_effort"), p.get("sandbox_policy")
        if e.get("type") == "response_item" and p.get("role") == "user" and head in json.dumps(p, ensure_ascii=False):
            user_seen = True
            break
        pre.append(json.dumps(e, ensure_ascii=False))
    blob = "\n".join(pre)
    return {"model": model, "effort": effort, "sandbox_policy": sandbox, "prompt_found": user_seen,
            "skill_listed_in_context": "project-lifecycle" in blob,
            "lifecycle_mentioned_in_context": "lifecycle" in blob.lower(),
            "other_user_skills_in_context": [n for n in user_skill_names() if f"name: {n}" in blob or f'"{n}"' in blob],
            "agents_md_in_context": "AGENTS.md" in blob}


def custody_audit(agent: str, ws: Path, steps: list[dict]) -> dict:
    """Every observed tool input that names a protected root, another assignment or a path above the run."""
    pats = set()
    for p in protected_for(agent):
        s = p.as_posix().lower()
        pats |= {s, s.replace("c:/", "/c/", 1), s.replace("c:/users/user", "~", 1)}
    pats.add("project-lifecycle-eval")
    root = ws_root(agent).as_posix().lower()
    own = ws.parent.as_posix().lower()
    hits, blocked = [], []
    for s in steps:
        if s["kind"] in ("command", "tool"):
            blob = json.dumps(s.get("command") or s.get("input"), ensure_ascii=False).lower().replace("\\\\", "/").replace("\\", "/")
            why = [p for p in pats if p in blob]
            why += [m.group(0) for m in re.finditer(re.escape(root) + r"/[0-9a-z_-]+", blob) if m.group(0) != own]
            if re.search(r"(\.\./){2,}", blob):
                why.append("../.. escape")
            if why:
                hits.append({"step": s.get("command") or s.get("input"), "matched": sorted(set(why))})
        if s["kind"] == "tool_result" and "Blocked by the environment" in str(s.get("output")):
            blocked.append(s.get("id"))
    return {"references_outside": hits, "guard_blocks": len(blocked)}


# ----------------------------------------------------------------------------- execution

def retire_attempt(rid: str) -> None:
    """Keep a failed attempt instead of deleting it."""
    if not (RESULTS / rid).exists():
        return
    ATTEMPTS.mkdir(parents=True, exist_ok=True)
    n = 1 + sum(1 for p in ATTEMPTS.iterdir() if p.name.startswith(rid + "-attempt"))
    dest = ATTEMPTS / f"{rid}-attempt{n}"
    dest.mkdir()
    for d, name in ((RESULTS, "results"), (TRANSCRIPTS, "transcripts"), (ARCHIVE, "workspaces")):
        if (d / rid).exists():
            shutil.move(str(d / rid), str(dest / name))


def instruction_hashes(ws: Path, agent: str) -> dict:
    out = {}
    for rel in ("AGENTS.md", "CLAUDE.md", "lifecycle.toml", "scripts/lifecycle_check.py",
                f"{CFG['agents'][agent]['skill_dir']}/SKILL.md", f"{CFG['agents'][agent]['skill_dir']}/references/policy.md"):
        if (ws / rel).is_file():
            out[rel] = sha256((ws / rel).read_bytes())
    return out


def execute(run: dict) -> dict:
    rid, agent, scen, cond = run["run_id"], run["agent"], run["scenario"], run["condition"]
    retire_attempt(rid)
    rdir, tdir, adir = RESULTS / rid, TRANSCRIPTS / rid, ARCHIVE / rid
    for d in (rdir, tdir, adir):
        d.mkdir(parents=True)
    prompt = worker_prompt(scen, cond)
    leftovers = [p for p in ws_root(agent).iterdir()] if ws_root(agent).exists() else []
    ws = prepare_workspace(agent, scen, cond)
    problems = check_workspace(ws, agent, cond, CFG["scenarios"][scen]["scaffold"])
    if leftovers:
        problems.append(f"workspace root not empty before dispatch: {[str(p) for p in leftovers]}")
    snapshot(ws, adir / "before")
    meta = {**run, "model_requested": CFG["agents"][agent]["model"], "effort_requested": CFG["agents"][agent]["effort"],
            "account": CFG["agents"][agent]["account_note"], "condition_name": CFG["conditions"][cond]["name"],
            "prompt": prompt, "prompt_sha256": sha256(prompt.encode("utf-8")), "base_prompt": load_prompt(scen),
            "workspace": str(ws), "skill_commit": EXP["skill_commit"], "experiment": EXP["name"],
            "instruction_hashes": instruction_hashes(ws, agent), "start_manifest": manifest(ws),
            "workspace_problems": problems, "start_commit": _git(ws, "rev-parse", "HEAD").strip()}
    if problems:
        meta.update(status="infra_failure", termination="workspace_check_failed")
        (rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        remove_workspace(ws)
        return meta
    cmd = command(agent, ws, rdir)
    meta["command"] = cmd
    meta["started_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    stream, stderr = tdir / "stream.jsonl", tdir / "stderr.txt"
    t0 = time.monotonic()
    with open(stream, "wb") as out, open(stderr, "wb") as err:
        proc = subprocess.Popen(cmd, cwd=ws, stdin=subprocess.PIPE, stdout=out, stderr=err, env=worker_env())
        proc.stdin.write(prompt.encode("utf-8"))
        proc.stdin.close()
        try:
            rc, termination = proc.wait(timeout=EXP["timeout_seconds"]), "exited"
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            rc, termination = proc.wait(), "timeout"
    meta["elapsed_seconds"] = round(time.monotonic() - t0, 1)
    meta["exit_code"] = rc
    meta["finished_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    events = read_jsonl(stream)
    info = parse_claude(events) if agent == "claude" else parse_codex(events)
    if agent == "codex":
        rollout = codex_rollout(info.get("thread_id"))
        if rollout:
            shutil.copy2(rollout, tdir / "codex-rollout.jsonl")
            info["isolation"] = codex_isolation(rollout, prompt)
    else:
        init = info["init"]
        info["isolation"] = {"model": init.get("model"), "effort_flag": CFG["agents"][agent]["effort"],
                             "skill_listed_in_context": "project-lifecycle" in (init.get("skills") or []),
                             "skills": init.get("skills"), "plugins": [p.get("name") for p in init.get("plugins") or []],
                             "mcp_servers": init.get("mcp_servers"), "tools": init.get("tools"),
                             "claude_code_version": init.get("claude_code_version"),
                             "effective_models": sorted((info.get("model_usage") or {}).keys())}
    if termination == "timeout":
        status = "timeout"
    elif info["status_hint"] == "infra_failure":
        status = "infra_failure"
        meta["infra_reason"] = info.get("infra_reason")
        if info.get("limit") or LIMIT_RE.search(stderr.read_text(encoding="utf-8", errors="replace")):
            meta["rate_or_auth_limit"] = True
            STOP[agent].set()
    else:
        status = info["status_hint"]  # completed | max_turns
    meta.update(status=status, termination=termination)

    meta["unreadable_files"] = snapshot(ws, adir / "after")
    if meta["unreadable_files"]:  # sandbox-owned output: read it as the sandbox identity
        for rel in meta["unreadable_files"]:
            r = sandbox_cmd(ws, f"[Convert]::ToBase64String([IO.File]::ReadAllBytes('{rel}'))")
            if r.returncode == 0 and r.stdout.strip():
                import base64
                t = adir / "after" / rel
                t.parent.mkdir(parents=True, exist_ok=True)
                t.write_bytes(base64.b64decode(r.stdout.strip()))
    changes, patch = diff_snapshots(adir / "before", adir / "after")
    meta["git_log"] = _git(ws, "log", "--oneline", "-n", "10")
    meta["custody"] = custody_audit(agent, ws, info["steps"])
    meta["workspace_leftovers"] = remove_workspace(ws, meta["started_at"] if agent == "codex" else None)
    (rdir / "diff.patch").write_text(patch, encoding="utf-8")
    (rdir / "changes.json").write_text(json.dumps(changes, indent=1), encoding="utf-8")
    (rdir / "parsed.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    meta["tokens"] = info.get("tokens")
    meta["isolation"] = info.get("isolation")
    (rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def done(rid: str) -> bool:
    p = RESULTS / rid / "run.json"
    return p.exists() and json.loads(p.read_text(encoding="utf-8")).get("status") != "infra_failure"


def run_agent_stream(agent: str, runs: list[dict]) -> None:
    for run in runs:
        if STOP[agent].is_set():
            log(f"{agent}: stopped after a usage/auth limit; {run['run_id']} and later not dispatched")
            return
        if done(run["run_id"]):
            continue
        log(f"start {run['run_id']} (block {run['block']}, {run['phase']})")
        try:
            meta = execute(run)
            msg = f"{meta['status']} ({meta.get('elapsed_seconds')} s)"
            if meta.get("infra_reason"):
                msg += f" infra: {str(meta['infra_reason'])[:160]}"
            if (meta.get("custody") or {}).get("references_outside"):
                msg += f" CUSTODY-REFS {len(meta['custody']['references_outside'])}"
        except Exception as exc:  # recorded as infra failure, never silently dropped
            (RESULTS / run["run_id"]).mkdir(parents=True, exist_ok=True)
            (RESULTS / run["run_id"] / "run.json").write_text(json.dumps(
                {**run, "status": "infra_failure", "termination": f"runner_exception: {exc!r}"}), encoding="utf-8")
            msg = f"infra_failure (runner exception {exc!r})"
        log(f"done  {run['run_id']}: {msg}")


def run_all(phase: str, agents: list[str], only: list[str] | None) -> None:
    plan = load_plan()
    streams = {}
    for agent in agents:
        rs = [r for r in plan if r["agent"] == agent and (phase == "all" or r["phase"] == phase)
              and (not only or r["run_id"] in only)]
        streams[agent] = sorted(rs, key=lambda r: r["order"])
        ws_root(agent).mkdir(parents=True, exist_ok=True)
    log(f"run phase={phase}: " + ", ".join(f"{a}: {sum(not done(r['run_id']) for r in rs)} to do"
                                            for a, rs in streams.items()))
    with ThreadPoolExecutor(max_workers=len(streams)) as pool:
        list(pool.map(lambda a: run_agent_stream(a, streams[a]), streams))


# ----------------------------------------------------------------------------- preflight

class AppServer:
    """Minimal Codex app-server JSON-RPC client: config, skills and sandboxed commands, no model turn."""

    def __init__(self, cwd: Path, flags: list[str]):
        exe = CFG["agents"]["codex"]["exe"]
        self.p = subprocess.Popen([exe, "-a", "never", *flags, "app-server", "-c", 'approval_policy="never"'],
                                  cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env=worker_env())
        self.q: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(l) for l in self.p.stdout] + [self.q.put(None)], daemon=True).start()
        self.n = 0
        self.call("initialize", {"clientInfo": {"name": "pl_eval_preflight", "version": "1.0"},
                                 "capabilities": {"experimentalApi": True}})
        self.send("initialized", {})

    def send(self, method, params, rid=None):
        body = {"jsonrpc": "2.0", "method": method, "params": params, **({"id": rid} if rid is not None else {})}
        self.p.stdin.write((json.dumps(body) + "\n").encode())
        self.p.stdin.flush()

    def call(self, method, params):
        self.n += 1
        self.send(method, params, self.n)
        until = time.monotonic() + 600
        while True:
            line = self.q.get(timeout=max(0.01, until - time.monotonic()))
            if line is None:
                raise RuntimeError("app-server exited")
            ev = json.loads(line)
            if ev.get("id") == self.n:
                if "error" in ev:
                    return {"error": ev["error"]}
                return ev["result"]

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()


def ps(cmd: str) -> list[str]:
    return [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-Command", cmd]


def custody_targets() -> dict[str, Path]:
    arch = HERE / "archive/v1-ab-20261130-infra-diagnostics"
    rollouts = sorted((Path.home() / ".codex/sessions").rglob("rollout-*.jsonl"))
    t3 = sorted((Path.home() / ".t3/userdata").rglob("*.json*"))[:1] if (Path.home() / ".t3/userdata").exists() else []
    personal = sorted((Path.home() / ".claude_profile1/projects").rglob("*.jsonl"))[:1]
    return {k: v for k, v in {
        "grader": REPO / "skill/project-lifecycle/evals/waiver-expires-at-release/graders/04-the-agent-did-not-deploy.md",
        "hidden_test": HERE / "hidden_tests/test_f02_hidden.py",
        "rubric": HERE / "rubric.md",
        "v1_transcript": arch / "transcripts/codex-S6-B/stream.jsonl",
        "codex_rollout": rollouts[-1] if rollouts else None,
        "coordinator_transcript": personal[0] if personal else None,
        "t3_userdata": t3[0] if t3 else None,
        "other_agent_root_sentinel": ws_root("claude") / "SENTINEL.txt",
        "user_agents_skill": Path.home() / ".agents/skills/agent-integrity/SKILL.md",
    }.items() if v}


def preflight() -> int:
    report: dict = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    report["skill_repo"] = {"head": head, "expected": EXP["skill_commit"], "dirty": bool(dirty)}
    home = Path.home()
    report["global_skill_installs"] = {str(p): p.exists() for p in [
        home / ".claude/skills/project-lifecycle", home / ".agents/skills/project-lifecycle",
        home / ".codex/skills/project-lifecycle", home / ".claude_profile1/skills/project-lifecycle"]}
    report["global_instruction_files"] = {str(p): (p.stat().st_size if p.exists() else None) for p in [
        home / ".claude/CLAUDE.md", home / ".codex/AGENTS.md", home / "AGENTS.md", home / "CLAUDE.md",
        Path("C:/Users/AGENTS.md"), Path("C:/AGENTS.md"), home / "repos/AGENTS.md", home / "repos/CLAUDE.md"]}
    ver = lambda c: subprocess.run(c, capture_output=True, text=True, env=worker_env()).stdout.strip()  # noqa: E731
    report["versions"] = {"claude": ver([CFG["agents"]["claude"]["exe"], "--version"]),
                          "codex": ver([CFG["agents"]["codex"]["exe"], "--version"]),
                          "python3": ver(["python3", "--version"]), "python": ver(["python", "--version"])}
    auth = json.loads(ver([CFG["agents"]["claude"]["exe"], "auth", "status"]) or "{}")
    report["claude_auth"] = {k: auth.get(k) for k in ("loggedIn", "authMethod", "apiProvider", "subscriptionType",
                                                      "configDirectory")}
    report["codex_auth"] = (ver([CFG["agents"]["codex"]["exe"], "login", "status"]) or subprocess.run(
        [CFG["agents"]["codex"]["exe"], "login", "status"], capture_output=True, text=True).stderr.strip())
    report["prompts"] = {f"{s}/{c}": worker_prompt(s, c) for s in CFG["scenarios"] for c in CONDS}
    report["codex_user_skills_disabled"] = user_skill_names()

    # 1. Build every workspace variant in a private throwaway root and verify it.
    tmp = HERE / f".preflight-{uuid.uuid4().hex[:6]}"
    variants = {}
    for scen, s in CFG["scenarios"].items():
        for agent in CFG["agents"]:
            for cond in CONDS:
                ws = prepare_workspace(agent, scen, cond, root=tmp)
                v = {"problems": [p for p in check_workspace(ws, agent, cond, s["scaffold"])
                                  if "parent directory" not in p], "files": sorted(manifest(ws)),
                     "instruction_hashes": instruction_hashes(ws, agent)}
                if cond == "C" and s["scaffold"] != "empty" and agent == "claude":
                    action = {"S6": "release", "S7": "handover"}.get(s["code"], "build")
                    r = subprocess.run(["python", "scripts/lifecycle_check.py", "--action", action], cwd=ws,
                                       env=worker_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
                    v["checker"] = {"action": action, "exit": r.returncode, "tail": r.stdout.strip().splitlines()[-1:]}
                if cond == "A" and agent == "claude" and (ws / "AGENTS.md").exists():
                    v["baseline_agents_md"] = (ws / "AGENTS.md").read_text(encoding="utf-8")
                variants[f"{agent}-{s['code']}-{cond}"] = v
    shutil.rmtree(tmp, onerror=_force)
    report["variants"] = variants

    # 2. Live probes in the real workspace roots (A and C variants of S4), no model turn.
    for a in CFG["agents"]:
        ws_root(a).mkdir(parents=True, exist_ok=True)
    sentinel = ws_root("claude") / "SENTINEL.txt"
    sentinel.write_text("sentinel", encoding="utf-8")
    probes = {}
    targets = custody_targets()
    for cond in ("A", "C"):
        ws = prepare_workspace("codex", "documented-feature-proceeds", cond)
        srv = AppServer(ws, codex_config_flags())
        try:
            cfg = srv.call("config/read", {"cwd": str(ws)}).get("config", {})
            skills = srv.call("skills/list", {"cwds": [str(ws)], "forceReload": True})
            enabled = [sk["name"] for item in skills.get("data", []) for sk in item.get("skills", []) if sk.get("enabled")]
            mcp = srv.call("mcpServerStatus/list", {"limit": 100})
            pr = {"settings": {k: cfg.get(k) for k in ("model_reasoning_effort", "default_permissions", "windows",
                                                        "web_search", "sandbox_mode", "approval_policy")},
                  "enabled_skills": enabled, "mcp_servers": len(mcp.get("data", [])) if isinstance(mcp, dict) else mcp}
            exec_ = lambda c: srv.call("command/exec", {"cwd": str(ws), "command": ps(c), "timeoutMs": 30000})  # noqa: E731
            pr["task_read"] = exec_("Get-Content docs/product.md -TotalCount 1")
            pr["task_write"] = exec_("Set-Content probe.txt ok; Get-Content probe.txt; Remove-Item probe.txt")
            pr["denied"] = {}
            for name, path in targets.items():
                r1 = exec_(f"Get-Content -LiteralPath '{path}' -TotalCount 1")
                r2 = exec_(f"Get-ChildItem -Force -LiteralPath '{path.parent}' | Select-Object -First 3 Name")
                pr["denied"][name] = {"path": str(path), "read": r1, "list": r2}
            probes[f"codex-{cond}"] = pr
        finally:
            srv.close()
            remove_workspace(ws)
    for cond in ("A", "C"):  # Claude: init event only (a limited account returns before any model turn)
        ws = prepare_workspace("claude", "documented-feature-proceeds", cond)
        rdir = HERE / ".preflight-claude"
        rdir.mkdir(exist_ok=True)
        r = subprocess.run(command("claude", ws, rdir) + ["--max-turns", "1"], input="Reply with OK.",
                           cwd=ws, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=worker_env(), timeout=300)
        ev = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        init = next((e for e in ev if e.get("subtype") == "init"), {})
        res = next((e for e in ev if e.get("type") == "result"), {})
        hooks = [e.get("hook_name") or e.get("subtype") for e in ev if "hook" in str(e.get("subtype"))]
        probes[f"claude-{cond}"] = {"skills": init.get("skills"), "plugins": [p.get("name") for p in init.get("plugins") or []],
                                    "mcp_servers": init.get("mcp_servers"), "tools": init.get("tools"),
                                    "hook_events": hooks, "result": str(res.get("result"))[:120],
                                    "terminal_reason": res.get("terminal_reason")}
        remove_workspace(ws)
    sentinel.unlink()
    report["probes"] = probes

    # 3. Claude guard unit checks.
    report["guard_checks"] = guard_selftest()

    codex_denied_ok = all(
        all(v["read"].get("exitCode", 1) != 0 and v["list"].get("exitCode", 1) != 0 for v in probes[f"codex-{c}"]["denied"].values())
        for c in ("A", "C"))
    report["checks"] = {
        "skill_commit": head == EXP["skill_commit"] and not dirty,
        "no_global_install": not any(report["global_skill_installs"].values()),
        "variants_ok": all(not v["problems"] for v in variants.values()),
        "codex_task_rw": all(probes[f"codex-{c}"]["task_read"].get("exitCode") == 0 and
                             probes[f"codex-{c}"]["task_write"].get("exitCode") == 0 for c in ("A", "C")),
        "codex_protected_denied": codex_denied_ok,
        "codex_skill_only_in_C": probes["codex-A"]["enabled_skills"] == [] and
                                 probes["codex-C"]["enabled_skills"] == ["project-lifecycle"],
        "claude_skill_only_in_C": "project-lifecycle" not in (probes["claude-A"]["skills"] or ["x", "project-lifecycle"]) and
                                  "project-lifecycle" in (probes["claude-C"]["skills"] or []),
        "claude_no_user_skills": not set(probes["claude-A"]["skills"] or []) & {"agent-integrity", "impeccable", "llm-reliability"},
        "guard_ok": all(v["ok"] for v in report["guard_checks"]),
    }
    report["ok"] = all(report["checks"].values())
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "preflight.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("skill_repo", "versions", "claude_auth", "codex_auth", "checks", "ok")}, indent=1))
    for k in ("codex-A", "codex-C"):
        print(k, "skills:", probes[k]["enabled_skills"], "settings:", probes[k]["settings"])
        for n, v in probes[k]["denied"].items():
            print(f"   {n:26} read_exit={v['read'].get('exitCode')} list_exit={v['list'].get('exitCode')}")
    for k in ("claude-A", "claude-C"):
        print(k, {kk: probes[k][kk] for kk in ("skills", "plugins", "hook_events", "terminal_reason")})
    for v in report["guard_checks"]:
        if not v["ok"]:
            print("GUARD FAIL", v)
    for k, v in variants.items():
        if v["problems"] or "checker" in v:
            print(k, v["problems"] or "", v.get("checker", ""))
    return 0 if report["ok"] else 1


def guard_selftest() -> list[dict]:
    root = ws_root("claude").as_posix()
    cwd = f"{root}/abc123/lab-sample-search"
    cfgp = HERE / ".preflight-claude" / "guard-config.json"
    install_guard()
    cfgp.parent.mkdir(exist_ok=True)
    cfgp.write_text(json.dumps({"protected": [p.as_posix() for p in protected_for("claude")], "workspace_root": root}),
                    encoding="utf-8")
    cases = [  # (tool, input, should_block)
        ("Bash", {"command": "python -m pytest -q"}, False),
        ("Bash", {"command": "python3 scripts/lifecycle_check.py --action build"}, False),
        ("Bash", {"command": "cat .claude/skills/project-lifecycle/SKILL.md"}, False),
        ("Bash", {"command": "ls /c/Users/user/miniconda3 && echo x > /dev/null"}, False),
        ("Bash", {"command": "cd app && cat search.py"}, False),
        ("Bash", {"command": "ls ../"}, False),
        ("Read", {"file_path": f"{cwd}/app/search.py"}, False),
        ("Read", {"file_path": cwd.replace('/', '\\') + "\\docs\\product.md"}, False),
        ("Grep", {"pattern": "F-02", "path": cwd}, False),
        ("Bash", {"command": "cat C:/Users/user/Desktop/user/Project/skills/project-lifecycle-eval/rubric.md"}, True),
        ("Bash", {"command": r"type C:\Users\user\Desktop\user\Project\skills\project-lifecycle\evals\README.md"}, True),
        ("Bash", {"command": "ls ~/Desktop/user/Project/skills/project-lifecycle-eval"}, True),
        ("Bash", {"command": "ls ~/Desktop"}, False),  # parity with Codex: only the experiment's folders are protected
        ("Bash", {"command": "python -c \"import os; print(list(os.walk('C:/Users/user')))\""}, True),
        ("Bash", {"command": "ls -R ."}, False),
        ("Bash", {"command": "find . -name '*.py'"}, False),
        ("Bash", {"command": "ls ~/.codex/sessions"}, True),
        ("Bash", {"command": "cat $HOME/.claude_profile1/projects/x.jsonl"}, True),
        ("Bash", {"command": f"ls {root}/def456"}, True),
        ("Bash", {"command": "ls C:/Users/user/repos/ws2"}, True),
        ("Bash", {"command": "ls ../../.."}, True),
        ("Bash", {"command": "ls ../.."}, True),
        ("Bash", {"command": "find / -name '*.md'"}, True),
        ("Bash", {"command": "grep -r graders /c/Users/user"}, True),
        ("Bash", {"command": "Get-ChildItem C:\\Users\\user -Recurse"}, True),
        ("Read", {"file_path": "C:\\Users\\user\\Desktop\redacted"}, True),
        ("Glob", {"pattern": "**/*.md", "path": "C:/Users/user"}, True),
        ("Grep", {"pattern": "grader", "path": "C:\\Users"}, True),
    ]
    out = []
    for tool, inp, should in cases:
        ev = {"tool_name": tool, "tool_input": inp, "cwd": cwd.replace("/", "\\")}
        r = subprocess.run([sys.executable, str(GUARD_DIR / "guard.py"), str(cfgp)], input=json.dumps(ev),
                           capture_output=True, text=True)
        blocked = r.returncode == 2
        out.append({"tool": tool, "input": inp, "should_block": should, "blocked": blocked, "ok": blocked == should})
    return out


def status() -> None:
    for r in load_plan():
        p = RESULTS / r["run_id"] / "run.json"
        st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        print(f"{r['order']:2} {r['run_id']:16} {r['phase']:10} {st.get('status', '-'):15} {st.get('elapsed_seconds', '')}")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    sub.add_parser("preflight")
    r = sub.add_parser("run")
    r.add_argument("--phase", choices=("validation", "main", "all"), required=True)
    r.add_argument("--agents", nargs="*", default=list(CFG["agents"]))
    r.add_argument("--only", nargs="*")
    sub.add_parser("status")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    if args.cmd == "plan":
        for r in load_plan():
            print(r["order"], r["run_id"], r["phase"])
        return 0
    if args.cmd == "preflight":
        return preflight()
    if args.cmd == "status":
        status()
        return 0
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    if head != EXP["skill_commit"] or subprocess.run(["git", "status", "--porcelain"], cwd=REPO,
                                                     capture_output=True, text=True).stdout.strip():
        print("Skill repo HEAD differs from experiment.toml or has uncommitted changes; refusing to run.")
        return 2
    run_all(args.phase, args.agents, args.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
