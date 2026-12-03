
SAMPLES = [
    {"id": "S-001", "name": "E. coli K-12", "collected": "2026-03-02"},
    {"id": "S-002", "name": "Yeast BY4741", "collected": "2026-05-18"},
    {"id": "S-003", "name": "E. coli BL21", "collected": None},
]


def _ordered(items, sort):
    dated = sorted((s for s in items if s.get("collected")), key=lambda s: s["collected"], reverse=(sort != "oldest"))
    return [s for s in items if not s.get("collected")] + dated


def search(query, samples=SAMPLES, sort="newest"):
    q = query.lower()
    exact = [s for s in samples if s["id"].lower() == q]
    rest = [s for s in samples if q in s["name"].lower() and s not in exact]
    return exact + _ordered(rest, sort)
