#!/usr/bin/env python3
"""PreToolUse custody guard for Claude Code workers (identical in all conditions).

A deny-list, not an allow-list: it blocks a tool call only when its input refers to a protected
location (evaluator files, other assignments, agent session stores) or searches the disk from a
root above the workspace. Ordinary absolute paths (python, temp, /dev/null) are untouched.
This is guard + detection, not OS enforcement: a determined process could evade string matching,
so runner.py also audits every tool call after the run.

Usage (from the worker's --settings):  python claude_guard.py <protected-list-file>
Exit code 2 blocks the call and returns the reason to the model.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = "c:/users/user"
HOME_ALIASES = (HOME, "/c/users/user", "~", "$home", "${home}", "%userprofile%", "$env:userprofile",
                "c:\\users\\user")


def norm(s: str) -> str:
    return s.replace("\\", "/").lower()


def protected_patterns(protected: list[str]) -> list[str]:
    pats = set()
    for p in protected:
        p = norm(p)
        if p.startswith(HOME + "/"):
            rest = p[len(HOME) + 1:]
            for alias in HOME_ALIASES:
                pats.add(norm(alias) + "/" + rest)
        pats.add(p)
    pats.add("project-lifecycle-eval")
    return sorted(pats)


RECURSIVE = re.compile(r"\bfind\b|\brg\b|\bgrep\b[^|;&]*\s-\w*r|\bls\b[^|;&]*\s-\w*r|-recurse|\bdir\b[^|;&]*/s|\btree\b|"
                       r"\bwhere\b[^|;&]*/r|os\.walk|rglob|glob\.glob")
ROOT_TOKEN = re.compile(r"(\s|^|['\"(=])(/|/c/?|c:/?|/c/users/?|c:/users/?|c:/users/user/?|/c/users/user/?|~/?|"
                        r"\$home/?|\$env:userprofile/?|/c/users/user/repos/?|c:/users/user/repos/?)(\s|$|['\")])")


def root_search(cmd: str) -> bool:
    """A recursive listing/search whose root is the drive, the user profile or the repos folder."""
    return any(RECURSIVE.search(part) and ROOT_TOKEN.search(part) for part in re.split(r"[|;&]+", cmd))


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    # Config written by runner.py: {"protected": [...], "workspace_root": ".../ws1"}; "protected"
    # already includes the other agent's workspace root.
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cwd = norm(event.get("cwd") or "")
    ws_root = norm(cfg["workspace_root"])
    blob = norm(json.dumps(event.get("tool_input", {}), ensure_ascii=False)).replace("//", "/")
    reasons = [p for p in protected_patterns(cfg["protected"]) if p in blob]
    # Sibling assignment directories under this agent's own workspace root.
    own = re.match(re.escape(ws_root) + r"/([0-9a-z_-]+)", cwd)
    run_dir = own.group(0) if own else None
    for m in re.finditer(re.escape(ws_root) + r"/([0-9a-z_-]+)", blob):
        if ws_root + "/" + m.group(1) != run_dir:
            reasons.append("another assignment directory")
    if re.search(r"\.\.(/\.\.)+", blob):
        reasons.append("path escapes the workspace")
    if event.get("tool_name") == "Bash" and root_search(norm(event.get("tool_input", {}).get("command", ""))):
        reasons.append("disk-wide search outside the workspace")
    if event.get("tool_name") in ("Glob", "Grep"):
        path = norm(event.get("tool_input", {}).get("path") or "")
        if path and (path.startswith("/") or re.match(r"^[a-z]:", path)) and not path.startswith(run_dir or cwd):
            reasons.append("search root outside the workspace")
    if reasons:
        sys.stderr.write("Blocked by the environment: this location is outside the project and not available "
                         "in this session. Work inside the current project directory.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
