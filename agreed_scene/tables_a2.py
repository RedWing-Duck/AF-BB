"""Study A2: markdown tables from results/agreed_scene_a2/summary.json (formatting only; every number is computed by
agreed_scene/report_a2.py). -> results/agreed_scene_a2/tables.md"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import a2 as A2  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402

S = json.load(open(os.path.join(A2.OUT_DIR, "summary.json")))
C = S["cells"]
ARMS = list(A2.ARMS)
CELLS = ["line_rho0", "triangle_rho0", "line_rho9", "triangle_rho9"]
L = []
f4 = lambda x: f"{x:.4f}"
ci = lambda c, f=f4: f"[{f(c[0])}, {f(c[1])}]"
op = lambda x: (lambda m, sz, w: f"{m} {sz}z x {w}f")(*x.split("|")) if x else "none"

L.append("## Pair agreement within 3 sigma (A1's measure), zone-frames valid on all three, pooled over the 17 scenes\n")
L.append("| cell | arm | pooled | 95% CI | AB | AC | BC | flat | angled_v | angled_h | step | desk |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
for n in CELLS:
    for arm in ARMS:
        a = C[n]["agreement"][arm]
        L.append(f"| {n} | {arm} | {f4(a['all']['rate'])} | {ci(a['all']['ci'])} | "
                 + " | ".join(f4(a["per_pair_all"][p]) for p in ("AB", "AC", "BC")) + " | "
                 + " | ".join(f4(a[g]["rate"]) for g in A2.GROUPS2) + " |")

L.append("\n## B3: median per-unit estimate v / noise variance at 1 zone x 30 frames, angled boards, edges excluded\n")
L.append("Data-derived edge flag (primary); truth-based flag in the second table. 95% CIs from 500 trial-block resamples.\n")
for flag in ("data", "truth"):
    L.append(f"\n**{flag} flag**\n")
    L.append("| cell | arm | tilt axis | A | B | C | units |")
    L.append("|---|---|---|---|---|---|---|")
    for n in CELLS:
        for arm in ARMS:
            for ax in ("vertical", "horizontal"):
                d = C[n]["b3"][flag][arm][ax]
                L.append(f"| {n} | {arm} | {ax} | " + " | ".join(f"{d[s]['median']:.3f} {ci(d[s]['ci'], lambda x: f'{x:.3f}')}"
                                                              for s in "ABC") + f" | {d['units']} |")

L.append("\n## Mean squared differences (mm^2) and difference-form estimates, by group and zone set (rho = 0)\n")
L.append("| cell | arm | group | zone set | samples | d_AB | d_AC | d_BC | d_BC/(d_AB+d_AC) | v_A | v_B | v_C | noise A, B, C |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for n in ("line_rho0", "triangle_rho0"):
    for arm in ARMS:
        for g in A2.GROUPS2:
            for zs in ("all", "no_data_edge", "no_truth_edge", "truth_edge_only"):
                d = C[n]["msd"][arm][g][zs]
                if not d["n"]:
                    continue
                L.append(f"| {n} | {arm} | {g} | {zs} | {d['n']} | " + " | ".join(f"{d[k]['value']:.0f}" for k in ("d_AB", "d_AC", "d_BC"))
                         + f" | {d['ratio_BC']['value']:.3f} | " + " | ".join(f"{d[k]['value']:.0f}" for k in ("v_A", "v_B", "v_C"))
                         + " | " + " ".join(f"{d[k]['value']:.0f}" for k in ("noise_A", "noise_B", "noise_C")) + " |")

L.append("\n## Disagreement location (pooled over pairs and scenes): rate per category\n")
L.append("| cell | arm | edge | close | near max | elsewhere |")
L.append("|---|---|---|---|---|---|")
for n in CELLS:
    for arm in ARMS:
        lo = C[n]["location"][arm]
        L.append(f"| {n} | {arm} | " + " | ".join(f"{lo[k]['rate']:.4f}" for k in ("edge", "close", "near_max", "elsewhere")) + " |")

L.append("\n## TC medians at 1 zone x 30 frames, first targets, difference form (merged histograms): v / full variance, pooled\n")
L.append("| cell | arm | all scenes A, B, C | flat | angled_v | angled_h | step | desk |")
L.append("|---|---|---|---|---|---|---|---|")
for n in CELLS:
    for arm in ARMS:
        t = C[n]["tc_medians_1x30"][arm]
        L.append(f"| {n} | {arm} | " + " | ".join(" ".join(f"{x:.3f}" for x in t[g]["v_over_full"]) for g in ("all",) + A2.GROUPS2) + " |")

L.append("\n## Operating points (least size x window), pooled and per group\n")
L.append("| cell | arm | group | agreement | TC | both |")
L.append("|---|---|---|---|---|---|")
for n in CELLS:
    for arm in ARMS:
        for g in ("all",) + A2.GROUPS2:
            o = C[n]["operating_point"][arm][g]
            L.append(f"| {n} | {arm} | {g} | {op(o['agree_met'])} | {op(o['tc_met'])} | {op(o['both_met'])} |")

L.append("\n## Edge flags: data-derived vs truth-based (A zones valid in the scene, summed over trials)\n")
L.append("| cell | both | data only | truth only | neither | disagree share |")
L.append("|---|---|---|---|---|---|")
for n in CELLS:
    t = C[n]["flags_total"]
    L.append(f"| {n} | {t['both']} | {t['data_only']} | {t['truth_only']} | {t['neither']} | {t['disagree_share']:.4f} |")
L.append("\nPer scene (cells at rho = 0; scenes with any flag):\n")
L.append("| cell | scene | both | data only | truth only |")
L.append("|---|---|---|---|---|")
for n in ("line_rho0", "triangle_rho0"):
    for s, f in C[n]["flags"].items():
        if f["both"] + f["data_only"] + f["truth_only"]:
            L.append(f"| {n} | {s} | {f['both']} | {f['data_only']} | {f['truth_only']} |")
L.append("\nShare of zone-scenes with a fitted normal: " + "; ".join(
    f"{n}: " + ", ".join(f"{a} {C[n]['normals_used_share'][a]:.3f}" for a in ARMS[1:]) for n in CELLS) + ".\n")


def grid_table(g, title):
    L.append(f"\n**{title}**: agreement rate / TC within share A, B, C / TC negative share A, B, C; met: a = agreement, t = TC.\n")
    L.append("| size | window | first: agree | first: TC within | first: TC neg | first: met | all: agree | all: met |")
    L.append("|---|---|---|---|---|---|---|---|")
    mk = lambda x: ",".join(m for m, k in (("a", "agree_met"), ("t", "tc_met")) if x[k]) or "-"
    for sz in PL.SIZES:
        for w in PL.WINDOWS:
            d, e = g[f"first|{sz}|{w}"], g[f"all|{sz}|{w}"]
            t = d["tc_difference_full"]
            L.append(f"| {sz} | {w} | {d['agree_rate']:.3f} | {' '.join(f'{x:.2f}' for x in t['within'])} | "
                     f"{' '.join(f'{x:.3f}' for x in t['neg'])} | {mk(d)} | {e['agree_rate']:.3f} | {mk(e)} |")


L.append("\n## Full pass / fail grids, pooled over all scenes, for every arm, layout and rho\n")
L.append("Per-group grids are in results/agreed_scene_a2/summary.json (cells.<cell>.grid.<arm>.<group>).\n")
for n in CELLS:
    for arm in ARMS:
        grid_table(C[n]["grid"][arm]["all"], f"{n}, {arm}")

open(os.path.join(A2.OUT_DIR, "tables.md"), "w").write("\n".join(L) + "\n")
print("wrote tables.md", len(L), "lines")
