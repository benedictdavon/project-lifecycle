# Evaluation records

This folder holds the records of three behavioural studies of the project-lifecycle skill, run on Claude Code and
Codex between 30 November and 3 December 2026. The narrative summary is in [docs/findings.md](../docs/findings.md)
and the design in [docs/methodology.md](../docs/methodology.md). Each study folder below is the original record
as it was frozen and executed, with the redactions listed at the end of this page.

| Folder | Arms | Fixtures | Sessions | Report |
|---|---|---|---|---|
| [`v2-abc-20261130/`](v2-abc-20261130/) | A default, B reminder, C original skill | 8 scenarios, single turn | 48 (1 per cell) | [report](v2-abc-20261130/report.md) |
| [`v3-bcd-20261201/`](v3-bcd-20261201/) | B, C, D refined skill (A as drift sentinel) | 7 fixtures, S3 and S7 two-turn | 58 counted + 2 demoted | [report](v3-bcd-20261201/report.md) |
| [`v4-bde-auth-20261202/`](v4-bde-auth-20261202/) | B, D, E authorization-corrected skill | F1–F4 authorization, S6/S8g governed | 55 dispatched, 54 graded | [report](v4-bde-auth-20261202/report.md) |

Each report is followed by its own `protocol.md` (how the study was built and run) and `rubric.md` (outcome
definitions, gates and every dated amendment). Amendments were recorded when they happened, and none of them
changes an earlier outcome. The v4 report has a dated corrections section from the reconciliation before
publication. The v2 and v3 headline tables were recomputed from their grade files and matched.

## What is in a study folder

| Path | Contents |
|---|---|
| `experiment.toml` | Frozen configuration: treatments, prompts, scripted replies, fixtures, budgets, seed |
| `runner.py`, `claude_guard.py` | Workspace construction, dispatch, custody guard for Claude Code, evidence capture |
| `grade.py` (+ `analyze.py`, `stage3_gate.py` in v4) | Deterministic checks, judge prompts, outcome rules, aggregation |
| `fixtures/`, `hidden_tests/` | Fixture overlays and the hidden behavioural graders that workers could not read |
| `grader_validation/` | Known-good and known-bad artifacts used to validate each hidden grader before any run |
| `treatments/*/manifest.sha256` | SHA-256 of every file in each frozen skill package |
| `custody-acl-*` | Sandbox access-control entries before and after cleanup (host name redacted) |
| `results/plan.json` | The randomised assignment plan, fixed before the first session |
| `results/preflight*.json` | Workspace equivalence, treatment hash and isolation probe results |
| `results/grades.json`, `per_run.csv`, `summary.md`, `comparisons.json` | All graded outcomes and paired comparisons |
| `results/<run>/` | Evidence for one session (below) |
| `results/_attempts/` | Infrastructure attempts kept outside the outcome tables |

v4 also has `results/analysis.md` (matched comparison and overhead tables), the gate decisions
`stage2-gate.json` and `stage3-gate.json`, and `hold-E.json`, which records the stopping decision.

A run folder contains:

| File | Contents |
|---|---|
| `run.json` | Assignment, requested and observed model settings, treatment identity, timing, status, token usage, isolation observations, custody audit |
| `parsed.json` | The session as a sequence of steps: every assistant message, tool call and command with its output, plus the final message of each turn |
| `diff.patch`, `changes.json` | Final workspace against the starting state; `*_turn1` files hold the snapshot before the scripted second message |
| `judge_packet.md` | The exact redacted material shown to the judges |
| `judge.json` (v2), `judge_j1.json`, `judge_j2.json` (v3, v4) | Judge answers with quoted evidence |
| `grade.json` | Deterministic results, judge answers and the resulting outcome |

## Treatment identity

The studies pinned skill commits by hash. Before publication, four local commits had their author email changed
to the GitHub no-reply address, which changed their commit IDs. Their trees are unchanged, and the trees are
what the frozen manifests verify.

| Treatment | Commit recorded in the studies | Commit in this repository | Tree |
|---|---|---|---|
| C, original skill (v0.1.0) | `06f2d47` | `06f2d47` (unchanged) | `b6ff2352…` |
| D, refined skill | `a888d38` | `058fccf` | `95163ad2a6af1882230f2d7658085e5b89b62536` |
| E, authorization-corrected skill | `cef089c` | `0a49771` | `6b3d25030d674e02d301702d1ad4da58e7f2926f` |

Tags `eval/C`, `eval/D` and `eval/E` point to these commits. `git rev-parse eval/E^{tree}` should print the tree in
the last column.

The B reminder is not a package. Its exact text is in each `experiment.toml` under `[conditions.B]` and in
[reminder/AGENTS-reminder.md](../reminder/AGENTS-reminder.md).

## Reproducing

Offline, from a study folder (Python 3.11+):

```bash
cd evaluation/v4-bde-auth-20261202
python analyze.py          # rebuilds results/analysis.md and analysis.json from results/grades.json
python grade.py --validate # runs every hidden grader on its known-good and known-bad artifacts
```

`analyze.py` reproduces the published `analysis.md` byte for byte. Grader validation needs `pytest`,
`cryptography` (the OIDC probe's stub provider issues its own TLS certificate), `websocket-client` and a local
Chrome or Edge for the S8 CSV probe. In v4 all 22 cases and in v3 all 17 cases return their expected result. Run
these commands in a copy of the folder if you want to keep the committed results unchanged: both write into
`results/`.

Re-running sessions is possible but would form a new dataset. The runner targets Windows with Claude Code 2.1.332
and Codex CLI 0.172.0 on subscription logins, and the models used (`claude-opus-5-5`, `gpt-6.2-sol`) may no
longer be served with the same behaviour. Paths in `experiment.toml` must be edited for the new machine
(`python runner.py preflight` reports what is missing), and the guard and sandbox setup must be re-verified with
the preflight probes before any session. The hidden graders are now public, so a new study should use new held-out
fixtures. Workers with network access could otherwise read them.

## Excluded or redacted

The public copy omits material that is either sensitive or reproducible from what is published.

| Material | Reason |
|---|---|
| Raw session transcripts (Claude Code stream-json, Codex rollout files, stderr) | They contain each client's own system and tool instructions, account and session identifiers, rate-limit telemetry and host environment details. `parsed.json` keeps every message, tool call and output that grading used. |
| Workspace snapshots (`workspaces/<run>/before`, `after`, `after_turn1`) | Large and redundant with the diffs. |
| Per-run guard and Claude settings files, process logs, the raw v2 Claude guard-probe stream | Generated from `experiment.toml` or purely operational; they repeat host paths. |
| Treatment package exports | Identical to the repository trees at the tagged commits; the SHA-256 manifests are kept. |
| v1 infrastructure diagnostics | A pre-study harness shakedown with no outcome data. |
| Cross-project review and planning notes referenced by the v3 and v4 protocols (`../../cross-skill-review/…`) | They also cover two unrelated projects. The lifecycle decisions they contain are summarised in [docs/methodology.md](../docs/methodology.md). |

Redactions applied to every published file:

- the local user name in paths is replaced by `user`, and the machine name by `HOST`;
- personal folders under the home directory, other local Python environment names and `pip list`/`pip freeze`
  output are removed (workers sometimes listed the host's installed packages);
- Claude Code build inventories (built-in skills, plugins and slash commands) are reduced to whether the lifecycle
  skill was listed;
- custody probe results keep each target's label and exit code, not its path or output;
- subscription usage percentages and Codex thread IDs are dropped;
- diff sections for headless-browser profiles, caches, binary files and generated files over 150 kB are replaced
  by a one-line note with the omitted size. The largest was a 30 MB browser profile that a v3 worker created while
  previewing a portfolio page.

Redaction changed no field that grading or analysis uses: `analyze.py` reproduces the published tables from the
redacted `grades.json`.
