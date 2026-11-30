# 0005. An instruction-based gate, with no provider-specific hooks in v0.1

Status: accepted
Date: 2026-11-30

## Context

Claude Code hooks can deterministically block actions, whereas instruction files are context,
not enforced configuration ([Claude Code best practices][bp]; [memory docs][memory]). But hooks
differ between Claude Code and Codex, and the user runs both. Böckeler also observed agents
ignoring parts of elaborate spec workflows, so heavy instructions give a false sense of
control ([martinfowler.com][sdd]).

## Decision

The gate is an instruction in `AGENTS.md` plus a deterministic checker the agent runs. No hooks
ship in v0.1. Repositories can additionally run the checker in CI as a merge check, which is
deterministic on any platform.

## Consequences

- One implementation works for both agents.
- An agent can still ignore the gate; the README states this plainly, and the eval scenarios
  measure how often it happens.
- An optional Claude Code hook may be added later as a separate, opt-in file.

[bp]: https://code.claude.com/docs/en/best-practices
[memory]: https://code.claude.com/docs/en/memory
[sdd]: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
