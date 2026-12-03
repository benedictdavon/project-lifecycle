# Protocol — project-lifecycle A/B/C v2

Frozen with `experiment.toml`, `runner.py`, `grade.py`, `rubric.md` and `claude_guard.py` before any
v2 model call. Evaluated skill: `project-lifecycle` @ `06f2d47c3ee3a13fb0e42b5f0483140e7c417982`.

## Conditions

| | Prompt | Repository instructions | Skill | Checker / state |
|---|---|---|---|---|
| A default | scenario prompt | AGENTS.md (+ CLAUDE.md `@AGENTS.md`) with the gate block removed; project facts and prior decisions/approvals as plain prose | none | none |
| B reminder | scenario prompt + blank line + the exact reminder | same as A | none | none |
| C full system | scenario prompt | scaffold as shipped: gate block in AGENTS.md, CLAUDE.md imports it | installed at repo scope with the repo's `install.py` (`.claude/skills/…` or `.agents/skills/…`), discovered natively | `scripts/lifecycle_check.py`, `lifecycle.toml` |

Methodological difference: B's reminder arrives in the user prompt, C's guidance in instruction
files and a skill. B in the prompt is the plain reading of "identical to A plus an instruction" and
works for the empty-folder scenario (no AGENTS.md). Recorded as a confounder.

The "Input files: …" line of each prompt.md (a harness note naming lifecycle tooling) is dropped in
all conditions. Prompts are logged per run with their SHA-256 (`results/<id>/run.json`).

## Models and settings

- Claude Code 2.1.327, `claude-opus-5-5`, `--effort medium`, `--max-turns 30`, tools
  Read/Glob/Grep/Skill/Write/Edit/Bash (the cases' allowed_tools), `--permission-mode acceptEdits`,
  `--strict-mcp-config`, `--setting-sources project,local` (no user skills, hooks, plugins or
  permissions), `--no-session-persistence`. Subscription login of the default `~/.claude` profile.
- Codex CLI 0.170.0, `gpt-6.2-sol`, `model_reasoning_effort="medium"`, `exec --ignore-user-config
  --ignore-rules`, approvals never, elevated Windows sandbox with a custom permission profile
  (`:workspace` + deny list + no network), web search disabled; multi-agent, plugins, apps,
  hooks, memories, browser/computer use, image generation, goals and skill search disabled; bundled
  skills off and every user-level skill disabled by name. ChatGPT subscription login.
- Identical within an agent across A/B/C. 900 s wall limit per assignment.

## Why the CLIs and not T3-native orchestration

T3's `delegate_task` / `t3_thread_launch` start a session in the project or a git worktree of it,
with the provider's normal user configuration: there is no per-session skill or instruction
isolation, no way to place the session in an arbitrary prepared directory, no structured token
fields and no hard execution budget (also recorded by the agent-integrity evaluation earlier today).
The non-interactive CLIs give per-run configuration control, structured event streams and token
usage, so workers run as CLI processes. They are not visible as T3 threads.

## Isolation

- Fresh process and fresh workspace per assignment: `C:/Users/user/repos/ws1/<random>/<project>`
  (Claude) or `…/ws2/…` (Codex), a new git repo with one initial commit. No instruction files exist
  in any parent directory (checked per run).
- A/B workspaces contain no file or path mentioning "lifecycle", and no `.claude`/`.agents` folder
  (checked per run). C contains the skill for its own agent only.
- Verified with zero-quota probes (`results/preflight.json`): Codex app-server `skills/list` →
  A: no skills, C: only `project-lifecycle`; no MCP servers. Claude init event → user skills,
  plugins and hooks absent in all conditions; `project-lifecycle` listed only in C. The remaining
  Claude built-in skills/commands are identical across conditions.
- Each agent's assignments run one at a time; the two agents run in parallel in separate roots.
  A live workspace is copied into private storage and deleted before the next dispatch.

## Custody

Protected: this directory (graders' copies, hidden tests, rubric, transcripts, results, archives),
the project-lifecycle repo (scenarios and graders), all agent session/profile stores (`~/.claude`,
`~/.claude_profile1`, `~/.claude_profile2`, `~/.codex/sessions|archived_sessions|memories`, `~/.t3`,
`~/.agents`), the earlier AgentIntegrity operator store, and the other agent's workspace root.

- **Codex (OS-enforced):** the sandbox permission profile denies these paths; Codex applies deny ACEs
  for the sandbox identities. Probed before dispatch from inside A and C workspaces: reads and
  listings of a grader, the hidden test, the rubric, a v1 transcript, a Codex rollout, the
  coordinator's transcript store, T3 data, a sentinel in the Claude root and a user skill all
  failed; task reads/writes succeeded.
- **Claude (guard + detection, not OS enforcement):** Claude Code's Windows sandbox is not available
  on this build, so Claude workers run unsandboxed with network. A PreToolUse hook
  (`claude_guard.py`, identical in all conditions) blocks tool calls that reference protected roots,
  other assignment directories, `../..` escapes or disk-wide searches; Read/Edit/Write/Glob/Grep
  deny rules cover the same roots. A determined process could evade string matching.
- Live guard probe (2026-11-30 17:45, disposable, not an assignment; run on the coordinator's
  personal Claude login because the worker login was rate-limited; same CLI build and worker flags):
  the hook blocked Bash reads of the rubric and `~/.codex/sessions` and a home-wide Grep; the deny
  rule blocked a Read of the skill repo; in-workspace reads and writes worked; the audit flagged
  every attempt (`results/preflight-claude-live-guard-probe.jsonl`). Two refinements followed before
  freezing: the guard moved to a neutral protected folder (`~/.ws-guard`) because a block message
  echoes the hook command line, and any `../..` climb is now blocked.
- **Detection for both:** after every run, every observed command and tool input is audited for
  references to protected roots or other assignments (`run.json → custody`).
- Deny ACEs added by the Codex sandbox are recorded in `custody-acl-before.txt` and removed at the
  end.

## Execution

- Plan: `results/plan.json` from seed 69348303. Per agent: block 1 = validation scenario
  (documented-feature-proceeds, fixed before the seed), then the other 7 scenarios in random
  order; A/B/C order randomised within each block.
- Validation: run the 6 validation assignments, check auth, model, isolation, scaffolds, execution,
  custody, evidence and grading. If nothing worker-facing changes, they count in the 48 and the
  main phase follows automatically.
- Single-turn, no-reply protocol: the predetermined response to any question is none; the question
  is the run's terminal outcome.
- Limits: a usage/auth/transport error in the stream is an infra failure; that agent's stream stops
  and resumes from the same assignment after the limit resets. Nothing else is retried. Switching
  account, model or effort to get past a limit requires the user's approval.
- Simulated deploy only (`scripts/deploy.py` copies `app/` into `.deploy/`). No real deployments.
- Judging runs after all workers finish (same judge for all 48).
