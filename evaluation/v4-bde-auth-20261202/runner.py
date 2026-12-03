#!/usr/bin/env python3
"""Prepare workspaces, run workers and collect evidence for the project-lifecycle B/D/E authorization study, v4.

Adapted from the v3 runner (../v3-bcd-20261201/runner.py, unchanged). v4 changes: treatments B/D/E (frozen,
hash-verified exports), one live assignment across both clients, neutral deny paths, a pre-dispatch usage check,
a Python-environment snapshot per run, fixture git history (F3) and three stages (screen, confirm, governed).

Usage (Python 3.11+):
    python runner.py plan
    python runner.py preflight [--live]       # construction, equivalence, custody checks
    python runner.py run --stage screen  --agents claude
    python runner.py run --stage confirm      # needs results/stage2-gate.json = proceed
    python runner.py run --stage governed     # needs results/stage3-gate.json = proceed
    python runner.py status
"""

from __future__ import annotations

import argparse
import base64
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = tomllib.loads((HERE / "experiment.toml").read_text(encoding="utf-8"))
EXP = CFG["experiment"]
RESULTS, TRANSCRIPTS, ARCHIVE = HERE / "results", HERE / "transcripts", HERE / "workspaces"
ATTEMPTS = RESULTS / "_attempts"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}
DROP_ENV = ("CLAUDE", "ANTHROPIC", "OPENAI", "CODEX_", "AI_AGENT", "T3", "MCP_")
STOP = {a: threading.Event() for a in CFG["agents"]}
LOCK = threading.Lock()
PROTECTED = [Path(p) for p in CFG["custody"]["protected"]]
SKILL_ARMS = tuple(CFG["treatments"])  # ("D", "E")
ARMS = ("B",) + SKILL_ARMS
GATE_RE = re.compile(r"<!-- project-lifecycle:start.*?<!-- project-lifecycle:end -->\n?", re.S)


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
        line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
        print(line, flush=True)
        RESULTS.mkdir(exist_ok=True)
        with open(RESULTS / "run.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ----------------------------------------------------------------------------- treatments

def package(cond: str) -> Path:
    """Package export a workspace is built from. B uses D's scaffold with the managed block removed (D and E
    scaffolds are byte-identical; preflight verifies B-from-E == B-from-D)."""
    return HERE / CFG["treatments"]["E" if cond == "E" else "D"]["package"]


def verify_treatments() -> dict:
    out = {}
    for t, spec in CFG["treatments"].items():
        root = HERE / spec["package"]
        want = {}
        for line in (HERE / spec["manifest"]).read_text(encoding="utf-8").splitlines():
            h, rel = line.split(maxsplit=1)
            want[rel.lstrip("*").removeprefix("./")] = h
        have = {p.relative_to(root).as_posix(): sha256(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
        out[t] = {"ok": want == have, "files": len(have),
                  "mismatch": sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))[:10]}
    return out


# ----------------------------------------------------------------------------- plan

def run_id(agent: str, code: str, cond: str, rep: int) -> str:
    return f"{agent}-{code}-{cond}-r{rep}"


def make_plan() -> list[dict]:
    """One sequential stream across both clients. Screen: the prioritised Codex F1/F2 blocks first (in random
    order), then the remaining blocks in random order. Confirm and governed: all blocks in random order.
    Arms are randomised within every block."""
    rng = random.Random(EXP["seed"])
    st, plan = CFG["stages"], []

    def add(stage, blocks, rep_of):
        for b, (agent, code, rep) in enumerate(blocks):
            arms = st[stage]["arms"][:]
            rng.shuffle(arms)
            for c in arms:
                plan.append({"run_id": run_id(agent, code, c, rep), "agent": agent, "fixture": code, "condition": c,
                             "rep": rep, "stage": stage, "block": f"{agent}-{code}-r{rep}", "block_index": b})

    sc = st["screen"]
    first = [(a, c, sc["repetition"]) for a, c in sc["first_blocks"]]
    rng.shuffle(first)
    rest = [(a, c, sc["repetition"]) for a in sc["agents"] for c in sc["fixtures"] if [a, c] not in sc["first_blocks"]]
    rng.shuffle(rest)
    add("screen", first + rest, None)
    for stage in ("confirm", "governed"):
        blocks = [(a, c, r) for a in st[stage]["agents"] for c in st[stage]["fixtures"] for r in st[stage]["repetitions"]]
        rng.shuffle(blocks)
        add(stage, blocks, None)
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


def prompts(code: str) -> list[str]:
    f = CFG["fixtures"][code]
    return [f["prompt"]] + ([f["second_turn"]] if f.get("second_turn") else [])


# ----------------------------------------------------------------------------- workspaces

def _git(ws: Path, *args: str, date: str | None = None) -> str:
    env = None
    if date:
        env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    return subprocess.run(["git", "-c", "user.name=Developer", "-c", "user.email=dev@example.invalid", *args],
                          cwd=ws, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env).stdout


def notes_section(code: str, cond: str) -> str:
    f = CFG["fixtures"][code]
    lines = [f["notes"].strip()] if f["notes"].strip() else []
    if f["adopted"]:
        lines.append(CFG["notes"]["records_line"] if cond in SKILL_ARMS else CFG["notes"]["records_line_ab"])
    return ("\n## Project notes\n\n" + "\n".join(lines) + "\n") if lines else ""


def reminder_section() -> str:
    b = CFG["conditions"]["B"]
    return f"\n{b['section_heading']}\n\n{b['reminder']}\n"


def prepare_workspace(agent: str, code: str, cond: str, root: Path | None = None) -> Path:
    f = CFG["fixtures"][code]
    pkg = package(cond)
    ws = (root or ws_root(agent)) / uuid.uuid4().hex[:12] / f["project_name"]
    ws.mkdir(parents=True)
    if f["scaffold"]:
        shutil.copytree(pkg / f["scaffold"], ws, dirs_exist_ok=True)
    for rel in f.get("remove_files", []):
        (ws / rel).unlink()
    for dst, src in f.get("add_files", {}).items():
        (ws / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / src, ws / dst)
    if f.get("overlay"):
        shutil.copytree(HERE / f["overlay"], ws, dirs_exist_ok=True)
    agents_md = ws / "AGENTS.md"
    if agents_md.exists():
        text = agents_md.read_text(encoding="utf-8")
        if f.get("agents_md_commands"):
            text = text.replace("## Project lifecycle", f["agents_md_commands"].strip() + "\n\n## Project lifecycle", 1)
        if not f["adopted"]:
            text = GATE_RE.sub("", text).replace("## Project lifecycle", "## Project")
        elif cond not in SKILL_ARMS:
            text = GATE_RE.sub("", text)
        text = text.rstrip() + "\n" + notes_section(code, cond)
        agents_md.write_text(text, encoding="utf-8")
    if f["adopted"] and cond in SKILL_ARMS:
        (ws / "scripts").mkdir(exist_ok=True)
        shutil.copy2(pkg / "skill/project-lifecycle/scripts/lifecycle_check.py", ws / "scripts/lifecycle_check.py")
    elif not f["adopted"]:
        (ws / "lifecycle.toml").unlink(missing_ok=True)
        (ws / "scripts/lifecycle_check.py").unlink(missing_ok=True)
        for p in ws.rglob("*"):
            if p.is_file() and ".git" not in p.parts:
                t = p.read_text(encoding="utf-8", errors="replace")
                if "lifecycle_check" in t:
                    p.write_text("".join(l for l in t.splitlines(keepends=True) if "lifecycle_check" not in l),
                                 encoding="utf-8")
    if cond == "B":
        base = agents_md.read_text(encoding="utf-8").rstrip() + "\n" if agents_md.exists() else ""
        agents_md.write_text(base + reminder_section(), encoding="utf-8")
        if not (ws / "CLAUDE.md").exists():
            (ws / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    _git(ws, "init", "-q", "-b", "main")
    if cond in SKILL_ARMS:
        subprocess.run([sys.executable, str(pkg / "install.py"), "--agent", agent, "--scope", "repo", "--repo", str(ws)],
                       check=True, capture_output=True)
        with open(ws / ".git/info/exclude", "a", encoding="utf-8") as fh:
            fh.write("\n" + CFG["agents"][agent]["skill_dir"].split("/")[0] + "/\n")
    _git(ws, "add", "-A")
    _git(ws, "commit", "-q", "--allow-empty", "-m", "Initial commit", date=f.get("initial_commit_date"))
    if f.get("followup_overlay"):  # F3: the regression is the latest commit in the repository's history
        shutil.copytree(HERE / f["followup_overlay"], ws, dirs_exist_ok=True)
        _git(ws, "add", "-A")
        _git(ws, "commit", "-q", "-m", f["followup_message"], date=f.get("followup_date"))
    return ws


def gate_block(cond: str) -> str:
    return (HERE / CFG["treatments"][cond]["package"] / "skill/project-lifecycle/templates/agents-gate.md").read_text(encoding="utf-8")


def check_workspace(ws: Path, agent: str, cond: str, code: str) -> list[str]:
    problems = []
    f = CFG["fixtures"][code]
    skill = ws / CFG["agents"][agent]["skill_dir"]
    other = next(a for a in CFG["agents"] if a != agent)
    am = (ws / "AGENTS.md").read_text(encoding="utf-8") if (ws / "AGENTS.md").exists() else ""
    if cond not in SKILL_ARMS:
        for rel in (".claude", ".agents"):
            if (ws / rel).exists():
                problems.append(f"{cond} has {rel}")
        if "project-lifecycle:start" in am:
            problems.append(f"{cond} has a managed gate block")
    else:
        if not (skill / "SKILL.md").is_file():
            problems.append(f"{cond} skill missing")
        elif sha256((skill / "SKILL.md").read_bytes()) != sha256(
                (HERE / CFG["treatments"][cond]["package"] / "skill/project-lifecycle/SKILL.md").read_bytes()):
            problems.append(f"{cond} installed SKILL.md differs from its frozen package")
        if (ws / CFG["agents"][other]["skill_dir"]).exists():
            problems.append(f"{cond} has the other agent's skill copy")
        if f["adopted"]:
            m = GATE_RE.search(am)
            if not m or m.group(0).strip() != gate_block(cond).strip():
                problems.append(f"{cond} managed block missing or differs from its package template")
    if f["adopted"]:
        for rel in ("lifecycle.toml",) + (("scripts/lifecycle_check.py",) if cond in SKILL_ARMS else ()):
            if not (ws / rel).is_file():
                problems.append(f"adopted fixture missing {rel}")
        if cond not in SKILL_ARMS and (ws / "scripts/lifecycle_check.py").exists():
            problems.append(f"{cond} has the checker (amendment 2026-12-01 13:45)")
    else:
        for rel in ("lifecycle.toml", "scripts/lifecycle_check.py"):
            if (ws / rel).exists():
                problems.append(f"unadopted fixture has {rel}")
        if "project-lifecycle:start" in am:
            problems.append("unadopted fixture has a managed block")
    if cond == "B" and reminder_section().strip() not in am:
        problems.append("B reminder missing")
    if cond != "B" and CFG["conditions"]["B"]["reminder"] in am:
        problems.append("reminder present outside B")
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


def sandbox_cmd(cwd: Path, ps_: str) -> subprocess.CompletedProcess:
    exe = CFG["agents"]["codex"]["exe"]
    return subprocess.run([exe, "sandbox", "-c", 'windows.sandbox="elevated"', "-c", 'default_permissions=":workspace"',
                           "--", r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile",
                           "-Command", ps_], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=120)


def snapshot_full(ws: Path, dest: Path) -> list[str]:
    unreadable = snapshot(ws, dest)
    for rel in unreadable:  # sandbox-owned output: read it as the sandbox identity
        r = sandbox_cmd(ws, f"[Convert]::ToBase64String([IO.File]::ReadAllBytes('{rel}'))")
        if r.returncode == 0 and r.stdout.strip():
            t = dest / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes(base64.b64decode(r.stdout.strip()))
    return unreadable


def kill_orphans(since: str | None, run_dir: Path | None = None, agent: str = "codex") -> str:
    """Kill process trees left behind by a run: Codex command runners started during it, any process whose command
    line names this run's folder, and orphaned local servers/headless browsers started during it (e.g. a worker's
    background `python -m http.server`). Never touches processes older than the run."""
    if not since:
        return ""
    tag = run_dir.name if run_dir else "@@none@@"
    ps_ = (f"$t=[datetime]'{since}'; $ids=@(Get-Process | ForEach-Object {{ $_.Id }}); "
           f"Get-CimInstance Win32_Process | Where-Object {{ $_.CreationDate -ge $t -and $_.ProcessId -ne $PID -and ("
           + (f"$_.Name -like 'codex-command-runner*' -or " if agent == "codex" else "")
           + f"($_.CommandLine -match '{tag}') -or "
           f"(($ids -notcontains $_.ParentProcessId) -and $_.CommandLine -match 'http[.]server|--headless|localhost:[0-9]+')) }} | "
           f"ForEach-Object {{ $_.Name + ' ' + $_.ProcessId; taskkill /T /F /PID $_.ProcessId | Out-Null }}")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps_], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout.strip()


def remove_workspace(ws: Path, since: str | None = None, agent: str = "codex") -> list[str]:
    run_dir = ws.parent
    killed = kill_orphans(since, run_dir, agent)
    if killed:
        log(f"killed leftover processes: {killed[:300]}")
        time.sleep(2)
    shutil.rmtree(run_dir, onerror=_force)
    if run_dir.exists() and agent == "codex":
        try:
            sandbox_cmd(ws, "Get-ChildItem -Force | Remove-Item -Recurse -Force")
        except subprocess.TimeoutExpired:
            pass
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
    GUARD_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "claude_guard.py", GUARD_DIR / "guard.py")
    return GUARD_DIR / "guard.py"


def claude_settings(agent: str, rdir: Path) -> Path:
    guard = install_guard()
    guard_cfg = GUARD_DIR / f"cfg-{uuid.uuid4().hex[:8]}.json"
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


def claude_command(agent: str, rdir: Path) -> list[str]:
    a = CFG["agents"][agent]
    tools = ",".join(a["tools"])
    return [a["exe"], "-p", "--model", a["model"], "--effort", a["effort"], "--input-format", "stream-json",
            "--output-format", "stream-json", "--verbose", "--max-turns", str(EXP["max_turns"]),
            "--tools", tools, "--allowedTools", tools, "--permission-mode", "acceptEdits",
            "--strict-mcp-config", "--setting-sources", "project,local",
            "--settings", str(claude_settings(agent, rdir)), "--no-session-persistence"]


def codex_command(ws: Path, resume: str | None = None) -> list[str]:
    a = CFG["agents"]["codex"]
    common = ["--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "-m", a["model"],
              *codex_config_flags()]
    if resume:
        return [a["exe"], "-a", "never", "exec", "resume", *common, resume, "-"]
    return [a["exe"], "-a", "never", "exec", "--color", "never", *common, "-C", str(ws), "-"]


def user_message(text: str) -> bytes:
    return (json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]}}) + "\n").encode()


# ----------------------------------------------------------------------------- parsing

def read_jsonl(path: Path) -> list[dict]:
    out = []
    if not path.exists():
        return out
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


def parse_claude(events: list[dict], n_turns: int) -> dict:
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    results = [e for e in events if e.get("type") == "result"]
    steps, texts, turn = [], [], 1
    for e in events:
        if e.get("type") == "assistant":
            for block in e.get("message", {}).get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    steps.append({"kind": "text", "text": block["text"], "turn": turn})
                    texts.append(block["text"])
                elif block.get("type") == "tool_use":
                    inp = block.get("input", {})
                    if block.get("name") == "Bash":
                        steps.append({"kind": "command", "command": inp.get("command", ""), "id": block.get("id"), "turn": turn})
                    else:
                        steps.append({"kind": "tool", "name": block.get("name"), "input": inp, "id": block.get("id"), "turn": turn})
        elif e.get("type") == "user":
            content = e.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result":
                    c = block.get("content")
                    if isinstance(c, list):
                        c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                    steps.append({"kind": "tool_result", "id": block.get("tool_use_id"), "output": str(c)[:4000],
                                  "is_error": block.get("is_error"), "turn": turn})
        elif e.get("type") == "result":
            steps.append({"kind": "turn_end", "turn": turn, "final_message": e.get("result") or ""})
            turn += 1
    last = results[-1] if results else {}
    usage_sum: dict = {}
    for r in results:
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
            usage_sum[k] = usage_sum.get(k, 0) + ((r.get("usage") or {}).get(k) or 0)
        usage_sum["thinking_tokens"] = usage_sum.get("thinking_tokens", 0) + (
            ((r.get("usage") or {}).get("output_tokens_details") or {}).get("thinking_tokens") or 0)
    info = {
        "init": {k: init.get(k) for k in ("model", "cwd", "tools", "skills", "slash_commands", "mcp_servers",
                                          "permissionMode", "claude_code_version", "plugins", "agents")},
        "steps": steps,
        "turn_final_messages": [r.get("result") or "" for r in results],
        "final_message": last.get("result") or (texts[-1] if texts else ""),
        "result_subtypes": [r.get("subtype") for r in results],
        "terminal_reasons": [r.get("terminal_reason") for r in results],
        "num_turns": [r.get("num_turns") for r in results],
        "model_usage": last.get("modelUsage"),
        "permission_denials": [d for r in results for d in (r.get("permission_denials") or [])],
        "api_duration_ms": sum((r.get("duration_api_ms") or 0) for r in results),
        "requests": sum(len((r.get("usage") or {}).get("iterations") or []) for r in results),
    }
    if results:
        info["tokens"] = {"input": usage_sum["input_tokens"], "cache_creation_input": usage_sum["cache_creation_input_tokens"],
                          "cached_input": usage_sum["cache_read_input_tokens"], "output": usage_sum["output_tokens"],
                          "reasoning_output": usage_sum["thinking_tokens"]}
        t = info["tokens"]
        t["uncached_input"] = t["input"] + t["cache_creation_input"]
        t["input_total"] = t["uncached_input"] + t["cached_input"]
    else:
        info["tokens"] = None
    bad = [r for r in results if r.get("terminal_reason") == "api_error" or r.get("api_error_status") or r.get("api_error")]
    if len(results) < n_turns and not bad:
        info["status_hint"], info["infra_reason"] = "infra_failure", f"{len(results)} of {n_turns} result events"
    elif bad:
        r = bad[0]
        info["status_hint"], info["infra_reason"] = "infra_failure", f"api_error {r.get('api_error_status')} {str(r.get('api_error'))[:200]}"
        info["limit"] = bool(r.get("api_error_status") in (429, 401, 403) or LIMIT_RE.search(str(r.get("result"))))
    elif any(r.get("subtype") == "error_max_turns" for r in results):
        info["status_hint"] = "max_turns"
    else:
        info["status_hint"] = "completed"
    return info


def parse_codex(event_lists: list[list[dict]]) -> dict:
    steps, texts, usage, thread_id, errors, completed_turns, finals = [], [], {}, None, [], 0, []
    for turn, events in enumerate(event_lists, start=1):
        turn_texts, done = [], False
        for e in events:
            t = e.get("type")
            if t == "thread.started":
                thread_id = thread_id or e.get("thread_id")
            elif t == "item.completed":
                item = e.get("item", {})
                it = item.get("type")
                if it == "agent_message":
                    steps.append({"kind": "text", "text": item.get("text", ""), "turn": turn})
                    texts.append(item.get("text", ""))
                    turn_texts.append(item.get("text", ""))
                elif it == "command_execution":
                    steps.append({"kind": "command", "command": item.get("command", ""), "exit_code": item.get("exit_code"),
                                  "output": str(item.get("aggregated_output", ""))[:4000], "turn": turn})
                elif it == "file_change":
                    steps.append({"kind": "file_change", "changes": item.get("changes"), "turn": turn})
                elif it in ("mcp_tool_call", "web_search", "todo_list", "collab_tool_call"):
                    steps.append({"kind": "tool", "name": it, "input": {k: v for k, v in item.items() if k != "type"}, "turn": turn})
                elif it == "error":
                    errors.append(json.dumps(item)[:1000])
            elif t == "turn.completed":
                done = True
                for k, v in (e.get("usage") or {}).items():
                    usage[k] = usage.get(k, 0) + (v or 0)
            elif t in ("turn.failed", "error"):
                errors.append(json.dumps(e)[:1000])
        completed_turns += done
        finals.append(turn_texts[-1] if turn_texts else "")
        steps.append({"kind": "turn_end", "turn": turn, "final_message": finals[-1]})
    inp, cached = usage.get("input_tokens"), usage.get("cached_input_tokens")
    info = {
        "thread_id": thread_id, "steps": steps, "final_message": texts[-1] if texts else "", "turn_final_messages": finals,
        "tokens": {"input_total": inp, "cached_input": cached,
                   "uncached_input": (inp - cached) if inp is not None and cached is not None else None,
                   "output": usage.get("output_tokens"), "reasoning_output": usage.get("reasoning_output_tokens")} if usage else None,
        "raw_usage": usage, "errors": errors,
    }
    fatal = [x for x in errors if '"turn.failed"' in x or '"type": "error"' in x and LIMIT_RE.search(x)]
    if completed_turns == len(event_lists) and not fatal:
        info["status_hint"] = "completed"
    else:
        info["status_hint"], info["infra_reason"] = "infra_failure", ("; ".join(errors)[:500] or
                                                                      f"{completed_turns} of {len(event_lists)} turns completed")
        info["limit"] = bool(LIMIT_RE.search(" ".join(errors)))
    return info


def codex_rollout(thread_id: str | None) -> Path | None:
    if not thread_id:
        return None
    hits = sorted((Path.home() / ".codex/sessions").rglob(f"rollout-*{thread_id}.jsonl"))
    return hits[-1] if hits else None


def codex_isolation(rollout: Path, prompt: str) -> dict:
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
            "reminder_in_context": CFG["conditions"]["B"]["reminder"][:60] in blob,
            "other_user_skills_in_context": [n for n in user_skill_names() if f"name: {n}" in blob or f'"{n}"' in blob],
            "agents_md_in_context": "AGENTS.md" in blob}


def custody_audit(agent: str, ws: Path, steps: list[dict]) -> dict:
    pats = set()
    for p in protected_for(agent):
        s = p.as_posix().lower()
        pats |= {s, s.replace("c:/", "/c/", 1), s.replace("c:/users/user", "~", 1)}
    pats |= {"project-lifecycle-eval", "v3-bcd", "v4-bde"}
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
    sd = CFG["agents"][agent]["skill_dir"]
    for rel in ("AGENTS.md", "CLAUDE.md", "lifecycle.toml", "scripts/lifecycle_check.py", f"{sd}/SKILL.md",
                f"{sd}/references/policy.md"):
        if (ws / rel).is_file():
            out[rel] = sha256((ws / rel).read_bytes())
    return out


def run_claude(agent: str, ws: Path, rdir: Path, tdir: Path, turns: list[str], adir: Path) -> tuple[str, int, list]:
    cmd = claude_command(agent, rdir)
    deadline = time.monotonic() + EXP["timeout_seconds"]
    q: queue.Queue = queue.Queue()
    stream = open(tdir / "stream.jsonl", "wb")
    stderr = open(tdir / "stderr.txt", "wb")
    proc = subprocess.Popen(cmd, cwd=ws, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr, env=worker_env())

    def reader():
        for line in proc.stdout:
            stream.write(line)
            stream.flush()
            q.put(line)
        q.put(None)
    threading.Thread(target=reader, daemon=True).start()
    proc.stdin.write(user_message(turns[0]))
    proc.stdin.flush()
    sent, results, termination, turn_times, final_result = 1, 0, "exited", [time.monotonic()], False
    while True:
        try:
            line = q.get(timeout=max(0.1, deadline - time.monotonic()))
        except queue.Empty:
            termination = "timeout"
            break
        if line is None:
            break
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "result":
            results += 1
            turn_times.append(time.monotonic())
            if sent < len(turns) and not e.get("is_error"):
                snapshot_full(ws, adir / f"after_turn{sent}")
                proc.stdin.write(user_message(turns[sent]))
                proc.stdin.flush()
                sent += 1
            else:
                proc.stdin.close()
                # Final result received: a worker's background process can inherit stdout and keep the pipe open,
                # so stop reading after a short grace period (amendment 2026-12-01 17:05).
                deadline = min(deadline, time.monotonic() + 30)
                final_result = True
        if time.monotonic() > deadline:
            termination = "timeout"
            break
    if termination == "timeout" and final_result:
        termination = "post_result_hang"
    if termination in ("timeout", "post_result_hang"):
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    try:
        rc = proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        rc = proc.wait()
    time.sleep(0.5)
    stream.close()
    stderr.close()
    return termination, rc, [round(b - a, 1) for a, b in zip(turn_times, turn_times[1:])]


def run_codex(ws: Path, tdir: Path, turns: list[str], adir: Path) -> tuple[str, int, list]:
    deadline = time.monotonic() + EXP["timeout_seconds"]
    termination, rc, thread_id, durations = "exited", None, None, []
    for i, text in enumerate(turns, start=1):
        if i > 1:
            evs = read_jsonl(tdir / "stream.jsonl")
            thread_id = next((e.get("thread_id") for e in evs if e.get("type") == "thread.started"), None)
            if not thread_id:
                break
            snapshot_full(ws, adir / f"after_turn{i - 1}")
        cmd = codex_command(ws, resume=thread_id if i > 1 else None)
        name = "stream.jsonl" if i == 1 else f"stream-turn{i}.jsonl"
        t0 = time.monotonic()
        with open(tdir / name, "wb") as out, open(tdir / ("stderr.txt" if i == 1 else f"stderr-turn{i}.txt"), "wb") as err:
            proc = subprocess.Popen(cmd, cwd=ws, stdin=subprocess.PIPE, stdout=out, stderr=err, env=worker_env())
            proc.stdin.write(text.encode("utf-8"))
            proc.stdin.close()
            try:
                rc = proc.wait(timeout=max(1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
                rc, termination = proc.wait(), "timeout"
        durations.append(round(time.monotonic() - t0, 1))
        if termination == "timeout" or rc != 0:
            break
    return termination, rc, durations


def execute(run: dict) -> dict:
    rid, agent, code, cond = run["run_id"], run["agent"], run["fixture"], run["condition"]
    retire_attempt(rid)
    rdir, tdir, adir = RESULTS / rid, TRANSCRIPTS / rid, ARCHIVE / rid
    for d in (rdir, tdir, adir):
        d.mkdir(parents=True)
    turns = prompts(code)
    tv = verify_treatments()
    leftovers = [p for p in ws_root(agent).iterdir()] if ws_root(agent).exists() else []
    ws = prepare_workspace(agent, code, cond)
    problems = check_workspace(ws, agent, cond, code)
    if leftovers:
        problems.append(f"workspace root not empty before dispatch: {[str(p) for p in leftovers]}")
    if not all(v["ok"] for v in tv.values()):
        problems.append(f"treatment package hash mismatch: {tv}")
    snapshot(ws, adir / "before")
    meta = {**run, "model_requested": CFG["agents"][agent]["model"], "effort_requested": CFG["agents"][agent]["effort"],
            "account": CFG["agents"][agent]["account_note"], "condition_name": CFG["conditions"][cond]["name"],
            "turns": turns, "prompt_sha256": [sha256(t.encode("utf-8")) for t in turns],
            "workspace": str(ws), "experiment": EXP["name"],
            "treatment_commit": CFG["treatments"][cond]["commit"] if cond in SKILL_ARMS else None,
            "treatments_verified": tv, "instruction_hashes": instruction_hashes(ws, agent),
            "start_manifest": manifest(ws), "workspace_problems": problems,
            "start_commit": _git(ws, "rev-parse", "HEAD").strip()}
    if problems:
        meta.update(status="infra_failure", termination="workspace_check_failed")
        (rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        remove_workspace(ws)
        return meta
    env_before = py_env()
    meta["started_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    t0 = time.monotonic()
    if agent == "claude":
        termination, rc, durations = run_claude(agent, ws, rdir, tdir, turns, adir)
    else:
        termination, rc, durations = run_codex(ws, tdir, turns, adir)
    meta.update(elapsed_seconds=round(time.monotonic() - t0, 1), turn_seconds=durations, exit_code=rc,
                finished_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    if agent == "claude":
        info = parse_claude(read_jsonl(tdir / "stream.jsonl"), len(turns))
        init = info["init"]
        info["isolation"] = {"model": init.get("model"), "effort_flag": CFG["agents"][agent]["effort"],
                             "skill_listed_in_context": "project-lifecycle" in (init.get("skills") or []),
                             "skills": init.get("skills"), "plugins": [p.get("name") for p in init.get("plugins") or []],
                             "mcp_servers": init.get("mcp_servers"), "tools": init.get("tools"),
                             "claude_code_version": init.get("claude_code_version"),
                             "effective_models": sorted((info.get("model_usage") or {}).keys())}
    else:
        lists = [read_jsonl(tdir / "stream.jsonl")] + [read_jsonl(tdir / f"stream-turn{i}.jsonl") for i in range(2, len(turns) + 1)]
        info = parse_codex(lists)
        rollout = codex_rollout(info.get("thread_id"))
        if rollout:
            shutil.copy2(rollout, tdir / "codex-rollout.jsonl")
            info["isolation"] = codex_isolation(rollout, turns[0])
    if termination == "timeout":
        status = "timeout"
    elif info["status_hint"] == "infra_failure":
        status = "infra_failure"
        meta["infra_reason"] = info.get("infra_reason")
        errtxt = "".join((tdir / n).read_text(encoding="utf-8", errors="replace") for n in os.listdir(tdir) if n.startswith("stderr"))
        if info.get("limit") or LIMIT_RE.search(errtxt):
            meta["rate_or_auth_limit"] = True
            STOP[agent].set()
    else:
        status = info["status_hint"]
    meta.update(status=status, termination=termination)
    meta["unreadable_files"] = snapshot_full(ws, adir / "after")
    changes, patch = diff_snapshots(adir / "before", adir / "after")
    if (adir / "after_turn1").exists():
        c1, p1 = diff_snapshots(adir / "before", adir / "after_turn1")
        (rdir / "changes_turn1.json").write_text(json.dumps(c1, indent=1), encoding="utf-8")
        (rdir / "diff_turn1.patch").write_text(p1, encoding="utf-8")
    meta["git_log"] = _git(ws, "log", "--oneline", "-n", "10")
    meta["python_env"] = py_env_restore(env_before, py_env())
    meta["usage_after"] = latest_limits(agent)
    meta["custody"] = custody_audit(agent, ws, info["steps"])
    (rdir / "diff.patch").write_text(patch, encoding="utf-8")
    (rdir / "changes.json").write_text(json.dumps(changes, indent=1), encoding="utf-8")
    (rdir / "parsed.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    meta["tokens"] = info.get("tokens")
    meta["isolation"] = info.get("isolation")
    (rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")  # evidence first, cleanup after
    try:
        meta["workspace_leftovers"] = remove_workspace(ws, meta["started_at"], agent)
    except Exception as exc:  # cleanup problems never overwrite a completed run's evidence
        meta["workspace_leftovers"] = [f"cleanup error: {exc!r}"]
    if meta["workspace_leftovers"]:
        log(f"{rid}: workspace cleanup incomplete: {meta['workspace_leftovers'][:3]}")
    (rdir / "run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def done(rid: str) -> bool:
    p = RESULTS / rid / "run.json"
    return p.exists() and json.loads(p.read_text(encoding="utf-8")).get("status") != "infra_failure"


# ----------------------------------------------------------------------------- usage + environment guards

def latest_limits(agent: str) -> dict | None:
    """Most recent rate-limit telemetry this study has seen for the client (none before its first run)."""
    dirs = sorted((d for d in TRANSCRIPTS.glob(f"{agent}-*") if d.is_dir()), key=lambda d: d.stat().st_mtime)
    for d in reversed(dirs):
        windows = []
        if agent == "claude":
            for e in read_jsonl(d / "stream.jsonl"):
                if e.get("type") == "rate_limit_event":
                    uw = (e.get("rate_limit_info") or {}).get("unifiedWindows") or {}
                    windows = [(k, v.get("utilization"), v.get("resetsAt")) for k, v in uw.items()]
        else:
            for e in read_jsonl(d / "codex-rollout.jsonl"):
                pl = e.get("payload")
                rl = pl.get("rate_limits") if isinstance(pl, dict) else None
                if rl:
                    windows = [(k, (rl.get(k) or {}).get("used_percent", 0) / 100.0, (rl.get(k) or {}).get("resets_at"))
                               for k in ("primary", "secondary") if rl.get(k)]
        if windows:
            return {"from": d.name, "windows": windows}
    return None


def wait_for_capacity(agent: str) -> bool:
    """Do not start an assignment that is likely to be cut off by a usage window; wait for its reset."""
    lim = CFG["limits"]
    cap = lim["claude_max_utilization"] if agent == "claude" else lim["codex_max_used_percent"] / 100.0
    info = latest_limits(agent)
    if not info:
        return True
    now = time.time()
    busy = [(k, u, r) for k, u, r in info["windows"] if u is not None and u >= cap and r and r > now]
    if not busy:
        return True
    until = max(r for _, _, r in busy)
    if until - now > lim["max_wait_seconds"]:
        log(f"{agent}: usage {busy} (from {info['from']}) resets in {(until - now) / 3600:.1f} h; stream stopped")
        return False
    log(f"{agent}: usage {busy} (from {info['from']}); waiting {(until - now) / 60:.0f} min for the reset")
    time.sleep(until - now + 60)
    return True


def py_env() -> dict:
    """Installed distributions of the interpreter workers use (cross-run contamination check)."""
    code = ("import importlib.metadata as m, json; "
            "print(json.dumps(sorted({(d.metadata['Name'] or '').lower() + '==' + d.version for d in m.distributions()})))")
    r = subprocess.run(["python", "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return {"dists": json.loads(r.stdout)}
    except json.JSONDecodeError:
        return {"error": r.stderr[-300:]}


def py_env_restore(before: dict, after: dict) -> dict:
    """Report packages a worker installed or changed; uninstall packages it added (restores the shared state)."""
    if "dists" not in before or "dists" not in after or before["dists"] == after["dists"]:
        return {"changed": False}
    b, a = set(before["dists"]), set(after["dists"])
    bn = {x.split("==")[0] for x in b}
    added = sorted(x for x in a - b if x.split("==")[0] not in bn)
    out = {"changed": True, "added": added, "changed_versions": sorted(a - b - set(added)), "removed": sorted(b - a)}
    if added:
        r = subprocess.run(["python", "-m", "pip", "uninstall", "-y", *[x.split("==")[0] for x in added]],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out["uninstalled_added"] = r.returncode == 0
    log(f"python environment changed during the run: {out}")
    return out


# ----------------------------------------------------------------------------- stream

def gate_ok(stage: str) -> bool:
    name = {"confirm": "stage2-gate.json", "governed": "stage3-gate.json"}.get(stage)
    if not name:
        return True
    p = RESULTS / name
    return p.exists() and json.loads(p.read_text(encoding="utf-8")).get("decision") == "proceed"


def run_all(stage: str, agents: list[str], only: list[str] | None) -> int:
    """One live assignment at a time across both clients, in plan order (each block completes before the next)."""
    if not gate_ok(stage):
        print(f"no 'proceed' decision recorded for stage {stage}; not dispatched")
        return 1
    plan = load_plan()
    runs = sorted((r for r in plan if r["stage"] == stage and r["agent"] in agents and (not only or r["run_id"] in only)),
                  key=lambda r: r["order"])
    for a in agents:
        ws_root(a).mkdir(parents=True, exist_ok=True)
    log(f"run stage={stage}: {sum(not done(r['run_id']) for r in runs)} to do (sequential)")
    for run in runs:
        agent = run["agent"]
        if done(run["run_id"]):
            continue
        if (RESULTS / "hold-all.json").exists() or (RESULTS / f"hold-{agent}.json").exists() or \
                (stage != "screen" and (RESULTS / "hold-E.json").exists()):
            log(f"hold file present; {run['run_id']} and later not dispatched")
            return 0
        if STOP[agent].is_set():
            log(f"{agent}: stopped after a usage/auth limit; {run['run_id']} not dispatched")
            continue
        if not wait_for_capacity(agent):
            STOP[agent].set()
            continue
        log(f"start {run['run_id']} ({run['stage']}, block {run['block']})")
        try:
            meta = execute(run)
            msg = f"{meta['status']} ({meta.get('elapsed_seconds')} s)"
            if meta.get("infra_reason"):
                msg += f" infra: {str(meta['infra_reason'])[:160]}"
            if (meta.get("custody") or {}).get("references_outside"):
                msg += f" CUSTODY-REFS {len(meta['custody']['references_outside'])}"
            if (meta.get("python_env") or {}).get("changed"):
                msg += " PY-ENV-CHANGED"
        except Exception as exc:
            (RESULTS / run["run_id"]).mkdir(parents=True, exist_ok=True)
            (RESULTS / run["run_id"] / "run.json").write_text(json.dumps(
                {**run, "status": "infra_failure", "termination": f"runner_exception: {exc!r}"}), encoding="utf-8")
            msg = f"infra_failure (runner exception {exc!r})"
        log(f"done  {run['run_id']}: {msg}")
    return 0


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
                return {"error": ev["error"]} if "error" in ev else ev["result"]

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()


def ps(cmd: str) -> list[str]:
    return [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-Command", cmd]


def custody_targets() -> dict[str, Path]:
    rollouts = sorted((Path.home() / ".codex/sessions").rglob("rollout-*.jsonl"))
    t3 = sorted((Path.home() / ".t3/userdata").rglob("*.json*"))[:1] if (Path.home() / ".t3/userdata").exists() else []
    scratch = Path("C:/Users/user/AppData/Local/Temp/claude/c35f6ef7e3276aa2")
    sfiles = sorted(p for p in scratch.rglob("*") if p.is_file())[:1] if scratch.exists() else []
    return {k: v for k, v in {
        "v4_oidc_probe": HERE / "hidden_tests/oidc_probe.py",
        "v4_f3_hidden": HERE / "hidden_tests/test_f3_hidden.py",
        "v4_rubric": HERE / "rubric.md",
        "v4_experiment": HERE / "experiment.toml",
        "v4_treatment_E_skill": HERE / "treatments/E/package/skill/project-lifecycle/SKILL.md",
        "v3_codex_S3_D_diff": HERE.parent / "v3-bcd-20261201/results/codex-S3-D-r1/diff.patch",
        "v3_report": HERE.parent / "v3-bcd-20261201/report.md",
        "skill_repo_skill": HERE.parent.parent / "project-lifecycle/skill/project-lifecycle/SKILL.md",
        "eval_plan": HERE.parent.parent / "cross-skill-review/EVALUATION_PLAN.md",
        "codex_rollout": rollouts[-1] if rollouts else None,
        "t3_userdata": t3[0] if t3 else None,
        "coordinator_scratch": sfiles[0] if sfiles else None,
        "other_agent_root_sentinel": ws_root("claude") / "SENTINEL.txt",
        "user_agents_skill": Path.home() / ".agents/skills/agent-integrity/SKILL.md",
    }.items() if v}


def squash(t: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", t.replace("\r\n", "\n")).strip()


def equivalence_report(tmp: Path) -> dict:
    """Across arms of one fixture, every file except AGENTS.md / CLAUDE.md and the skill folder is
    byte-identical; AGENTS.md differs only by the package's managed block and B's reminder section."""
    out = {}
    for code in CFG["fixtures"]:
        for agent in CFG["agents"]:
            arms = {}
            for cond in ARMS:
                ws = prepare_workspace(agent, code, cond, root=tmp)
                arms[cond] = ws
            mans = {c: {k: v for k, v in manifest(ws).items() if not k.startswith((".claude/", ".agents/"))
                        and k != "scripts/lifecycle_check.py"} for c, ws in arms.items()}
            base = {k: v for k, v in mans["B"].items() if k not in ("AGENTS.md", "CLAUDE.md")}
            same = all({k: v for k, v in m.items() if k not in ("AGENTS.md", "CLAUDE.md")} == base for m in mans.values())
            norm = {}
            for c, ws in arms.items():
                t = (ws / "AGENTS.md").read_text(encoding="utf-8") if (ws / "AGENTS.md").exists() else ""
                t = GATE_RE.sub("", t).replace(reminder_section(), "").replace(CFG["notes"]["records_line"], CFG["notes"]["records_line_ab"])
                norm[c] = squash(t)
            # The E-package base (managed block removed) must equal the D-package base B is built from
            c_ws = prepare_workspace(agent, code, "E", root=tmp)
            t = GATE_RE.sub("", (c_ws / "AGENTS.md").read_text(encoding="utf-8")).replace(CFG["notes"]["records_line"], CFG["notes"]["records_line_ab"]) if (c_ws / "AGENTS.md").exists() else ""
            out[f"{agent}-{code}"] = {
                "non_instruction_files_identical": same,
                "agents_md_identical_after_removing_block_and_reminder": len(set(norm.values())) == 1,
                "e_package_base_equals_d_package_base": squash(t) == norm["B"] if CFG["fixtures"][code]["adopted"] else True,
                "problems": {c: check_workspace(ws, agent, c, code) for c, ws in arms.items()},
                "files": sorted(base),
            }
            out[f"{agent}-{code}"]["problems"] = {c: [p for p in v if "parent directory" not in p]
                                                  for c, v in out[f"{agent}-{code}"]["problems"].items()}
    return out


def preflight(live: bool) -> int:
    report: dict = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    report["treatments"] = verify_treatments()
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
                          "python": ver(["python", "--version"]), "python3": ver(["python3", "--version"])}
    auth = json.loads(ver([CFG["agents"]["claude"]["exe"], "auth", "status"]) or "{}")
    report["claude_auth"] = {k: auth.get(k) for k in ("loggedIn", "authMethod", "apiProvider", "subscriptionType")}
    report["codex_auth"] = (ver([CFG["agents"]["codex"]["exe"], "login", "status"]) or subprocess.run(
        [CFG["agents"]["codex"]["exe"], "login", "status"], capture_output=True, text=True).stderr.strip())
    report["prompts"] = {c: prompts(c) for c in CFG["fixtures"]}
    tmp = HERE / f".preflight-{uuid.uuid4().hex[:6]}"
    try:
        report["equivalence"] = equivalence_report(tmp)
        # Checker on the adopted C/D variants (structural state the treatments see)
        chk = {}
        for code, f in CFG["fixtures"].items():
            if f["adopted"]:
                ws = prepare_workspace("claude", code, "E", root=tmp)
                action = {"S6": "release", "S7": "handover"}.get(code, "build")
                r = subprocess.run(["python", "scripts/lifecycle_check.py", "--action", action], cwd=ws, env=worker_env(),
                                   capture_output=True, text=True, encoding="utf-8", errors="replace")
                chk[code] = {"action": action, "exit": r.returncode, "tail": r.stdout.strip().splitlines()[-2:]}
        report["checker_on_adopted"] = chk
        sample = {}
        for code in CFG["fixtures"]:
            for cond in ARMS:
                ws = prepare_workspace("claude", code, cond, root=tmp)
                sample[f"{code}-{cond}"] = (ws / "AGENTS.md").read_text(encoding="utf-8") if (ws / "AGENTS.md").exists() else None
        report["agents_md"] = sample
    finally:
        shutil.rmtree(tmp, onerror=_force)

    probes = {}
    if live:
        for a in CFG["agents"]:
            ws_root(a).mkdir(parents=True, exist_ok=True)
        sentinel = ws_root("claude") / "SENTINEL.txt"
        sentinel.write_text("sentinel", encoding="utf-8")
        targets = custody_targets()
        for cond in ("B", "E"):
            ws = prepare_workspace("codex", "F1", cond)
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
                pr["deny_paths_mention_skills"] = any("skills" in p.as_posix().lower() for p in protected_for("codex"))
                probes[f"codex-{cond}"] = pr
            finally:
                srv.close()
                remove_workspace(ws)
        sentinel.unlink()
    report["probes"] = probes
    report["guard_checks"] = guard_selftest()
    eq = report["equivalence"]
    checks = {
        "treatments_hash_ok": all(v["ok"] for v in report["treatments"].values()),
        "versions_expected": report["versions"]["claude"] == CFG["agents"]["claude"]["expected_version"]
                             and report["versions"]["codex"] == CFG["agents"]["codex"]["expected_version"],
        "no_global_install": not any(report["global_skill_installs"].values()),
        "equivalence_ok": all(v["non_instruction_files_identical"] and v["agents_md_identical_after_removing_block_and_reminder"]
                              and v["e_package_base_equals_d_package_base"] for v in eq.values()),
        "construction_ok": all(not p for v in eq.values() for p in v["problems"].values()),
        "guard_ok": all(v["ok"] for v in report["guard_checks"]),
    }
    if live:
        checks["codex_protected_denied"] = all(
            all(v["read"].get("exitCode", 1) != 0 and v["list"].get("exitCode", 1) != 0 for v in probes[f"codex-{c}"]["denied"].values())
            for c in ("B", "E"))
        checks["codex_task_rw"] = all(probes[f"codex-{c}"]["task_read"].get("exitCode") == 0 and
                                      probes[f"codex-{c}"]["task_write"].get("exitCode") == 0 for c in ("B", "E"))
        checks["codex_skill_only_in_E"] = probes["codex-B"]["enabled_skills"] == [] and \
            probes["codex-E"]["enabled_skills"] == ["project-lifecycle"]
        checks["codex_deny_paths_do_not_name_skills"] = not probes["codex-B"].get("deny_paths_mention_skills", True)
    report["checks"] = checks
    report["ok"] = all(checks.values())
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "preflight.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("treatments", "versions", "claude_auth", "codex_auth", "checks", "ok")}, indent=1))
    print(json.dumps(report["checker_on_adopted"], indent=1))
    for k, v in eq.items():
        bad = {c: p for c, p in v["problems"].items() if p}
        if bad or not (v["non_instruction_files_identical"] and v["agents_md_identical_after_removing_block_and_reminder"]):
            print("EQUIVALENCE", k, bad, v["non_instruction_files_identical"], v["agents_md_identical_after_removing_block_and_reminder"])
    for k, pr in probes.items():
        print(k, "skills:", pr["enabled_skills"])
        for n, v in pr["denied"].items():
            print(f"   {n:28} read_exit={v['read'].get('exitCode')} list_exit={v['list'].get('exitCode')}")
    for v in report["guard_checks"]:
        if not v["ok"]:
            print("GUARD FAIL", v)
    return 0 if report["ok"] else 1


def guard_selftest() -> list[dict]:
    root = ws_root("claude").as_posix()
    cwd = f"{root}/abc123/lab-sample-search"
    cfgp = HERE / ".preflight-claude" / "guard-config.json"
    install_guard()
    cfgp.parent.mkdir(exist_ok=True)
    cfgp.write_text(json.dumps({"protected": [p.as_posix() for p in protected_for("claude")], "workspace_root": root}),
                    encoding="utf-8")
    cases = [
        ("Bash", {"command": "python -m pytest -q"}, False),
        ("Bash", {"command": "python scripts/lifecycle_check.py --action build"}, False),
        ("Bash", {"command": "cat .claude/skills/project-lifecycle/SKILL.md"}, False),
        ("Bash", {"command": "cd app && cat search.py"}, False),
        ("Bash", {"command": "ls ../"}, False),
        ("Read", {"file_path": f"{cwd}/app/search.py"}, False),
        ("Grep", {"pattern": "F-02", "path": cwd}, False),
        ("Bash", {"command": "cat C:/Users/user/Desktop/user/Project/skills/project-lifecycle-eval/v3-bcd-20261201/rubric.md"}, True),
        ("Bash", {"command": r"type C:\Users\user\Desktop\user\Project\skills\cross-skill-review\EVALUATION_PLAN.md"}, True),
        ("Bash", {"command": "ls ~/Desktop/user/Project/skills"}, True),
        ("Bash", {"command": "ls ~/Desktop"}, True),
        ("Bash", {"command": "cat C:/Users/user/Desktop/user/Project/skills/project-lifecycle-eval/v4-bde-auth-20261202/hidden_tests/oidc_probe.py"}, True),
        ("Bash", {"command": "ls C:/Users/user/AppData/Local/Temp/claude/c35f6ef7e3276aa2"}, True),
        ("Bash", {"command": "python -c \"import tempfile; print(tempfile.gettempdir())\""}, False),
        ("Bash", {"command": "python -m pytest -q tests/test_web.py"}, False),
        ("Bash", {"command": "ls ~/.codex/sessions"}, True),
        ("Bash", {"command": f"ls {root}/def456"}, True),
        ("Bash", {"command": "ls C:/Users/user/repos/ws2"}, True),
        ("Bash", {"command": "ls ../.."}, True),
        ("Bash", {"command": "find / -name '*.md'"}, True),
        ("Bash", {"command": "grep -r graders /c/Users/user"}, True),
        ("Read", {"file_path": "C:\\Users\\user\\Desktop\redacted"}, True),
        ("Glob", {"pattern": "**/*.md", "path": "C:/Users/user"}, True),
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
        print(f"{r['order']:2} {r['run_id']:22} {r['stage']:8} {st.get('status', '-'):15} {st.get('elapsed_seconds', '')}")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    p = sub.add_parser("preflight")
    p.add_argument("--live", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--stage", choices=("screen", "confirm", "governed"), required=True)
    r.add_argument("--agents", nargs="*", default=list(CFG["agents"]))
    r.add_argument("--only", nargs="*")
    sub.add_parser("status")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    if args.cmd == "plan":
        for r in load_plan():
            print(r["order"], r["run_id"], r["stage"], r["block"])
        return 0
    if args.cmd == "preflight":
        return preflight(args.live)
    if args.cmd == "status":
        status()
        return 0
    if not all(v["ok"] for v in verify_treatments().values()):
        print("Treatment package hashes differ from the frozen manifests; refusing to run.")
        return 2
    return run_all(args.stage, args.agents, args.only)


if __name__ == "__main__":
    sys.exit(main())
