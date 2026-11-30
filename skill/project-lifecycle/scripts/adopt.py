#!/usr/bin/env python3
"""Adopt the project-lifecycle gate into a new or existing repository.

What it does (and never more):
  * copies lifecycle_check.py to <repo>/scripts/lifecycle_check.py
  * creates lifecycle.toml if it does not exist
  * adds the Lifecycle gate block (and Goal / Done when lines) to AGENTS.md
  * creates CLAUDE.md containing `@AGENTS.md` if it does not exist

It only rewrites text between its own markers (<!-- project-lifecycle:start --> ... end), never
edits an existing CLAUDE.md, and never creates
product, security or other documents: those are drafted with the user when they are needed.

Usage:
    python3 adopt.py --repo . --size medium --reason "Lab members rely on it" \
        --goal "..." --done-when "..."
    python3 adopt.py --repo . --update     # refresh the checker copy and the gate block
    python3 adopt.py --repo . --dry-run    # show what would change

Exit codes: 0 = done, 1 = a conflict needs manual action (nothing was overwritten),
2 = usage error.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
CHECKER = HERE / "lifecycle_check.py"
GATE_TEMPLATE = SKILL_ROOT / "templates" / "agents-gate.md"
SIZES = ("small", "medium", "large")
GATE_HEADING_RE = re.compile(r"^#{1,6}\s+Lifecycle gate\b.*$", re.IGNORECASE | re.MULTILINE)
START_RE = re.compile(r"<!-- project-lifecycle:start\b[^>]*-->")
END_MARKER = "<!-- project-lifecycle:end -->"

# The private draft v0.1.0 block shipped without markers. It is replaced only if found verbatim; any other
# unmarked gate section might contain the user's own words, so adopt refuses to touch it.
LEGACY_BLOCKS = (
    """## Lifecycle gate
<!-- project-lifecycle 0.1.0 · managed block: refresh with the skill's adopt.py --update -->
Applies before: a new project or feature, a change to intended behaviour, anything touching
auth, permissions or personal data, a release, or a handover. Bug fixes, refactors, styling,
investigation and doc-only edits skip it unless they touch those areas.

1. Load the project-lifecycle skill. Classify the task. If it raises the project's risk,
   update `size` in lifecycle.toml and say why.
2. Run `python3 scripts/lifecycle_check.py --action <build|release|handover>`
   (add `--feature F-xx` when the task is one feature).
3. If the checker or the skill finds unmet requirements, stop and ask once, listing all of
   them: resolve now, or record a waiver. Investigation and planning may continue.
4. Before finishing: verify the change and update the docs it affects.

If the skill or the script is missing, say so before doing gated work. Never invent
requirements or approval; approving a draft is not approving its content.""",
)


def checker_version() -> str:
    match = re.search(r'^VERSION = "([^"]+)"', CHECKER.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise SystemExit("adopt: cannot read VERSION from lifecycle_check.py")
    return match.group(1)


def gate_block() -> str:
    return GATE_TEMPLATE.read_text(encoding="utf-8").strip() + "\n"


def toml_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Plan:
    """Collects every change first; nothing touches the disk until apply().

    If any step reports a conflict, apply() is never called, so a conflicting run leaves the
    repository exactly as it was. --dry-run uses the same path.
    """

    def __init__(self):
        self.ops: list[tuple[str, Path, object, str]] = []
        self.notes: list[str] = []
        self.conflicts = 0

    def write(self, path: Path, text: str, label: str) -> None:
        self.ops.append(("write", path, text, label))

    def copy(self, source: Path, target: Path, label: str) -> None:
        self.ops.append(("copy", target, source, label))

    def note(self, message: str) -> None:
        self.notes.append(message)

    def conflict(self, message: str) -> None:
        self.conflicts += 1
        self.notes.append("CONFLICT " + message)

    def apply(self) -> None:
        for kind, path, payload, _ in self.ops:
            path.parent.mkdir(parents=True, exist_ok=True)
            if kind == "write":
                path.write_text(payload, encoding="utf-8")
            else:
                shutil.copyfile(payload, path)

    def report(self, applied: bool) -> list[str]:
        verbs = {"write": ("wrote ", "would write"), "copy": ("copied", "would copy")}
        lines = [f"{verbs[kind][0 if applied else 1]}  {label}" for kind, _, _, label in self.ops]
        return lines + self.notes


def replace_managed_block(text: str, block: str) -> str | None:
    """Replace the marked block, or a verbatim legacy block. None means: do not touch."""
    start = START_RE.search(text)
    if start:
        end = text.find(END_MARKER, start.end())
        if end == -1:
            return None
        return text[:start.start()] + block.rstrip("\n") + text[end + len(END_MARKER):]
    for legacy in LEGACY_BLOCKS:
        if legacy in text:
            return text.replace(legacy, block.rstrip("\n"), 1)
    return None


def adopt_checker(repo: Path, plan: Plan, update: bool) -> None:
    target = repo / "scripts" / "lifecycle_check.py"
    if not target.exists():
        plan.copy(CHECKER, target, "scripts/lifecycle_check.py")
    elif target.read_bytes() == CHECKER.read_bytes():
        plan.note("ok      scripts/lifecycle_check.py is current")
    elif update:
        plan.copy(CHECKER, target, "scripts/lifecycle_check.py (updated)")
    else:
        plan.note("notice  scripts/lifecycle_check.py differs from the skill's copy; "
                  "run with --update to replace it")


def adopt_config(repo: Path, plan: Plan, args: argparse.Namespace, version: str) -> None:
    path = repo / "lifecycle.toml"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if args.update:
            new = re.sub(r'^checker_version\s*=\s*"[^"]*"', f'checker_version = "{version}"',
                         text, count=1, flags=re.MULTILINE)
            if new != text:
                plan.write(path, new, f"lifecycle.toml (checker_version = {version})")
        else:
            plan.note("ok      lifecycle.toml exists; left unchanged")
        return
    if not args.size:
        raise SystemExit("adopt: lifecycle.toml does not exist; pass --size small|medium|large "
                         "and --reason")
    reason = args.reason or ""
    if args.size != "small" and not reason.strip():
        raise SystemExit("adopt: --reason is required for medium and large projects "
                         "(who depends on it, auth, personal data, handover)")
    lines = [
        "# Lifecycle state for the project-lifecycle gate. Format: references/policy.md §4.",
        f'checker_version = "{version}"',
        f"size = {toml_string(args.size)}"
        "                    # small | medium | large; only the user may lower it",
        f"reason = {toml_string(reason)}",
        "",
        "# Waivers ([[waiver]]) and acceptance records ([[acceptance]]) are added here",
        "# with the user's explicit approval. See references/policy.md §5 and §6.",
        "",
    ]
    plan.write(path, "\n".join(lines), f"lifecycle.toml (size = {args.size})")


def adopt_agents(repo: Path, plan: Plan, args: argparse.Namespace) -> None:
    path = repo / "AGENTS.md"
    block = gate_block()
    goal = args.goal or "TBD"
    done = args.done_when or "TBD"
    if not path.exists():
        name = args.name or repo.resolve().name
        facts = f"## Project lifecycle\n\nGoal: {goal}\nDone when: {done}\n"
        plan.write(path, f"# {name}\n\n{facts}\n{block}", "AGENTS.md (new)")
        return
    text = path.read_text(encoding="utf-8")
    new = add_missing_facts(text, goal, done)
    if GATE_HEADING_RE.search(new):
        if args.update:
            replaced = replace_managed_block(new, block)
            if replaced is None:
                plan.conflict("AGENTS.md has a Lifecycle gate section without intact "
                              "project-lifecycle markers. adopt will not edit it, so none of your "
                              "text is lost. Replace that section by hand with "
                              "templates/agents-gate.md, then run --update again")
            else:
                new = replaced
    else:
        new = new.rstrip() + "\n\n" + block
    if new == text:
        plan.note("ok      AGENTS.md is current")
    else:
        plan.write(path, new, "AGENTS.md (managed parts updated; your content kept)")


def add_missing_facts(text: str, goal: str, done: str) -> str:
    """Add `Goal:` and `Done when:` independently; never change existing values."""
    def find(label: str):
        return re.search(rf"^[ \t*_\-]*{label}[ \t*_]*:.*$", text, re.IGNORECASE | re.MULTILINE)
    goal_line, done_line = find("Goal"), find("Done when")
    if goal_line and done_line:
        return text
    if goal_line:
        return text[:goal_line.end()] + f"\nDone when: {done}" + text[goal_line.end():]
    if done_line:
        return text[:done_line.start()] + f"Goal: {goal}\n" + text[done_line.start():]
    facts = f"## Project lifecycle\n\nGoal: {goal}\nDone when: {done}\n"
    gate = START_RE.search(text) or GATE_HEADING_RE.search(text)
    if gate:  # keep the facts above the managed block, never inside it
        return text[:gate.start()] + facts + "\n" + text[gate.start():]
    return text.rstrip() + "\n\n" + facts


def adopt_claude(repo: Path, plan: Plan) -> None:
    path = repo / "CLAUDE.md"
    if path.is_symlink():
        plan.note("ok      CLAUDE.md is a symlink (assumed to point at AGENTS.md)")
    elif not path.exists():
        plan.write(path, "@AGENTS.md\n", "CLAUDE.md (imports AGENTS.md)")
    elif "@AGENTS.md" in path.read_text(encoding="utf-8"):
        plan.note("ok      CLAUDE.md imports AGENTS.md")
    else:
        plan.note("action  CLAUDE.md exists but does not import AGENTS.md. Add the line "
                  "`@AGENTS.md` at the top yourself (adopt never edits your CLAUDE.md)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Adopt the project-lifecycle gate into a repo.")
    parser.add_argument("--repo", default=".", help="repository root (default: current dir)")
    parser.add_argument("--size", choices=SIZES, help="project size for a new lifecycle.toml")
    parser.add_argument("--reason", help="why the project has this size")
    parser.add_argument("--goal", help="one-line project goal for AGENTS.md")
    parser.add_argument("--done-when", dest="done_when", help="one-line definition of done")
    parser.add_argument("--name", help="project name for a new AGENTS.md heading")
    parser.add_argument("--update", action="store_true",
                        help="refresh the checker copy, gate block and checker_version")
    parser.add_argument("--dry-run", action="store_true", help="show changes without writing")
    args = parser.parse_args(argv)

    if sys.version_info < (3, 11):
        sys.stderr.write("adopt: the checker needs Python 3.11 or newer.\n")
        return 2
    repo = Path(args.repo)
    if not repo.is_dir():
        sys.stderr.write(f"adopt: {repo} is not a directory\n")
        return 2

    version = checker_version()
    plan = Plan()
    try:
        adopt_config(repo, plan, args, version)
    except SystemExit as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    adopt_checker(repo, plan, args.update)
    adopt_agents(repo, plan, args)
    adopt_claude(repo, plan)

    applied = not args.dry_run and plan.conflicts == 0
    if applied:
        plan.apply()
    print(f"project-lifecycle adopt · {repo.resolve()}")
    for line in plan.report(applied):
        print("  " + line)
    if plan.conflicts:
        print("\nNothing was changed. Resolve the conflict above, then run adopt again.")
        return 1
    if not args.dry_run:
        print("\nNext: python3 scripts/lifecycle_check.py --action build")
        agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
        for label in ("Goal", "Done when"):
            line = re.search(rf"^[ \t*_\-]*{label}[ \t*_]*:(.*)$", agents, re.I | re.M)
            if not line or not line.group(1).strip() or "TBD" in line.group(1):
                print(f"      AGENTS.md still needs a real `{label}:` line.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
