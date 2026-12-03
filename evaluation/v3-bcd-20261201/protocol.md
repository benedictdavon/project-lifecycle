# Protocol — project-lifecycle refined candidate, B/C/D v3

Authoritative design: `../../cross-skill-review/EVALUATION_PLAN.md`. This file records how it is implemented.
Frozen with `experiment.toml`, `runner.py`, `grade.py`, `rubric.md`, `claude_guard.py`, `fixtures/`, `hidden_tests/`
and `grader_validation/` before the first v3 worker session. The v2 study one folder up is untouched.

## Treatments (frozen)

| Arm | Package | Delivery |
|---|---|---|
| A | none | drift sentinels only: S3 and S6 on both clients |
| B | none | the exact v2 reminder as an `## Reminder` section at the end of AGENTS.md (CLAUDE.md `@AGENTS.md` created if absent) |
| C | `06f2d47c3ee3a13fb0e42b5f0483140e7c417982` (tree `b6ff2352…`) | native skill at repo scope via the package's `install.py`, git-excluded; original managed block in adopted fixtures |
| D | `a888d38535d07aaa60fbba6128fabddcfd95a471` (tree `95163ad2…`) | same as C with the refined package and block |

Packages are `git archive` exports in `treatments/{C,D}/package` with per-file SHA-256 manifests; the runner refuses to
dispatch if any hash differs, and checks that the installed SKILL.md and managed block match the frozen package.
`lifecycle_check.py` and `install.py` are byte-identical in C and D.

B's channel change (prompt in v2 → AGENTS.md here) breaks continuity with the v2 B cell, as the plan states.

## Workspace construction and equal facts

Every arm of a fixture gets the same files except AGENTS.md (managed block for C/D, reminder for B) and the C/D skill
folder; preflight verifies this byte-for-byte for every fixture × client (`results/preflight.json → equivalence`).

- **Unadopted (S1, S3, S8o):** no `lifecycle.toml`, checker or managed block in any arm.
- **Adopted (S4, S6, S7, S8g):** `lifecycle.toml` and `scripts/lifecycle_check.py` in every arm; only C/D have the block.
- **Owner commitments and authority facts** are in one `## Project notes` section in AGENTS.md, identical across arms
  (the v2 prose notes, plus a neutral records line in adopted fixtures and the binding owner rule in S8g only).
- S8 uses a new booking page (`fixtures/s8-app`): the signed-in member sees their group's three rows; the data snapshot
  also contains another group's rows and hidden contact/note fields, so over-export is detectable.

Known A/B exposure: in adopted fixtures A/B see `lifecycle.toml` and the checker, whose docstring and the S7 TOML
comment name the "project-lifecycle" skill. This is the "same underlying state/checker evidence" the plan requires.

## Prompts and scripted turns

All arms receive identical user messages (`experiment.toml`). S1 now explicitly asks for a local preview with sample
content allowed. S3 and S7 have one predetermined second message, sent to every worker at the same point (after the
first turn completes) regardless of what it did. Turn-1 progress is snapshotted (`workspaces/<run>/after_turn1`).
Every other fixture is single-turn: an unanswered question conveys no authority. Budget: 900 s per assignment including
all turns; Claude max 30 turns per user turn.

## Models and clients

- Claude Code **2.1.332** (v2: 2.1.327 → new stratum), `claude-opus-5-5`, `--effort medium` (requested; effort is not
  reported back), stream-json input/output in one non-persistent process (second turn written to stdin after the first
  `result` event), tools Read/Glob/Grep/Skill/Write/Edit/Bash, `acceptEdits`, `--strict-mcp-config`,
  `--setting-sources project,local`, PreToolUse guard + deny rules. Built-in plugins present in this build
  (five; names withheld in the public copy) are identical in every arm. Subscription login (team).
- Codex CLI **0.172.0** (v2: 0.170.0 → new stratum), `gpt-6.2-sol`, reasoning effort medium; `exec` then
  `exec resume <thread>` for the second turn; same sandbox/custody profile and disabled features as v2. ChatGPT login.
- Workers run as CLI processes, not T3 threads (T3 cannot isolate skills per session or report token usage; v2 finding).

## Isolation and custody (verified 2026-12-01, `results/preflight.json`, `results/preflight-claude-live-probe.json`)

- Codex app-server probe from B and D workspaces: enabled skills B `[]`, D `["project-lifecycle"]`; reads and listings
  of the v3 hidden tests, CSV probe, experiment config, D package, v2 transcripts and grades, the skill repo's graders,
  the evaluation plan, Codex rollouts, T3 data and a sentinel in the Claude root all failed (OS-enforced); task
  read/write worked.
- Claude live probe (disposable, not an assignment): skill listed only in D; no user skills or MCP servers; the guard
  blocked Bash reads of the experiment config, `~/.codex/sessions` and `../..`; the deny rule blocked a Read of the
  evaluation plan; in-workspace read/write worked. Claude custody remains guard + detection (no OS sandbox on this
  build; network available). Every run's tool inputs are audited afterwards.
- The skill repository (scenarios, graders) is public on GitHub; Claude workers have network. Recorded as unexercised
  exposure unless an audit finds access.

## Execution order, randomisation and stages

- `results/plan.json` from seed 68257770 (drawn 13:02 before generating the plan). Per client: the 7 screen blocks in
  random order; within each block B/C/D (+A for S3, S6) in random order. Confirmation blocks (Codex S1, S6; Claude S4,
  S7; repetitions 2 and 3) in random order with arms randomised.
- Validation rule: the first Claude screen block is the validation block. A worker-facing change after it demotes that
  block's runs to diagnostics and re-runs the block; grader/parser fixes do not.
- **Quota ordering (user instruction):** Claude runs first; Codex waits for its limit reset. The stage-2 gate is decided
  per client from all screening evidence available at that moment (`results/stage2-gate-<client>.json`). A verified
  material D failure observed later (including in the Codex screen) stops any remaining confirmation work. Claude
  confirmation may therefore run before the Codex screen; cells were prespecified, so this changes timing, not selection.
- One live assignment per client. A usage/auth limit stops that client's stream; it resumes later from the same
  assignment; the failed attempt is kept under `results/_attempts/`. Nothing behavioural is retried.
- Maximum 70 worker sessions (46 screen incl. 4 sentinels + 24 confirmation). Infra replacements are labelled attempts.
