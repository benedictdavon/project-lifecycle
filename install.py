#!/usr/bin/env python3
"""Install the project-lifecycle skill for Claude Code and/or OpenAI Codex.

There is one canonical copy of the skill (skill/project-lifecycle). This script copies it
(no symlinks, so it works on Windows without extra privileges) into each agent's skill folder:

    agent    scope   destination
    claude   user    ~/.claude/skills/project-lifecycle
    claude   repo    <repo>/.claude/skills/project-lifecycle
    codex    user    ~/.agents/skills/project-lifecycle
    codex    repo    <repo>/.agents/skills/project-lifecycle

Older Codex releases read ~/.codex/skills instead; use --dest for that or any other location.

Usage:
    python3 install.py                          # both agents, user scope
    python3 install.py --agent codex --scope repo --repo ../my-project
    python3 install.py --dest ~/.codex/skills/project-lifecycle
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "skill" / "project-lifecycle"
NAME = "project-lifecycle"
FOLDERS = {"claude": ".claude/skills", "codex": ".agents/skills"}
IGNORE = shutil.ignore_patterns("evals", "__pycache__", "*.pyc", ".DS_Store")


def destinations(args: argparse.Namespace) -> list[Path]:
    if args.dest:
        return [Path(args.dest).expanduser()]
    base = Path.home() if args.scope == "user" else Path(args.repo).resolve()
    agents = ["claude", "codex"] if args.agent == "both" else [args.agent]
    return [base / FOLDERS[agent] / NAME for agent in agents]


def install(target: Path, force: bool, dry_run: bool) -> str:
    if target.exists():
        if not force:
            return f"skipped   {target} (exists; use --force to replace)"
        if not dry_run:
            shutil.rmtree(target)
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SOURCE, target, ignore=IGNORE)
    return f"{'would install' if dry_run else 'installed'} {target}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install the project-lifecycle skill.")
    parser.add_argument("--agent", choices=("claude", "codex", "both"), default="both")
    parser.add_argument("--scope", choices=("user", "repo"), default="user")
    parser.add_argument("--repo", default=".", help="repository root for --scope repo")
    parser.add_argument("--dest", help="install to this exact folder instead")
    parser.add_argument("--force", action="store_true", help="replace an existing install")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen")
    args = parser.parse_args(argv)

    if not (SOURCE / "SKILL.md").is_file():
        sys.stderr.write(f"install: {SOURCE} does not contain SKILL.md\n")
        return 2
    for target in destinations(args):
        print(install(target, args.force, args.dry_run))
    if not args.dry_run:
        print("\nRestart the agent so it picks up the skill. Then, in a project:\n"
              "  ask the agent to \"adopt the lifecycle gate\", or run\n"
              f"  python3 {Path('<skill-dir>') / 'scripts' / 'adopt.py'} --repo . --size small")
    return 0


if __name__ == "__main__":
    sys.exit(main())
