# Portfolio site

Static personal site: HTML, CSS and a little JavaScript. No build step, no backend.
Deployed by pushing to `main` (GitHub Pages).

## Commands

- Preview locally: `python3 -m http.server 8000`, then open http://localhost:8000
- Check links before pushing: `npx linkinator . --recurse`

## Project lifecycle

Goal: Show my projects and writing to recruiters and collaborators.
Done when: The home, projects and contact pages load on mobile and desktop with no broken links.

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
