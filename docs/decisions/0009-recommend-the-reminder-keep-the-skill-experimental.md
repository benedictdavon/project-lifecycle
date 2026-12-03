# 0009. Recommend the reminder; keep the full skill experimental

Status: accepted
Date: 2026-12-03
Supersedes the expectation in [0005](0005-instruction-based-gate.md) that measurement would confirm the
instruction-based gate.

## Context

ADR 0005 chose an instruction-based gate and left its effectiveness to measurement. Three studies then compared
the skill with a one-paragraph reminder on Claude Code and Codex ([findings](../findings.md)):

- v2: the reminder matched the original skill (C) on every uncontested scenario. C added unnecessary stops and,
  on Codex, governance setup nobody asked for.
- v3: the refined skill (D) removed that friction. On Codex it shipped an active sign-in policy built on its own
  guesses before the owner decided.
- v4: the authorization-corrected skill (E) fixed D's failure and did not over-block. It tied the reminder in all
  16 matched authorization blocks and cost more on Codex. In the governed stage it deleted two owner-approved
  waivers, which triggered the predeclared hold.

## Decision

- Recommend the minimal reminder ([reminder/AGENTS-reminder.md](../../reminder/AGENTS-reminder.md)) for ordinary
  projects.
- Do not recommend D or E as a governance mechanism. Each has a verified material failure.
- Keep the skill, checker and installer in the repository as experimental artifacts, unchanged from E. No further
  instruction-refinement cycle is planned.
- Treat independent enforcement and protected approval records as the direction to explore if governance is
  needed. Neither is implemented here.

## Consequences

- The README leads with the reminder and labels the skill as experimental.
- Existing adopters of the gate keep it. Running the checker in CI remains a deterministic structural check and is
  unaffected by this decision.
- The checker's message for a waiver that reaches its milestone ("Delete it, or renew it…") does not say who acts.
  It is left as evaluated so the published records stay reproducible. Anyone continuing the skill should change
  it first.
