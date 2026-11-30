# 0004. One-way traceability with stable IDs; no test-case IDs

Status: accepted
Date: 2026-11-30

## Context

The predecessor scheme kept separate test-case IDs and resolution IDs alongside feature IDs.
Hand-maintained links in both directions drift. Requirements engineering practice is that IDs
must be stable and never reused, because positional or hierarchical IDs break traceability when
a document is reorganised ([OMG SysML issue 17-142][omg]).

## Decision

Features (`F-01`) and questions (`Q-01`) have stable IDs that are never renumbered or reused.
Tests cite the feature they verify in their name or description; features never list their
tests. The checker computes the reverse direction. A resolved question keeps its ID.

## Consequences

- One place to update per change, so links cannot disagree.
- A citation is evidence of intent, not proof of coverage: the checker reports a missing
  citation as a warning, never as an error.
- Numbered document files (`docs/01-...`) were dropped for named files for the same reason:
  inserting a document should not renumber the others.

[omg]: https://issues.omg.org/issues/SYSML17-142
