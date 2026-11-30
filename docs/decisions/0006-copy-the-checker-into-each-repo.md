# 0006. Copy the checker into each repository

Status: accepted
Date: 2026-11-30

## Context

Skills install to different folders per agent and scope (`~/.claude/skills`, `.agents/skills`,
and older Codex releases used `~/.codex/skills`). A gate instruction cannot name one path to the
checker, and CI runners cannot see a developer's personal skill folder.

## Decision

`adopt.py` copies the checker to `scripts/lifecycle_check.py` in each repository. The copy is
versioned (`VERSION` in the script, `checker_version` in `lifecycle.toml`), and
`adopt.py --update` refreshes it. Local modifications are reported, never silently overwritten.

## Consequences

- The gate instruction and CI use the same relative path everywhere.
- Copies can age; the checker warns when its version differs from `checker_version`.
- One small file is added to every adopted repository.
