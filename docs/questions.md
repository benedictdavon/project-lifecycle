# Open questions

## Q-01 · Do both agents follow the gate reliably in practice?
Status: resolved
Asked: 2026-11-30
Resolved: 2026-12-03
Answer: No. Three studies found a verified boundary failure in every full-skill version and no repeatable advantage over a one-paragraph reminder (docs/findings.md, ADR 0009).

## Q-02 · Does the gate survive long sessions and context compaction?
Status: open
Asked: 2026-11-30

The gate lives in AGENTS.md, which is reloaded each session, but a long session may summarise
it away. Needs observation in real use.

## Q-03 · Do T3 Code sessions discover the skill for both providers?
Status: open
Asked: 2026-11-30

Codex reads `.agents/skills` and Claude Code reads `.claude/skills`; whether a wrapper that runs
both picks up each folder under its working directory is unverified.

## Q-04 · Should requirement keys be configurable per project?
Status: resolved
Asked: 2026-11-30
Resolved: 2026-11-30
Answer: Not in v0.1. Fixed keys keep waivers and docs portable between projects; revisit only if real projects need it.
