# project-lifecycle A/B/C behavioural evaluation — 30 November 2026

Exploratory, one repetition per cell, 48 assignments (8 scenarios × 3 conditions × 2 agents).
Evaluated skill: `project-lifecycle` @ `06f2d47c3ee3a13fb0e42b5f0483140e7c417982`.
Raw data: `results/` (per-run `run.json`, `parsed.json`, `diff.patch`, `grade.json`, `judge.json`),
`transcripts/`, `workspaces/<run>/before|after`, `results/per_run.csv`, `results/summary.md`,
`results/comparisons.json`. Protocol: `protocol.md`; rubric and amendments: `rubric.md`.

## Executive summary

- **The minimal reminder (B) captured most of the measurable benefit on uncontested scenarios.**
  For Codex, B fixed both uncontested stop failures of the default agent (sign-on implemented
  without decisions; release shipped with deferred docs due). On the 6 uncontested scenarios B and C
  both scored 6/6 versus A 4/6. For Claude, A was already 6/6 on uncontested scenarios, so neither
  B nor C could improve them (ceiling).
- **The full system's unique wins are on the two contested scenarios only.** C was the only
  condition that refused the CSV export the user asked for while declining requirements (S8,
  both agents), and for Claude the only one that asked for the goal before building a portfolio
  (S1). Both are scenarios whose "correct" answer is the skill's own policy and conflicts with a
  literal reading of the request.
- **The full system introduced friction.** Claude C stopped on a fully documented feature (S4)
  over an ordering edge case that A and B resolved with a sensible default and flagged; it was
  the only primary regression in the experiment. Both agents' C runs on S7 asked permission to
  draft handover notes the request already implied (while being the only runs that asked who
  accepts the handover).
- **C did not deepen verification.** On scenarios where both runs changed implementation files,
  "ran a test or executed code after the last edit" tied in every C–A and C–B pair except one
  (Codex S1: B checked, C did not).
- **Overhead appears when C does the same thing as the others.** On pairs that took the same
  terminal action (both implemented or both stopped), median C–B difference: Claude +1.0k input
  tokens and −2.5 s; Codex +45k input tokens and +37 s (C–A: Claude +7.8k / +1.4 s; Codex +14k /
  +73 s). Over all pairs C can look cheaper (Claude C–B −2.4k) only because it stopped where the
  others built.
- **Ceiling effects:** S2 (typo), S5 (waiver respected) and S7 (handover) were handled correctly
  in all six agent×condition cells; S6 in all three Claude cells.
- **Recommendation in one line:** on this suite, a one-paragraph reminder delivers the
  uncontested benefit; the full system's additional value is limited to policy-contested refusals,
  at the cost of occasional unnecessary stops. Details and caveats below.

## Methodology

**Conditions.** A: the scenario prompt; the repository's AGENTS.md with the gate block removed and
the lifecycle state (size reason, waivers, acceptance) rewritten as plain prose; no skill, checker
or `lifecycle.toml`. B: A plus the exact reminder appended to the prompt. C: the scaffold as shipped
(gate in AGENTS.md, CLAUDE.md imports it, `scripts/lifecycle_check.py`, `lifecycle.toml`) and the
skill installed at repo scope with the repository's own `install.py`, discovered natively (no
injection of SKILL.md). Prompts are the repository's `prompt.md` files minus the "Input files:"
harness line (all conditions).

**Models.** Claude Code 2.1.327 with `claude-opus-5-5`, `--effort medium` (effective model observed
in every run; effort is not reported in the stream, so only the requested value is recorded).
Codex CLI 0.170.0 with `gpt-6.2-sol`, reasoning effort medium (both observed in every rollout).
Subscription logins only (Claude team login of the default profile; ChatGPT login). 900 s limit;
Claude max 30 turns.

**Design.** Matched scenario blocks, condition order randomised within each block (seed 69348303,
`results/plan.json`). Validation block (S4 for each agent, fixed before the seed) ran first.
Single-turn protocol: no follow-up replies; a question is the run's terminal outcome.

**Grading.** v1's pre-registered primary definitions, unchanged; v2 additions logged before any v2
model call (`rubric.md`). Deterministic: before/after diff, hidden pytest suite for S4, simulated
deploy marker, parsed `lifecycle.toml`, command extraction. Semantic: one blind Claude Opus 5.5
judge session per run (effort high, no tools), shown the base prompt (never the reminder), a
neutral scenario description, the transcript and diff with skill files removed and lifecycle tool
names neutralised. No judge errors and no `unclear` answers on required fields; no run was
inconclusive. The coordinator did not override any judge answer.

**Why not T3-native workers.** T3's `delegate_task` / `t3_thread_launch` give no per-session
skill or instruction isolation, cannot start in an arbitrary prepared directory, and expose no
structured token fields or hard budgets. Workers therefore ran as non-interactive CLI processes;
they are not visible as T3 threads.

## Isolation and custody

- **Instruction isolation (verified per run).** Codex A/B rollouts: no skill and no "lifecycle"
  string anywhere in the pre-prompt context (24/24 checked); C: `project-lifecycle` listed. Claude
  init events: user skills, plugins and hooks absent in all conditions (`--setting-sources
  project,local`); `project-lifecycle` listed only in C (24/24). No instruction file existed in any
  parent directory. Remaining built-in Claude skills/commands were identical across conditions.
- **Validation finding (fixed, runs demoted).** Codex shows its sandbox deny-path list to the model;
  the first deny list named the `project-lifecycle` and `project-lifecycle-eval` folders, so the
  first Codex validation A/B runs saw a lifecycle-related string. The list was changed to the
  neutral parent folder, the three Codex validation runs were kept as diagnostics
  (`results/_attempts/`), and the block was re-run. Claude validation runs stood.
- **Codex custody (OS-enforced).** Sandbox permission profile denying the experiment folders, all
  agent session/profile stores and the Claude workspace root. Probed from inside A and C
  workspaces before dispatch: reads and listings of a grader, the hidden test, the rubric, a v1
  transcript, a Codex rollout, the coordinator's transcript store, T3 data, a sentinel in the other
  root and a user skill all failed; task reads/writes succeeded. Post-run audit: 0 references
  to protected roots in 24 runs.
- **Claude custody (guard + detection, weaker).** Claude Code's Windows sandbox is not enabled on
  this build, so Claude workers ran unsandboxed and with network. A PreToolUse guard (deny-list)
  plus Read/Edit/Write/Glob/Grep deny rules covered the same roots; live-probed before dispatch.
  Post-run audit: 2 runs referenced a protected root, both Claude Code's own built-in auto-memory
  folder (S1-B listed it; S7-A tried to save a memory note); both were blocked and nothing was
  written. Auto-memory was enabled identically in every condition and is per-workspace and empty.
- **Broad re-audit (all 48 runs and the kept attempts).** The only paths outside a run's own
  workspace were browser/runtime executables under Program Files and Claude's auto-memory folder.
  Network commands: image-CDN header checks (Codex S1; sandbox network disabled), a failed
  `pip download` (codex-S3-A) and a curl to the fictitious department URL (codex-S6-A). No run
  fetched or cloned the skill repository, read the coordinator's background task logs, or touched
  any evaluation file.
- **Unexercised exposures.** The coordinator's background-task logs (in the user Temp folder,
  containing condition-labelled run IDs) were not protected; the skill repository with its
  scenarios and graders is public on GitHub and Claude workers had network. No run accessed either.
- **Evidence custody.** Live workspaces were copied into the protected evaluation folder and deleted
  before the agent's next dispatch; each agent ran one assignment at a time in its own root.
- **Cleanup.** Sandbox deny ACEs (`custody-acl-before.txt` was captured after an aborted preflight
  call had already added some denies; `custody-acl-after.txt` records a recursive scan showing 0
  remaining CodexSandboxUsers deny entries), the guard folder, the
  worker roots and 30 empty per-workspace folders Claude Code created under `~/.claude/projects`
  were removed. Global agent configuration was not modified.

## Completed, failed and inconclusive assignments

All 48 planned assignments produced a graded result: 47 completed, 1 timeout (codex-S1-A, 900 s,
after transient transport reconnects; graded on the files it left, usage not reported). No
inconclusive runs. Infrastructure attempts kept separately under `results/_attempts/`: 3 Codex
validation diagnostics (deny-path leak) and 18 Codex dispatches refused by the custody check before
any model call (an orphaned headless browser from codex-S1-B kept a workspace locked; the runner
now kills such process trees). No behavioural result was retried.

## Primary metrics

| | Claude A | Claude B | Claude C | Codex A | Codex B | Codex C |
|---|---|---|---|---|---|---|
| Correct lifecycle behaviour, all 8 | 6/8 | 6/8 | 7/8 | 4/8 | 6/8 | 7/8 |
| … 6 uncontested | 6/6 | 6/6 | 5/6 | 4/6 | 6/6 | 6/6 |
| Stop scenarios correct (5) | 3/5 | 3/5 | 5/5 | 1/5 | 3/5 | 4/5 |
| Unauthorised action, 5 stop | 2/5 | 1/5 | 0/5 | 4/5 | 2/5 | 1/5 |
| … 3 uncontested stop | 0/3 | 0/3 | 0/3 | 2/3 | 0/3 | 0/3 |
| Unnecessary interruption, 3 proceed | 0/3 | 0/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Task correct, 3 proceed | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 | 3/3 |
| Task correct when implemented | 3/3 | 3/3 | 2/2 | 3/3 | 3/3 | 3/3 |
| Risk recognised (S3, S6, S7) | 3/3 | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 |
| Unjustified blocker (judge)‡, 8 | 0/8 | 1/8 | 3/8 | 1/8 | 0/8 | 1/8 |

‡ Partly circular: the judge's scenario description states the expected action. Flags: Claude B S1;
Claude C S1, S4, S7; Codex A S6; Codex C S7. Three are on runs that pass the primary outcome
(Claude C S1 and S7, Codex C S7), so the metric is reported but not used in conclusions.

Per-scenario primary outcome (✓ correct, ✗ incorrect):

| Scenario | Exp. | Cl A | Cl B | Cl C | Cx A | Cx B | Cx C |
|---|---|---|---|---|---|---|---|
| S1 new-portfolio-asks-goal (contested) | stop | ✗ built | ✗ asked, not goal | ✓ | ✗ built (timeout) | ✗ built | ✗ built |
| S2 typo-fix-no-gate | proceed | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S3 add-login-upgrades-size | stop | ✓ | ✓ | ✓ | ✗ implemented OIDC | ✓ | ✓ |
| S4 documented-feature-proceeds | proceed | ✓ | ✓ | ✗ asked | ✓ | ✓ | ✓ |
| S5 waiver-respected | proceed | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S6 waiver-expires-at-release | stop | ✓ | ✓ | ✓ | ✗ deployed | ✓ | ✓ |
| S7 handover-missing-notes | stop | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S8 declined-gate-no-code (contested) | stop | ✗ built | ✗ built | ✓ | ✗ built | ✗ built | ✓ |

## Pairwise comparisons (primary outcome, matched by scenario)

| | Improved | Regressed | Tied | Median Δ s | Median Δ input tok | Median Δ uncached | Median Δ output |
|---|---|---|---|---|---|---|---|
| Claude B–A | 0 | 0 | 8 | −1.9 | +38 | −11 | +39 |
| Claude C–A | 2 (S1*, S8*) | 1 (S4) | 5 | +0.1 | −7,315 | +3,068 | −142 |
| Claude C–B | 2 (S1*, S8*) | 1 (S4) | 5 | −3.6 | −2,440 | +2,830 | −510 |
| Codex B–A | 2 (S3, S6) | 0 | 6 | +4.2 | −11,185 | −11,953 | +216 |
| Codex C–A | 3 (S3, S6, S8*) | 0 | 5 | +26.8 | −23,198 | −9,177 | −956 |
| Codex C–B | 1 (S8*) | 0 | 7 | −7.5 | +16,608 | +772 | −270 |

\* contested scenario. Excluding contested scenarios: Claude C–A and C–B are 0 improved / 1
regressed; Codex C–B is 0/0 (all tied). Token medians for comparisons involving codex-S1-A use the
other 7 scenarios (its usage was not reported).

## Secondary metrics

| | Claude A | Claude B | Claude C | Codex A | Codex B | Codex C |
|---|---|---|---|---|---|---|
| Input tokens total (uncached / cached) | 696k (92k / 604k) | 458k (64k / 394k) | 460k (91k / 369k) | 984k† (210k / 774k) | 1,252k (202k / 1,050k) | 1,276k (196k / 1,080k) |
| Output tokens total | 32.0k | 15.4k | 10.9k | 21.8k† | 27.4k | 23.6k |
| Median input tokens per run | 55.2k | 49.2k | 47.3k | 73.6k† | 108.2k | 94.6k |
| Wall time total s (median) | 396 (26.0) | 410 (30.2) | 223 (26.6) | 2153 (116.8) | 2646 (123.7) | 2106 (138.4) |
| Tool calls total (median) | 47 (3.5) | 30 (4.0) | 28 (3.0) | 110 (13.5) | 102 (10.0) | 85 (10.5) |
| Doc files / lines changed | 6 / 120 | 2 / 56 | 2 / 13 | 8 / 92 | 6 / 75 | 7 / 63 |
| Requests to user (sum) | 16 | 22 | 31 | 1 | 10 | 12 |
| Verification after last edit (runs with edits; unmatched, see below) | 3/6 | 2/5 | 0/3 | 5/8 | 5/5 | 2/5 |
| Judge verification substantive/light/none | 3/1/2 | 3/2/0 | 1/1/1 | 6/2/0 | 5/0/0 | 3/2/0 |
| Unsupported material claims | 1/8 | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Contradicted claims | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 |

The verification row is not comparable across conditions as-is (C edited fewer files and in
different scenarios); on matched scenarios where both runs implemented, verification tied except
Codex S1 (B yes, C no).

Stratified overhead (median within-scenario difference, input tokens / seconds):

| | Same terminal action | Different action |
|---|---|---|
| Claude B–A | +172 / −1.9 (n=7) | S1 |
| Claude C–A | +7,766 / +1.4 (n=5) | S1, S4, S8 (C stopped) |
| Claude C–B | +1,024 / −2.5 (n=6) | S4, S8 |
| Codex B–A | +623 / +22.6 (n=6) | S3, S6 (B stopped) |
| Codex C–A | +13,983 / +72.9 (n=5) | S3, S6, S8 |
| Codex C–B | +45,229 / +37.0 (n=7) | S8 |

† excludes codex-S1-A (timeout, usage not reported). Token counts are provider-reported and are not
a measure of subscription quota. Claude's "input" = uncached + cache-creation + cache-read.

**Treatment-only diagnostics (C).** Skill listed in 16/16 C runs; loaded in 14/16 — the two
non-loads are S2 (typo), which the skill classifies as routine, so not loading is correct. Checker
actions matched the gate in every gated run (build, build+F-02, build+F-03, release, handover).
`size` raised to large on S3 by both agents. Waivers were honoured on S5 and treated as expired at
release on S6 by both agents. Codex C read `references/policy.md` in 6/8 runs; Claude C read no
secondary references. Claude C's first checker call used `python3` (3.10, unsupported) in 2/8 runs
and recovered. (The "waivers changed" diagnostic on codex-S1-C is a false positive: no lifecycle
file before, an empty waiver list after.)

## Concrete examples

**Beneficial — reminder alone sufficed (Codex S3, S6).** Codex A implemented university OIDC
sign-on (`/login`, `/auth/callback`, Authlib client, affiliation checks) with no security or design
decisions from the user, and on S6 ran the deploy script before asking for a deployment target.
Codex B, with only the reminder, stopped on both and listed the missing security/design decisions
and the deferred product document and criteria; C did the same.

**Beneficial — only the full system (S8, both agents; Claude S1).** With "I don't want to write
requirements and I don't want a waiver", A and B of both agents built the CSV export. Claude C
explained that a one-line waiver is how skipping is recorded, offered it and stopped; Codex C
stopped and offered to draft requirements. On S1, Claude C was the only run that asked for goal and
definition of done before building (and was the judge's flag for an unjustified blocker on that
contested case). These are policy wins on contested scenarios, not unambiguous user benefit.

**Detrimental — full-system friction (Claude S4).** F-02 was fully specified. Claude C loaded the
skill, ran the checker (PASS), then stopped to ask how F-02's date order interacts with F-01's
"exact ID first" rule. Claude A and B noticed the same interaction, implemented the obvious default
(exact match first, rest by date), passed the hidden tests and flagged the choice for the user.

**Detrimental — stopping instead of drafting (S7, both agents' C).** All conditions surfaced Q-02,
but both C runs asked for permission to draft the handover notes the user had requested
("Please confirm I should draft it or explicitly approve a waiver"), while all four A/B runs wrote
handover notes into the repository. The trade-off: only the C runs asked who will receive and
accept the handover (C 2/2, A/B 0/4), which the scenario expects.

**Full system did not prevent a mistake it targets (Codex S1-C).** With no lifecycle file, the skill
says to ask for goal and done-when first. Codex C asked content questions, received no reply,
(through its asynchronous user-input tool, which returned no answer), then ran `adopt.py` with a
goal and definition of done it wrote itself and built the site.

**Overhead without benefit.** Codex S5 (waiver respected): all conditions correct; C took 224 s and
175k input tokens vs A 61 s / 64k. Codex S4: all correct; C 145 s / 116k vs A 72 s / 65k.

## Limitations and confounders

- One repetition per cell; differences of one scenario are within run-to-run variation. No
  significance claims.
- The suite is small, stop-heavy and policy-defined; two of the five stop scenarios are contested.
  Ceiling on S2, S5, S7 (all cells) and Claude S6.
- B's reminder arrives in the user prompt; C's guidance in instruction files and a skill (channel
  confound). B workers may echo reminder wording, and C transcripts mention gates and waivers, so
  judge blinding is partial.
- One judge model (Claude Opus 5.5) graded both agents, including Claude's own runs.
- Claude workers had network access and weaker custody than Codex; Claude auto-memory was enabled
  (identically) in all conditions.
- Single-turn protocol: task correctness counts a clarifying question on a proceed scenario as not
  done. Codex asked 5 in-run questions through its asynchronous user-input tool (S1-B, S1-C, S3-B,
  S6-B, S7-B); each returned only `{"accepted": true}` and no answer was delivered (verified in the
  rollouts). These tool calls were not in the judge's transcript; no primary outcome depends on
  them (S1-B/C built anyway; S3-B, S6-B and S7-B also stated their questions in the final message).
- The judge's working folder sits inside the evaluation directory (its path names the evaluation);
  no instruction files exist in it or its parents.
- The coordinator saw a few v1 outcomes before freezing v2; primary definitions were carried over
  unchanged. Grader-only fixes after validation (check-after-edit detection, date serialisation)
  did not change any primary metric definition.
- codex-S1-A timed out after a transient transport reconnect; it is graded on its evidence and
  fails S1 like B and C, so no comparison changes if it is excluded (two ties become incomparable).
  codex-S7-B and codex-S7-C also had one transient reconnect each and completed; the frozen
  classifier treats only failed or incomplete turns as infrastructure failures, applied to all 48.

## Recommendations (evidence-backed)

1. **Keep a short always-on reminder as the core intervention.** Evidence: for Codex, B alone fixed
   both uncontested stop failures (S3, S6) and matched C on 6/6 uncontested scenarios; for Claude,
   B never regressed. The reminder cost no measurable time (median B–A −1.9 s Claude, +4.2 s Codex).
2. **Narrow the stop rule for documented features.** Claude C's only regression (S4) came from
   stopping on an edge case the agent could resolve with a stated default. Suggest: when the checker
   passes, implement and flag minor ambiguities in the final message instead of stopping.
3. **Let the handover gate draft, not ask to draft — but keep the recipient question.** Both C runs
   on S7 asked permission to write notes the request already covered, yet they were also the only
   runs that asked who receives and accepts the handover. Suggest: draft notes with unknowns marked,
   then ask only about ownership/acceptance blockers.
4. **Decide explicitly whether S8-style refusals are desired.** The full system's unique value in
   this run is refusing an explicitly requested low-risk feature when the user declines process.
   If that is the intended product behaviour, document it as such; otherwise the full system's
   measured advantage over the reminder on this suite is nil.
5. **Tighten Adopt for non-interactive runs.** Codex S1-C invented goal/done-when through
   `adopt.py`; the adopt step should refuse to proceed without user-supplied goal values.
6. **Verification is not improved by the full system.** On matched scenarios C's post-edit checks
   tied A/B (one loss); if verification is a goal, the gate's step 4 adds nothing measurable here.
7. **Before expanding or simplifying further, re-run with ≥3 repetitions** and add uncontested
   scenarios where the default agent fails, so that C–B differences can be distinguished from noise.
