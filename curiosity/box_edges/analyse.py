"""EXPLORATORY: tables for curiosity/box_edges/FINDINGS.md from results/<layout>_counts.npy and results/meta.json.
Counts: [window, case, scene group, truth orientation, verdict], summed over trials; units are zone-windows in A's grid.
Zone-windows with no evaluable pair ('not_eval') are excluded everywhere."""

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import box_edges as B  # noqa: E402

meta = json.load(open(os.path.join(B.OUT, "meta.json")))
V = {v: i for i, v in enumerate(B.VERDICTS)}
T = {t: i for i, t in enumerate(B.TRUTH)}
FAULT_V = [V["fault_A"], V["fault_B"], V["fault_C"], V["fault_D"]]
C = {lay: np.load(os.path.join(B.OUT, f"{lay}_counts.npy")) for lay in B.LAYOUTS}
S, L = {}, []
pct = lambda x: f"{100 * x:.1f}" if np.isfinite(x) else "-"


def rate(num, den):
    return float(num / den) if den else float("nan")


L.append("All numbers EXPLORATORY. Units: zone-windows in A's grid (8 x 8 zones x 60 / W windows per scene and trial), "
         "pooled over 100 trials; zone-windows with no evaluable pair excluded. Percentages.\n")
L.append("## Frozen thresholds k (99th percentile of the zone-window max |z| on healthy flat boards, 30 calibration trials)\n")
L.append("| layout | W = 1 | W = 5 | W = 15 |")
L.append("|---|---|---|---|")
for lay in B.LAYOUTS:
    L.append(f"| {lay} | " + " | ".join(f"{meta['k'][lay][str(W)] if str(W) in meta['k'][lay] else meta['k'][lay][W]:.3f}"
                                         for W in B.WINDOWS) + " |")

# 1. edge detection (no fault)
L.append("\n## 1. Edge detection, no fault: precision and recall by true edge orientation\n")
L.append("Detected = box: vertical or horizontal verdict ('oriented'), or any non-fault disagreement (vertical, horizontal or "
         "ambiguous: 'any'); row: 'edge'. Recall per true orientation (vertical only, horizontal only, both); precision = "
         "detected zone-windows with any true edge / all detected. The last two columns: recall of horizontal edges on the "
         "horizontal-edge scenes (rotated steps, table edge) and of vertical edges on the step targets.\n")
L.append("| layout | detection | W | precision | recall vertical | recall horizontal | recall both | horizontal on steph + table edge | vertical on step_v |")
L.append("|---|---|---|---|---|---|---|---|---|")
S["detection"] = {}
gi_h = [B.GROUPS.index("step_h"), B.GROUPS.index("table_edge")]
gi_v = [B.GROUPS.index("step_v")]
for lay, (kind, _) in B.LAYOUTS.items():
    sets = {"oriented": [V["vertical"], V["horizontal"]], "any": [V["vertical"], V["horizontal"], V["ambiguous"]]} \
        if kind == "box" else {"edge": [V["edge"]]}
    for dname, dv in sets.items():
        for wi, W in enumerate(B.WINDOWS):
            c = C[lay][wi, 0]                                 # (G, T, V)
            det = c[..., dv].sum(-1)                          # (G, T)
            tot = c[..., :V["not_eval"]].sum(-1)
            prec = rate(det[:, 1:].sum(), det.sum())
            rec = {t: rate(det[:, T[t]].sum(), tot[:, T[t]].sum()) for t in ("vertical", "horizontal", "both")}
            rh = rate(det[gi_h, T["horizontal"]].sum(), tot[gi_h, T["horizontal"]].sum())
            rv = rate(det[gi_v, T["vertical"]].sum(), tot[gi_v, T["vertical"]].sum())
            S["detection"][f"{lay}|{dname}|{W}"] = dict(precision=prec, recall=rec, recall_h_scenes=rh, recall_v_steps=rv)
            L.append(f"| {lay} | {dname} | {W} | {pct(prec)} | {pct(rec['vertical'])} | {pct(rec['horizontal'])} | "
                     f"{pct(rec['both'])} | {pct(rh)} | {pct(rv)} |")

# 2. orientation accuracy (box)
L.append("\n## 2. Orientation accuracy (box, no fault): of the zone-windows given an orientation, the share that is right\n")
L.append("| layout | W | true vertical: called vertical | true horizontal: called horizontal | on step_v | on steph | on table edge |")
L.append("|---|---|---|---|---|---|---|")
S["orientation"] = {}
for lay, (kind, _) in B.LAYOUTS.items():
    if kind != "box":
        continue
    for wi, W in enumerate(B.WINDOWS):
        c = C[lay][wi, 0]
        acc = lambda t, right, g=slice(None): rate(c[g, T[t], V[right]].sum(),
                                                    c[g, T[t], V["vertical"]].sum() + c[g, T[t], V["horizontal"]].sum())
        av, ah = acc("vertical", "vertical"), acc("horizontal", "horizontal")
        sv = acc("vertical", "vertical", B.GROUPS.index("step_v"))
        sh = acc("horizontal", "horizontal", B.GROUPS.index("step_h"))
        te = acc("horizontal", "horizontal", B.GROUPS.index("table_edge"))
        S["orientation"][f"{lay}|{W}"] = dict(vertical=av, horizontal=ah, step_v=sv, step_h=sh, table_edge=te)
        L.append(f"| {lay} | {W} | {pct(av)} | {pct(ah)} | {pct(sv)} | {pct(sh)} | {pct(te)} |")

# 3. faults
L.append("\n## 3. Faults: faulty sensor correctly named, and a healthy sensor blamed (share of zone-windows)\n")
L.append("Pooled over the faulty sensor (each sensor in turn) and all scenes; split by zones without / with a true edge. "
         "'no fault' rows: any blame is false.\n")
L.append("| layout | fault | W | named, no edge | named, edge | healthy blamed, no edge | healthy blamed, edge |")
L.append("|---|---|---|---|---|---|---|")
S["faults"] = {}
for lay, (kind, _) in B.LAYOUTS.items():
    names = B.sensor_names(kind)
    cases = meta["cases"][lay]
    for fault in ("none",) + B.FAULTS:
        for wi, W in enumerate(B.WINDOWS):
            nm_ne = nm_e = bl_ne = bl_e = tot_ne = tot_e = 0
            idx = [0] if fault == "none" else [cases.index(f"{fault}_{n}") for n in names]
            for ci in idx:
                who = None if fault == "none" else names.index(cases[ci].split("_")[1])
                c = C[lay][wi, ci].sum(0)                      # (T, V)
                ev = c[:, :V["not_eval"]].sum(-1)
                fv = c[:, FAULT_V[:len(names)]]                # (T, S)
                right = fv[:, who] if who is not None else np.zeros(len(B.TRUTH))
                wrong = fv.sum(-1) - right
                nm_ne += right[0]; nm_e += right[1:].sum(); bl_ne += wrong[0]; bl_e += wrong[1:].sum()
                tot_ne += ev[0]; tot_e += ev[1:].sum()
            d = dict(named_no_edge=rate(nm_ne, tot_ne), named_edge=rate(nm_e, tot_e), blamed_no_edge=rate(bl_ne, tot_ne),
                     blamed_edge=rate(bl_e, tot_e))
            S["faults"][f"{lay}|{fault}|{W}"] = d
            L.append(f"| {lay} | {fault} | {W} | " + ("- | - | " if fault == "none" else
                     f"{pct(d['named_no_edge'])} | {pct(d['named_edge'])} | ") +
                     f"{pct(d['blamed_no_edge'])} | {pct(d['blamed_edge'])} |")

# per sensor naming for the box (which sensor is easiest to name)
L.append("\n### Naming by faulty sensor (W = 5, all zones)\n")
L.append("| layout | fault | " + " | ".join(f"sensor {n}" for n in "ABCD") + " |")
L.append("|---|---|---|---|---|---|")
for lay, (kind, _) in B.LAYOUTS.items():
    names = B.sensor_names(kind)
    cases = meta["cases"][lay]
    for fault in B.FAULTS:
        row = []
        for n in "ABCD":
            if n not in names:
                row.append("-")
                continue
            c = C[lay][1, cases.index(f"{fault}_{n}")].sum((0, 1))
            row.append(pct(rate(c[V[f"fault_{n}"]], c[:V["not_eval"]].sum())))
        L.append(f"| {lay} | {fault} | " + " | ".join(row) + " |")

# 4. ambiguous share
L.append("\n## 4. Verdict shares (all scenes, all zones): clear / fault / oriented or edge / ambiguous\n")
L.append("| layout | case | W | clear | any fault verdict | vertical | horizontal | edge (row) | ambiguous |")
L.append("|---|---|---|---|---|---|---|---|---|")
S["shares"] = {}
for lay, (kind, _) in B.LAYOUTS.items():
    cases = meta["cases"][lay]
    groups = {"no fault": [0]} | {f: [i for i, c in enumerate(cases) if c.startswith(f + "_")] for f in B.FAULTS}
    for gname, idx in groups.items():
        for wi, W in enumerate(B.WINDOWS):
            c = C[lay][wi, idx].sum((0, 1, 2))
            ev = c[:V["not_eval"]].sum()
            sh = dict(clear=rate(c[V["clear"]], ev), fault=rate(c[FAULT_V].sum(), ev), vertical=rate(c[V["vertical"]], ev),
                      horizontal=rate(c[V["horizontal"]], ev), edge=rate(c[V["edge"]], ev), ambiguous=rate(c[V["ambiguous"]], ev))
            S["shares"][f"{lay}|{gname}|{W}"] = sh
            L.append(f"| {lay} | {gname} | {W} | " + " | ".join(pct(sh[k]) for k in ("clear", "fault", "vertical", "horizontal",
                                                                                      "edge", "ambiguous")) + " |")

# 5. runtime
L.append("\n## 5. Runtime\n")
L.append(f"Calibration of k (30 trials per layout, 3 layouts in parallel): {meta['cal_seconds']:.0f} s wall. Main run wall time "
         f"{meta['wall_seconds']:.0f} s on 4 processes (including calibration). CPU seconds per layout (100 trials, every "
         "fault case analysed on the same recordings): " +
         ", ".join(f"{lay} {meta['cpu_seconds'][lay]:.0f} s ({meta['cpu_seconds'][lay] / meta['trials']:.1f} s per trial, "
                   f"{len(meta['cases'][lay])} cases x 18 scenes)" for lay in B.LAYOUTS) + ".\n")
json.dump(S, open(os.path.join(B.OUT, "summary.json"), "w"), indent=1, default=float)
open(os.path.join(B.OUT, "tables.md"), "w").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
