# Example: small portfolio site

A personal site that is public but has no users who depend on it, no sign-in and no personal
data. Public visibility alone does not raise the size, so it stays **small**.

What the gate requires here: a `Goal:` and a `Done when:` line in `AGENTS.md`. Nothing else.
No product document, no ADRs, no CI. The agent still verifies each change before finishing.

```bash
python3 ../../skill/project-lifecycle/scripts/lifecycle_check.py --repo . --action build
```

In a real repository the checker lives at `scripts/lifecycle_check.py` (copied there by
`adopt.py`); the examples call the canonical copy to avoid duplicating it.
