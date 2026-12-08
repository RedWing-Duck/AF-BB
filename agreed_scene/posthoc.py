"""Study A post-hoc, exploratory analyses requested after the results (no new experiment, no change to criteria or
verdicts). The run stored counts only, so the per-unit differences are regenerated: the primary rho = 0 cell's trials are
re-simulated from the pre-registered seeds with the committed code, and each trial is checked against the stored run
(agree3 per scene and grid_agree per scene group must be identical), so the samples analysed are the run's own.

  1. Consistency of the TC medians: the stored histograms of v / full and v / own (own = (1 - rho) x full) are the same
     per-unit ratios on different bins; both are merged into one set of CDF knots before the median is read, so the
     median no longer depends on one coarse bin.
  2. Effect size at 64 zones x 30 frames: |mean pairwise difference| per unit (mm and % of the unit's mean reading), per
     pair and scene group; with the unit's agreement threshold 3 sqrt(mean(s1^2 + s2^2) / n).
  3. Mechanism for negative TC estimates on A: pooled mean squared differences d_AB, d_AC, d_BC (first targets, triples),
     per scene group, with and without edge-flagged zones; and per depth-varied scene (angled boards, step targets).

  python3 -m agreed_scene.posthoc [--trials N] [--jobs 4]
"""

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

CELL = "s25_rho0_dark_n2"
PAIRS = ["AB", "AC", "BC"]


# --- 1. TC medians from both histograms -----------------------------------------------------------------------------------

def merged_median(h_full, h_own, scale):
    """Per-unit ratio q = v / full. Full-histogram knots: q = 1 + edge; own-histogram knots: q = scale (1 + edge). Both
    give the CDF of the same q at their knots; merge the knots (finite ones) and interpolate the CDF linearly."""
    e = PL.REL_EDGES
    h_full, h_own = np.asarray(h_full, float), np.asarray(h_own, float)
    n = h_full.sum()
    if n == 0:
        return float("nan")
    knots = {}
    for h, s in ((h_full, 1.0), (h_own, scale)):
        c = np.concatenate([[0.0], np.cumsum(h)])            # c[k] = count below edge k
        for k, ed in enumerate(e):
            if np.isfinite(ed):
                knots[round(s * (1 + ed), 12)] = c[k] / n
    q = np.array(sorted(knots)); F = np.array([knots[x] for x in q])
    F = np.maximum.accumulate(F)
    if F[0] >= 0.5 or F[-1] < 0.5:
        return float("nan")                                    # median outside the finite knots
    k = int(np.searchsorted(F, 0.5))
    if F[k] == F[k - 1]:
        return float(q[k] - 1)
    return float(q[k - 1] + (q[k] - q[k - 1]) * (0.5 - F[k - 1]) / (F[k] - F[k - 1]) - 1)


def tc_medians():
    out = {}
    for name, cell in RN.cells():
        a = np.load(os.path.join(RN.OUT_DIR, f"{name}.npz"))
        GT = a["grid_tc"].sum((0, 1))                          # (F, M, S, W, 3, 2, nb)
        scale = 1.0 - cell["rho"]
        res = {}
        for grp, gsel in (("all", slice(None)),) + tuple((g, [i]) for i, g in enumerate(RN.GROUPS)):
            G = a["grid_tc"][:, gsel].sum((0, 1)) if grp != "all" else GT
            for sz, w in ((1, 1), (1, 30), (4, 15), (64, 30)):
                si, wi = PL.SIZES.index(sz), PL.WINDOWS.index(w)
                h = G[0, 0, si, wi]                            # difference form, first targets
                mf = [merged_median(h[c, 0], h[c, 1], scale) for c in range(3)]
                res[f"{grp}|{sz}x{w}"] = dict(v_over_full=[1 + x for x in mf],
                                              v_over_own=[(1 + x) / scale for x in mf],
                                              neg_full=[float(h[c, 0, 0] / h[c, 0].sum()) for c in range(3)],
                                              neg_own=[float(h[c, 1, 0] / h[c, 1].sum()) for c in range(3)])
        out[name] = res
    return out


# --- 2 and 3: regenerate the primary rho = 0 trials -----------------------------------------------------------------------

def one_trial(tr):
    cell = dict(RN.cells())[CELL]
    scenes = SC.study_scenes()
    ss = np.random.SeedSequence([RN.SEED_BASE, cell["group"], tr])
    kids = ss.spawn(2 + len(scenes))
    rmis = np.random.default_rng(kids[0])
    mis_true = {c: tuple(rmis.uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, 2)) for c in GM.CAMS}
    rig = GM.Rig(cell["spacing"], mis_true)
    al, _, _ = RN.calibrate(rig, cell, np.random.default_rng(kids[1]))
    eff = {g: {p: [] for p in PAIRS} for g in RN.GROUPS}      # rows: |mean diff| m, mean reading m, threshold m
    dsum = {g: {e: np.zeros(4) for e in ("all", "no_edge", "edge")} for g in RN.GROUPS}   # n, sum dAB, dAC, dBC
    dscene = {n: {e: np.zeros(4) for e in ("all", "no_edge", "edge")} for n in SC.DEPTH_VARIED}
    chk = dict(agree3=[], grid_agree={g: np.zeros((2, 4, 5, 2), np.int64) for g in RN.GROUPS})
    for k, sc in enumerate(scenes):
        g = RN.scene_group(sc.name)
        rig_s = GM.Rig(cell["spacing"], mis_true, base=sc.base)
        rows, truth = SN.simulate(sc, rig_s, RN.FRAMES, rho=cell["rho"], light=cell["light"], n_max=cell["n_max"],
                                  dist_kind="radial", rng=np.random.default_rng(kids[2 + k]), merge=cell["merge"])
        r = RN.analyse(rows, al, truth, varied=g != "flat", light=cell["light"], rho=cell["rho"])
        chk["agree3"].append(r["agree3"]); chk["grid_agree"][g] += r["grid_agree"]
        fr = PL.parse(rows)
        s = PL.pair_samples(fr, al, "first")
        # 2. units of 64 zones x 30 frames: one region, two frame blocks
        blk = s["frame"] // 30
        for p in range(3):
            for b in (0, 1):
                m = (s["pair"] == p) & (blk == b)
                n = m.sum()
                if n:
                    thr = PL.K_AGREE * np.sqrt(np.mean(s["s1"][m] ** 2 + s["s2"][m] ** 2) / n)
                    eff[g][PAIRS[p]].append((abs(s["diff"][m].mean()), 0.5 * (s["v1"][m] + s["v2"][m]).mean(), thr))
        # 3. mean squared differences on triples, with and without edge zones
        t = PL.triples(fr, al, "first")
        edge = PL.edge_mask(al, truth)[t["zone_row"], t["zone_col"]]
        for key, sel in (("all", np.ones_like(edge)), ("no_edge", ~edge), ("edge", edge)):
            x, y, z = t["x"][sel], t["y"][sel], t["z"][sel]
            v = (len(x), ((x - y) ** 2).sum(), ((x - z) ** 2).sum(), ((y - z) ** 2).sum())
            dsum[g][key] += v
            if sc.name in dscene:
                dscene[sc.name][key] += v
    return tr, eff, dsum, chk, dscene


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=1000)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    stored = np.load(os.path.join(RN.OUT_DIR, f"{CELL}.npz"))
    eff = {g: {p: [] for p in PAIRS} for g in RN.GROUPS}
    dsum = {g: {e: np.zeros(4) for e in ("all", "no_edge", "edge")} for g in RN.GROUPS}
    dscene = {n: {e: np.zeros(4) for e in ("all", "no_edge", "edge")} for n in SC.DEPTH_VARIED}
    mismatch = []
    with ProcessPoolExecutor(max(1, min(4, a.jobs))) as ex:
        for tr, e, d, chk, dsc in ex.map(one_trial, range(a.trials)):
            for n in dsc:
                for k in dsc[n]:
                    dscene[n][k] += dsc[n][k]
            ok = np.array_equal(np.stack(chk["agree3"]), stored["agree3"][tr]) and all(
                np.array_equal(chk["grid_agree"][g], stored["grid_agree"][tr, i]) for i, g in enumerate(RN.GROUPS))
            if not ok:
                mismatch.append(tr)
            for g in RN.GROUPS:
                for p in PAIRS:
                    eff[g][p] += e[g][p]
                for k in d[g]:
                    dsum[g][k] += d[g][k]
    out = {"cell": CELL, "trials": a.trials, "trials_not_reproduced": mismatch, "tc_medians": tc_medians()}
    E = {}
    for g in RN.GROUPS:
        E[g] = {}
        for p in PAIRS:
            r = np.array(eff[g][p])
            if not len(r):
                continue
            md, rd, th = r[:, 0], r[:, 1], r[:, 2]
            E[g][p] = dict(units=len(r), agree_share=float((md <= th).mean()),
                           absdiff_mm_median=float(1000 * np.median(md)), absdiff_mm_p95=float(1000 * np.percentile(md, 95)),
                           absdiff_pct_median=float(100 * np.median(md / rd)), absdiff_pct_p95=float(100 * np.percentile(md / rd, 95)),
                           threshold_mm_median=float(1000 * np.median(th)))
    out["effect_size_64x30"] = E
    D = {}
    groups = dict(dsum)
    groups.update({f"scene:{n}": dscene[n] for n in SC.DEPTH_VARIED})
    for kind in ("angled", "step"):
        groups[f"kind:{kind}"] = {k: sum(dscene[n][k] for n in SC.DEPTH_VARIED if n.startswith(kind))
                                  for k in ("all", "no_edge", "edge")}
    for g in groups:
        D[g] = {}
        for k, v in groups[g].items():
            n = v[0]
            if n:
                dab, dac, dbc = (1e6 * v[1:] / n)
                D[g][k] = dict(n=int(n), d_AB_mm2=float(dab), d_AC_mm2=float(dac), d_BC_mm2=float(dbc),
                               v_A_mm2=float((dab + dac - dbc) / 2), v_B_mm2=float((dab + dbc - dac) / 2),
                               v_C_mm2=float((dac + dbc - dab) / 2))
    out["pairwise_msd"] = D
    p = os.path.join(RN.OUT_DIR, "posthoc.json")
    json.dump(out, open(p, "w"), indent=1)
    print("wrote", p, "not reproduced:", len(mismatch))


if __name__ == "__main__":
    main()
