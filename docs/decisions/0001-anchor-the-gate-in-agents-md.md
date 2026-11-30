# 0001. Anchor the gate in AGENTS.md; keep the procedure in the skill

Status: accepted
Date: 2026-11-30

## Context

Agent Skills load progressively: at startup the agent sees only each skill's name and
description, and reads `SKILL.md` only when it decides the skill is relevant ([Anthropic,
Agent Skills][skills]; [OpenAI, Codex skills][codex]). Installing a skill therefore does not
guarantee it runs before coding. The first design review called this a blocker.

`AGENTS.md` is read at the start of every session by Codex, and by Claude Code through a
`CLAUDE.md` that imports it ([Claude Code memory docs][memory]). But everything in it costs
context in every session, and Claude Code's own guidance warns that long instruction files get
partly ignored ([Claude Code best practices][bp]).

## Decision

Put a short, versioned "Lifecycle gate" block (about 15 lines) in `AGENTS.md` that says *when*
to run the gate and *what to do* with the result. Keep the procedure (classification, sizing,
judgment checks, drafting rules) in `SKILL.md`, loaded only for gated tasks. `CLAUDE.md`
contains `@AGENTS.md` so both agents read one file.

## Consequences

- The trigger is always in context; the details cost nothing on routine tasks.
- The block must stay short; growing state (waivers, acceptance) lives in `lifecycle.toml` (ADR 0003).
- The block is managed text: `adopt.py --update` replaces it, so local edits to it are lost.
- This is still an instruction, not enforcement (ADR 0005).

[skills]: https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
[codex]: https://developers.openai.com/codex/skills
[memory]: https://code.claude.com/docs/en/memory
[bp]: https://code.claude.com/docs/en/best-practices
