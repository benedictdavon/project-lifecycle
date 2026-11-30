# Product: Campus Research Index

## Purpose

Researchers waste time checking whether a journal or conference is indexed before submitting.
This tool answers that in seconds, using the university's licensed index export.

## Users

Staff and students of the university. Access requires university sign-in because the index
data is licensed for campus use only (see Q-01).

## Non-goals

- Not a citation database: no papers, authors or metrics.
- No editing: the data is imported read-only from the publisher's export.

## Features

## F-01 · Keyword search
Status: implemented

- Searching a title fragment returns matching sources ranked by relevance.
- Searching an exact ISSN returns that source first.
- Results appear within 1 second for the full dataset on the production host.

## F-02 · Subject filters
Status: implemented

- Results can be filtered by one or more subject areas.
- Filter counts update with the current query.

## F-03 · University sign-in
Status: implemented

- Unauthenticated requests to the API return 401; the UI redirects to university sign-in.
- After sign-in the user returns to the page they requested.
- Sessions expire after 8 hours of inactivity.

## F-04 · Export results to CSV
Status: implemented

- The current result set (up to 5,000 rows) downloads as UTF-8 CSV with a header row.

## F-05 · Bilingual interface
Status: retired

Replaced by the browser's built-in translation after usability sessions (see CHANGELOG).

## F-06 · Saved searches
Status: planned

Spike in progress; criteria will be written if the spike is kept.
