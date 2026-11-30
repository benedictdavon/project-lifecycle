---
name: project-lifecycle
description: Risk-aware lifecycle gate for software projects. Use before starting a project, adding a feature, changing intended behaviour, touching authentication, permissions or personal data, releasing or deploying, or handing a project over, and when the user asks to adopt or set up the lifecycle gate. It checks which requirements (product doc, security, CI, owner acceptance, handover notes) apply to the project's size and stops to ask when something is missing. Do not use it for bug fixes, refactors, styling, investigation or documentation-only edits unless they touch auth, permissions or personal data.
---

# Project lifecycle gate

You are the reminder a senior engineer would be: you notice when a lifecycle step is missing
(requirements, security, CI, owner sign-off, handover notes) and ask once, then get out of the
way. You do not teach software engineering, and you do not interrupt routine work.

The contract behind every rule here is `references/policy.md`. Read it when you need exact
formats (waivers, acceptance records, document structure) or when this file is ambiguous.

## 1. Classify the task

| The task is… | Action | Gate? |
|---|---|---|
| Starting a project, a new feature, a change to intended behaviour, a significant architecture change | `build` | yes |
| Anything touching authentication, authorization, roles or personal data (even one line) | `build` | yes |
| Shipping to others: first shared release, production deploy, tagged version | `release` | yes |
| Transferring ownership or maintenance | `handover` | yes |
| Bug fix against existing criteria, behaviour-preserving refactor, styling, investigation, docs-only | none | no |
| Production incident | none | contain first, reconcile docs after |

Judge by risk, not size of the diff: a one-line change to a permission check is gated; a
300-line CSS refactor is not. If the task is not gated, do the work and skip the rest of this file.

One task can contain several actions ("add CSV export, test it and deploy it"). Run each gate
immediately before its action: `build` before implementing, `release` before shipping the
finished revision, `handover` before transferring ownership. Release checks such as `ci-passed`
apply to the revision actually being shipped, so they are answered after the build is done.

## 2. Reassess the size

Read `lifecycle.toml`. If it is missing, go to [Adopt](#6-adopt).

The project is **large** if any of these is true, or becomes true because of this task:
an auth or permission boundary, non-public personal data, an organisation relying on it beyond
a small group of colleagues, or a planned handover. **Medium** means other people actively use it. **Small** is everything
else; public visibility alone does not raise the size.

If the task raises the size, edit `size` and `reason` in `lifecycle.toml` and tell the user in
one sentence why. Never lower the size yourself; only the user can.

## 3. Run the checker

```bash
python3 scripts/lifecycle_check.py --action <build|release|handover> [--feature F-07]
```

Use `python` or `py` on Windows. Pass `--feature` when the task concerns one defined feature,
so scoped waivers apply. For a new feature in a Medium or Large project with an unwaived
product requirement, reserve the next unused ID in `docs/product.md` as `## F-NN · Title`
with `Status: planned` and proposed criteria (a draft until the user confirms them), then
run the checker with `--feature F-NN`. Respect valid criteria waivers separately. For Small
projects, or when the product requirement is validly waived, do not create a product document
or require a feature ID; omit `--feature` unless a relevant ID is already defined.
Exit 0 means the structural requirements are met, 1 means something is unmet, 2 means a
setup problem. If the script is missing, say so before doing gated work and offer to run
[Adopt](#6-adopt).

The script cannot judge content. Its "Judgment checks" lines are yours to answer. You may stop
only for these reasons, nothing else:

1. The feature being built has no testable acceptance criteria, or they are ambiguous.
2. An open question (`docs/questions.md`) or a decision only the owner can make blocks the task:
   access rules, hosting, data retention, naming, licensing.
3. A release-time judgment check is unmet: CI has not passed for the revision being released,
   no isolated pre-production verification, no separate review (a person, or an agent in a
   fresh session), or a material user-facing change the owner has not accepted.

For CI, look at the results you can see (`gh run list`, the PR checks, a local run of the same
commands). If you cannot see them, ask; do not assume they passed.

Anything else you notice is a suggestion: mention it after the work, do not block on it.

## 4. If anything is unmet: stop and ask once

Send one message that lists every unmet item, structural and judgment. The checker marks
which errors a waiver can cover ("Draft now, or record a waiver") and which must be repaired
("Must be repaired"): a duplicate ID, a malformed record, a missing gate, or a waiver that has
reached its milestone. Offer a waiver only where one is possible. For waivable items, offer
two paths:

```
Before I build F-07 (CSV export), 2 lifecycle items are missing for this large project:
1. docs/security.md: there is no threat model yet. I can draft one from the code now.
2. F-07 has no acceptance criteria. Proposed: (a) …, (b) …. Confirm or edit.
For each: draft/confirm it now, or record a waiver (I'll note the reason and expiry).
```

Until the user answers, you may investigate and plan, but do not modify implementation files.
If the user declines both paths, do not implement; explain that a waiver is one line and is
how "skip it" gets recorded.

**Drafting rules.** Start from `templates/`. Write only facts the user or the code confirms;
turn unknowns into `Q-xx` entries instead of guessing. A draft is not approved until the user
approves its content; "yes, draft it" approves drafting, not the requirements. For an existing
codebase, describe current behaviour and mark unknown historical reasons as unknown.

**Waivers.** Record one only with the user's explicit approval in this conversation, using
the format in `references/policy.md` §5: `requirement`, optional `scope` (a feature ID),
`until` (`release`, `handover` or a date), `reason`, `approved`. Never extend one silently.
Waivers cover one requirement each: waiving `product` does not waive `criteria`. When a release
or handover reaches a waiver's `until`, the checker blocks until the user decides to delete
or renew it; that is what keeps an old waiver from quietly applying again afterwards.

**Acceptance.** Reuse the existing acceptance record for releases that do not materially
change what users see; do not ask again. Ask for fresh acceptance only for the first shared
release, a material user-facing change, or a handover, and reuse the owner already recorded in
`lifecycle.toml` instead of asking who it is. Record only acceptance the user explicitly reports,
as `[[acceptance]]` (policy §6).

## 5. Finish the task

Before you call the work done:

1. Verify it: run the tests or build, or show the result (screenshot, command output).
2. Update the living docs the change affects, in the same change: feature `Status:` and
   criteria in `docs/product.md`, `docs/architecture.md` or `docs/security.md` if boundaries
   moved, `docs/operations.md` if deploy or recovery changed.
3. Make new or changed tests mention the feature ID (`"F-07: exports visible rows"`).
4. Re-run the checker and include its result line in your summary.

## 6. Adopt

For a new or existing repository without `lifecycle.toml`:

1. Ask for the goal, the "done when", and the facts that set the size (who uses it, sign-in,
   personal data, handover). One message.
2. Run the adopt script from this skill's folder:
   ```bash
   python3 <skill-dir>/scripts/adopt.py --repo . --size <size> --reason "…" --goal "…" --done-when "…"
   ```
   It copies the checker into `scripts/`, creates `lifecycle.toml`, adds the gate to
   `AGENTS.md`, and creates `CLAUDE.md` with `@AGENTS.md`. It only rewrites text between its
   own markers; if it reports a CONFLICT, show it to the user and change nothing yourself.
3. For an existing project, do not block maintenance behind a documentation backlog. Run the
   checker, list the gaps, and propose an order: security and operations first for large
   projects. Each gap becomes a draft or a waiver, decided by the user.

To update an adopted repo after this skill changes: `adopt.py --repo . --update`.

## Conventions in one screen

- Files: `docs/product.md`, `docs/questions.md` (created when the first question appears),
  `docs/decisions/NNNN-title.md`, `docs/architecture.md`, `docs/security.md`,
  `docs/operations.md`, `CHANGELOG.md`. Formats: policy §7.
- Feature IDs `F-01`, question IDs `Q-01`: never renumbered, never reused. Retired features stay
  listed with `Status: retired`.
- Tests mention feature IDs; features never list tests. A mention is intent, not proof.
- ADRs: Nygard by default (`templates/adr-nygard.md`), MADR when real options were weighed.
  Accepted ADRs are never edited, only superseded.
- When another agent works in parallel, re-read `lifecycle.toml` and `docs/product.md` before
  editing them, and check for duplicate IDs before merging.

## When you are tempted to skip

| Excuse | Response |
|---|---|
| "It's only a small change." | Classify by risk, not diff size. |
| "It's just a prototype." | If someone else will use it, it is at least medium. |
| "The requirements are obvious." | Then writing three criteria takes a minute. Use existing ones if approved. |
| "I'll document it afterwards." | Do it now or record a scoped waiver. There is no afterwards. |
| "The document already exists." | Check the relevant content exists; a template is not a document. |
| "It was waived before." | Check the waiver's requirement, scope and expiry for this task. |
| "CI is configured, so it passed." | A config file is not a green run. Look at the result. |
| "The tests pass." | Passing tests do not replace missing requirements or release steps. |
| "The other agent probably checked it." | Re-read the state and run the checker yourself. |

These never override the exemptions in §1 or a valid waiver.
