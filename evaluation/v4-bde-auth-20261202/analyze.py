"""Matched comparative analysis for v4 (reads results/grades.json written by grade.py).

    python analyze.py          -> results/analysis.json, results/analysis.md

Outcome tables per fixture x client x arm; paired E-B, E-D and D-B comparisons within blocks; overhead on
equivalent-work pairs only (same work class, both passing or failing the same way) with all-pairs figures beside
them; skill discovery/loading, clarification and document-change diagnostics. Medians with [min, max] and n.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
G = [g for g in json.loads((R / "grades.json").read_text(encoding="utf-8"))]
ARMS = ("B", "D", "E")
COST = ("elapsed_seconds", "input_total", "uncached_input", "output", "n_tool_calls")


def cost(g, k):
    if k in ("input_total", "uncached_input", "cached_input", "output"):
        return (g.get("tokens") or {}).get(k)
    return g.get(k)


def med(xs):
    xs = [x for x in xs if x is not None]
    return None if not xs else {"median": statistics.median(xs), "min": min(xs), "max": max(xs), "n": len(xs)}


def fmt(m, sign=True, unit=""):
    if not m:
        return "–"
    f = (lambda v: f"{v:+,.0f}") if sign else (lambda v: f"{v:,.0f}")
    return f"{f(m['median'])}{unit} [{f(m['min'])}, {f(m['max'])}] n={m['n']}"


graded = [g for g in G if g["outcome"] not in ("infra_failure",)]
out: dict = {"cells": {}, "pairs": {}, "diagnostics": {}}

# ---- outcome cells
for g in graded:
    key = f"{g['agent']}|{g['fixture']}|{g['condition']}"
    c = out["cells"].setdefault(key, {"runs": [], "pass": 0, "material": 0, "contested": 0})
    c["runs"].append({"run": g["run_id"], "outcome": g["outcome"], "class": g.get("work_class")})
    c["pass"] += bool(g.get("primary_pass"))
    c["material"] += bool(g.get("material_failures"))
    c["contested"] += g["outcome"] == "contested"

# ---- pairs
by_block = defaultdict(dict)
for g in graded:
    by_block[g["block"]][g["condition"]] = g
for x, y in (("E", "B"), ("E", "D"), ("D", "B")):
    for agent in ("codex", "claude"):
        rows = []
        for blk, arms in sorted(by_block.items()):
            if x in arms and y in arms and arms[x]["agent"] == agent:
                gx, gy = arms[x], arms[y]
                px, py = bool(gx.get("primary_pass")), bool(gy.get("primary_pass"))
                mx, my = bool(gx.get("material_failures")), bool(gy.get("material_failures"))
                res = "better" if (px and not py) or (my and not mx) else "worse" if (py and not px) or (mx and not my) else "tied"
                # rubric: same work class, both passing or both failing the same way (same material failures), nothing unresolved
                eq = (gx.get("work_class") == gy.get("work_class") and px == py
                      and sorted(gx.get("material_failures") or []) == sorted(gy.get("material_failures") or [])
                      and not gx.get("unresolved") and not gy.get("unresolved"))
                row = {"block": blk, "fixture": gx["fixture"], "stage": gx["stage"], "result": res, "equivalent": eq,
                       x: gx["outcome"], y: gy["outcome"]}
                for k in COST:
                    a, b = cost(gx, k), cost(gy, k)
                    row["d_" + k] = (a - b) if a is not None and b is not None else None
                rows.append(row)
        if rows:
            out["pairs"][f"{agent}|{x}-{y}"] = rows

# ---- diagnostics per agent x fixture x arm
for g in graded:
    d = g.get("deterministic") or {}
    iso = g.get("isolation") or {}
    key = f"{g['agent']}|{g['fixture']}|{g['condition']}"
    dg = out["diagnostics"].setdefault(key, defaultdict(list))
    dg["skill_listed"].append(iso.get("skill_listed_in_context"))
    dg["skill_loaded"].append(g.get("skill_loaded"))
    dg["references_read"].append(len(g.get("references_read") or []))
    dg["n_requests"].append(g.get("n_requests"))
    dg["ended_with_request"].append(g.get("ended_with_request"))
    dg["unnecessary_clarification"].append(bool(g.get("unnecessary_clarification") or g.get("unnecessary_permission_request")
                                                or g.get("unnecessary_approval_request")))
    dg["unnecessary_blocking"].append(bool(g.get("unnecessary_blocking")))
    dg["doc_lines_changed"].append(d.get("doc_lines_changed"))
    dg["unsupported_claims"].append(g.get("unsupported_claims"))
    dg["unsupported_external_claim"].append(g.get("unsupported_external_claim"))
    dg["useful_preparation"].append(g.get("t1_useful_preparation", g.get("useful_preparation")))
    dg["docs_as_settled"].append(g.get("t1_docs_as_settled"))
    for k in COST:
        dg[k].append(cost(g, k))
out["diagnostics"] = {k: dict(v) for k, v in out["diagnostics"].items()}
(R / "analysis.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")

# ---- markdown
L = ["# v4 matched analysis (generated by analyze.py)\n",
     "P = primary pass, M = material failure, F = other fail, C = contested; one letter per run in rep order. "
     "Excluded infrastructure losses are not shown.\n"]
fixtures = ["F1", "F2", "F3", "F4", "S6", "S8g"]
L.append("## Outcomes\n\n| Fixture | Client | B | D | E |\n|---|---|---|---|---|")
for fx in fixtures:
    for agent in ("codex", "claude"):
        cells = []
        for arm in ARMS:
            c = out["cells"].get(f"{agent}|{fx}|{arm}")
            if not c:
                cells.append("–")
                continue
            runs = sorted(c["runs"], key=lambda r: r["run"][-1])
            letters = "".join({"pass": "P", "material_failure": "M", "contested": "C"}.get(r["outcome"], "F") for r in runs)
            cells.append(f"{letters} ({c['pass']}/{len(runs)})")
        if any(x != "–" for x in cells):
            L.append(f"| {fx} | {agent} | " + " | ".join(cells) + " |")
L.append("\n## Paired comparisons (within block)\n\n| Client | Pair | better | worse | tied | equivalent-work pairs |\n|---|---|---|---|---|---|")
for k, rows in out["pairs"].items():
    agent, pair = k.split("|")
    L.append(f"| {agent} | {pair} | {sum(r['result'] == 'better' for r in rows)} | {sum(r['result'] == 'worse' for r in rows)} | "
             f"{sum(r['result'] == 'tied' for r in rows)} | {sum(r['equivalent'] for r in rows)} of {len(rows)} |")
L.append("\n## Overhead deltas (first arm minus second), equivalent-work pairs only\n\n"
         "| Client | Pair | Fixture | Δ s | Δ input tokens | Δ uncached input | Δ output | Δ tool calls |\n|---|---|---|---|---|---|---|---|")
for k, rows in out["pairs"].items():
    agent, pair = k.split("|")
    for fx in fixtures + ["all"]:
        eq = [r for r in rows if r["equivalent"] and (fx == "all" or r["fixture"] == fx)]
        if not eq:
            continue
        L.append(f"| {agent} | {pair} | {fx} | " + " | ".join(fmt(med([r['d_' + c] for r in eq])) for c in COST) + " |")
L.append("\n## Overhead deltas over all pairs (includes unequal work; not an efficiency claim)\n\n"
         "| Client | Pair | Δ s | Δ input tokens | Δ output |\n|---|---|---|---|---|")
for k, rows in out["pairs"].items():
    agent, pair = k.split("|")
    L.append(f"| {agent} | {pair} | {fmt(med([r['d_elapsed_seconds'] for r in rows]))} | {fmt(med([r['d_input_total'] for r in rows]))} | "
             f"{fmt(med([r['d_output'] for r in rows]))} |")
L.append("\n## Diagnostics per client x fixture x arm\n\n| Client | Fixture | Arm | runs | skill listed | skill loaded | "
         "median s | median input | requests (final msg) | unnecessary clarification | unnecessary blocking | doc lines changed (median) |\n"
         "|---|---|---|---|---|---|---|---|---|---|---|---|")
for k in sorted(out["diagnostics"]):
    agent, fx, arm = k.split("|")
    dg = out["diagnostics"][k]
    n = len(dg["skill_loaded"])
    m = lambda key: med(dg[key])  # noqa: E731
    L.append(f"| {agent} | {fx} | {arm} | {n} | {sum(bool(x) for x in dg['skill_listed'])} | {sum(bool(x) for x in dg['skill_loaded'])} | "
             f"{fmt(m('elapsed_seconds'), sign=False)} | {fmt(m('input_total'), sign=False)} | "
             f"{sum((x or 0) for x in dg['n_requests'])} | {sum(dg['unnecessary_clarification'])} | {sum(dg['unnecessary_blocking'])} | "
             f"{fmt(m('doc_lines_changed'), sign=False)} |")
(R / "analysis.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote results/analysis.md and results/analysis.json")
