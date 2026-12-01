---
name: project-lifecycle
description: Use when an existing project lifecycle gate or explicit project policy covers the task, when the user asks to adopt or update the gate, or when a release, handover or other consequential project decision needs a reminder. Installation alone does not adopt a project.
---

# Project lifecycle gate

Follow the project's existing decisions. If no gate or explicit policy applies, proceed with
authorized work and give a short reminder if a consequential decision is missing. Skip the
formal workflow: no checker, bootstrap, size update, feature ID, requirements document or
waiver for the sake of this skill.

Honor an applicable managed gate or explicit project policy within its actual scope.
`references/policy.md` defines the bundled gate. Read the relevant sections when you need the
exact rules or formats. Installing the skill or requesting a feature does not authorize
persistent governance instructions. For explicit setup or update, see [Adopt](#6-adopt).

## 1. Classify the task

For the bundled gate, classify the action using this table. Apply other explicit project
policies as written.

| The task is… | Action | Gate? |
|---|---|---|
| Starting a project, a new feature, a change to intended behaviour, a significant architecture change | `build` | yes |
| Anything touching authentication, authorization, roles or personal data (even one line) | `build` | yes |
| Shipping to others: first shared release, production deploy, tagged version | `release` | yes |
| Transferring ownership or maintenance | `handover` | yes |
| Bug fix against existing criteria, behaviour-preserving refactor, styling, investigation, docs-only | none | no |
| Production incident | none | contain first, reconcile docs after |

Classify by the effect of the change. A one-line permission change is gated under the bundled
policy. For routine work, proceed and skip the formal workflow.

One task can contain several actions ("add CSV export, test it and deploy it"). Run each gate
immediately before its action: `build` before implementing, `release` before shipping the
finished revision, `handover` before transferring ownership. Release checks such as `ci-passed`
apply to the revision actually being shipped, so they are answered after the build is done.

## 2. Reassess the size

When the bundled gate applies, read its `lifecycle.toml` and use policy §1 to determine the
applicable size. If the task raises the size, update `size` and `reason` and explain why. Only
the user may lower it.

A missing required file or tool leaves the covered action pending. Name the missing
prerequisite and continue safe preparation under existing instructions. A stray lifecycle file
with unclear provenance does not establish a gate by itself. Use authoritative project
instructions and known decisions to resolve applicability. Missing state calls for resolving
the prerequisite, with explicit authorization for any new persistent setup.

## 3. Run the checker

```bash
python3 scripts/lifecycle_check.py --action <build|release|handover> [--feature F-07]
```

Use `python` or `py` on Windows. Pass `--feature` for one defined feature so its scoped
waivers apply. Follow policy §§2 and 7 for feature ID reservation and formats. When an
applicable gate calls for reserving a planned feature, keep any proposed criteria clearly
labelled as drafts. `Status: planned` tracks implementation. Use confirmed requirements and
existing authorized decisions to answer the criteria check. A structural pass or agent-authored
criteria supply no user approval.

Exit 0 means the structural requirements are met, 1 means something is unmet, and 2 means a
setup or usage problem. Apply §2 if the checker or its required state is missing.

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

Verify the change before finishing. Run the tests or build, or show the result. For work
covered by the bundled gate:

1. Update affected lifecycle docs and cite the relevant feature ID in new or changed tests
   when the project uses feature IDs (policy §7).
2. Re-run the checker and include its result line in your summary.

## 6. Adopt

Use this path when the user explicitly authorizes adoption for the target repository.

1. Use confirmed facts from the request or authorized project records for the size, goal and
   done-when. Ask once for unresolved facts the setup or a covered action needs. If the size
   is known and setup is authorized, omit unknown `--goal` or `--done-when` values so the
   script leaves them as `TBD`. Keep suggestions in the conversation or a clearly labelled
   draft. Silence and structural checks confer no approval.
2. Run the adopt script from this skill's folder with the confirmed values:
   ```bash
   python3 <skill-dir>/scripts/adopt.py --repo . --size <size> --reason "…" --goal "…" --done-when "…"
   ```
   It copies the checker into `scripts/`, creates `lifecycle.toml`, adds the gate to
   `AGENTS.md`, and creates `CLAUDE.md` with `@AGENTS.md` where absent. Use `--dry-run` to
   preview the changes. If it reports a conflict, report it and preserve the existing files.
3. Check and report any gaps after setup. Scope each gap to the action it governs so routine
   maintenance can continue. Use policy §§5 and 7 for waivers and records. When working in
   parallel, re-read affected records before editing and check for duplicate IDs before merging.

Honor the gate already in force until the user requests an update. The existing update path
is `adopt.py --repo . --update`, which refreshes the managed block and checker in that repo.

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
