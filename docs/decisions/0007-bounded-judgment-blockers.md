# 0007. A closed list of judgment blockers

Status: accepted
Date: 2026-11-30

## Context

The checker validates structure, not content: it cannot tell whether criteria are testable or
whether the owner has been consulted. The second review proposed letting the agent stop for
"semantic blockers" too. Unbounded, that lets an agent invent reasons to interrupt, recreating
the over-interruption that makes people disable gates. Addy Osmani's agent-skills work makes the
complementary point: agents rationalise skipping steps, so the rules must name the excuses
explicitly ([addyosmani.com][addy]).

## Decision

The agent may stop on its own judgment for exactly three reasons: missing or ambiguous
acceptance criteria for the feature being built; an open question or owner-only decision that
blocks the task; an unmet release-time check (pre-production verification, separate review,
owner acceptance of a material change). Everything else is a suggestion. A short
anti-rationalisation table covers the common excuses for skipping in the other direction.

## Consequences

- Interruptions are predictable and explainable.
- Some real problems will only be mentioned, not blocked on. That is intended.
- The list lives in `policy.md`; the checker prints the applicable ones for each action.

[addy]: https://addyosmani.com/blog/agent-skills/
