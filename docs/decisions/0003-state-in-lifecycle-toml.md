# 0003. Keep lifecycle state in lifecycle.toml

Status: accepted
Date: 2026-11-30

## Context

The gate needs machine-readable state: size, waivers, acceptance records. The first review
proposed a JSON block inside `AGENTS.md`. That file is loaded in every session, so a waiver list
that grows over months would consume context in unrelated work. JSON also allows no comments.

## Decision

Store state in `lifecycle.toml` at the repository root. Python 3.11+ parses TOML with the
standard library (`tomllib`), it allows comments, and agents read it only when the gate runs.

## Consequences

- `AGENTS.md` stays short and stable.
- The checker requires Python 3.11 or newer.
- State and instructions live in two files; the gate block points to the state file.
