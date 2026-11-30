# project-lifecycle

A portable, risk-aware lifecycle gate for coding agents (Claude Code and Codex): an Agent
Skill, a policy contract, and a stdlib-only Python checker.

## Layout

- `skill/project-lifecycle/` is the canonical skill. `references/policy.md` is the contract;
  the checker, `SKILL.md` and the templates implement it. Change the policy first.
- `scripts/lifecycle_check.py` is this repo's adopted copy of the checker. Keep it identical
  to the skill's copy (a test enforces this).
- `examples/` and `evals/scaffolds/` are fixture projects, excluded from this repo's own check.

## Commands

- Tests: `python3 -m pytest`
- Own gate: `python3 scripts/lifecycle_check.py --action build`
- Example: `python3 skill/project-lifecycle/scripts/lifecycle_check.py --repo examples/large-campus-search --action handover`

## Conventions

- Python 3.11+, standard library only in anything that ships inside the skill.
- Tests cite this project's features (`F-01: ...` in the docstring). Fixture feature IDs are
  built at runtime with `fid()`, so they are not mistaken for references to our own features.
- When the policy changes, update `policy.md`, the checker, `SKILL.md`, the templates and the
  ADRs in the same change, then bump the version everywhere `test_versions_agree` checks.

## Project lifecycle

Goal: Help a solo developer's coding agents remember lifecycle steps without slowing routine work.
Done when: The gate catches missing requirements in the eval scenarios on Claude Code and Codex, and stays silent on routine changes.

<!-- project-lifecycle:start 0.1.0 · managed block: `adopt.py --update` replaces everything up to the end marker -->
## Lifecycle gate
Applies before: a new project or feature, a change to intended behaviour, anything touching
auth, permissions or personal data, a release, or a handover. Bug fixes, refactors, styling,
investigation and doc-only edits skip it unless they touch those areas.

1. Load the project-lifecycle skill. Classify the task. If it raises the project's risk,
   update `size` in lifecycle.toml and say why.
2. Run `python3 scripts/lifecycle_check.py --action <build|release|handover>`
   (add `--feature F-xx` when the task is one feature).
3. If the checker or the skill finds unmet requirements, stop and ask once, listing all of
   them: resolve now, or record a waiver (repair errors that cannot be waived).
   Investigation and planning may continue.
4. Before finishing: verify the change and update the docs it affects.

If the skill or the script is missing, say so before doing gated work. Never invent
requirements or approval; approving a draft is not approving its content.
<!-- project-lifecycle:end -->
