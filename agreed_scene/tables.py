"""Study A: markdown tables for RESULTS_A.md from results/agreed_scene/summary.json (formatting only; every number is
computed by agreed_scene/report.py). -> results/agreed_scene/tables.md"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402

S = json.load(open(os.path.join(RN.OUT_DIR, "summary.json")))
C = S["cells"]
L = []
f3 = lambda x: f"{x:.3f}"
f4 = lambda x: f"{x:.4f}"
ci = lambda c, f=f4: f"[{f(c[0])}, {f(c[1])}]"


def grid_table(g, title):
    L.append(f"\n**{title}**: agreement rate / TC (difference form, full variance): within share A, B, C; negative share "
             "A, B, C. Marks: a = agreement met, t = TC met, both = a and t.\n")
    L.append("| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |")
    L.append("|---|---|---|---|---|---|---|---|")
    for sz in PL.SIZES:
        for w in PL.WINDOWS:
            d, e = g[f"first|{sz}|{w}"], g[f"all|{sz}|{w}"]
            t = d["tc_difference_full"]
            mk = lambda x: ",".join(m for m, k in (("a", "agree_met"), ("t", "tc_met")) if x[k]) or "-"
            L.append(f"| {sz} | {w} | {d['agree_rate']:.3f} | {' '.join(f'{x:.2f}' for x in t['within'])} | "
                     f"{' '.join(f'{x:.3f}' for x in t['neg'])} | {mk(d)} | {e['agree_rate']:.3f} | {mk(e)} |")


# primary cells
P = {r: f"s25_rho{int(r * 10)}_dark_n2" for r in RN.RHOS}
L.append("## Pair agreement within 3 sigma, zone-frames valid on all three (primary cells)\n")
L.append("| rho | AB | AC | BC | pooled | flat boards only (pooled) |")
L.append("|---|---|---|---|---|---|")
for r, n in P.items():
    a, fl = C[n]["agreement"], C[n]["agreement_flat"]
    L.append(f"| {r} | " + " | ".join(f"{f4(a[p]['rate'])} {ci(a[p]['ci'])}" for p in ("AB", "AC", "BC", "pooled"))
             + f" | {f4(fl['pooled']['rate'])} |")
L.append("\n### Per scene (primary, rho = 0; pooled over pairs; valid overlap = share of A zone-frames valid on all three)\n")
L.append("| scene | agreement | 95% CI | valid overlap |")
L.append("|---|---|---|---|")
c0 = C[P[0.0]]
for s, v in c0["agreement_per_scene"].items():
    ok = v["rate"] == v["rate"]
    L.append(f"| {s} | {f4(v['rate']) if ok else 'no zone valid on all three'} | {ci(v['ci']) if ok else '-'} | "
             f"{c0['valid_overlap_per_scene'][s]:.3f} |")

L.append("\n## Where disagreements fall (all pair-valid first-target samples, pooled over pairs)\n")
for r, n in P.items():
    lo = C[n]["location"]
    L.append(f"\n**rho = {r}**\n")
    L.append("| category | samples | disagreements | rate | 95% CI | ratio to elsewhere | 95% CI |")
    L.append("|---|---|---|---|---|---|---|")
    for cat in ("edge", "close", "near_max", "elsewhere"):
        d = lo[cat]
        rr = lo["ratio_vs_elsewhere"].get(cat)
        L.append(f"| {cat} | {d['n']} | {d['disagree']} | {d['rate']:.4f} | {ci(d['ci'])} | "
                 + (f"{rr['ratio']:.2f} | {ci(rr['ci'], lambda x: f'{x:.2f}')} |" if rr else "1 | - |"))
L.append("\nPer pair, rho = 0 (rate):\n")
L.append("| pair | edge | close | near max | elsewhere |")
L.append("|---|---|---|---|---|")
for p, d in c0["location"]["per_pair"].items():
    L.append(f"| {p} | " + " | ".join(f"{d[k]['rate']:.4f}" for k in ("edge", "close", "near_max", "elsewhere")) + " |")

L.append("\n## Errors (primary, rho = 0)\n")
e = c0["errors"]
L.append("| | A | B | C |")
L.append("|---|---|---|---|")
L.append("| own grid: bias (mm) | " + " | ".join(f"{x:.3f}" for x in e["own_grid"]["bias_mm"]) + " |")
L.append("| own grid: RMS (mm) | " + " | ".join(f"{x:.2f}" for x in e["own_grid"]["rms_mm"]) + " |")
L.append("| A's grid: bias (mm) | " + " | ".join(f"{x:.2f}" for x in e["a_grid"]["bias_mm"]) + " |")
L.append("| A's grid: RMS (mm) | " + " | ".join(f"{x:.2f}" for x in e["a_grid"]["rms_mm"]) + " |")

L.append("\n## Error correlation (A's grid, within-zone, pooled; 95% CIs)\n")
L.append("| cell | AB | AC | BC |")
L.append("|---|---|---|---|")
for n, c in C.items():
    k = c["correlation"]
    L.append(f"| {n} | " + " | ".join(f"{k[p]['r']:.3f} {ci(k[p]['ci'], f3)}" for p in ("AB", "AC", "BC")) + " |")

L.append("\n## Operating points (least size x window; pooled over all scenes and per scene group)\n")
L.append("| cell | pooled: agree | pooled: TC | pooled: both | flat: agree | flat: TC | flat: both | varied: agree / TC | desk: agree / TC |")
L.append("|---|---|---|---|---|---|---|---|---|")
for n, c in C.items():
    o, g = c["operating_point"], c["operating_point_per_group"]
    s = lambda x: (lambda m, sz, w: f"{m} {sz}z x {w}f")(*x.split("|")) if x else "none"
    L.append(f"| {n} | {s(o['agree_met'])} | {s(o['tc_met'])} | {s(o['both_met'])} | {s(g['flat']['agree_met'])} | "
             f"{s(g['flat']['tc_met'])} | {s(g['flat']['both_met'])} | {s(g['varied']['agree_met'])} / {s(g['varied']['tc_met'])} | "
             f"{s(g['desk']['agree_met'])} / {s(g['desk']['tc_met'])} |")

L.append("\n## Sensitivity cells: agreement, overlap, calibration\n")
L.append("| cell | trials | AB | AC | BC | pooled | flat | valid overlap | misalignment error RMS (deg) | radial detected |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for n, c in C.items():
    a = c["agreement"]
    L.append(f"| {n} | {c['meta']['trials']} | " + " | ".join(f4(a[p]["rate"]) for p in ("AB", "AC", "BC", "pooled"))
             + f" | {f4(c['agreement_flat']['pooled']['rate'])} | {c['valid_overlap']:.3f} | "
             f"{c['calibration']['mis_err_rms_deg']:.3f} | {c['calibration']['kind_radial']:.3f} |")

PH = json.load(open(os.path.join(RN.OUT_DIR, "posthoc.json")))["tc_medians"]
L.append("\n## TC median relative error at size 1, window 30, first targets (difference form), both truths, pooled over all "
         "scenes\n")
L.append("Corrected after the results (post-hoc, 2026-09-30): the medians are read from the merged cut points of the full- and "
         "own-variance histograms of the same per-unit ratios (agreed_scene/posthoc.py). The first version read each "
         "histogram separately and interpolated inside one bin; against the full variance at rho >= 0.3 that bin spans "
         "-1 to -0.5, which gave e.g. -0.72 / -0.60 at rho 0.9 instead of -0.89 / -0.85. Rho = 0 values are unchanged.\n")
L.append("| cell | full variance: A, B, C | own-error variance: A, B, C |")
L.append("|---|---|---|")
for n in C:
    d = PH[n]["all|1x30"]
    L.append(f"| {n} | {' '.join(f'{x - 1:+.3f}' for x in d['v_over_full'])} | "
             f"{' '.join(f'{x - 1:+.3f}' for x in d['v_over_own'])} |")

L.append("\n## Covariance-form TC (depth-varied scenes: angled and step boards; primary rho = 0; full variance)\n")
L.append("| size | window | within A, B, C | neg A, B, C | met |")
L.append("|---|---|---|---|---|")
for sz in PL.SIZES:
    for w in PL.WINDOWS:
        t = c0["grid_per_group"]["varied"][f"first|{sz}|{w}"]["tc_covariance_full"]
        L.append(f"| {sz} | {w} | {' '.join(f'{x:.2f}' for x in t['within'])} | {' '.join(f'{x:.3f}' for x in t['neg'])} | {t['met']} |")

L.append("\n## Full pass / fail grid per rho (primary cells, pooled over all scenes)\n")
for r, n in P.items():
    grid_table(C[n]["grid"], f"rho = {r}")
L.append("\n## Full pass / fail grid per rho, flat boards only (primary cells)\n")
for r, n in P.items():
    grid_table(C[n]["grid_per_group"]["flat"], f"flat, rho = {r}")

open(os.path.join(RN.OUT_DIR, "tables.md"), "w").write("\n".join(L) + "\n")
print("wrote tables.md", len(L), "lines")
