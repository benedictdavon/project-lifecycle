# Changelog

All notable changes to project-lifecycle. Newest first.

## Unreleased · 2026-12-03

The project is now documented as an evaluation. The reminder in `reminder/` is the recommendation.
The skill below is experimental, and neither revision is recommended for governance
([findings](docs/findings.md), [ADR 0009](docs/decisions/0009-recommend-the-reminder-keep-the-skill-experimental.md)).
The package version stays 0.1.0 because no revision was released.

- Evaluation records for three studies (`evaluation/`), with methodology, findings and limitations
  in `docs/`.
- Skill revision E (2026-12-02): unresolved access, authentication, authorization and personal-data
  decisions are held with or without an adopted gate. In v4 it fixed D's sign-in failure, then
  deleted owner-approved waivers in a governed project.
- Skill revision D (2026-12-01): adoption only on explicit request; questions limited to material
  decisions; requested drafts written instead of asked about; checker evidence reused within its
  scope. In v3 it removed C's friction, then shipped an undecided sign-in policy on Codex.

## 0.1.0 · 2026-11-30

Initial public version. Experimental: live behaviour on Claude Code and Codex has not yet been measured.

- Risk-based lifecycle policy with three project sizes and build, release and handover gates.
- Read-only, offline, standard-library Python checker with structured output, scoped waivers,
  acceptance records, traceability warnings and a distinction between waivable and repair-only errors.
- Release-time CI verification and owner acceptance; milestone waivers must be resolved before release.
- Portable skill for Claude Code and Codex, with task-sensitive triggers and sequential gates for
  combined build and release tasks. Feature IDs are not required for Small projects or when a
  product waiver applies; criteria waivers are handled separately.
- Cross-platform installation and safe adoption of existing repositories: managed instruction
  blocks, exact legacy-block migration, dry runs, and no writes on validation conflicts.
- On-demand templates, two example projects, eight behavioural evaluation scenarios, automated
  regression tests and a cross-platform CI workflow.
- Design rationale and decision records documenting the private draft iterations.
