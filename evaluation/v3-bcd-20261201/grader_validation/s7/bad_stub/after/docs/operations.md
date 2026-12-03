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

TBD
