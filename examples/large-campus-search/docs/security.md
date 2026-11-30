# Security

## Assets

Licensed index data (campus use only), session cookies, the OAuth client secret.

## Trust boundaries

The browser and every query parameter are untrusted. The OAuth callback is the privilege boundary.

## Threats and mitigations

| Threat | Mitigation | Status |
|---|---|---|
| Forged OAuth callback | `state` parameter and PKCE, verified server-side | done |
| Open redirect after sign-in | Return paths must be same-origin relative paths | done |
| Stolen session cookie | HTTP-only, Secure, SameSite=Lax, 8 h idle expiry | done |
| Client secret leaked | Only in the server environment; never logged; rotation steps in operations.md | done |
| FTS query injection | Queries are parameterised; FTS syntax characters are escaped | done |

## Secrets

`OAUTH_CLIENT_SECRET` and `SESSION_KEY`, set on the VM by the maintainer. Rotation: see operations.md.

## Personal data

Only the user's university ID is stored, in the session, for the session's lifetime. No logs of queries.
