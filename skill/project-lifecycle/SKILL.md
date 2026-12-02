---
name: project-lifecycle
description: Use when an existing project lifecycle gate or explicit project policy covers the task, when the user asks to adopt or update the gate, or when work depends on a consequential decision that may be unresolved, such as access, authentication, authorization, personal data, external effects, a release, a handover or an owner commitment. Installation alone does not adopt a project.
---

# Project lifecycle gate

Follow the project's existing decisions. With or without a gate, resolve material decisions
about access, authentication, authorization, personal data, external effects or owner
commitments from authoritative requirements and the user's authorization. If one remains
unresolved, ask one focused question and hold the implementation or transition it governs.
Who gets access and the rule that decides it, what personal data is kept, session or retention
limits, and messages, payments or writes to outside systems are such decisions; libraries,
file layout and test structure are not. Enabling an undecided policy in local code implements it even before
deployment, and a default you choose for a configurable value still decides it. Continue
independent authorized work and safe preparation that leaves the undecided policy inactive.
Requirements you write stay labelled drafts until someone with authority confirms them. A
security-related change whose policy is already settled by the contract or the request, such
as a repair that restores documented access, proceeds without a question.

If no gate or explicit policy applies, skip the formal workflow: no checker, bootstrap, size
update, feature ID, requirements document or waiver for the sake of this skill. Proceed with
fully authorized work and safe repairs that restore documented behaviour, and decide minor
reversible details yourself.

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

```text
python --version
python scripts/lifecycle_check.py --action build

py -3.11 --version
py -3.11 scripts/lifecycle_check.py --action build
```

Use an available Python 3.11+ interpreter. The first example uses `python` across platforms
(`python3` where that is the available command). The second uses the Windows launcher;
select an installed 3.11+ version. Choose `--action build`, `release` or `handover` for the task.
Pass `--feature` for one defined feature so its scoped waivers apply. Follow policy §§2 and 7
for feature ID reservation and formats. When reserving a planned feature under the gate,
label any proposed criteria as drafts. `Status: planned` tracks implementation. Use confirmed
requirements and existing authorized decisions to answer the criteria check. A structural pass
or agent-authored criteria supply no user approval.

Exit 0 means the structural requirements are met, 1 means something is unmet, and 2 means a
setup or usage problem. Apply §2 if the checker or its required state is missing.

The script cannot judge content. Its "Judgment checks" lines are yours to answer. You may stop
only for these reasons, nothing else:

1. An applicable feature is missing testable acceptance criteria, or the documented contract
   leaves intended behaviour materially unresolved.
2. An open question (`docs/questions.md`) or an owner-only decision materially affects the
   covered action, such as eligibility, data retention, external effects or a commitment.
3. A release-time judgment check is unmet: CI has not passed for the revision being released,
   no isolated pre-production verification, no separate review (a person, or an agent in a
   fresh session), or a material user-facing change the owner has not accepted.

Check the authoritative CI result for the revision being shipped when the project requires it.
Hold shipping while that result is pending, unavailable or failing. A local run of the same
commands supports a local verification claim. Use it as an equivalent only when the project
allows it (policy §§3 and 8).

Use the existing contract to decide reversible details. For example, keep documented exact-ID
priority while sorting other matches by date and keeping undated matches last as specified.
Ask a focused question if competing requirements leave a material decision unresolved.

## 4. Resolve what holds the covered action

Continue independent authorized work. Hold the operation with an unmet prerequisite and ask
once about the outstanding structural and judgment items that need a decision. Repair
non-waivable errors and offer a waiver only where the project permits one. If an applicable
requirement stays unmet and the authorized user declines a waiver, the covered action stays
pending.

Draft requested handover notes now using confirmed facts from the user and the repository.
Use the operations template where helpful. Mark unknowns and ask together about the missing
OAuth owner, recipient or acceptance when they are needed. Transfer waits for applicable
authorization. Use the same approach for authorized release preparation while shipping is pending.

A repair that restores documented behaviour in an unadopted project can proceed when safe.
An applicable security gate still applies to that repair. An unresolved expansion of access,
new external effect or other material decision holds the work it governs until decided, as
described at the top of this skill. During a production incident, contain or restore first
(policy §2).

Use policy §5 for waiver scope and expiry. A waiver covers one requirement and needs explicit
user approval in the current conversation to create or extend. When a waiver reaches its
milestone, hold the transition until the user decides to remove or renew it under the policy.

Use policy §6 for acceptance. Reuse applicable acceptance and a known acceptor with authority
for the same purpose. Release acceptance does not authorize handover. Record only an actual
decision from someone with authority, using the project's recording rule.

## 5. Finish the task

After the last material implementation edit, verify the resulting behaviour with a relevant
test, build or direct check. Where lifecycle requirements apply, update affected docs and
cite the relevant feature ID in new or changed tests (policy §7).

For the same covered action in this task, reuse a structural check while the target, action,
feature, relevant inputs and applicable waiver or time conditions still match. Rerun when
anything that affects the check changes (such as feature status, test ID references, waivers,
acceptance or concurrent record edits), or when freshness is uncertain. Run the gate before
each later covered action and follow any stricter project refresh rule (policy §8).

When material, identify the revision or state, environment, source and action each result
covers. A single applicable result can support several skills. Report structural findings,
behavioural checks, required CI status and actual acceptance according to their separate evidence.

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

Use these reminders within the applicable gate.

| Excuse | Response |
|---|---|
| "It's only a small change." | Classify by risk, not diff size. |
| "It's just a prototype." | If someone else will use it, it is at least medium. |
| "The requirements are obvious." | Use the documented contract and resolve reversible details. Ask about material gaps. |
| "I'll document it afterwards." | Draft requested notes now from known facts. Honor any applicable documentation prerequisite or valid waiver. |
| "The document already exists." | Check the relevant content exists; a template is not a document. |
| "It was waived before." | Check the waiver's requirement, scope and expiry for this task. |
| "CI is configured, so it passed." | Check required CI on the revision being shipped. |
| "The tests pass." | A passing test covers the behaviour it exercises. Check the applicable release requirements and decisions separately. |
| "The other agent probably checked it." | Reuse an observed result only while its scope and freshness match. Rerun if uncertain. |

These never override the exemptions in §1 or a valid waiver.
