# Example: large campus search tool

An anonymized version of a real project: a search tool for a university's licensed research
index, used campus-wide with university sign-in, maintained by student assistants who change
every year or two. Sign-in, licensed data and planned handovers each make it **large**.

It is shown mid-life on purpose, so the gate has something to say:

| Command | Result | Why |
|---|---|---|
| `--action build` | pass, 1 warning | F-04 is implemented but no test mentions it |
| `--action build --feature F-06` | pass | The `criteria` judgment check is waived for the F-06 spike until 2026-12-14 |
| `--action release` | pass, 1 warning | Docs, CI config and owner acceptance are in place. The agent still answers the judgment checks, including whether CI actually passed |
| `--action handover` | **blocked** | No Handover section in operations.md, no handover acceptance, and Q-02 is open |

```bash
S=../../skill/project-lifecycle/scripts/lifecycle_check.py
python3 $S --repo . --action handover
```

Only the documents and tests are included; the application code is omitted because the point
is the lifecycle structure, not the app. The tests show the traceability convention: each test
cites the feature it verifies, and the checker reports implemented features that no test cites.
A citation shows intent, not proof that the feature is covered.

The F-06 waiver is dated (`until = 2026-12-14`) rather than tied to a release, because a spike
can outlive a release. After that date the checker ignores it and warns until it is deleted.
