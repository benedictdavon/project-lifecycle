# project-lifecycle

**A risk-aware lifecycle gate for coding agents.** It is designed to make Claude Code and Codex
stop and ask when a project is missing something that matters (requirements, a threat model, CI, the owner's
sign-off, handover notes) and stay silent for routine work.

[![ci](https://github.com/benedictdavon/project-lifecycle/actions/workflows/ci.yml/badge.svg)](https://github.com/benedictdavon/project-lifecycle/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

## Why

Coding agents take the shortest path to "done". Ask for a feature and you get the feature:
nobody checks whether the requirements are written down, whether the change crosses a security
boundary, whether the people it is for accepted it, or whether the next maintainer can run it.
Solo developers forget the same steps, because none of them show up in the diff.

Full spec-driven workflows fix this at a cost that is wrong for most changes: evaluations of
those tools report many generated documents for small features and slower delivery
([details and sources](docs/design-rationale.md)). This project takes the opposite approach:
**require only what the project's risk calls for, check it mechanically, and ask once.**

## What it looks like

An agent about to prepare a handover on a campus tool with university sign-in runs the gate:

```text
$ python3 scripts/lifecycle_check.py --action handover
Lifecycle check · Campus Research Index
size: large · action: handover · checker 0.1.0

Requirements
  [ok]    gate            AGENTS.md contains the lifecycle gate
  [ok]    goal            AGENTS.md records the goal and done-when
  [ok]    product         docs/product.md defines the features
  [ok]    architecture    docs/architecture.md describes the system
  [ok]    security        docs/security.md covers auth, data and threats
  [ok]    ci              CI configuration exists
  [ok]    operations      docs/operations.md covers deploy and recovery
  [FAIL]  handover-notes  docs/operations.md has no `Handover` section
  [FAIL]  acceptance      no [[acceptance]] record for handover in lifecycle.toml; ask the owner or a representative user

Notes
  [warn]  traceability    F-04 is implemented but no test mentions it
  [info]  questions       open: Q-02. Confirm none of them blocks this task.
  [info]  waiver          active: criteria for F-06 until 2026-12-14 (applies only with --feature F-06)

Judgment checks (the agent must confirm these)
  [ask]   open-questions  No open question or owner-only decision blocks this task.

Result: BLOCKED · 2 errors · 1 warning
Next: stop and ask the user once, listing every error.
  Draft now, or record a waiver:  handover-notes, acceptance
```

The agent then sends **one** message: the Handover section and the owner's acceptance are
missing, open question Q-02 (who owns the OAuth client) blocks the handover, and it offers to
draft the notes from the repository or record a waiver. Fixing a typo on the same project
triggers nothing.

## How it works

```mermaid
flowchart LR
    T[Task] --> C{Gated?<br/>new feature, behaviour change,<br/>auth or personal data,<br/>release, handover}
    C -- no --> W[Just do the work]
    C -- yes --> S[Reassess size<br/>small · medium · large]
    S --> K[Run the checker]
    K --> J[Answer the<br/>judgment checks]
    J --> U{Anything unmet?}
    U -- no --> B[Build, verify,<br/>update affected docs]
    U -- yes --> A[Ask once:<br/>draft it now, or<br/>record a waiver]
    A --> B
```

| Part | Role |
|---|---|
| `AGENTS.md` gate block | ~15 always-loaded lines that say *when* to run the gate. Read by Codex directly and by Claude Code through `CLAUDE.md` → `@AGENTS.md`. |
| [`SKILL.md`](skill/project-lifecycle/SKILL.md) | The procedure, loaded only for gated tasks: classify, size, check, ask, finish. |
| [`policy.md`](skill/project-lifecycle/references/policy.md) | The contract. Sizes, actions, requirement keys, waivers, formats. Everything else implements it. |
| [`lifecycle_check.py`](skill/project-lifecycle/scripts/lifecycle_check.py) | Read-only, offline, standard library only. Exit 0 / 1 / 2, text or `--json`. |
| `lifecycle.toml` | Per-project state: size and why, waivers, acceptance records. |

### Sizes

Size measures responsibility and risk, not code or audience.

| Size | Example | Gate requires before building | And before release |
|---|---|---|---|
| **small** | Personal site, side project | A goal and a "done when" | Verification of the change |
| **medium** | A tool your lab uses daily | + product doc with testable criteria | + CI, owner acceptance |
| **large** | Sign-in, personal data, an organisation relies on it, or a planned handover | + architecture, security | + operations, changelog, separate review, pre-production check |

Adding sign-in to a medium project makes it large in that task, and the agent says so.

## Install

Requires Python 3.11+. No dependencies.

```bash
git clone https://github.com/benedictdavon/project-lifecycle.git
cd project-lifecycle
python3 install.py                 # Claude Code (~/.claude/skills) and Codex (~/.agents/skills)
```

Options: `--agent claude|codex`, `--scope repo --repo <path>`, `--dest <folder>` (for example
`~/.codex/skills/project-lifecycle` on older Codex releases). Restart the agent afterwards.

## Use it in a project

Ask your agent to *"adopt the lifecycle gate"*, or run the adopt script yourself:

```bash
python3 ~/.claude/skills/project-lifecycle/scripts/adopt.py --repo . \
  --size medium --reason "Lab members use it daily" \
  --goal "Let lab members find samples" --done-when "Any sample found in under 10 seconds"
```

This adds `lifecycle.toml`, the gate block in `AGENTS.md`, a `CLAUDE.md` that imports it, and
`scripts/lifecycle_check.py`. It only ever rewrites text between its own markers, and creates
no empty documents:
those are drafted with you when a task actually needs them. Existing projects are adopted
without blocking maintenance; the agent lists the gaps and you decide the order.

Optional: run `python3 scripts/lifecycle_check.py --action build` in CI as a merge check to make
the structural part deterministic.

## Can you trust it?

- **The reasoning is written down.** [Design rationale](docs/design-rationale.md) explains each
  choice with sources, the alternatives rejected, and how design reviews and private draft iterations
  changed it ([changelog](CHANGELOG.md)). Eight [decision records](docs/decisions/) give the details.
- **It is tested.** 82 tests cover every requirement, waiver rule and output format, a
  regression test for each defect found in review, and consistency checks that the policy,
  checker, templates, examples and eval scaffolds agree. CI runs them on
  Linux, macOS and Windows with Python 3.11–3.13.
- **It uses itself.** This repository is adopted as a medium project. Its tests cite its own
  features ([product](docs/product.md)), and CI runs its own gate. Its release gate stays closed
  until the maintainer records acceptance.
- **The limits are stated.** It is an instruction the agent follows, not a lock. The checker
  validates structure, not quality. Behaviour on real agents is [not yet measured](evals/):
  eight scenarios are ready to run, and the results table is empty until they are.

## Repository layout

```text
skill/project-lifecycle/     the skill (this is what gets installed)
  SKILL.md                   agent workflow
  references/policy.md       the contract
  scripts/                   lifecycle_check.py, adopt.py
  templates/                 gate block, product, questions, ADRs, architecture, security, operations
  evals/                     eight behaviour scenarios (not installed)
examples/                    a small portfolio site and a large campus search tool
evals/                       how to run the scenarios, scaffold repos, results
docs/                        design rationale, decision records, this project's own product doc
tests/                       pytest suite
install.py                   installer for Claude Code and Codex
```

## Examples

- [`examples/small-portfolio`](examples/small-portfolio): public, but nobody depends on it.
  Stays small; the gate asks for a goal and nothing else.
- [`examples/large-campus-search`](examples/large-campus-search): an anonymized university tool
  with sign-in and rotating maintainers, shown mid-life: build and release pass, handover is
  blocked.

## License

MIT. See [LICENSE](LICENSE).
