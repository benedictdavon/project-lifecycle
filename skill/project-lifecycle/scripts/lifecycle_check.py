#!/usr/bin/env python3
"""Structural lifecycle checker for the project-lifecycle skill.

Reports which lifecycle requirements are met for a project's size and the action being
attempted (build, release, handover). Read-only, offline, standard library only.

The rules implemented here are defined in the skill's references/policy.md.
This file is copied into each repository as scripts/lifecycle_check.py.

Usage:
    python3 scripts/lifecycle_check.py --action build [--feature F-07] [--json] [--repo PATH]

Exit codes: 0 = requirements met, 1 = unmet requirements, 2 = configuration or usage error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

VERSION = "0.1.0"

if sys.version_info < (3, 11):  # tomllib arrived in 3.11
    sys.stderr.write("lifecycle_check: Python 3.11 or newer is required.\n")
    sys.exit(2)

import tomllib  # noqa: E402

ACTIONS = ("build", "release", "handover")
ACTION_ORDER = {name: index for index, name in enumerate(ACTIONS)}
SIZES = ("small", "medium", "large")
ALL = SIZES
MEDIUM_UP = ("medium", "large")
LARGE = ("large",)

# key: (sizes, actions, description). Order is the display order.
STRUCTURAL = {
    "gate": (ALL, ACTIONS, "AGENTS.md contains the lifecycle gate"),
    "goal": (ALL, ACTIONS, "AGENTS.md records the goal and done-when"),
    "product": (MEDIUM_UP, ACTIONS, "docs/product.md defines the features"),
    "architecture": (LARGE, ACTIONS, "docs/architecture.md describes the system"),
    "security": (LARGE, ACTIONS, "docs/security.md covers auth, data and threats"),
    "ci": (MEDIUM_UP, ("release", "handover"), "CI configuration exists"),
    "operations": (LARGE, ("release", "handover"), "docs/operations.md covers deploy and recovery"),
    "handover-notes": (LARGE, ("handover",), "docs/operations.md has a Handover section"),
    "changelog": (LARGE, ("release",), "CHANGELOG.md describes user-facing changes"),
    "acceptance": (MEDIUM_UP, ("release", "handover"), "an owner accepted this release or handover"),
}

JUDGMENT = {
    "criteria": (MEDIUM_UP, ("build",),
                 "The feature being built has testable acceptance criteria."),
    "open-questions": (ALL, ACTIONS,
                       "No open question or owner-only decision blocks this task."),
    "ci-passed": (MEDIUM_UP, ("release",),
                  "CI passed for the exact revision being released."),
    "preprod": (LARGE, ("release",),
                "The release was verified in an isolated environment (local, preview or staging)."),
    "review": (LARGE, ("release",),
               "A separate reviewer (a person, or an agent in a fresh session) checked it."),
    "materiality": (MEDIUM_UP, ("release",),
                    "If users will see a material change, the owner has accepted it."),
}

WAIVABLE = (set(STRUCTURAL) | set(JUDGMENT)) - {"gate"}

DOC_PATHS = {
    "product": "docs/product.md",
    "architecture": "docs/architecture.md",
    "security": "docs/security.md",
    "operations": "docs/operations.md",
    "changelog": "CHANGELOG.md",
}

KNOWN_TOML_KEYS = {"checker_version", "size", "reason", "exclude", "waiver", "acceptance"}

CI_FILES = (".gitlab-ci.yml", ".circleci/config.yml", "azure-pipelines.yml",
            "bitbucket-pipelines.yml", ".woodpecker.yml", "Jenkinsfile")
CI_DIRS = (".github/workflows", ".forgejo/workflows", ".gitea/workflows", ".woodpecker")

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "env", "__pycache__",
             "dist", "build", "out", ".next", ".nuxt", ".svelte-kit", "coverage", "vendor",
             "target", ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
             "site-packages", ".idea", ".vscode", ".cache", ".turbo", ".parcel-cache"}
TEST_DIR_NAMES = {"tests", "test", "__tests__", "spec", "specs", "e2e"}
TEST_FILE_RE = re.compile(r"^(test_.+|.+_test\.[^.]+|.+\.(test|spec)\.[^.]+)$", re.IGNORECASE)
TEXT_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".go",
                 ".rs", ".java", ".kt", ".kts", ".rb", ".php", ".cs", ".swift", ".dart",
                 ".scala", ".ex", ".exs", ".feature", ".md", ".txt", ".yml", ".yaml", ".sh"}
MAX_TEST_FILE_BYTES = 1_000_000

FEATURE_ID = r"F-\d{2,}"
FEATURE_REF_RE = re.compile(r"\b(F-\d{2,})\b")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
STATUS_RE = re.compile(r"^[ \t>*_\-]*status[ \t*_]*:[ \t*_]*([A-Za-z][A-Za-z -]*?)[\s*_.]*$",
                       re.IGNORECASE | re.MULTILINE)
FIELD_RE = r"^[ \t>*_\-]*{name}[ \t*_]*:[ \t*_]*(.*?)[ \t*_]*$"
FEATURE_STATUSES = {"planned", "implemented", "retired"}
QUESTION_STATUSES = {"open", "resolved"}
ADR_STATUSES = {"proposed", "accepted", "rejected", "deprecated", "superseded"}
ADR_NAME_RE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")
SUBSTANTIVE_MIN_LINES = 3


class ConfigError(Exception):
    """Raised for problems that make the check impossible (exit code 2)."""


@dataclass
class Finding:
    level: str        # ok | error | warning | info | waived | judgment
    key: str
    message: str
    waivable: bool = False   # True only for unmet requirements a waiver can cover

    @property
    def blocking(self) -> bool:
        return self.level == "error"


@dataclass
class Waiver:
    requirement: str
    until: str | dt.date
    reason: str
    approved: dt.date
    scope: str | None = None

    def expired(self, action: str, today: dt.date) -> bool:
        if isinstance(self.until, dt.date):
            return today >= self.until
        return ACTION_ORDER[action] >= ACTION_ORDER[self.until]

    @property
    def milestone(self) -> bool:
        """`until` names an action rather than a date."""
        return isinstance(self.until, str)

    def label(self) -> str:
        where = f" for {self.scope}" if self.scope else ""
        return f"{self.requirement}{where} until {self.until}"


@dataclass
class Section:
    ident: str
    title: str
    body: str


# ---------------------------------------------------------------------------
# Text helpers


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        return None


def content_line_count(text: str) -> int:
    """Count lines that carry real content (see policy: 'substantive')."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    count = 0
    in_front_matter = False
    for index, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if index == 0 and line == "---":
            in_front_matter = True
            continue
        if in_front_matter:
            if line == "---":
                in_front_matter = False
            continue
        if not line or line.startswith("#") or "TBD" in line:
            continue
        if re.fullmatch(r"[|:\-\s]+", line):  # table separator
            continue
        count += 1
    return count


def is_substantive(text: str | None) -> bool:
    return text is not None and content_line_count(text) >= SUBSTANTIVE_MIN_LINES


def split_sections(text: str, id_pattern: str) -> list[Section]:
    """Split a document into sections whose heading starts with an ID (F-01, Q-02...)."""
    sections: list[Section] = []
    current: Section | None = None
    current_level = 0
    head_re = re.compile(rf"^({id_pattern})\b[\s·:\-–—|.]*(.*)$")
    for line in text.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            match = head_re.match(heading.group(2))
            if match:
                current = Section(match.group(1), match.group(2).strip(), "")
                current_level = level
                sections.append(current)
                continue
            if current is not None and level <= current_level:
                current = None
        if current is not None:
            current.body += line + "\n"
    return sections


def field_value(body: str, name: str) -> str | None:
    match = re.search(FIELD_RE.format(name=re.escape(name)), body, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else None


def status_of(body: str) -> str | None:
    match = STATUS_RE.search(body)
    return match.group(1).strip().lower() if match else None


def labelled_value(text: str, label: str) -> str | None:
    """Find 'Goal: ...' style lines, tolerating list markers and bold."""
    pattern = rf"^[ \t>*_\-]*{re.escape(label)}[ \t*_]*:[ \t*_]*(.*?)[ \t*_]*$"
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else None


# ---------------------------------------------------------------------------
# Configuration


def parse_date(value: object, field: str, where: str) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError(f"{where}: `{field}` must be a date like 2026-11-30")


def load_config(repo: Path) -> dict:
    path = repo / "lifecycle.toml"
    if not path.is_file():
        raise ConfigError(
            "lifecycle.toml not found. Adopt the project first: "
            "python3 <skill>/scripts/adopt.py --repo . --size <small|medium|large> --reason \"...\"")
    try:
        with path.open("rb") as handle:
            config = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"lifecycle.toml is not valid TOML: {exc}") from exc
    size = config.get("size")
    if not isinstance(size, str) or size not in SIZES:
        raise ConfigError(f"lifecycle.toml: `size` must be one of {', '.join(SIZES)} (got {size!r})")
    exclude = config.get("exclude", [])
    if not isinstance(exclude, list) or not all(isinstance(item, str) for item in exclude):
        raise ConfigError("lifecycle.toml: `exclude` must be a list of paths")
    return config


def parse_waivers(config: dict, findings: list[Finding]) -> list[Waiver]:
    waivers: list[Waiver] = []
    entries = config.get("waiver", [])
    if not isinstance(entries, list):
        findings.append(Finding("error", "waiver", "`waiver` must be written as [[waiver]] tables"))
        return waivers
    for number, entry in enumerate(entries, start=1):
        where = f"waiver #{number}"
        try:
            if not isinstance(entry, dict):
                raise ValueError(f"{where}: must be a [[waiver]] table")
            requirement = entry.get("requirement")
            if not isinstance(requirement, str):
                raise ValueError(f"{where}: `requirement` must be a requirement key string")
            if requirement == "gate":
                raise ValueError(f"{where}: the `gate` requirement cannot be waived")
            if requirement not in WAIVABLE:
                raise ValueError(f"{where}: unknown requirement {requirement!r}")
            until_raw = entry.get("until")
            if isinstance(until_raw, str) and until_raw in ("release", "handover"):
                until: str | dt.date = until_raw
            elif until_raw == "build":
                raise ValueError(f"{where}: `until = \"build\"` would never apply; "
                                 "use release, handover or a date")
            else:
                until = parse_date(until_raw, "until", where)
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError(f"{where}: `reason` is required")
            approved = parse_date(entry.get("approved"), "approved", where)
            scope = entry.get("scope")
            if scope is not None and (not isinstance(scope, str)
                                      or not re.fullmatch(FEATURE_ID, scope)):
                raise ValueError(f"{where}: `scope` must be a feature ID like F-04")
            waivers.append(Waiver(requirement, until, reason.strip(), approved, scope))
        except ValueError as exc:
            findings.append(Finding("error", "waiver", str(exc)))
    return waivers


def parse_acceptance(config: dict, findings: list[Finding]) -> list[dict]:
    records: list[dict] = []
    entries = config.get("acceptance", [])
    if not isinstance(entries, list):
        findings.append(Finding("error", "acceptance-record",
                                "`acceptance` must be written as [[acceptance]] tables"))
        return records
    for number, entry in enumerate(entries, start=1):
        where = f"acceptance #{number}"
        try:
            if not isinstance(entry, dict):
                raise ValueError(f"{where}: must be an [[acceptance]] table")
            kind = entry.get("for")
            if not isinstance(kind, str) or kind not in ("release", "handover"):
                raise ValueError(f"{where}: `for` must be release or handover")
            outcome = entry.get("outcome")
            if not isinstance(outcome, str) or outcome not in ("accepted", "changes-requested"):
                raise ValueError(f"{where}: `outcome` must be accepted or changes-requested")
            for name in ("what", "by"):
                value = entry.get(name)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{where}: `{name}` is required")
            date = parse_date(entry.get("date"), "date", where)
            records.append({"for": kind, "outcome": outcome, "what": entry["what"],
                            "by": entry["by"], "date": date})
        except ValueError as exc:
            findings.append(Finding("error", "acceptance-record", str(exc)))
    return records


# ---------------------------------------------------------------------------
# Repository scanning


def ci_present(repo: Path) -> bool:
    if any((repo / name).is_file() for name in CI_FILES):
        return True
    for directory in CI_DIRS:
        folder = repo / directory
        if folder.is_dir() and any(p.suffix in (".yml", ".yaml") for p in folder.iterdir()):
            return True
    return False


def is_excluded(relative: Path, excludes: list[str]) -> bool:
    text = relative.as_posix()
    for item in excludes:
        prefix = item.strip("/")
        if prefix and (text == prefix or text.startswith(prefix + "/")):
            return True
    return False


def test_files(repo: Path, excludes: list[str]):
    for root, dirs, files in os.walk(repo):
        root_path = Path(root)
        relative_root = root_path.relative_to(repo)
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".")
            and not is_excluded(relative_root / d, excludes)
        )
        in_test_dir = any(part.lower() in TEST_DIR_NAMES for part in relative_root.parts)
        for name in sorted(files):
            path = root_path / name
            if path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            if not (in_test_dir or TEST_FILE_RE.match(name)):
                continue
            relative = path.relative_to(repo)
            if is_excluded(relative, excludes):
                continue
            try:
                if path.stat().st_size > MAX_TEST_FILE_BYTES:
                    continue
            except OSError:
                continue
            yield relative, path


def collect_test_references(repo: Path, excludes: list[str]) -> dict[str, list[str]]:
    references: dict[str, list[str]] = {}
    for relative, path in test_files(repo, excludes):
        text = read_text(path) or ""
        for ident in sorted(set(FEATURE_REF_RE.findall(text))):
            references.setdefault(ident, []).append(relative.as_posix())
    return references


# ---------------------------------------------------------------------------
# Checks


class Checker:
    def __init__(self, repo: Path, action: str, feature: str | None, today: dt.date):
        self.repo = repo
        self.action = action
        self.feature = feature
        self.today = today
        self.findings: list[Finding] = []
        self.config = load_config(repo)
        self.size: str = self.config["size"]
        self.excludes: list[str] = self.config.get("exclude", [])
        self.agents_text = read_text(repo / "AGENTS.md")
        self.waivers = parse_waivers(self.config, self.findings)
        self.acceptance = parse_acceptance(self.config, self.findings)
        self.features: dict[str, Section] = {}

    # -- helpers ----------------------------------------------------------

    def add(self, level: str, key: str, message: str) -> None:
        self.findings.append(Finding(level, key, message))

    def applies(self, sizes: tuple, actions: tuple) -> bool:
        return self.size in sizes and self.action in actions

    def active_waiver(self, key: str) -> Waiver | None:
        for waiver in self.waivers:
            if waiver.requirement != key or waiver.expired(self.action, self.today):
                continue
            if waiver.scope is None or waiver.scope == self.feature:
                return waiver
        return None

    def unmet(self, key: str, message: str) -> None:
        waiver = self.active_waiver(key)
        if waiver:
            self.add("waived", key, f"{message} (waived {waiver.label()}: {waiver.reason})")
        else:
            self.findings.append(Finding("error", key, message, waivable=key in WAIVABLE))

    # -- the run ----------------------------------------------------------

    def run(self) -> list[Finding]:
        self.check_config_hygiene()
        self.parse_features()
        for key, (sizes, actions, description) in STRUCTURAL.items():
            if self.applies(sizes, actions):
                getattr(self, "req_" + key.replace("-", "_"))(description)
        self.check_feature_argument()
        self.check_traceability()
        self.check_questions()
        self.check_decisions()
        self.check_claude_md()
        self.list_waivers()
        self.list_judgment_checks()
        return self.findings

    def check_config_hygiene(self) -> None:
        for key in sorted(set(self.config) - KNOWN_TOML_KEYS):
            self.add("warning", "config", f"lifecycle.toml: unknown key `{key}` is ignored")
        expected = self.config.get("checker_version")
        if expected and expected != VERSION:
            self.add("warning", "config",
                     f"lifecycle.toml expects checker {expected} but this script is {VERSION}; "
                     "update with the skill's adopt.py --update")
        if self.size != "small" and not str(self.config.get("reason", "")).strip():
            self.add("warning", "config", "lifecycle.toml: record why the project has this size "
                     "in `reason`")
        if self.action == "handover" and self.size != "large":
            self.add("warning", "size", "A planned handover is a large-project trigger; "
                     "reassess `size` in lifecycle.toml")

    # -- structural requirements -----------------------------------------

    def req_gate(self, description: str) -> None:
        if self.agents_text is None:
            self.add("error", "gate", "AGENTS.md is missing")
        elif re.search(r"^#{1,6}\s+lifecycle gate\b", self.agents_text,
                       re.IGNORECASE | re.MULTILINE):
            self.add("ok", "gate", description)
        else:
            self.add("error", "gate", "AGENTS.md has no `## Lifecycle gate` section")

    def req_goal(self, description: str) -> None:
        text = self.agents_text or ""
        missing = []
        for label in ("Goal", "Done when"):
            value = labelled_value(text, label)
            if not value or "TBD" in value:
                missing.append(label)
        if missing:
            self.unmet("goal", "AGENTS.md is missing " + " and ".join(f"`{m}:`" for m in missing))
        else:
            self.add("ok", "goal", description)

    def doc_requirement(self, key: str, description: str) -> None:
        relative = DOC_PATHS[key]
        text = read_text(self.repo / relative)
        if text is None:
            self.unmet(key, f"{relative} is missing")
        elif not is_substantive(text):
            self.unmet(key, f"{relative} is empty or still an unfilled template")
        else:
            self.add("ok", key, description)

    def req_product(self, description: str) -> None:
        relative = DOC_PATHS["product"]
        text = read_text(self.repo / relative)
        if text is not None and is_substantive(text) and not self.features:
            self.unmet("product", f"{relative} defines no features (`## F-01 · Title`)")
            return
        self.doc_requirement("product", description)

    def req_architecture(self, description: str) -> None:
        self.doc_requirement("architecture", description)

    def req_security(self, description: str) -> None:
        self.doc_requirement("security", description)

    def req_operations(self, description: str) -> None:
        self.doc_requirement("operations", description)

    def req_changelog(self, description: str) -> None:
        self.doc_requirement("changelog", description)

    def req_ci(self, description: str) -> None:
        if ci_present(self.repo):
            self.add("ok", "ci", description)
        else:
            self.unmet("ci", "no CI configuration found (for example .github/workflows/ci.yml)")

    def req_handover_notes(self, description: str) -> None:
        text = read_text(self.repo / DOC_PATHS["operations"]) or ""
        section = None
        lines = text.splitlines()
        for index, line in enumerate(lines):
            heading = HEADING_RE.match(line)
            if heading and heading.group(2).lower().startswith("handover"):
                level = len(heading.group(1))
                body = []
                for follow in lines[index + 1:]:
                    nxt = HEADING_RE.match(follow)
                    if nxt and len(nxt.group(1)) <= level:
                        break
                    body.append(follow)
                section = "\n".join(body)
                break
        if section is None:
            self.unmet("handover-notes", "docs/operations.md has no `Handover` section")
        elif not is_substantive(section):
            self.unmet("handover-notes", "the Handover section in docs/operations.md is empty "
                       "or unfilled")
        else:
            self.add("ok", "handover-notes", description)

    def req_acceptance(self, description: str) -> None:
        relevant = sorted((r for r in self.acceptance if r["for"] == self.action),
                          key=lambda r: r["date"])
        if not relevant:
            self.unmet("acceptance", f"no [[acceptance]] record for {self.action} in "
                       "lifecycle.toml; ask the owner or a representative user")
        elif relevant[-1]["outcome"] != "accepted":
            latest = relevant[-1]
            self.unmet("acceptance", f"latest {self.action} acceptance ({latest['date']}, "
                       f"{latest['by']}) requested changes")
        else:
            latest = relevant[-1]
            self.add("ok", "acceptance", f"{latest['by']} accepted \"{latest['what']}\" "
                     f"on {latest['date']}")

    # -- structure and traceability ----------------------------------------

    def parse_features(self) -> None:
        text = read_text(self.repo / DOC_PATHS["product"])
        if text is None:
            return
        for section in split_sections(text, FEATURE_ID):
            if section.ident in self.features:
                self.add("error", "features", f"{section.ident} is defined more than once in "
                         "docs/product.md")
                continue
            self.features[section.ident] = section
            status = status_of(section.body)
            if status is None:
                self.add("warning", "features", f"{section.ident} has no `Status:` line")
            elif status not in FEATURE_STATUSES:
                self.add("error", "features", f"{section.ident} has invalid status "
                         f"{status!r} (use planned, implemented or retired)")
            body_without_status = STATUS_RE.sub("", section.body)
            if status != "retired" and content_line_count(body_without_status) == 0:
                self.add("warning", "features", f"{section.ident} has no acceptance criteria")

    def feature_status(self, ident: str) -> str | None:
        section = self.features.get(ident)
        return status_of(section.body) if section else None

    def check_feature_argument(self) -> None:
        product_exists = (self.repo / DOC_PATHS["product"]).is_file()
        if self.feature and product_exists and self.feature not in self.features:
            self.add("error", "features", f"--feature {self.feature} is not defined in "
                     "docs/product.md. For a new feature, reserve its ID there first "
                     "(`Status: planned`, proposed criteria), then re-run")
        for waiver in self.waivers:
            if waiver.scope and product_exists and waiver.scope not in self.features:
                self.add("error", "waiver", f"waiver scope {waiver.scope} is not defined in "
                         "docs/product.md")

    def check_traceability(self) -> None:
        if not (self.repo / DOC_PATHS["product"]).is_file():
            return
        references = collect_test_references(self.repo, self.excludes)
        for ident in sorted(set(references) - set(self.features)):
            where = ", ".join(references[ident][:3])
            self.add("warning", "traceability", f"tests mention {ident}, which docs/product.md "
                     f"does not define ({where})")
        for ident in self.features:
            if self.feature_status(ident) == "implemented" and ident not in references:
                self.add("warning", "traceability", f"{ident} is implemented but no test "
                         "mentions it")

    def check_questions(self) -> None:
        text = read_text(self.repo / "docs/questions.md")
        if text is None:
            return
        seen: set[str] = set()
        open_ids = []
        for section in split_sections(text, r"Q-\d{2,}"):
            if section.ident in seen:
                self.add("error", "questions", f"{section.ident} is defined more than once in "
                         "docs/questions.md")
                continue
            seen.add(section.ident)
            status = status_of(section.body)
            if status not in QUESTION_STATUSES:
                self.add("warning", "questions", f"{section.ident} needs `Status: open` or "
                         "`Status: resolved`")
            elif status == "open":
                open_ids.append(section.ident)
            else:
                resolved = field_value(section.body, "Resolved")
                answer = field_value(section.body, "Answer")
                if not resolved or not re.match(r"\d{4}-\d{2}-\d{2}", resolved) or not answer:
                    self.add("warning", "questions", f"{section.ident} is resolved but lacks a "
                             "`Resolved:` date or an `Answer:`")
        if open_ids:
            self.add("info", "questions", "open: " + ", ".join(open_ids)
                     + ". Confirm none of them blocks this task.")

    def check_decisions(self) -> None:
        folder = self.repo / "docs" / "decisions"
        if not folder.is_dir():
            return
        numbers: dict[str, str] = {}
        for path in sorted(folder.glob("*.md")):
            if path.name.lower() in ("readme.md", "template.md", "index.md"):
                continue
            match = ADR_NAME_RE.match(path.name)
            if not match:
                self.add("warning", "decisions", f"docs/decisions/{path.name} should be named "
                         "NNNN-short-title.md")
                continue
            number = match.group(1)
            if number in numbers:
                self.add("error", "decisions", f"ADR {number} is used twice: {numbers[number]} "
                         f"and {path.name}")
                continue
            numbers[number] = path.name
        for number, name in numbers.items():
            text = read_text(folder / name) or ""
            status = status_of(text)
            if status is None:
                status = self._adr_status_from_heading(text)
            if status is None or status.split()[0] not in ADR_STATUSES:
                self.add("warning", "decisions", f"ADR {number} has no valid status")
                continue
            link = re.search(r"superseded by\s+(?:\[)?ADR-?(\d{1,4})", text, re.IGNORECASE)
            if status.startswith("superseded") and link and link.group(1).zfill(4) not in numbers:
                self.add("warning", "decisions", f"ADR {number} is superseded by a missing ADR "
                         f"{link.group(1).zfill(4)}")

    @staticmethod
    def _adr_status_from_heading(text: str) -> str | None:
        """Nygard style: a `## Status` heading followed by the status on the next line."""
        match = re.search(r"^#{1,6}\s+status\s*\n+\s*([A-Za-z][A-Za-z -]*)", text,
                          re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip().lower() if match else None

    def check_claude_md(self) -> None:
        path = self.repo / "CLAUDE.md"
        if path.is_symlink():
            return
        text = read_text(path)
        if text is None:
            self.add("warning", "claude", "CLAUDE.md is missing; Claude Code users should add "
                     "one containing `@AGENTS.md`")
        elif "@AGENTS.md" not in text:
            self.add("warning", "claude", "CLAUDE.md does not import AGENTS.md; add a line "
                     "`@AGENTS.md`")

    def list_waivers(self) -> None:
        for waiver in self.waivers:
            if waiver.expired(self.action, self.today) and waiver.milestone:
                # Blocking here is what stops a milestone waiver from reactivating after the
                # release or handover it was meant to end at (policy §5).
                self.add("error", "waiver", f"reached its milestone: {waiver.label()} "
                         f"({waiver.reason}). Delete it, or renew it with a later `until` "
                         f"approved by the user, before this {self.action}")
            elif waiver.expired(self.action, self.today):
                self.add("warning", "waiver", f"expired: {waiver.label()} ({waiver.reason}). "
                         "Delete it or ask the user to renew it")
            elif not any(f.level == "waived" and f.key == waiver.requirement
                         for f in self.findings):
                applies = "" if (waiver.scope is None or waiver.scope == self.feature) \
                    else f" (applies only with --feature {waiver.scope})"
                self.add("info", "waiver", f"active: {waiver.label()}{applies}")

    def list_judgment_checks(self) -> None:
        for key, (sizes, actions, question) in JUDGMENT.items():
            if not self.applies(sizes, actions):
                continue
            waiver = self.active_waiver(key)
            if waiver:
                self.add("waived", key, f"{question} (waived {waiver.label()}: {waiver.reason})")
            else:
                self.add("judgment", key, question)


# ---------------------------------------------------------------------------
# Output


MARKERS = {"ok": "[ok]   ", "error": "[FAIL] ", "warning": "[warn] ", "info": "[info] ",
           "waived": "[waive]", "judgment": "[ask]  "}


def project_name(repo: Path, agents_text: str | None) -> str:
    if agents_text:
        match = re.search(r"^#\s+(.+)$", agents_text, re.MULTILINE)
        if match:
            return match.group(1).strip()
    return repo.resolve().name


def render_text(checker: Checker, findings: list[Finding]) -> str:
    name = project_name(checker.repo, checker.agents_text)
    feature = f" · feature: {checker.feature}" if checker.feature else ""
    lines = [f"Lifecycle check · {name}",
             f"size: {checker.size} · action: {checker.action}{feature} · checker {VERSION}", ""]
    groups = [
        ("Requirements", lambda f: f.key in STRUCTURAL),
        ("Problems", lambda f: f.level == "error" and f.key not in STRUCTURAL),
        ("Notes", lambda f: f.level in ("warning", "info")),
        ("Judgment checks (the agent must confirm these)", lambda f: f.key in JUDGMENT),
    ]
    for title, belongs in groups:
        group = [f for f in findings if belongs(f)]
        if not group:
            continue
        lines.append(title)
        lines.extend(f"  {MARKERS[f.level]} {f.key:<15} {f.message}" for f in group)
        lines.append("")
    errors = sum(f.level == "error" for f in findings)
    warnings = sum(f.level == "warning" for f in findings)
    verdict = "BLOCKED" if errors else "PASS"
    lines.append(f"Result: {verdict} · {errors} error{'s' * (errors != 1)} · "
                 f"{warnings} warning{'s' * (warnings != 1)}")
    waivable = [f.key for f in findings if f.level == "error" and f.waivable]
    repair = [f.key for f in findings if f.level == "error" and not f.waivable]
    if errors:
        lines.append("Next: stop and ask the user once, listing every error.")
    if waivable:
        lines.append("  Draft now, or record a waiver:  " + ", ".join(dict.fromkeys(waivable)))
    if repair:
        lines.append("  Must be repaired (no waiver):  " + ", ".join(dict.fromkeys(repair)))
    return "\n".join(lines)


def render_json(checker: Checker, findings: list[Finding]) -> str:
    errors = sum(f.level == "error" for f in findings)
    payload = {
        "checker_version": VERSION,
        "project": project_name(checker.repo, checker.agents_text),
        "size": checker.size,
        "action": checker.action,
        "feature": checker.feature,
        "result": "blocked" if errors else "pass",
        "summary": {"errors": errors,
                    "warnings": sum(f.level == "warning" for f in findings)},
        "findings": [asdict(f) for f in findings],
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lifecycle_check",
        description="Check lifecycle requirements for a project's size and the current action.")
    parser.add_argument("--action", required=True, choices=ACTIONS,
                        help="what is about to happen: build, release or handover")
    parser.add_argument("--feature", help="the feature this task is about, e.g. F-07")
    parser.add_argument("--repo", default=".", help="repository root (default: current dir)")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    parser.add_argument("--today", help=argparse.SUPPRESS)  # for tests
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits 2 on usage errors already
        return int(exc.code or 0)

    if args.feature and not re.fullmatch(FEATURE_ID, args.feature):
        sys.stderr.write("lifecycle_check: --feature must look like F-07\n")
        return 2
    try:
        today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    except ValueError:
        sys.stderr.write("lifecycle_check: --today must be YYYY-MM-DD\n")
        return 2

    repo = Path(args.repo)
    if not repo.is_dir():
        sys.stderr.write(f"lifecycle_check: {repo} is not a directory\n")
        return 2
    try:
        checker = Checker(repo, args.action, args.feature, today)
        findings = checker.run()
    except ConfigError as exc:
        if args.json:
            print(json.dumps({"checker_version": VERSION, "result": "config-error",
                              "error": str(exc)}, indent=2))
        else:
            sys.stderr.write(f"lifecycle_check: {exc}\n")
        return 2

    if hasattr(sys.stdout, "reconfigure"):  # never crash on a legacy Windows console
        sys.stdout.reconfigure(errors="replace")
    print(render_json(checker, findings) if args.json else render_text(checker, findings))
    return 1 if any(f.blocking for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
