# 0001. Use the university OAuth provider for sign-in

Status: accepted
Date: 2026-11-26

## Context

The product owner widened access from one lab to the whole university, and the licensing
office requires that only university members see the data (Q-01). We need sign-in without
managing passwords ourselves.

## Decision

Use the university's OAuth 2.0 provider with the Authorization Code flow and PKCE. The backend
keeps a signed, HTTP-only session cookie; no tokens reach the browser or the logs.

## Consequences

- No password storage or account management on our side.
- We depend on the provider's availability and on someone owning the client registration (Q-02).
- Local development needs a separate client registration for `localhost`.
