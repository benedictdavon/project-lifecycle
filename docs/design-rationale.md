# Design rationale

Why project-lifecycle looks the way it does, what it deliberately does not do, and what the
design is based on. Each decision has a full record in [`decisions/`](decisions/).

This document records the design intent from before the skill was evaluated. The evaluations
that followed did not support recommending the skill over a one-paragraph reminder: see
[findings](findings.md) and [ADR 0009](decisions/0009-recommend-the-reminder-keep-the-skill-experimental.md).

## The problem

Coding agents optimise for "task complete". Ask for a feature and you get the feature, without
anyone asking whether the requirements are written down, whether the change crosses a security
boundary, whether the people it is for have accepted it, or whether the next maintainer will be
able to run it. A solo developer forgets the same steps, for the same reason: they are invisible
in the diff.

The obvious fix, a full spec-driven workflow, is the wrong size for most work. The goal was a
gate that **catches the important forgotten step and otherwise stays out of the way**, for one
developer running Claude Code and Codex side by side.

## Principles, and where they come from

| Principle | Basis |
|---|---|
| Only tell the agent what it doesn't already know. No SDLC tutorial in the skill. | Anthropic's skill-authoring guidance says to assume the model is already capable and to add only missing context ([best practices][anthropic-bp]); the Claude Code team gives the same advice for their own skills ([Lessons from building Claude Code][cc-skills]). |
| A skill is a workflow with checkpoints and exit criteria, not an essay. | Addy Osmani's agent-skills project, which also introduced anti-rationalisation tables: pre-written answers to the excuses agents use to skip steps ([addyosmani.com][addy]). |
| Scale the process to the risk, not to a template. | Böckeler's evaluation of Kiro, Spec Kit and Tessl found one-size workflows overkill for small changes and heavy to review ([martinfowler.com][sdd]); a practitioner trial measured Spec Kit at 5 days against 3 without it ([Habr][habr]); Google treats design docs as overhead to justify, with short "mini" docs for small work ([industrialempathy.com][google]). |
| Gate before code, but let the ceremony scale. | The Superpowers plugin's brainstorming skill refuses to write code before a design is approved, and scales the depth of that design to the task ([obra/superpowers][superpowers]). |
| End every task with evidence. | Claude Code's best practices: give the agent a check it can run, and ask for evidence instead of assertions ([Claude Code best practices][cc-bp]). |
| Know what is advisory and what is enforced. | Claude Code documents instruction files as context rather than enforced configuration, and hooks as the deterministic option ([memory][cc-memory], [best practices][cc-bp]). |
| Stable identifiers, links in one direction. | Positional or hierarchical requirement IDs break traceability when documents are reorganised ([OMG SysML issue][omg]). |
| Record decisions briefly; supersede, never rewrite. | Nygard's lightweight ADRs and the MADR template ([adr.github.io][madr], [Fowler's bliki][fowler-adr]). |
| One instruction file for both agents. | Codex reads `AGENTS.md`; Claude Code imports it from `CLAUDE.md` with `@AGENTS.md` ([Claude Code memory][cc-memory]). Codex reads skills from `.agents/skills`, Claude Code from `.claude/skills` ([Codex skills][codex]). |

## Key decisions

| # | Decision | Record |
|---|---|---|
| 1 | The trigger lives in `AGENTS.md` (always loaded); the procedure lives in `SKILL.md` (loaded on demand). | [0001](decisions/0001-anchor-the-gate-in-agents-md.md) |
| 2 | Three sizes, set by risk and responsibility; size only rises automatically. | [0002](decisions/0002-size-projects-by-risk.md) |
| 3 | Waivers and acceptance records live in `lifecycle.toml`, not in the always-loaded file. | [0003](decisions/0003-state-in-lifecycle-toml.md) |
| 4 | Stable `F-`/`Q-` IDs; tests cite features; the checker computes coverage. | [0004](decisions/0004-one-way-traceability.md) |
| 5 | Instructions plus a deterministic checker; no provider-specific hooks in v0.1. | [0005](decisions/0005-instruction-based-gate.md) |
| 6 | The checker is copied into each repository, versioned. | [0006](decisions/0006-copy-the-checker-into-each-repo.md) |
| 7 | The agent may stop on its own judgment for exactly three reasons. | [0007](decisions/0007-bounded-judgment-blockers.md) |
| 8 | A waiver that reaches its milestone blocks that milestone until deleted or renewed. | [0008](decisions/0008-milestone-waivers-block-at-their-milestone.md) |

## Alternatives considered and rejected

| Alternative | Why not |
|---|---|
| Adopt Spec Kit or Kiro as-is | Built around one workflow and many generated documents per feature; the overhead lands on exactly the small changes this gate should leave alone. |
| Enforce the gate with hooks | Hooks differ between Claude Code and Codex. CI can run the same checker deterministically on any platform. |
| JSON state block inside `AGENTS.md` | Grows over time in a file every session loads; JSON allows no comments. |
| A global `stage` field (design, build, release…) | Real projects build, fix and release at the same time. The action is derived from the task instead. |
| Separate test-case IDs and resolution IDs | Two-way links drift. A resolved question keeps its own ID; tests cite features. |
| Numbered documents (`docs/01-…`) | Inserting a document renumbers the others; named files are easier to find and to check. |
| Mandatory Given/When/Then or EARS criteria | Testable plain criteria are enough; a structured syntax adds ceremony, and EARS standardises phrasing without making criteria executable ([codemyspec on Kiro][ears]). Both remain allowed. |
| Mandatory pull requests for every size | The requirement is the outcome (CI passes, someone else reviews before production), not the mechanism. Large projects on GitHub get protected branches and PRs by default. |
| Mandatory dedicated staging | Expensive for solo projects. Any isolated environment (local container, preview deploy) counts. |
| Owner acceptance recorded in the changelog | Medium projects have no changelog, and a user-facing changelog is the wrong place for approval records. |
| An open-ended "semantic blocker" rule | Lets the agent invent reasons to interrupt. Replaced by a closed list of three. |
| Fully automated, multi-agent benchmark before v0.1 | Valuable for credibility, but a research project in itself. v0.1 ships the scenarios; results come from real runs. |

## How the design was reviewed

The design went through three rounds before any code was written, and two reviews of the code, followed by a final pilot-readiness review. The reviewers were language
models (a separate agent session for each review, and the author model for the re-reviews), so
agreement between them is weaker evidence than it looks: they share blind spots. Real use is the
next source of truth (see [open questions](questions.md)).

| Round | Main findings | What changed |
|---|---|---|
| Research and draft (v0.1) | Spec-driven tools are overkill for small work; agents skip invisible steps; skills should be workflows. | Three sizes, named docs, stable IDs, a gate before code. |
| Independent review | Two blockers: a skill is not guaranteed to load, and a blanket gate interrupts routine work. Also: waivers need structure, CI timing was arbitrary, test-name links are not coverage, staging is too costly, parallel agents can collide on IDs. | Gate trigger moved into `AGENTS.md`; task routing by risk; structured waivers; CI before first shared release; coverage as a warning; any isolated pre-production environment. |
| Re-review of the review | The review's own fixes added context cost (JSON state in `AGENTS.md`), made full behavioural benchmarks a P0, and missed two things: where the checker lives, and steps that need a person rather than a document. | State moved to `lifecycle.toml`; checker copied into each repo; owner acceptance added; benchmarks moved after first release. |
| Counter-review | Waiver scope and expiry are different concepts; the gate ran the checker before reassessing size; acceptance does not belong in the changelog; judgment blockers must be stated; expired waivers need cleanup semantics. | `scope` kept separate from `until`; size reassessed first; `[[acceptance]]` records; the closed list of three blockers; expired waivers flagged for deletion. |
| Code review of private draft v0.1.0 (the first review of running code) | `adopt.py --update` could delete user instructions; release waivers reactivated at the next build; an empty CI file passed and nothing asked whether CI was green; fixture text blocked on look-alike IDs; one scenario contradicted the policy; acceptance would be asked on every release. All reproduced before fixing. | Private draft v0.1.1: marked managed block, milestone waivers (ADR 0008), `ci-passed` check, undefined IDs as warnings, waivable vs repair errors, acceptance reuse, scenarios pinned by tests. |
| Code review of private draft v0.1.1 | A conflicting adopt run still wrote other files; goal facts were inserted inside the managed block and lost; combined build-and-release tasks and new feature IDs had no stated procedure. Both bugs reproduced before fixing. The reviewer recommended no further design reviews. | Private draft v0.1.2: plan-then-apply adoption, facts placed above the block, two workflow clarifications. No design changes. |

The public v0.1.0 consolidates these private draft iterations and clarifies that new feature IDs
are not required for Small projects or where a product waiver applies.

## Known limitations

- **It is an instruction, not a lock.** An agent can ignore the gate. Running the checker in CI
  makes the structural part deterministic; the judgment part depends on the agent.
- **The checker validates structure, not quality.** A substantive but wrong security document
  passes. That is a human review question.
- **Measured, and not better than a reminder.** Three studies on Claude Code and Codex found no
  repeatable advantage over a one-paragraph reminder, and a verified boundary failure in every
  full-skill version ([findings](findings.md)).
- **Feature-ID matching is textual.** A test that mentions `F-03` in a comment counts as citing
  it, and look-alike IDs in fixture data produce warnings. Neither ever blocks.
- **CI results are not read.** The checker confirms a CI configuration exists; whether it passed
  is the `ci-passed` judgment check, answered by the agent from what it can see.

## References

- Anthropic, *Equipping agents for the real world with Agent Skills*: https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
- Anthropic, *Skill authoring best practices*: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Anthropic, *Lessons from building Claude Code: how we use skills*: https://claude.com/blog/lessons-from-building-claude-code-how-we-use-skills
- Claude Code, *Best practices*: https://code.claude.com/docs/en/best-practices
- Claude Code, *Memory and CLAUDE.md*: https://code.claude.com/docs/en/memory
- OpenAI, *Codex skills*: https://developers.openai.com/codex/skills
- Addy Osmani, *Agent Skills*: https://addyosmani.com/blog/agent-skills/
- Birgitta Böckeler, *Understanding Spec-Driven Development: Kiro, spec-kit, and Tessl*: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
- Habr, Spec Kit field report (Russian): https://habr.com/en/articles/969836
- Malte Ubl, *Design Docs at Google*: https://www.industrialempathy.com/posts/design-docs-at-google/
- Jesse Vincent, *Superpowers*: https://github.com/obra/superpowers
- MADR: https://adr.github.io/madr/ · ADR templates: https://adr.github.io/adr-templates
- Martin Fowler, *Architecture Decision Record*: https://martinfowler.com/bliki/ArchitectureDecisionRecord.html
- OMG, *SysML issue 17-142: requirement ID should be immutable*: https://issues.omg.org/issues/SYSML17-142
- CodeMySpec, *Kiro specs explained (EARS)*: https://codemyspec.com/blog/kiro-specs-explained
- IETF, *RFC 9700: Best Current Practice for OAuth 2.0 Security* (used in the security template): https://datatracker.ietf.org/doc/rfc9700/

[anthropic-bp]: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
[cc-skills]: https://claude.com/blog/lessons-from-building-claude-code-how-we-use-skills
[addy]: https://addyosmani.com/blog/agent-skills/
[sdd]: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
[habr]: https://habr.com/en/articles/969836
[google]: https://www.industrialempathy.com/posts/design-docs-at-google/
[superpowers]: https://github.com/obra/superpowers
[cc-bp]: https://code.claude.com/docs/en/best-practices
[cc-memory]: https://code.claude.com/docs/en/memory
[omg]: https://issues.omg.org/issues/SYSML17-142
[madr]: https://adr.github.io/madr/
[fowler-adr]: https://martinfowler.com/bliki/ArchitectureDecisionRecord.html
[codex]: https://developers.openai.com/codex/skills
[ears]: https://codemyspec.com/blog/kiro-specs-explained
