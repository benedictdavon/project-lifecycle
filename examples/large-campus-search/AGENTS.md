# Campus Research Index

Internal search over the university's licensed research-source index. Staff and students
sign in with the university's OAuth provider. FastAPI backend, Vue frontend, one read-only
SQLite database with FTS5 full-text search, packaged with Docker.

## Commands

- Backend tests: `cd backend && pytest`
- Frontend tests: `cd frontend && npm test`
- Run everything: `docker compose up --build`

## Conventions

- Settings and secrets come from the environment (`backend/.env.example` lists them).
- Branch, open a PR, let CI pass, then squash-merge. PR titles use Conventional Commits.

## Project lifecycle

Goal: Let anyone at the university find which journals and conferences are indexed, in seconds.
Done when: A signed-in user can search by title, ISSN or subject and get correct results within 1 s.

<!-- project-lifecycle:start 0.1.0 · managed block: `adopt.py --update` replaces everything up to the end marker -->
## Lifecycle gate
Applies before: a new project or feature, a change to intended behaviour, anything touching
auth, permissions or personal data, a release, or a handover. Bug fixes, refactors, styling,
investigation and doc-only edits skip it unless they touch those areas.

1. Load the project-lifecycle skill. Classify the task. If it raises the project's risk,
   update `size` in lifecycle.toml and say why.
2. Before each covered action, run the checker with an available Python 3.11+ interpreter.
   Check `python --version`, then run `python scripts/lifecycle_check.py --action build`.
   On Windows, for example, check `py -3.11 --version` and use `py -3.11` in place of
   `python` if that version is installed. Choose `build`, `release` or `handover` and add
   `--feature F-xx` when the task concerns one defined feature.
3. Resolve reversible details using the documented contract. Hold the covered action for
   unmet requirements or material decisions that need authority, and ask once about them.
   Honor applicable waivers and repair non-waivable errors. Continue independent authorized
   work, including drafting requested handover notes with unknowns marked. Transfer or ship
   only with applicable authorization.
4. Before finishing: verify the change and update the docs it affects.

If the skill or the script is missing, say so before doing gated work. Never invent
requirements or approval; approving a draft is not approving its content.
<!-- project-lifecycle:end -->
