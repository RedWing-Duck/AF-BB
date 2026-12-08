"""Study A analysis of the stored counts (results/agreed_scene/*.npz) -> results/agreed_scene/summary.json and the tables
for RESULTS_A.md (results/agreed_scene/tables.md). Written before the real run finished; every rule follows
criteria/agreed_scene.yaml. CIs: 95% percentile intervals from a trial-block bootstrap (2000 resamples, seed 20264199);
paired where cells share seeds.

  python3 -m agreed_scene.report
"""

import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402

B = 2000
BOOT_SEED = 20264199
PAIRS = ["AB", "AC", "BC"]
CATS = ["edge", "close", "near_max", "elsewhere"]
CAMS = ["A", "B", "C"]
EDGES = PL.REL_EDGES
WITHIN = (EDGES[:-1] >= -PL.TOL_TC) & (EDGES[1:] <= PL.TOL_TC)
NEG = EDGES[1:] <= -1.0


def load(out_dir=RN.OUT_DIR):
    D = {}
    for name, cell in RN.cells():
        p = os.path.join(out_dir, f"{name}.npz")
        if os.path.exists(p):
            D[name] = dict(cell=cell, a=dict(np.load(p)), meta=json.load(open(p[:-4] + ".json")))
    return D


def boot_idx(T, rng):
    return rng.integers(0, T, (B, T))


def ci(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))] if len(x) else [float("nan")] * 2


def ratio_stat(num, den, idx):
    """num, den per trial (T, ...) -> point, CI of sum(num) / sum(den)."""
    pt = num.sum(0) / den.sum(0)
    bs = np.stack([num[i].sum(0) / den[i].sum(0) for i in idx])
    lo, hi = np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0)
    return pt, lo, hi


def wilson_upper(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def hist_median(h):
    """Median of rel from a histogram over EDGES: linear within the bin (the outer bins are open: their edge is
    returned, with a flag)."""
    h = np.asarray(h, float)
    n = h.sum()
    if n == 0:
        return float("nan")
    c = np.cumsum(h)
    k = int(np.searchsorted(c, n / 2))
    lo, hi = EDGES[k], EDGES[k + 1]
    if not np.isfinite(lo):
        return float(hi)
    if not np.isfinite(hi):
        return float(lo)
    prev = c[k - 1] if k > 0 else 0.0
    return float(lo + (hi - lo) * (n / 2 - prev) / h[k])


def tc_stats(h):
    """Histogram (..., nbins) -> within share, negative share, median rel."""
    h = np.asarray(h, float)
    n = h.sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return h[..., WITHIN].sum(-1) / n, h[..., NEG].sum(-1) / n, n


def tc_met(h3):
    """h3: (3 sensors, nbins) -> bool."""
    w, ng, n = tc_stats(h3)
    return bool(np.all(n > 0) and np.all(w >= 0.5) and np.all(ng <= PL.MAX_NEG))


def agreement(D, name, idx, scenes_mask=None):
    a = D[name]["a"]["agree3"]                               # (T, S, 3, 2)
    if scenes_mask is not None:
        a = a[:, scenes_mask]
    num, den = a[..., 1].sum(1), a[..., 0].sum(1)             # (T, 3)
    pt, lo, hi = ratio_stat(num, den, idx)
    allp = ratio_stat(num.sum(1, keepdims=True), den.sum(1, keepdims=True), idx)
    return {PAIRS[p]: dict(rate=float(pt[p]), ci=[float(lo[p]), float(hi[p])], n=int(den[:, p].sum())) for p in range(3)} | \
        {"pooled": dict(rate=float(allp[0][0]), ci=[float(allp[1][0]), float(allp[2][0])], n=int(den.sum()))}


def location(D, name, idx):
    L = D[name]["a"]["loc"]                                   # (T, G, 3, 4, 2)
    tot = L.sum((1, 2))                                        # (T, 4, 2)
    n, k = tot[..., 0], tot[..., 1]
    out = {}
    pt, lo, hi = ratio_stat(k, n, idx)
    for c in range(4):
        out[CATS[c]] = dict(n=int(n[:, c].sum()), disagree=int(k[:, c].sum()), rate=float(pt[c]),
                            ci=[float(lo[c]), float(hi[c])])
    per_pair = {}
    for p in range(3):
        pp = L[:, :, p].sum(1)
        ptp, lop, hip = ratio_stat(pp[..., 1], pp[..., 0], idx)
        per_pair[PAIRS[p]] = {CATS[c]: dict(n=int(pp[:, c, 0].sum()), disagree=int(pp[:, c, 1].sum()),
                                            rate=float(ptp[c]), ci=[float(lop[c]), float(hip[c])]) for c in range(4)}
    out["per_pair"] = per_pair
    # ratios vs elsewhere; a zero 'elsewhere' count -> its Wilson upper bound (ratio then a lower bound)
    ke, ne = int(k[:, 3].sum()), int(n[:, 3].sum())
    den_pt = ke / ne if ke > 0 else wilson_upper(0, ne)
    rat = {}
    for c, nm in ((0, "edge"), (1, "close"), (2, "near_max")):
        r_pt = (k[:, c].sum() / n[:, c].sum()) / den_pt if n[:, c].sum() else float("nan")
        bs = []
        for i in idx:
            kb, nb = k[i].sum(0), n[i].sum(0)
            d = kb[3] / nb[3] if kb[3] > 0 else wilson_upper(0, int(nb[3]))
            bs.append((kb[c] / nb[c]) / d if nb[c] else np.nan)
        rat[nm] = dict(ratio=float(r_pt), ci=ci(bs), elsewhere_zero=ke == 0)
    out["ratio_vs_elsewhere"] = rat
    return out


def correlation(D, name, idx, groups=None):
    E = D[name]["a"]["err_centred"]                           # (T, G, 11): n, zones, S (9)
    if groups is not None:
        E = E[:, groups]
    E = E.sum(1)

    def corr(e):
        S = e[2:].reshape(3, 3) / max(e[0] - e[1], 1)
        d = np.sqrt(np.diag(S))
        return S / np.outer(d, d), d

    C, sd = corr(E.sum(0))
    bs = np.stack([corr(E[i].sum(0))[0] for i in idx])
    out = {}
    for i, j in ((0, 1), (0, 2), (1, 2)):
        out[CAMS[i] + CAMS[j]] = dict(r=float(C[i, j]), ci=ci(bs[:, i, j]))
    out["sd_m"] = [float(x) for x in sd]
    return out


def errors(D, name):
    R = D[name]["a"]["err_raw"].sum((0, 1))                    # n, S_i, S_ij
    n = R[0]
    mean = R[1:4] / n
    ms = np.diag(R[4:].reshape(3, 3)) / n
    own = D[name]["a"]["own_err"].sum((0, 1))                  # (3, 3): n, sum, sumsq
    return dict(a_grid=dict(n=int(n), bias_mm=[float(1000 * x) for x in mean], rms_mm=[float(1000 * math.sqrt(x)) for x in ms]),
                own_grid=dict(n=[int(x) for x in own[:, 0]], bias_mm=[float(1000 * s / m) for m, s in own[:, :2]],
                              rms_mm=[float(1000 * math.sqrt(q / m)) for m, _, q in own]))


def grid(D, name, group=None):
    """-> dict per (mode, size, window): agreement rate, met; TC per form and truth: within, neg, median rel, met."""
    a = D[name]["a"]
    GA, GT = a["grid_agree"], a["grid_tc"]                     # (T,G,M,S,W,2), (T,G,F,M,S,W,3,2truths,nb)
    if group is not None:
        GA, GT = GA[:, [group]], GT[:, [group]]
    GA, GT = GA.sum((0, 1)), GT.sum((0, 1))
    out = {}
    for mi, m in enumerate(RN.MODES):
        for si, sz in enumerate(PL.SIZES):
            for wi, w in enumerate(PL.WINDOWS):
                n, k = GA[mi, si, wi]
                d = dict(agree_rate=float(k / n) if n else float("nan"), n_units=int(n))
                d["agree_met"] = bool(n and k / n >= PL.AGREE_RATE)
                for fi, f in enumerate(RN.FORMS):
                    for ti, tr in enumerate(("full", "own")):
                        h = GT[fi, mi, si, wi, :, ti]
                        wv, ng, nn = tc_stats(h)
                        d[f"tc_{f}_{tr}"] = dict(within=[float(x) for x in wv], neg=[float(x) for x in ng],
                                                 median_rel=[hist_median(x) for x in h], n=[int(x) for x in nn],
                                                 met=tc_met(h) if nn.sum() else None)
                d["tc_met"] = d["tc_difference_full"]["met"]
                d["both_met"] = bool(d["agree_met"] and d["tc_met"])
                out[f"{m}|{sz}|{w}"] = d
    return out


def operating_point(g):
    """Least information (size x window; ties: shorter window, then first before all) meeting each rule."""
    pts = []
    for key, d in g.items():
        m, sz, w = key.split("|")
        pts.append((int(sz) * int(w), int(w), RN.MODES.index(m), key, d))
    pts.sort(key=lambda x: x[:3])
    res = {}
    for rule in ("agree_met", "tc_met", "both_met"):
        hit = [p for p in pts if p[4][rule]]
        res[rule] = hit[0][3] if hit else None
    return res


def main():
    D = load()
    rng = np.random.default_rng(BOOT_SEED)
    S = {"cells": {}, "missing": [n for n, _ in RN.cells() if n not in D]}
    for name, v in D.items():
        T = v["a"]["agree3"].shape[0]
        idx = boot_idx(T, rng)
        scenes = v["meta"]["scenes"]
        flat = np.array([RN.scene_group(s) == "flat" for s in scenes])
        c = dict(meta={k: v["meta"][k] for k in ("trials", "spacing", "rho", "light", "n_max", "role", "code_commit",
                                                 "criteria_commit", "code_dirty", "seconds") if k in v["meta"]})
        c["merge"] = v["cell"]["merge"]
        c["agreement"] = agreement(D, name, idx)
        c["agreement_flat"] = agreement(D, name, idx, flat)
        c["agreement_per_scene"] = {s: agreement(D, name, idx[:200], np.arange(len(scenes)) == k)["pooled"]
                                    for k, s in enumerate(scenes)}
        c["location"] = location(D, name, idx)
        c["correlation"] = correlation(D, name, idx)
        c["correlation_per_group"] = {g: correlation(D, name, idx[:500], [gi]) for gi, g in enumerate(RN.GROUPS)}
        c["errors"] = errors(D, name)
        ov = v["a"]["overlap"].sum((0, 1))
        c["valid_overlap"] = float(ov[0] / ov[1])
        c["valid_overlap_per_scene"] = {s: float(v["a"]["overlap"][:, k, 0].sum() / v["a"]["overlap"][:, k, 1].sum())
                                        for k, s in enumerate(scenes)}
        c["invalid_zone_frames"] = int(v["a"]["invalid"].sum())
        mis = v["a"]["mis_est"] - v["a"]["mis_true"]
        c["calibration"] = dict(kind_radial=float(v["a"]["kind_radial"].mean()),
                                mis_err_rms_deg=float(np.sqrt((mis ** 2).mean())), mis_err_max_deg=float(np.abs(mis).max()))
        c["grid"] = grid(D, name)
        c["grid_per_group"] = {g: grid(D, name, gi) for gi, g in enumerate(RN.GROUPS)}
        c["operating_point"] = operating_point(c["grid"])
        c["operating_point_per_group"] = {g: operating_point(c["grid_per_group"][g]) for g in RN.GROUPS}
        S["cells"][name] = c
    # criteria and predictions on the primary cells
    P = {r: f"s25_rho{int(r * 10)}_dark_n2" for r in RN.RHOS}
    if all(n in S["cells"] for n in P.values()):
        c0, c9 = S["cells"][P[0.0]], S["cells"][P[0.9]]
        S["A1"] = dict(pass_=all(c0["agreement"][p]["rate"] >= PL.AGREE_RATE for p in PAIRS),
                       rates={p: c0["agreement"][p] for p in PAIRS})
        r = c0["location"]["ratio_vs_elsewhere"]
        S["A2"] = dict(pass_=all(r[k]["ratio"] >= 2 and r[k]["ci"][0] > 1 for k in ("edge", "close")), ratios=r)
        S["P1"] = dict(holds=all(c0["agreement_flat"][p]["rate"] >= PL.AGREE_RATE for p in PAIRS))
        g0, g9 = c0["grid"], c9["grid"]
        S["P2"] = dict(holds=not g0["first|1|1"]["tc_met"])
        S["P3"] = dict(holds=any(g0[f"first|1|{w}"]["tc_met"] for w in PL.WINDOWS),
                       windows_met=[w for w in PL.WINDOWS if g0[f"first|1|{w}"]["tc_met"]])
        m0 = g0["first|1|30"]["tc_difference_full"]["median_rel"]
        m9 = g9["first|1|30"]["tc_difference_full"]["median_rel"]
        S["P4"] = dict(holds=all(b < a for a, b in zip(m0, m9)) and c9["agreement"]["pooled"]["rate"] >= c0["agreement"]["pooled"]["rate"],
                       median_rel_rho0=m0, median_rel_rho9=m9,
                       agree_rho0=c0["agreement"]["pooled"]["rate"], agree_rho9=c9["agreement"]["pooled"]["rate"])
    json.dump(S, open(os.path.join(RN.OUT_DIR, "summary.json"), "w"), indent=1, default=float)
    print("wrote", os.path.join(RN.OUT_DIR, "summary.json"), "missing:", S["missing"])


if __name__ == "__main__":
    main()
