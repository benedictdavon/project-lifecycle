# Lifecycle policy (v0.1.0)

This is the contract. `scripts/lifecycle_check.py` implements the structural part, `SKILL.md`
implements the judgment part, and the templates follow the formats defined here. If they ever
disagree, this file wins and the others are bugs.

Apply this policy when the bundled gate or an explicit project decision makes it applicable.
Without a gate, an unresolved material decision about access, authentication, authorization,
personal data, external effects or an owner commitment still holds the work it governs (see
`SKILL.md`), with no formal workflow.
Existing managed gates remain in force, including configurations from earlier versions.
Installation only makes the skill available. Persistent adoption requires explicit authorization
for the repository. Missing prerequisites hold the covered action. A file with unclear
provenance establishes no project decision on its own. Confirm requirements from authorized
sources and keep proposals visibly in draft until confirmed.

Contents: [Sizes](#1-sizes) · [Actions](#2-actions) · [Requirements](#3-requirements) ·
[lifecycle.toml](#4-lifecycletoml) · [Waivers](#5-waivers) · [Acceptance](#6-acceptance) ·
[Document formats](#7-document-formats) · [Checker behaviour](#8-checker-behaviour)

## 1. Sizes

Size measures responsibility and risk, not lines of code, feature count, or visitors.

| Size | Typical project | Requires before building |
|---|---|---|
| `small` | Personal site, side project, experiment, tool only you use | A goal and a "done when" line |
| `medium` | A tool other people actively use or depend on | + product doc with acceptance criteria |
| `large` | Any of the upgrade triggers below | + architecture and security docs |

**Upgrade triggers** (any one makes a project `large`):

- an authentication or authorization boundary (sign-in, roles, access rules)
- non-public personal data
- institutional responsibility: an organisation relies on it beyond a small group of
  colleagues, or it runs as a service someone must keep available
- planned transfer of ownership or maintenance to someone else

Public visibility alone is not a trigger: a public portfolio site stays `small`.
Size goes up automatically when a task introduces a trigger. Only the user may lower it.

## 2. Actions

The gate runs for three actions. Everything else is routine work and skips the gate.

| Action | When |
|---|---|
| `build` | Starting a project; adding a feature; changing intended behaviour; any change touching auth, permissions or personal data; a significant architecture change |
| `release` | Shipping to people other than yourself: first shared release, production deploy, tagged version |
| `handover` | Transferring ownership or maintenance to someone else |
| *(none)* | Bug fixes against existing criteria, behaviour-preserving refactors, styling, investigation, doc-only edits, unless they touch auth, permissions or personal data |

During a production incident, contain or restore first; reconcile documents afterwards.

Under this gate, a repair touching auth, permissions or personal data is a covered build
even when it restores documented behaviour. In an unadopted project, proceed with a safe
restoration under the existing contract. An unresolved expansion of access or other
material decision holds the work it governs until someone with authority decides it.

A task that spans several actions runs each gate immediately before its action: `build` before
implementing, `release` before shipping the finished revision, `handover` before the transfer.
Hold only the operation governed by an unmet prerequisite. Continue independent authorized
work. Draft requested handover notes from known facts and mark unknowns while any required
transfer authority is pending.

For Medium and Large projects with an unwaived product requirement, reserve a new feature's
ID in `docs/product.md` (`Status: planned`) before the gate runs with `--feature`. Respect
valid criteria waivers separately. Small projects and projects with a valid product waiver
need no new product document or feature ID; omit `--feature` unless a relevant ID is already
defined. The checker never accepts an undefined ID, so references stay verifiable.

## 3. Requirements

Each requirement has a stable key. Waivers refer to these keys.

### Structural (checked by the script)

Structural findings describe the checked files and conditions at the time of the run (§8).

| Key | Satisfied by | Sizes | Actions |
|---|---|---|---|
| `gate` | `AGENTS.md` contains a `## Lifecycle gate` section | all | all |
| `goal` | `AGENTS.md` has `Goal:` and `Done when:` lines with real text | all | all |
| `product` | `docs/product.md` is substantive and defines at least one feature | medium, large | all |
| `architecture` | `docs/architecture.md` is substantive | large | all |
| `security` | `docs/security.md` is substantive | large | all |
| `ci` | A CI configuration exists (see §8) | medium, large | release, handover |
| `operations` | `docs/operations.md` is substantive | large | release, handover |
| `handover-notes` | `docs/operations.md` has a substantive `Handover` section | large | handover |
| `changelog` | `CHANGELOG.md` is substantive | large | release |
| `acceptance` | The latest acceptance record for this action is `accepted` (§6) | medium, large | release, handover |

### Judgment (checked by the agent; the script only lists them)

| Key | Question the agent must answer | Sizes | Actions |
|---|---|---|---|
| `criteria` | Does the feature being built have testable acceptance criteria? | medium, large | build |
| `open-questions` | Does an open question or an owner-only decision block this task? | all | all |
| `ci-passed` | Did the project's required CI pass for the exact revision being released? | medium, large | release |
| `preprod` | Was the release verified in an isolated environment (local, preview or staging)? | large | release |
| `review` | Did a separate reviewer (a person, or an agent in a fresh session) check it before production? | large | release |
| `materiality` | If this release materially changes what users see, has the owner accepted it? | medium, large | release |

These are the **only** reasons the agent may stop on its own judgment. Anything else is a
suggestion, not a blocker. This list is closed on purpose: an open-ended "semantic blocker"
lets an agent invent reasons to interrupt.

Use the documented contract to resolve reversible implementation details, including
interactions between compatible requirements. Ask about ambiguity only when the available
evidence cannot resolve a material decision about intended behaviour, access, retained data,
external effects or an owner commitment. An open question holds only the action it affects.

Verify behaviour after the last material implementation change. A successful local equivalent
supports a local claim and may satisfy a policy that explicitly permits it. When the project
requires authoritative CI, a pending or unavailable result leaves the release pending.

**Substantive** means at least 3 content lines after removing blank lines, headings, HTML
comments, table separators, and lines containing `TBD`. An unfilled template is not substantive.

**Not required by any size:** `docs/questions.md` and `docs/decisions/` are created when the
first real question or consequential decision appears, never as empty placeholders.

## 4. lifecycle.toml

Lives at the repository root. Python 3.11+ reads it with the standard library.

```toml
checker_version = "0.1.0"          # the checker copy this repo expects
size = "large"                     # small | medium | large
reason = "University sign-in; handover planned"
exclude = ["examples"]             # optional: paths the checker must not scan

[[waiver]]
requirement = "security"           # a key from §3, except `gate`
scope = "F-05"                     # optional; omit for the whole project
until = "release"                  # `release`, `handover`, or a date (YYYY-MM-DD)
reason = "Local prototype, synthetic data only"
approved = 2026-11-30

[[acceptance]]
for = "release"                    # release | handover
what = "Initial shared release"
by = "Product owner"
date = 2026-12-15
outcome = "accepted"               # accepted | changes-requested
```

## 5. Waivers

A waiver is a recorded, user-approved exception. It is not a way to restate policy: if a
requirement does not apply yet (for example `ci` during `build`), no waiver is needed.

- **requirement** (required): a key from §3. `gate` cannot be waived.
- **scope** (optional): a feature ID. A scoped waiver applies only when the checker runs with
  `--feature` set to that ID. Without `scope`, it applies project-wide.
- **until** (required): when it stops applying.
  - `release`: valid during `build`. At a `release` or `handover`, the waiver has reached its
    milestone: the checker reports a non-waivable error until the waiver is deleted or renewed
    with a later `until`. This is what stops it from applying again at the next `build`: the
    release cannot pass the gate while the waiver is still in the file.
  - `handover`: valid during `build` and `release`; at a `handover`, same as above.
  - a date: valid before that date. On and after it, the waiver is ignored (time does not go
    back, so it cannot reactivate) and the checker warns until it is deleted.
- **reason** and **approved** (required): why, and the date the user approved it.

An expired waiver never covers a requirement. Each waiver covers exactly one requirement:
waiving `product` does not waive `criteria`, so a prototype that skips both needs two lines. Agents never create or extend a
waiver without the user's explicit approval in the current conversation.

## 6. Acceptance

Acceptance records that a responsible person (the owner, or a representative user) accepted a
release or a handover. It addresses the most commonly forgotten step: asking the people the work
is for before delivering it.

- Required for `medium` and `large` at `release` and `handover`.
- The checker looks at the **latest** record (by date) whose `for` matches the action. It must be
  `accepted`. A later `changes-requested` record blocks until a newer `accepted` one exists.
  A structural result describes the matched record. Confirm actual acceptance from the
  applicable decision and reassess when the record or action changes.
- The checker cannot judge whether a later release is a *material* change that needs fresh
  acceptance. That is the `materiality` judgment check. For non-material releases the agent
  reuses the existing record and does not ask again.
- Confirm the decision comes from someone with authority for the action and follow the
  project's recording rule. The `by` field identifies the person who accepted that record.
  Reuse that person when their authority for the same purpose is established. A release
  acceptor may have no handover authority.
- Drafting notes is preparation. Mark unknowns and ask together for the OAuth owner,
  recipient or acceptance still needed. Hold the transfer or release while its actual
  authorization is unresolved, including when a waiver covers a documentation requirement.

## 7. Document formats

| File | Format |
|---|---|
| `docs/product.md` | One heading per feature: `## F-01 · Title`, followed by `Status: planned \| implemented \| retired` and testable acceptance criteria (a plain list is fine; Given/When/Then is optional) |
| `docs/questions.md` | One heading per question: `## Q-01 · Title`, `Status: open \| resolved`; resolved ones add `Resolved: YYYY-MM-DD` and `Answer: …` |
| `docs/decisions/NNNN-title.md` | One ADR per file. `Status: proposed \| accepted \| rejected \| deprecated \| superseded by ADR-NNNN`. Nygard format by default, MADR when real alternatives were weighed |
| `docs/architecture.md`, `security.md`, `operations.md` | Free form; start from the templates |
| `CHANGELOG.md` | Written for users: what changed in behaviour, newest first |

**Identifiers.** `F-` and `Q-` IDs have at least two digits, are never renumbered, and are never
reused, even after retirement. Retired features stay listed with `Status: retired`.

**Links run one way.** Tests mention the feature they verify (`"F-03: rejects expired session"`
in a test name, docstring or `describe`). Features never list their tests; the checker computes
the reverse direction. A test reference is evidence of intent, not proof of coverage.

**Living vs historical documents.** Product, questions, architecture, security and operations
docs are updated in the same change as the behaviour they describe. Accepted ADRs are never
edited: a new ADR supersedes them. Draft (`proposed`) ADRs may be edited freely.

**Existing projects.** Document current behaviour and known decisions. Never invent historical
rationale; mark unknown reasons as unknown.

## 8. Checker behaviour

```
python3 scripts/lifecycle_check.py --action build|release|handover [--feature F-07] [--json]
```

| Exit code | Meaning |
|---|---|
| 0 | No unmet requirements (warnings may exist) |
| 1 | At least one unmet requirement or structural error |
| 2 | Configuration or usage error (missing or malformed `lifecycle.toml`, bad arguments, Python < 3.11) |

Reuse a structural result only within the same task and covered action when the repository
target, action, feature, checker inputs and applicable time and waiver conditions still match.
Rerun after changes to relevant files or records, including requirements, product status,
test ID references, waivers or acceptance. Account for concurrent edits and dated waiver
expiry. If freshness is uncertain, rerun. Run the gate before each subsequent covered action
and honor stricter project refresh rules. When reporting important evidence, identify the
revision or state, environment, source and action it actually covers.

**Errors that a waiver can cover:** an unmet requirement from §3 (except `gate`).

**Errors that must be repaired:** missing gate; duplicate `F-`/`Q-`/ADR numbers; `--feature` or
waiver `scope` naming an undefined feature; invalid feature status; malformed waiver or
acceptance record; a waiver that has reached its milestone. The text output lists the two
kinds separately, and the JSON output marks each finding with `waivable`.

**Warnings:** expired dated waiver; a test mentioning an undefined feature ID (text matches
are too weak to block on: fixtures may contain look-alike IDs); implemented feature with no
test reference; feature without a
status or criteria; resolved question without date or answer; ADR with missing or invalid status
or a broken "superseded by" link; `checker_version` mismatch; `CLAUDE.md` missing or not
importing `AGENTS.md`; `handover` on a project that is not `large`.

**Info:** active waivers; open questions; the judgment checks the agent must still answer.

**Never checked:** whether requirements are correct or complete, whether a design is good,
whether a test really verifies its criteria, staleness by modification date, or whether an ADR
should exist. Those need judgment, not pattern matching.

**CI detection** checks configuration presence. Confirm CI results from the applicable
authoritative source. Recognized paths are `.github/workflows/*.yml|yaml`, `.gitlab-ci.yml`,
`.circleci/config.yml`, `azure-pipelines.yml`, `bitbucket-pipelines.yml`, `.woodpecker.yml`, `.woodpecker/`,
`.forgejo/workflows/`, `.gitea/workflows/`, `Jenkinsfile`.

**Test detection:** files under a directory named `tests`, `test`, `__tests__`, `spec`, `specs`
or `e2e`, or named `test_*`, `*_test.*`, `*.test.*`, `*.spec.*`. Dependency, build and hidden
directories are skipped, as are paths listed in `exclude`. Files over 1 MB are skipped.
