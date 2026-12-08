"""EXPLORATORY: tables for curiosity/two_eyes/FINDINGS.md from curiosity/two_eyes/results/*.npz -> results/summary.json and
results/tables.md. 95% intervals: trial-block bootstrap (1000 resamples, seed 20265099)."""

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import two_eyes as T  # noqa: E402

rng = np.random.default_rng(20265099)
B = 1000


def ci(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))] if len(x) else [float("nan")] * 2


def cells():
    for b in T.BASELINES:
        for s, rho, mode in T.SETTINGS:
            name = f"b{int(round(b * 100))}_{s}"
            yield name, b, s, np.load(os.path.join(T.OUT, name + ".npz")), json.load(open(os.path.join(T.OUT, name + ".json")))


def pr(c):
    tp, fp, fn, tn = c
    return (tp / (tp + fp) if tp + fp else float("nan")), (tp / (tp + fn) if tp + fn else float("nan"))


S, L = {}, []
L.append("All numbers EXPLORATORY.\n")
L.append("## 1. Edge detection: precision / recall against Study A's truth edge flag (zones valid in the left eye)\n")
L.append("Truth: Study A's edge_mask of the left eye, plus the right eye's mapped into the left eye's grid. two_eye_kK: the eyes' "
         "fused maps disagree by more than K x combined sigma in more than half the frames both are valid (>= 10 frames); "
         "_occ: or the right eye is valid in fewer than half of the left eye's valid frames there (occlusion). single_eye: "
         "Study A2's data-derived flag on the left eye.\n")
L.append("| cell | flag | flat P / R | angled P / R | step P / R | desk P / R | all P / R |")
L.append("|---|---|---|---|---|---|---|")
S["edge_detection"] = {}
for name, b, s, a, meta in cells():
    F = a["flags"].sum(0)                                   # (G, flags, 4)
    S["edge_detection"][name] = {}
    for fi, fl in enumerate(T.FLAGS):
        row = []
        for gi, g in enumerate(T.GROUPS):
            p, r = pr(F[gi, fi])
            row.append(f"{p:.2f} / {r:.2f}" if np.isfinite(p) or np.isfinite(r) else "-")
        p, r = pr(F[:, fi].sum(0))
        S["edge_detection"][name][fl] = dict(precision=p, recall=r, counts=F[:, fi].sum(0).tolist(),
                                            per_group={g: F[gi, fi].tolist() for gi, g in enumerate(T.GROUPS)})
        L.append(f"| {name} | {fl} | " + " | ".join(row) + f" | {p:.2f} / {r:.2f} |")
L.append("\nCounts (TP, FP, FN, TN) are in results/summary.json. 'nan' precision: no zone flagged.\n")

L.append("\n## 2. Shared error between the eyes' fused maps (error against ground truth, paired by device zone)\n")
L.append("Within-zone (temporal) covariance, i.e. each zone's mean error removed; 'raw' keeps it. corr with a 95% trial "
         "bootstrap interval; share = cov / var of each eye (the fraction of that eye's error variance the other eye "
         "carries too, as a regression slope).\n")
L.append("| cell | group | n | var L (mm^2) | var R (mm^2) | cov (mm^2) | corr | 95% CI | share of L | share of R | raw corr |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
S["shared_error"] = {}
for name, b, s, a, meta in cells():
    E = a["err"]                                             # (T, G, 2, 6)
    S["shared_error"][name] = {}
    for gi, g in enumerate(T.GROUPS + ("all",)):
        e = E[:, gi] if g != "all" else E.sum(1)
        tot = e.sum(0)
        n, nz, sxx, syy, sxy = tot[1][:5]
        dof = max(n - nz, 1)
        vx, vy, cxy = sxx / dof, syy / dof, sxy / dof
        corr = cxy / np.sqrt(vx * vy) if vx > 0 and vy > 0 else float("nan")
        idx = rng.integers(0, len(e), (B, len(e)))
        bs = [(lambda t: t[1][4] / np.sqrt(t[1][2] * t[1][3]))(e[i].sum(0)) for i in idx]
        nr, _, rxx, ryy, rxy, _ = tot[0]
        raw = rxy / np.sqrt(rxx * ryy) if rxx > 0 else float("nan")
        S["shared_error"][name][g] = dict(n=int(n), var_L=vx, var_R=vy, cov=cxy, corr=corr, corr_ci=ci(bs),
                                         share_L=cxy / vx if vx else float("nan"), share_R=cxy / vy if vy else float("nan"),
                                         raw_corr=raw)
        L.append(f"| {name} | {g} | {int(n)} | {1e6 * vx:.0f} | {1e6 * vy:.0f} | {1e6 * cxy:.0f} | {corr:.3f} | "
                 f"[{ci(bs)[0]:.3f}, {ci(bs)[1]:.3f}] | {cxy / vx:.3f} | {cxy / vy:.3f} | {raw:.3f} |")

L.append("\n## 3. Edge localisation (step targets, desk box): error of the edge's lateral position, mm\n")
L.append("Per trial, each estimator averages all its per-frame, per-row samples; error = estimate - true position. "
         "Over the 100 trials: mean (bias), SD, RMS and median |error|. one sensor = the left eye's middle sensor; "
         "left eye / right eye = that eye's three sensors' samples pooled; both eyes = all six sensors' samples pooled.\n")
L.append("| cell | edge | estimator | trials with samples | mean | SD | RMS | median abs | samples per trial |")
L.append("|---|---|---|---|---|---|---|---|---|")
S["localisation"] = {}
EST = {"one sensor (left A)": [0], "left eye": [0, 1, 2], "right eye": [3, 4, 5], "both eyes": [0, 1, 2, 3, 4, 5]}
for name, b, s, a, meta in cells():
    S["localisation"][name] = {}
    for ei, edge in enumerate(T.EDGES):
        yt = a["y_true"][ei]
        S["localisation"][name][edge] = {}
        for est, ss in EST.items():
            X = a["edges"][:, ei][:, ss]                    # (T, sensors, 3): sum, sumsq, n
            n = X[..., 2].sum(1)
            m = np.where(n > 0, X[..., 0].sum(1) / np.maximum(n, 1), np.nan)
            err = 1000 * (m - yt)
            ok = np.isfinite(err)
            if not ok.any():
                L.append(f"| {name} | {edge} | {est} | 0 | - | - | - | - | - |")
                continue
            d = dict(trials=int(ok.sum()), mean=float(err[ok].mean()), sd=float(err[ok].std()),
                     rms=float(np.sqrt((err[ok] ** 2).mean())), median_abs=float(np.median(np.abs(err[ok]))),
                     samples=float(n[ok].mean()))
            S["localisation"][name][edge][est] = d
            L.append(f"| {name} | {edge} | {est} | {d['trials']} | {d['mean']:+.1f} | {d['sd']:.1f} | {d['rms']:.1f} | "
                     f"{d['median_abs']:.1f} | {d['samples']:.0f} |")

L.append("\n## 4. Runtime and zones valid in both eyes\n")
L.append("| cell | seconds (100 trials) | peak memory (MB) | L-valid zone-frames | both valid | share | per group: flat, angled, step, desk |")
L.append("|---|---|---|---|---|---|---|")
S["validity"] = {}
for name, b, s, a, meta in cells():
    V = a["valid"].sum(0)                                   # (G, 3)
    tot = V.sum(0)
    S["validity"][name] = dict(seconds=meta["seconds"], peak_rss_mb=meta["peak_rss_mb"], l_valid=int(tot[0]),
                               both_valid=int(tot[1]), share=float(tot[1] / tot[0]),
                               per_group={g: float(V[gi, 1] / V[gi, 0]) for gi, g in enumerate(T.GROUPS)})
    L.append(f"| {name} | {meta['seconds']:.0f} | {meta['peak_rss_mb']} | {int(tot[0])} | {int(tot[1])} | {tot[1] / tot[0]:.3f} | "
             + ", ".join(f"{V[gi, 1] / V[gi, 0]:.3f}" for gi in range(len(T.GROUPS))) + " |")

json.dump(S, open(os.path.join(T.OUT, "summary.json"), "w"), indent=1, default=float)
open(os.path.join(T.OUT, "tables.md"), "w").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
