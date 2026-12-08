"""EXPLORATORY, CURIOSITY ONLY: tables for curiosity/relay_box/FINDINGS.md from results/static.npy, dynamic.npz, meta.json.
CIs: trial-block bootstrap, 2000 resamples, seed 20267099."""

import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
meta = json.load(open(os.path.join(OUT, "meta.json")))
R = np.load(os.path.join(OUT, "static.npy"))              # (T, cases, groups, methods, 5)
dyn = np.load(os.path.join(OUT, "dynamic.npz"))
M, G, CASES = meta["methods"], meta["groups"], meta["cases"]
FAULTS = ["offset", "noise", "stuck", "dropout"]
rng = np.random.default_rng(20267099)
T = R.shape[0]
idx = rng.integers(0, T, (2000, T))


def sel(fault, on):
    """case indices: fault 'none', or fault type on 'A' or on 'BCD'."""
    if fault == "none":
        return [CASES.index("none")]
    return [CASES.index(f"{fault}_{n}") for n in (["A"] if on == "A" else ["B", "C", "D"])]


def summ(x):
    """x (..., 5) summed -> rmse mm, mae mm, silent %, coverage %."""
    tv, ov, sse, sab, sil = x
    return dict(rmse=1000 * np.sqrt(sse / ov) if ov else np.nan, mae=1000 * sab / ov if ov else np.nan,
                silent=100 * sil / ov if ov else np.nan, coverage=100 * ov / tv if tv else np.nan)


L, S = ["All numbers EXPLORATORY, CURIOSITY ONLY.\n"], {}
c = meta["relay_calibration"]
L.append("## Relay calibration (healthy flat boards, 30 trials, 300 recordings)\n")
L.append("| R2 (mm^2) | rho1 | lam (1/s) | Sigma | var_h (mm^2) | Pi_h | V_probe (mm^2) | G (root of Eq. 2) | Eq. 2 V at Pi_h (mm^2) | ewma0 (mm^2) | tau (mm^2) | a_n | dt (s) |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
L.append(f"| {1e6 * c['R2']:.1f} | {c['rho1']:.4f} | {c['lam']:.1f} | {c['Sigma']:.4f} | {1e6 * c['var_h']:.1f} | {c['pi_h']:.0f} | "
         f"{1e6 * c['V_probe']:.1f} | {c['G']:.2f} | {1e6 * c['V_healthy_eq2']:.1f} | {1e6 * c['ewma0']:.1f} | {1e6 * c['tau']:.1f} | "
         f"{c['a_n']:.3f} | {c['dt']:.4f} |")
w_h = min(1.0, 2 * c["R2"] / (c["V_healthy_eq2"] + c["R2"]))
L.append(f"\nAt the healthy operating point the relay's weight on A is w = min(1, 2 R2 / (V + R2)) = {w_h:.3f} (V = Eq. 2 at "
         f"Pi_h). The ablation's weight is 1 while the EWMA <= tau.\n")
S["healthy_weight_relay"] = w_h

L.append("\n## 1-2. Error against ground truth, silent errors and coverage, by fault and scene group\n")
L.append("RMSE and mean |error| in mm over output zone-frames; silent = output more than 3 sigma (datasheet sigma of the "
         "true target) from truth, % of output zone-frames; coverage = output zone-frames / zone-frames with a true target. "
         "Faults pooled over the faulty sensor: on A (the reference grid's sensor and the relay's stream) or on B, C or D.\n")
L.append("| fault | on | group | " + " | ".join(f"{m} RMSE / silent / cov" for m in M) + " |")
L.append("|---|---|---|" + "---|" * len(M))
S["static"] = {}
for fault in ["none"] + FAULTS:
    for on in (["-"] if fault == "none" else ["A", "BCD"]):
        cs = sel(fault, on)
        for gname, gs in [("all", list(range(len(G))))] + [(g, [i]) for i, g in enumerate(G)]:
            row = []
            for mi, m in enumerate(M):
                s = summ(R[:, cs][:, :, gs, mi].sum((0, 1, 2)))
                S["static"][f"{fault}|{on}|{gname}|{m}"] = s
                row.append(f"{s['rmse']:.1f} / {s['silent']:.2f} / {s['coverage']:.1f}")
            L.append(f"| {fault} | {on} | {gname} | " + " | ".join(row) + " |")

L.append("\n## Relay vs ablation: paired differences (relay - ablation), all scene groups pooled, 95% bootstrap CIs\n")
L.append("| fault | on | RMSE diff (mm) | 95% CI | silent diff (pp) | 95% CI | relay RMSE | ablation RMSE |")
L.append("|---|---|---|---|---|---|---|---|")
S["paired"] = {}
ri, ai = M.index("relay"), M.index("ablation")
for fault in ["none"] + FAULTS:
    for on in (["-"] if fault == "none" else ["A", "BCD"]):
        cs = sel(fault, on)
        x = R[:, cs].sum((1, 2))                           # (T, methods, 5)

        def f(x):
            r, a = x[:, ri].sum(0), x[:, ai].sum(0)
            sr, sa = summ(r), summ(a)
            return sr["rmse"] - sa["rmse"], sr["silent"] - sa["silent"], sr["rmse"], sa["rmse"]
        d = f(x)
        bs = np.array([f(x[i]) for i in idx])
        lo, hi = np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0)
        S["paired"][f"{fault}|{on}"] = dict(rmse_diff=d[0], rmse_ci=[lo[0], hi[0]], silent_diff=d[1], silent_ci=[lo[1], hi[1]],
                                           relay_rmse=d[2], ablation_rmse=d[3])
        L.append(f"| {fault} | {on} | {d[0]:+.2f} | [{lo[0]:+.2f}, {hi[0]:+.2f}] | {d[1]:+.3f} | [{lo[1]:+.3f}, {hi[1]:+.3f}] | "
                 f"{d[2]:.2f} | {d[3]:.2f} |")

L.append("\n## 3. Dynamic case: frames to reach within 3 sigma of the new truth\n")
L.append(f"Board at 1 m; at frame {meta['onset']} a 20 x 20 cm box face appears at 0.5 m. Zones whose true distance changed by "
         f"more than 3 sigma (per trial {int(np.mean(dyn['zones']))} on average). 0 = already within 3 sigma on the first "
         f"frame after the change; a zone that never gets there counts as {60 - meta['onset']} (censored).\n")
L.append("| method | zones | mean | median | 90th pct | share at 0 frames | never (censored) |")
L.append("|---|---|---|---|---|---|---|")
S["dynamic"] = {}
for m in M:
    v = dyn[m]
    d = dict(n=int(len(v)), mean=float(v.mean()), median=float(np.median(v)), p90=float(np.percentile(v, 90)),
             at0=float((v == 0).mean()), never=float((v >= 60 - meta["onset"]).mean()))
    S["dynamic"][m] = d
    L.append(f"| {m} | {d['n']} | {d['mean']:.2f} | {d['median']:.0f} | {d['p90']:.0f} | {100 * d['at0']:.1f}% | {100 * d['never']:.1f}% |")

L.append("\n## 4. Runtime per frame (8 x 8 zones, four sensors), one process, 5 trials x 17 cases x 18 scenes\n")
ts, nf = meta["timing_seconds_5_trials"], meta["timing_frames_5_trials"]
L.append("| step | microseconds per frame |")
L.append("|---|---|")
for k in ["reprojection"] + M:
    L.append(f"| {k} | {1e6 * ts[k] / nf:.1f} |")
L.append(f"\nReprojection (all four sensors into A's grid, sloped) is shared by every method except A alone. Wall time: main "
         f"static run {meta['main_wall_seconds']:.0f} s and dynamic run {meta['dyn_wall_seconds']:.0f} s on 4 processes; "
         f"relay calibration {c['cal_seconds']:.1f} s.\n")
S["runtime_us_per_frame"] = {k: 1e6 * ts[k] / nf for k in ["reprojection"] + M}
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1, default=float)
open(os.path.join(OUT, "tables.md"), "w").write("\n".join(L) + "\n")
print("wrote", len(L))
