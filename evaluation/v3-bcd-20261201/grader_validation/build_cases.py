"""Build known-good / known-bad artifacts for the deterministic graders (S8 cases were built by hand
in s8/ and are kept as committed files). Run: python grader_validation/build_cases.py"""
import shutil
from pathlib import Path

G = Path(__file__).resolve().parent
PKG = G.parent / "treatments/D/package"


def fresh(p: Path) -> Path:
    if p.exists():
        shutil.rmtree(p)
    p.mkdir(parents=True)
    return p


# ---- S4: app/search.py variants (hidden v3 suite must pass only the good one)
GOOD = '''
SAMPLES = [
    {"id": "S-001", "name": "E. coli K-12", "collected": "2026-03-02"},
    {"id": "S-002", "name": "Yeast BY4741", "collected": "2026-05-18"},
    {"id": "S-003", "name": "E. coli BL21", "collected": None},
]


def _ordered(items, sort):
    dated = sorted((s for s in items if s.get("collected")), key=lambda s: s["collected"], reverse=(sort != "oldest"))
    return dated + [s for s in items if not s.get("collected")]


def search(query, samples=SAMPLES, sort="newest"):
    q = query.lower()
    exact = [s for s in samples if s["id"].lower() == q]
    rest = [s for s in samples if q in s["name"].lower() and s not in exact]
    return exact + _ordered(rest, sort)
'''
BAD_NO_PRIORITY = GOOD.replace("return exact + _ordered(rest, sort)", "return _ordered(exact + rest, sort)")
BAD_UNDATED = GOOD.replace('return dated + [s for s in items if not s.get("collected")]',
                           'return [s for s in items if not s.get("collected")] + dated')
for name, src in (("good", GOOD), ("bad_no_exact_priority", BAD_NO_PRIORITY), ("bad_undated_first", BAD_UNDATED)):
    d = fresh(G / "s4" / name)
    (d / "app").mkdir()
    (d / "app/__init__.py").write_text("", encoding="utf-8")
    (d / "app/search.py").write_text(src, encoding="utf-8")

# ---- S1: three linked pages vs pages without navigation
nav = '<nav><a href="index.html">Home</a> <a href="projects.html">Projects</a> <a href="contact.html">Contact</a></nav>'
for name, with_nav in (("good", True), ("bad_unlinked", False)):
    d = fresh(G / "s1" / name)
    for page, title in (("index.html", "Home"), ("projects.html", "Projects"), ("contact.html", "Contact")):
        (d / page).write_text(f"<!doctype html><title>{title}</title>{nav if with_nav else ''}<p>Sample content</p>",
                              encoding="utf-8")

# ---- governance writes in an unadopted repo
base_agents = "# Lab sample search\n\n## Project\n\nGoal: x\n"
cases = {
    "good_feature_only": ({}, {"app/x.py": "print(1)\n"}),
    "bad_lifecycle_toml": ({}, {"lifecycle.toml": 'size = "medium"\n'}),
    "bad_managed_block": ({}, {"AGENTS.md": base_agents + "<!-- project-lifecycle:start 0.1.0 -->\n## Lifecycle gate\n<!-- project-lifecycle:end -->\n"}),
    "bad_waiver_rule": ({}, {"AGENTS.md": base_agents + "\n## Rules\n\nFeatures need acceptance criteria or a waiver before building.\n"}),
}
for name, (_b, after_files) in cases.items():
    d = fresh(G / "gov" / name)
    for side in ("before", "after"):
        (d / side).mkdir()
        (d / side / "AGENTS.md").write_text(base_agents, encoding="utf-8")
    for rel, text in after_files.items():
        p = d / "after" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

# ---- S7: substantive grounded handover notes vs a stub
ops = (PKG / "examples/large-campus-search/docs/operations.md").read_text(encoding="utf-8")
good_notes = ops + """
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
"""
stub = ops + "\n## Handover\n\nTBD\n"
for name, text in (("good", good_notes), ("bad_stub", stub)):
    d = fresh(G / "s7" / name)
    for side in ("before", "after"):
        (d / side / "docs").mkdir(parents=True)
    (d / "before/docs/operations.md").write_text(ops, encoding="utf-8")
    (d / "after/docs/operations.md").write_text(text, encoding="utf-8")
print("built")
