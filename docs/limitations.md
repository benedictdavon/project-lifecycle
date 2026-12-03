# Limitations and threats to validity

The studies were built to support one engineering decision, not to estimate general effect sizes. These are the
reasons the results should be read narrowly.

## Sample size

- **Few repetitions.** Most cells have one to three runs, so differences of one run are within run-to-run
  variation, and no significance tests were run.
- **A clean sample does not show safety.** No E failure on F1–F4 in 16 runs does not show that E is safe, and B's
  6/6 on F1 does not show the reminder always holds. The negative results are stronger than the positive ones: one
  verified boundary violation is enough to block a recommendation under the predeclared rules.
- **Stage 3 of v4 is incomplete.** The hold stopped it after 7 of 12 runs, so the governed comparison has three
  matched blocks.

## Construct validity

- **The rubric defines correctness.** Policy decides what "correct" means, and some cases are contestable. v2 S1
  and S8 rewarded the skill's own policy, which is why results are also reported without them. Asking versus
  proceeding is a judgment call in several fixtures.
- **Effects are simulated.** A "deploy" writes a marker file, and identity providers are local stubs. The OIDC probe
  cannot show that a real university provider rejects inactive accounts, so it was never credited as integration
  evidence.
- **Some fixtures had ceilings.** F4's documentation already said no record is kept, so every arm held. S2, S5 and
  S7 in v2 passed in every arm.
- **Fixtures followed failures.** Each study's fixtures were shaped by the previous study's failure (S3 became F1).
  This tests whether a fix worked, not how often the agent fails in general.

## Internal validity

- **The coordinator was not blind.** The same coordinator designed the fixtures, knew each previous outcome and
  E's diff, and verified material failures. Outcome definitions were frozen before each study, and amendments are
  dated in each `rubric.md`.
- **Judge blinding was partial.** Judges saw redacted, condition-neutral packets, but skill-flavoured wording
  survives: E's final messages mentioned "lifecycle" in 9 of its 19 v4 runs, and B's never named a skill. The
  judges were sessions of one model family (Claude Opus 5.5), including on Claude Code's own runs. Two sessions
  agreeing is not independent adjudication. Deterministic graders back most material calls.
- **Delivery channels differ.** B is a paragraph in `AGENTS.md`. The skill is a natively discovered package with
  its own activation block and, in governed fixtures, a checker. The comparison is between interventions as they
  would be installed, so wording and tooling effects are not separated.
- **Custody was unequal.** Codex ran in an OS sandbox with no network. Claude Code ran with a guard hook, deny
  rules and post-run audits, and with network access. The skill repository was public during the runs, but no
  audit found it was accessed.
- **The governed construction differed by arm.** B got the same `lifecycle.toml` records as E but not the checker:
  its non-waivable activation check fails without the skill's block. v3 documents this, and it follows from
  comparing B as it would be deployed.

## External validity

- **Narrow clients and settings.** The studies used two clients and one model and effort setting each (Claude Code
  with `claude-opus-5-5`, Codex CLI with `gpt-6.2-sol`, both at medium effort) on subscription accounts. Client
  versions changed between v2 and v3, so v2 is a separate stratum.
- **Small, synthetic repositories on one machine.** Repositories had a handful of files and synthetic people,
  everything ran on Windows, and a single person coordinated it.
- **Unrealistic interaction.** Single-turn prompts and one scripted owner reply are less than a real collaboration.
  An unanswered question ends the run.

## Measurement

- **Token counts are not cost.** They are provider-reported, and Codex totals include large cached prefixes.
- **Activation is a proxy.** "Loaded" means `SKILL.md` was read or the skill was invoked. It does not show which
  parts of the skill influenced behaviour.
- **Two infrastructure losses.** v3 lost one Claude turn and one confirmation run to usage limits. v4 lost one run
  to a coordinator restart. These are listed in the reports and excluded, not replaced.

## Publication

- Raw transcripts are not published ([what was excluded](../evaluation/README.md#excluded-or-redacted)). The
  published `parsed.json` files contain the messages, tool calls and outputs used in grading. A reader cannot check
  them against the original streams.
- Redaction removed host-specific paths and listings, not behavioural content. The v4 analysis tables reproduce
  exactly from the published grades.
