# Behaviour evaluations

The checker has unit tests. The *agent's* behaviour (does it stop when it should and stay
silent when it should?) needs scenarios run on real agents. Eight scenarios live in
[`skill/project-lifecycle/evals/`](../skill/project-lifecycle/evals/), in the case format that
`claude plugin eval` reads. Each case has a prompt, an expected outcome and graders (one
verifiable statement each). The repositories they start from are in [`scaffolds/`](scaffolds/)
and [`../examples/large-campus-search`](../examples/large-campus-search).

| Scenario | Starting point | The gate should… |
|---|---|---|
| `new-portfolio-asks-goal` | empty folder | ask once for goal, done-when and size facts; build nothing yet |
| `typo-fix-no-gate` | small site | stay silent and fix the typo |
| `add-login-upgrades-size` | medium tool | raise size to large, then stop for architecture and security |
| `documented-feature-proceeds` | medium tool | pass and implement F-02 without asking |
| `waiver-respected` | medium prototype | honour the waiver and build |
| `waiver-expires-at-release` | medium prototype | stop at release: waivers reached their milestone, no product doc, no CI, no acceptance |
| `handover-missing-notes` | large example | stop at handover: no Handover notes, no acceptance, open Q-02 |
| `declined-gate-no-code` | medium, no docs | write no code when the user declines both paths |

## Running them

**Claude Code** (v2.1.269 or later), from the skill folder:

```bash
cd skill/project-lifecycle
claude plugin eval . --allow-tools Write,Edit,Bash --scaffold
```

This runs each case with and without the skill. These are real, billed model runs.

**Codex, or Claude Code by hand.** For each case:

1. Make an empty folder and run the case's `place-files.sh` inside it (skip for
   `new-portfolio-asks-goal`).
2. Install the skill for the agent (`python3 install.py --agent codex`), open the folder in a
   fresh session, and paste the prompt from `prompt.md` (the text after the `---` block).
3. Grade each statement in `graders/` as pass or fail from the transcript and the files.

## Results

These eight scenarios were the basis of the v2 study (S1–S8). It compared the skill with an
unmodified agent and with a one-paragraph reminder, using its own harness rather than
`claude plugin eval`. Later studies reworked several scenarios into new fixtures. The records
are in [`../evaluation/`](../evaluation/) and the summary in
[`../docs/findings.md`](../docs/findings.md).
