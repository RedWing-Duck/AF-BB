"""Study A2 analysis of the stored arrays (results/agreed_scene_a2/*.npz) -> results/agreed_scene_a2/summary.json.
Written during the run, before any result was seen; every rule follows criteria/agreed_scene_a2.yaml. CIs: 95% percentile
intervals from a trial-block bootstrap (seed 20264399; 2000 resamples for the criteria, 500 for descriptive medians).

  python3 -m agreed_scene.report_a2 [--dir DIR]
"""

import argparse
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import a2 as A2  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import posthoc as PH  # noqa: E402
from agreed_scene import report as RP  # noqa: E402
from agreed_scene import run as RN  # noqa: E402

BOOT_SEED = 20264399
ARMS = list(A2.ARMS)
SETS = ["all", "no_truth_edge", "no_data_edge", "truth_edge_only"]
CAMS = ["A", "B", "C"]
PAIRS = ["AB", "AC", "BC"]


def ci(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))] if len(x) else [float("nan")] * 2


def load(d):
    D = {}
    for lay in A2.LAYOUTS:
        for rho in A2.RHOS:
            name = f"{lay}_rho{int(round(rho * 10))}"
            p = os.path.join(d, name + ".npz")
            if os.path.exists(p):
                D[name] = dict(a=dict(np.load(p)), meta=json.load(open(p[:-4] + ".json")))
    return D


def msd_stat(a, arm, scenes, s, idx):
    """Pooled d's, ratio d_BC / (d_AB + d_AC), v_X and noise_X over the chosen scenes and zone set; with CIs."""
    M = a["msd"][:, arm, scenes, s].sum(1)                  # (T, 4): n, sAB, sAC, sBC
    Q = a["sig2"][:, arm, scenes, s].sum(1)                  # (T, 3)

    def f(m, q):
        n = m[0]
        dab, dac, dbc = m[1:] / n
        v = np.array([(dab + dac - dbc) / 2, (dab + dbc - dac) / 2, (dac + dbc - dab) / 2])
        noise = q / n
        return np.concatenate([[dab, dac, dbc, dbc / (dab + dac)], v, noise, v / noise - 1])

    pt = f(M.sum(0), Q.sum(0))
    bs = np.stack([f(M[i].sum(0), Q[i].sum(0)) for i in idx])
    keys = ["d_AB", "d_AC", "d_BC", "ratio_BC", "v_A", "v_B", "v_C", "noise_A", "noise_B", "noise_C",
            "rel_A", "rel_B", "rel_C"]
    out = {k: dict(value=float(pt[j]), ci=ci(bs[:, j])) for j, k in enumerate(keys)}
    for k in keys[:3] + keys[4:10]:
        out[k] = dict(value=float(pt[keys.index(k)]) * 1e6, ci=[x * 1e6 for x in ci(bs[:, keys.index(k)])])  # mm^2
    out["n"] = int(M[:, 0].sum())
    return out


def agree_stat(a, arm, scenes, idx):
    x = a["agree3"][:, arm, scenes]                          # (T, S, 3, 2)
    num, den = x[..., 1].sum((1, 2)), x[..., 0].sum((1, 2))
    return float(num.sum() / den.sum()), num, den


def unit_medians(u, layout_rows, arm, scene_ids, flag_col, idx_trials):
    """Median of v / truth per sensor over units (edge-flagged excluded by flag_col), with a trial bootstrap CI."""
    m = (u[:, 1] == arm) & np.isin(u[:, 2], scene_ids) & (u[:, flag_col] == 0)
    uu = u[m]
    r = uu[:, 5:8] / uu[:, 8:11]
    med = np.median(r, 0) if len(r) else np.full(3, np.nan)
    trials = uu[:, 0].astype(int)
    by = [r[trials == t] for t in range(int(u[:, 0].max()) + 1)]
    bs = []
    for i in idx_trials:
        rr = np.concatenate([by[t] for t in i])
        bs.append(np.median(rr, 0) if len(rr) else np.full(3, np.nan))
    bs = np.array(bs)
    return {c: dict(median=float(med[j]), ci=ci(bs[:, j])) for j, c in enumerate(CAMS)} | {"units": int(len(r))}


def grid_cell(a, arm, groups):
    """Study A's grid summary for one arm over the chosen groups (report.grid on a Study-A-shaped dict)."""
    GA = a["grid_agree"][:, arm][:, groups]
    GT = a["grid_tc"][:, arm][:, groups]
    fake = {"x": dict(a=dict(grid_agree=GA, grid_tc=GT))}
    return RP.grid(fake, "x")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=A2.OUT_DIR)
    ap.add_argument("--quiet", action="store_true", help="check that it runs; print no metric")
    a_ = ap.parse_args()
    D = load(a_.dir)
    rng = np.random.default_rng(BOOT_SEED)
    S = {"cells": {}, "missing": [f"{l}_rho{int(r * 10)}" for l in A2.LAYOUTS for r in A2.RHOS
                                  if f"{l}_rho{int(r * 10)}" not in D]}
    for name, v in D.items():
        a, meta = v["a"], v["meta"]
        T = a["agree3"].shape[0]
        idx = rng.integers(0, T, (2000, T))
        idx_s = idx[:500]
        sc = meta["scenes"]
        sid = lambda pred: np.array([k for k, n in enumerate(sc) if pred(n)])
        groups = {g: sid(lambda n, g=g: A2.scene_group(n) == g) for g in A2.GROUPS2}
        c = dict(meta={k: meta[k] for k in ("layout", "rho", "trials", "code_commit", "criteria_commit", "code_dirty", "seconds")})
        # A1's measure pooled over all scenes, and per group, per arm
        c["agreement"] = {}
        for ai, arm in enumerate(ARMS):
            d = {}
            for gname, ids in [("all", np.arange(len(sc)))] + list(groups.items()):
                pt, num, den = agree_stat(a, ai, ids, idx)
                d[gname] = dict(rate=pt, ci=ci([num[i].sum() / den[i].sum() for i in idx]))
            x = a["agree3"][:, ai]
            d["per_pair_all"] = {PAIRS[p]: float(x[..., p, 1].sum() / x[..., p, 0].sum()) for p in range(3)}
            c["agreement"][arm] = d
        # MSDs per group and zone set, per arm
        c["msd"] = {arm: {g: {SETS[s]: msd_stat(a, ai, ids, s, idx_s) for s in range(4)} for g, ids in groups.items()}
                    for ai, arm in enumerate(ARMS)}
        # disagreement location per arm (pooled over groups and pairs)
        c["location"] = {}
        for ai, arm in enumerate(ARMS):
            L = a["loc"][:, ai].sum((1, 2))                   # (T, 4, 2)
            c["location"][arm] = {cat: dict(n=int(L[:, k, 0].sum()), disagree=int(L[:, k, 1].sum()),
                                            rate=float(L[:, k, 1].sum() / max(L[:, k, 0].sum(), 1)),
                                            ci=ci([L[i, k, 1].sum() / max(L[i, k, 0].sum(), 1) for i in idx_s]))
                                  for k, cat in enumerate(RP.CATS)}
        # grids and operating points per arm (pooled and per group)
        c["grid"], c["operating_point"] = {}, {}
        for ai, arm in enumerate(ARMS):
            g_all = grid_cell(a, ai, list(range(len(A2.GROUPS2))))
            c["grid"][arm] = {"all": g_all} | {g: grid_cell(a, ai, [gi]) for gi, g in enumerate(A2.GROUPS2)}
            c["operating_point"][arm] = {k: RP.operating_point(gg) for k, gg in c["grid"][arm].items()}
        # TC medians (merged histograms) at 1 x 30, first targets, difference form, per arm and group
        c["tc_medians_1x30"] = {}
        scale = 1.0 - meta["rho"]
        si, wi = PL.SIZES.index(1), PL.WINDOWS.index(30)
        for ai, arm in enumerate(ARMS):
            dd = {}
            for gname, gsel in [("all", slice(None))] + [(g, [gi]) for gi, g in enumerate(A2.GROUPS2)]:
                h = a["grid_tc"][:, ai][:, gsel].sum((0, 1))[0, 0, si, wi]       # (3, 2, nb)
                mf = [PH.merged_median(h[k, 0], h[k, 1], scale) for k in range(3)]
                dd[gname] = dict(v_over_full=[1 + x for x in mf], v_over_own=[(1 + x) / scale for x in mf])
            c["tc_medians_1x30"][arm] = dd
        # B3 medians (per-unit, 1 x 30), both flags, per arm and tilt axis
        u = a["units"]
        tilt = {"vertical": [k for k, n in enumerate(sc) if n.startswith("angled_")],
                "horizontal": [k for k, n in enumerate(sc) if n.startswith("angledh_")]}
        c["b3"] = {flag: {arm: {ax: unit_medians(u, None, ai, ids, 13 if flag == "data" else 12, idx_s)
                                for ax, ids in tilt.items()} for ai, arm in enumerate(ARMS)}
                   for flag in ("data", "truth")}
        # edge-flag disagreement, normals used, calibration
        F = a["flags"].sum(0)                                 # (S, 4): both, data only, truth only, neither
        c["flags"] = {n: dict(both=int(F[k, 0]), data_only=int(F[k, 1]), truth_only=int(F[k, 2]), neither=int(F[k, 3]))
                      for k, n in enumerate(sc)}
        tot = F.sum(0)
        c["flags_total"] = dict(both=int(tot[0]), data_only=int(tot[1]), truth_only=int(tot[2]), neither=int(tot[3]),
                                disagree_share=float((tot[1] + tot[2]) / tot.sum()))
        c["normals_used_share"] = {arm: float(a["normals_used"][:, ai].sum() / (a["normals_used"][:, ai].size * 64))
                                   for ai, arm in enumerate(ARMS)}
        mis = a["mis_est"] - a["mis_true"]
        c["calibration"] = dict(kind_radial=float(a["kind_radial"].mean()), mis_err_rms_deg=float(np.sqrt((mis ** 2).mean())))
        S["cells"][name] = c
        c["_idx"] = idx
    # criteria and predictions (rho = 0)
    C = S["cells"]
    if "line_rho0" in C and "triangle_rho0" in C:
        a = D["line_rho0"]["a"]; sc = D["line_rho0"]["meta"]["scenes"]; idx = C["line_rho0"]["_idx"]
        av = [k for k, n in enumerate(sc) if n.startswith("angled_")]
        b1 = msd_stat(a, 1, av, 2, idx)
        b1_perp = msd_stat(a, 0, av, 2, idx)
        S["B1"] = dict(pass_=bool(b1["ratio_BC"]["value"] <= 0.6 and abs(b1["rel_A"]["value"]) <= 0.30),
                       slope_data=b1, perp=b1_perp, slope_data_truth_flag=msd_stat(a, 1, av, 1, idx))
        b2 = {}
        for gname, pred in (("flat", lambda n: A2.scene_group(n) == "flat"), ("step", lambda n: n.startswith("step"))):
            ids = np.array([k for k, n in enumerate(sc) if pred(n)])
            p0, n0, d0 = agree_stat(a, 0, ids, idx); p1, n1, d1 = agree_stat(a, 1, ids, idx)
            b2[gname] = dict(perp=p0, slope_data=p1, diff=p1 - p0,
                             ci=ci([n1[i].sum() / d1[i].sum() - n0[i].sum() / d0[i].sum() for i in idx]))
        S["B2"] = dict(pass_=bool(all(abs(b2[g]["diff"]) <= 0.005 for g in b2)), **b2)
        # P2: truth-edge zones, all scenes pooled
        allids = np.arange(len(sc))
        e0, e1 = msd_stat(a, 0, allids, 3, idx[:500]), msd_stat(a, 1, allids, 3, idx[:500])
        L = a["loc"].sum((2, 3))                              # (T, arm, 4, 2)
        r0 = L[:, 0, 0, 1].sum() / L[:, 0, 0, 0].sum(); r1 = L[:, 1, 0, 1].sum() / L[:, 1, 0, 0].sum()
        rel = {k: e1[k]["value"] / e0[k]["value"] - 1 for k in ("d_AB", "d_AC", "d_BC")}
        rel["edge_disagreement_rate"] = float(r1 / r0 - 1)
        S["P2"] = dict(holds=bool(all(abs(x) <= 0.10 for x in rel.values())), relative_change=rel,
                       perp=dict((k, e0[k]["value"]) for k in ("d_AB", "d_AC", "d_BC")) | {"edge_rate": float(r0)},
                       slope_data=dict((k, e1[k]["value"]) for k in ("d_AB", "d_AC", "d_BC")) | {"edge_rate": float(r1)})
        # P3 on B3 medians (data flag), rho = 0
        med = {(lay, arm, ax): np.array([C[f"{lay}_rho0"]["b3"]["data"][arm][ax][c]["median"] for c in CAMS])
               for lay in A2.LAYOUTS for arm in ("perp", "slope_data") for ax in ("vertical", "horizontal")}
        reproj = np.mean([np.abs(med[(l, "perp", ax)] - med[(l, "slope_data", ax)]).mean()
                          for l in A2.LAYOUTS for ax in ("vertical", "horizontal")])
        layout = np.mean([np.abs(med[("line", arm, ax)] - med[("triangle", arm, ax)]).mean()
                          for arm in ("perp", "slope_data") for ax in ("vertical", "horizontal")])
        within = all(np.all((med[(l, "slope_data", ax)] >= 0.7) & (med[(l, "slope_data", ax)] <= 1.3))
                     for l in A2.LAYOUTS for ax in ("vertical", "horizontal"))
        S["P3"] = dict(holds=bool(reproj >= 3 * layout and within), reprojection_effect=float(reproj),
                       layout_effect=float(layout), ratio=float(reproj / layout) if layout else float("inf"),
                       part_a=bool(reproj >= 3 * layout), part_b=bool(within))
        S["P1"] = dict(holds=S["B1"]["pass_"])
    for c in C.values():
        c.pop("_idx", None)
    out = os.path.join(a_.dir, "summary.json")
    json.dump(S, open(out, "w"), indent=1, default=float)
    print("wrote", out, "cells:", sorted(C), "missing:", S["missing"])


if __name__ == "__main__":
    main()
