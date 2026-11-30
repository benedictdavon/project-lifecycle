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
2. Run `python3 scripts/lifecycle_check.py --action <build|release|handover>`
   (add `--feature F-xx` when the task is one feature).
3. If the checker or the skill finds unmet requirements, stop and ask once, listing all of
   them: resolve now, or record a waiver (repair errors that cannot be waived).
   Investigation and planning may continue.
4. Before finishing: verify the change and update the docs it affects.

If the skill or the script is missing, say so before doing gated work. Never invent
requirements or approval; approving a draft is not approving its content.
<!-- project-lifecycle:end -->
