# 0002. Use a read-only SQLite file with FTS5 for search

Status: accepted
Date: 2026-11-10

## Context

About 50,000 sources, updated a few times a year from an Excel export. One maintainer, who
changes every year or two. A search server would be one more thing to run and hand over.

## Decision

Import the export into a single SQLite file with an FTS5 index at build time and ship it
read-only inside the container.

## Consequences

- No database server to operate; backups are the build artefact.
- Data refresh means rebuilding and redeploying the image.
- If write features or much larger data arrive, revisit with a new ADR.
