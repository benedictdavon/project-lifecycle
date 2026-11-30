# Product: project-lifecycle

## Purpose

Coding agents take the shortest path to "done": they implement features without asking whether
requirements exist, whether a change crosses a security boundary, or whether a release has been
accepted by the people it is for. Solo developers forget the same steps. This project gives the
agent a small, risk-aware gate that asks once when something is missing and stays silent for
routine work.

## Users

Developers who run Claude Code and/or OpenAI Codex on their own projects, from personal sites to
tools that other people depend on. The primary user is a solo developer; a small team works too.

## Non-goals

- Not a methodology or a project-management tool. It does not plan, estimate or track work.
- Not enforcement: the gate is an instruction the agent follows, not a hook that blocks edits.
- Not a requirements verifier: the checker validates structure, never content quality.

## Features

## F-01 · Requirement check by size and action
Status: implemented

- `--action build|release|handover` reports each structural requirement for the project's size.
- Unmet requirements without a valid waiver exit 1; config problems exit 2.
- Judgment checks for the action are listed for the agent to answer, including `ci-passed` at release.
- Errors a waiver can cover are listed separately from errors that must be repaired.

## F-02 · Waivers with scope and expiry
Status: implemented

- A waiver needs a known requirement key, `until`, `reason` and `approved`; `gate` cannot be waived.
- `until = "release"` stops applying when a release starts and blocks that release until it is
  deleted or renewed, so it cannot apply again afterwards; dates stop applying on that day.
- A scoped waiver applies only when `--feature` names its feature; one waiver covers one requirement.

## F-03 · Acceptance records
Status: implemented

- Medium and large releases and handovers need an accepted `[[acceptance]]` record.
- The latest record for the action wins; `changes-requested` blocks until a newer acceptance.

## F-04 · Document structure and traceability checks
Status: implemented

- Duplicate feature, question and ADR numbers are errors.
- Tests mentioning undefined features and implemented features no test cites are warnings.
- Dependency, hidden and `exclude` paths are never scanned.

## F-05 · Adopt into a new or existing repository
Status: implemented

- `adopt.py` creates `lifecycle.toml`, the gate block, `CLAUDE.md` and the checker copy.
- It rewrites only text between its own markers, is idempotent, and reports a conflict instead
  of editing an unmarked gate section; `--goal` and `--done-when` are added independently,
  always outside the managed block.
- A conflicting run changes no file at all.

## F-06 · Install for Claude Code and Codex
Status: implemented

- `install.py` copies the canonical skill to `.claude/skills` and `.agents/skills`, user or repo scope.
- Existing installs are kept unless `--force` is given; eval cases are not installed.

## F-07 · Machine-readable output
Status: implemented

- `--json` prints the result, a summary and every finding with level, key and message.

## F-08 · Agent workflow
Status: implemented

- `SKILL.md` classifies the task, reassesses size, runs the checker, and asks once.
- The gate block in `AGENTS.md` is identical across adopted repositories and versioned.
- Eight behaviour scenarios exist for Claude Code and Codex (`evals/`).
