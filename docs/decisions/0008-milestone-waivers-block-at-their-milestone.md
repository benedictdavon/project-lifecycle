# 0008. Milestone waivers block at their milestone

Status: accepted
Date: 2026-11-30

## Context

v0.1.0 decided whether a waiver with `until = "release"` had expired by comparing the current
action with `release`. The checker has no memory of whether a release already happened, so the
same waiver applied again at the next `build`. The policy promised the opposite. A code review
reproduced this with the example project's spike waiver.

Options: keep a history of releases (a state machine the project avoids, ADR 0003); infer a
past release from acceptance records (indirect, and medium projects can waive acceptance); or
make the milestone itself the moment the waiver must be resolved.

## Decision

When the current action reaches a waiver's `until` action, the waiver is a non-waivable error
until the user deletes it or renews it with a later `until`. The release or handover cannot
pass the gate while the waiver is still in the file, so it cannot reactivate afterwards.
Dated waivers keep their behaviour: past the date they are ignored and the checker warns.

## Consequences

- No new state, and the semantics match the policy text.
- Every milestone forces a one-line decision about each waiver aimed at it. That is the point:
  shipping is when deferred work must be faced.
- Short spikes that should outlive a release use a dated `until` instead.
