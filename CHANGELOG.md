# Changelog

All notable changes to project-lifecycle. Newest first.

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
