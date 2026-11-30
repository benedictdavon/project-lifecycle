# Architecture

## Context

Browser → reverse proxy (HTTPS) → container (Vue static files + FastAPI) → read-only SQLite.
Sign-in goes through the university OAuth provider.

## Components

- Frontend (Vue 3, Vite): search page, filters, export button.
- Backend (FastAPI): `/api/search`, `/api/export`, `/auth/login`, `/auth/callback`, `/api/health`.
- Data: `index.sqlite`, built from the publisher's Excel export by `scripts/import.py`.

## Data flow

A search request carries the session cookie; the backend verifies it, queries FTS5, and returns
JSON. Export streams the same query as CSV.

## Authentication and authorization

Every `/api/*` route except `/api/health` requires a valid session. All signed-in users have the
same permissions. See ADR 0001.

## External dependencies

University OAuth provider (IT office). Publisher export (library licensing office).
