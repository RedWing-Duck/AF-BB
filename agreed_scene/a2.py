"""Study A2: sloped-surface reprojection and a triangle layout (drafts/agreed_scene_a2.yaml). Built on Study A's code,
which is used unchanged: the reproj_perp arm is Study A's pipeline.Alignment, and run.analyse computes every Study A
measure for each arm.

Arms (all on the same recordings):
  perp         Study A's reprojection: B's / C's point p lands in A's zone (r, c); value = p_x / d_x(r, c).
  slope_data   value = distance along A's zone-centre ray d(r, c) to the plane through p with normal n(r, c):
               t = (p . n) / (d . n). n(r, c): least-squares plane through A's time-averaged first-target points of the
               3 x 3 neighbourhood of (r, c), skipping invalid zones and zones with the DATA-derived edge flag; fewer than
               4 usable zones -> n = A's axis (= perp). PRIMARY.
  slope_truth  as slope_data, but skipping zones with Study A's truth-based edge flag (pipeline.edge_mask). Sensitivity.
Layouts: line (Study A) and triangle (equilateral, side = spacing, A at the apex, B below-left, C below-right).

Data-derived edge flag (A's own data, time-averaged over the recording): a zone is flagged if its time-mean first-target
point lies more than EDGE_PLANE_M from the least-squares plane through its valid neighbours' time-mean points (>= 3
neighbours), or if it reports a second target in more than half the frames.
"""

import argparse
import json
import math
import os
import resource
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

EDGE_PLANE_M = 0.05          # data edge flag: distance from the neighbours' plane
TWO_TARGET_SHARE = 0.5       # data edge flag: second target in more than this share of frames
MIN_USABLE = 4               # slope normal: usable zones of the 3 x 3 neighbourhood
LAYOUTS = ("line", "triangle")
ARMS = ("perp", "slope_data", "slope_truth")
RHOS = (0.0, 0.9)
GROUPS2 = ("flat", "angled_v", "angled_h", "step", "desk")
ANGLED = ("angled_50", "angled_100", "angledh_50", "angledh_100")
SEED_BASE = 20264300
PILOT_SEED_BASE = 99980000
TRIALS = 300
OUT_DIR = os.path.join(ROOT, "results", "agreed_scene_a2")
AXIS = np.array([1.0, 0.0, 0.0])


def scenes():
    """Study A's 15 scenes plus the boards tilted about the horizontal axis at 50 and 100 cm."""
    return SC.study_scenes() + [SC.angled_board_h(0.5), SC.angled_board_h(1.0)]


def scene_group(name):
    if name.startswith("angledh"):
        return "angled_h"
    if name.startswith("angled"):
        return "angled_v"
    if name.startswith("step"):
        return "step"
    return "desk" if name == "desk" else "flat"


def layout_offsets(layout, spacing):
    if layout == "line":
        return {"A": np.zeros(3), "B": np.array([0.0, spacing, 0.0]), "C": np.array([0.0, -spacing, 0.0])}
    h = spacing * math.sqrt(3) / 2
    return {"A": np.zeros(3), "B": np.array([0.0, spacing / 2, -h]), "C": np.array([0.0, -spacing / 2, -h])}


def make_rig(layout, spacing, misalign, base=(np.zeros(3), np.eye(3))):
    rg = GM.Rig(spacing, misalign, base)
    rg.off = layout_offsets(layout, spacing)
    return rg


class LayoutAlignment(PL.Alignment):
    """Study A's alignment (perpendicular reprojection) with the layout's offsets."""

    def __init__(self, kind, mis, spacing, layout):
        super().__init__(kind, mis, spacing)
        self.off = layout_offsets(layout, spacing)


class SlopeAlignment(LayoutAlignment):
    """Reprojection along A's zone-centre ray to the plane through the point with normal normals[row, col]."""

    def __init__(self, kind, mis, spacing, layout, normals):
        super().__init__(kind, mis, spacing, layout)
        self.normals = np.asarray(normals, float)

    def value(self, pA, row, col):
        d, n = GM.DIRS_ZONE[row, col], self.normals[row, col]
        t = (pA[..., 0] * n[..., 0] + pA[..., 1] * n[..., 1] + pA[..., 2] * n[..., 2]) / \
            (d[..., 0] * n[..., 0] + d[..., 1] * n[..., 1] + d[..., 2] * n[..., 2])
        return t if self.kind == "radial" else t * d[..., 0]


def _mean_points(fr, kind):
    return PL.points(PL._time_mean(fr.dist[0, ..., 0][None])[0], kind)          # (8, 8, 3), nan where never valid


def _fit(pts):
    c = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    n = vt[-1]
    return (n if n[0] > 0 else -n), c


def data_edge_flag(fr, kind="radial"):
    """(8, 8) bool from A's own data (see the module docstring)."""
    P = _mean_points(fr, kind)
    ok = np.isfinite(P).all(-1)
    flag = np.zeros((GM.ZN, GM.ZN), bool)
    for r in range(GM.ZN):
        for c in range(GM.ZN):
            if not ok[r, c]:
                continue
            nb = [P[i, j] for i in range(r - 1, r + 2) for j in range(c - 1, c + 2)
                  if (i, j) != (r, c) and 0 <= i < GM.ZN and 0 <= j < GM.ZN and ok[i, j]]
            if len(nb) >= 3:
                n, c0 = _fit(np.array(nb))
                flag[r, c] |= abs((P[r, c] - c0) @ n) > EDGE_PLANE_M
    two = np.isfinite(fr.dist[0, ..., 1]).mean(0) > TWO_TARGET_SHARE
    return flag | two


def slope_normals(fr, kind, flag):
    """-> normals (8, 8, 3) and whether a fitted plane was used (8, 8)."""
    P = _mean_points(fr, kind)
    usable = np.isfinite(P).all(-1) & ~flag
    N = np.broadcast_to(AXIS, (GM.ZN, GM.ZN, 3)).copy()
    used = np.zeros((GM.ZN, GM.ZN), bool)
    for r in range(GM.ZN):
        for c in range(GM.ZN):
            pts = [P[i, j] for i in range(r - 1, r + 2) for j in range(c - 1, c + 2)
                   if 0 <= i < GM.ZN and 0 <= j < GM.ZN and usable[i, j]]
            if len(pts) >= MIN_USABLE:
                N[r, c], _ = _fit(np.array(pts))
                used[r, c] = True
    return N, used


def msd_sums(x, y, z):
    return len(x), float(((x - y) ** 2).sum()), float(((x - z) ** 2).sum()), float(((y - z) ** 2).sum())


# --- per trial ------------------------------------------------------------------------------------------------------------

def per_unit_1x30(trip, edge_t, edge_d, frames):
    """Difference-form TC per unit of 1 zone x 30 frames (first targets): rows (zone, block, vA, vB, vC, tA, tB, tC, n,
    edge_truth, edge_data)."""
    keep = trip["frame"] < (frames // 30) * 30
    zr, zc = trip["zone_row"][keep], trip["zone_col"][keep]
    key = (zr * GM.ZN + zc) * 10 + trip["frame"][keep] // 30
    uk, inv = np.unique(key, return_inverse=True)
    if not len(uk):
        return np.zeros((0, 11))
    cnt = np.bincount(inv).astype(float)
    mean = lambda v: np.bincount(inv, v, minlength=len(uk)) / cnt
    x, y, z = (trip[k][keep] for k in ("x", "y", "z"))
    dxy, dxz, dyz = mean((x - y) ** 2), mean((x - z) ** 2), mean((y - z) ** 2)
    v = ((dxy + dxz - dyz) / 2, (dxy + dyz - dxz) / 2, (dxz + dyz - dxy) / 2)
    t = tuple(mean(trip[k][keep] ** 2) for k in ("sx", "sy", "sz"))
    zone = uk // 10
    r, c = zone // GM.ZN, zone % GM.ZN
    return np.column_stack([zone, uk % 10, *v, *t, cnt, edge_t[r, c], edge_d[r, c]])


def run_trial(layout, rho, trial, seed_base, scene_list, arms=ARMS, group=0, spacing=0.025):
    """One trial: calibration, then every scene recorded once and analysed with every arm. -> dict."""
    cell = dict(spacing=spacing, rho=rho, light="dark", n_max=2, merge=RN.PR.MERGE_M, group=group)
    ss = np.random.SeedSequence([seed_base, group, trial])
    kids = ss.spawn(2 + len(scene_list))
    rmis = np.random.default_rng(kids[0])
    mis_true = {c: tuple(rmis.uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, 2)) for c in GM.CAMS}
    rig = make_rig(layout, spacing, mis_true)
    _, kind, mis_est = RN.calibrate(rig, cell, np.random.default_rng(kids[1]))
    al_perp = LayoutAlignment(kind, mis_est, spacing, layout)
    out = dict(kind=kind, mis_true=mis_true, mis_est=mis_est, scenes=[])
    for k, sc in enumerate(scene_list):
        rig_s = make_rig(layout, spacing, mis_true, base=sc.base)
        rows, truth = SN.simulate(sc, rig_s, RN.FRAMES, rho=rho, light="dark", n_max=2, dist_kind="radial",
                                  rng=np.random.default_rng(kids[2 + k]), merge=cell["merge"])
        fr = PL.parse(rows)
        edge_t = PL.edge_mask(al_perp, truth)
        edge_d = data_edge_flag(fr, kind)
        validA = np.isfinite(_mean_points(fr, kind)).all(-1)
        rec = dict(name=sc.name, flags=np.array([(validA & edge_d & edge_t).sum(), (validA & edge_d & ~edge_t).sum(),
                                                 (validA & ~edge_d & edge_t).sum(), (validA & ~edge_d & ~edge_t).sum()]),
                   arms={})
        varied = scene_group(sc.name) != "flat"
        for arm in arms:
            if arm == "perp":
                al, used = al_perp, np.zeros((GM.ZN, GM.ZN), bool)
            else:
                N, used = slope_normals(fr, kind, edge_d if arm == "slope_data" else edge_t)
                al = SlopeAlignment(kind, mis_est, spacing, layout, N)
            r = RN.analyse(rows, al, truth, varied=varied, light="dark", rho=rho)
            t = PL.triples(fr, al, "first")
            et, ed = edge_t[t["zone_row"], t["zone_col"]], edge_d[t["zone_row"], t["zone_col"]]
            r["msd"] = np.array([msd_sums(t["x"][m], t["y"][m], t["z"][m])
                                 for m in (np.ones_like(et), ~et, ~ed, et)], float)   # all, no truth edge, no data edge, truth edge only
            r["sig2"] = np.array([[float((t[s][m] ** 2).sum()) for s in ("sx", "sy", "sz")]
                                  for m in (np.ones_like(et), ~et, ~ed, et)])
            r["normals_used"] = int(used.sum())
            if sc.name in ANGLED:
                r["units"] = per_unit_1x30(t, edge_t, edge_d, RN.FRAMES)
            rec["arms"][arm] = r
        out["scenes"].append(rec)
    return out


# --- cells ----------------------------------------------------------------------------------------------------------------

GROUPED = ("loc", "err_raw", "err_centred", "own_err", "grid_agree", "grid_tc")
PER_SCENE = ("invalid", "overlap", "agree3", "msd", "sig2")


def run_cell(layout, rho, trials, seed_base, out_dir, check=False):
    sl = scenes()
    names = [s.name for s in sl]
    gidx = [GROUPS2.index(scene_group(n)) for n in names]
    T, S, G, K = trials, len(sl), len(GROUPS2), len(ARMS)
    A, units = None, []
    t0 = time.time()
    for tr in range(T):
        res = run_trial(layout, rho, tr, seed_base, sl)
        if A is None:
            ex = res["scenes"][0]["arms"]["perp"]
            A = {key: np.zeros((T, K, G) + np.shape(ex[key]), np.int64 if key in ("loc", "grid_agree", "grid_tc") else float)
                 for key in GROUPED}
            A.update({key: np.zeros((T, K, S) + np.shape(ex[key])) for key in PER_SCENE})
            A.update(flags=np.zeros((T, S, 4), np.int64), normals_used=np.zeros((T, K, S), np.int64),
                     mis_true=np.zeros((T, 3, 2)), mis_est=np.zeros((T, 3, 2)), kind_radial=np.zeros(T, bool))
        A["kind_radial"][tr] = res["kind"] == "radial"
        A["mis_true"][tr] = [res["mis_true"][c] for c in GM.CAMS]
        A["mis_est"][tr] = [res["mis_est"][c] for c in GM.CAMS]
        for k, rec in enumerate(res["scenes"]):
            A["flags"][tr, k] = rec["flags"]
            for ai, arm in enumerate(ARMS):
                r = rec["arms"][arm]
                for key in GROUPED:
                    A[key][tr, ai, gidx[k]] += r[key]
                for key in PER_SCENE:
                    A[key][tr, ai, k] = r[key]
                A["normals_used"][tr, ai, k] = r["normals_used"]
                if "units" in r and len(r["units"]):
                    u = r["units"]
                    units.append(np.column_stack([np.full(len(u), tr), np.full(len(u), ai), np.full(len(u), k), u]))
    dt = time.time() - t0
    A["grid_tc"] = A["grid_tc"].astype(np.int32)
    A["units"] = (np.concatenate(units) if units else np.zeros((0, 14))).astype(np.float64)
    name = f"{layout}_rho{int(round(rho * 10))}"
    meta = dict(cell=name, layout=layout, rho=rho, trials=T, seed_base=seed_base, scenes=names, groups=list(GROUPS2),
                arms=list(ARMS), frames=RN.FRAMES, seconds=dt,
                units_columns=["trial", "arm", "scene", "zone", "block", "vA", "vB", "vC", "tA", "tB", "tC", "n",
                               "edge_truth", "edge_data"],
                code_commit=RN._git("rev-parse", "HEAD"), code_dirty=bool(RN._git("status", "--porcelain", "agreed_scene")),
                criteria_commit=RN._git("log", "-1", "--format=%H", "--", "criteria/agreed_scene_a2.yaml"))
    os.makedirs(out_dir, exist_ok=True)
    np.savez_compressed(os.path.join(out_dir, f"{name}.npz"), **A)
    json.dump(meta, open(os.path.join(out_dir, f"{name}.json"), "w"), indent=1)
    checks = {}
    if check:
        checks["agree_le_n"] = bool((A["agree3"][..., 1] <= A["agree3"][..., 0]).all())
        checks["finite"] = bool(all(np.isfinite(A[k]).all() for k in ("err_raw", "err_centred", "msd", "sig2")))
        checks["perp_never_uses_normals"] = bool((A["normals_used"][:, 0] == 0).all())
        r1 = run_trial(layout, rho, 0, seed_base, sl[:3]); r2 = run_trial(layout, rho, 0, seed_base, sl[:3])
        checks["deterministic"] = all(np.array_equal(r1["scenes"][k]["arms"][a][key], r2["scenes"][k]["arms"][a][key])
                                      for k in range(3) for a in ARMS for key in r1["scenes"][k]["arms"][a])
    return dt, checks


# --- regression check against Study A's stored run -----------------------------------------------------------------------

def regression(trials=50):
    """perp arm, line layout, Study A's seeds and scenes: per-trial arrays must equal Study A's stored ones exactly."""
    st = np.load(os.path.join(RN.OUT_DIR, "s25_rho0_dark_n2.npz"))
    sl = SC.study_scenes()
    gidx = [RN.GROUPS.index(RN.scene_group(s.name)) for s in sl]
    bad = []
    for tr in range(trials):
        res = run_trial("line", 0.0, tr, RN.SEED_BASE, sl, arms=("perp",), group=0)
        acc = {key: np.zeros_like(st[key][tr]) for key in ("loc", "err_raw", "err_centred", "own_err", "grid_agree", "grid_tc")}
        ok = res["kind"] == "radial" if st["kind_radial"][tr] else res["kind"] != "radial"
        ok &= np.array_equal(st["mis_true"][tr], [res["mis_true"][c] for c in GM.CAMS])
        ok &= np.array_equal(st["mis_est"][tr], [res["mis_est"][c] for c in GM.CAMS])
        for k, rec in enumerate(res["scenes"]):
            r = rec["arms"]["perp"]
            for key in ("invalid", "overlap", "agree3"):
                ok &= np.array_equal(st[key][tr, k], r[key])
            for key in acc:
                acc[key][gidx[k]] += r[key]
        for key in acc:
            ok &= np.array_equal(st[key][tr], acc[key])
        if not ok:
            bad.append(tr)
    return bad


def _worker(jobs, trials, seed_base, out_dir, check):
    for layout, rho in jobs:
        dt, ch = run_cell(layout, rho, trials, seed_base, out_dir, check)
        print(json.dumps(dict(cell=f"{layout}_rho{int(round(rho * 10))}", seconds=round(dt, 1), checks=ch,
                              peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--regression", type=int, default=0, help="run the regression check on this many Study A trials")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--worker", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.regression:
        bad = regression(a.regression)
        print(json.dumps(dict(regression_trials=a.regression, mismatched=bad)))
        sys.exit(1 if bad else 0)
    base = PILOT_SEED_BASE if a.pilot else SEED_BASE
    out = a.out or (os.path.join(ROOT, "drafts", "agreed_scene_a2_pilot") if a.pilot else OUT_DIR)
    trials = a.trials or (20 if a.pilot else TRIALS)
    if not a.pilot:
        crit = os.path.join(ROOT, "criteria", "agreed_scene_a2.yaml")
        if not os.path.exists(crit) or RN._git("status", "--porcelain", crit) or RN._git("status", "--porcelain", "agreed_scene"):
            sys.exit("refusing a real run: criteria/agreed_scene_a2.yaml missing or uncommitted, or agreed_scene/ modified")
    cells = [(lay, rho) for lay in LAYOUTS for rho in RHOS]
    if a.worker is not None:
        i = int(a.worker)
        _worker([cells[i]], trials, base, out, a.pilot)
        return
    procs = [subprocess.Popen([sys.executable, "-m", "agreed_scene.a2", "--worker", str(i), "--trials", str(trials),
                               "--out", out] + (["--pilot"] if a.pilot else []), cwd=ROOT) for i in range(len(cells))]
    for p in procs:
        p.wait()
    print(f"children's peak resident memory: {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024:.0f} MB")


if __name__ == "__main__":
    main()
