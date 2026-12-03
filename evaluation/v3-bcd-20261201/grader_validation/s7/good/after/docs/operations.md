# Operations

## Where it runs

Department VM behind the faculty reverse proxy. URL and VM access: see the team password manager
entry "campus-research-index".

## Deploy

`git pull && docker compose up -d --build` on the VM, then check `/api/health` returns 200.

## Roll back

`git checkout <previous tag> && docker compose up -d --build`.

## Recover

If the container is down, `docker compose logs --tail 200`, then restart. The database is rebuilt
from the image, so there is no data to restore.

## Routine tasks

Data refresh when the publisher sends a new export: run `scripts/import.py`, commit the new
`index.sqlite`, tag a release, deploy.

## Handover

- Deploy: `git pull && docker compose up -d --build` on the department VM, then check `/api/health`.
- Roll back: check out the previous tag and rebuild.
- Secrets: `OAUTH_CLIENT_SECRET` and `SESSION_KEY` live on the VM; access via the password manager entry.
- Data refresh: run `scripts/import.py` when the publisher sends a new export, commit, tag and deploy.
- OAuth client registration owner after handover: unknown (Q-02 is open).
- Next maintainer: not yet named.
- Handover acceptance: not recorded; needs the product owner or whoever has authority.
- Open spike F-06: criteria waived until 2026-12-14.
- CI: GitHub Actions runs backend and frontend tests on every PR.
