"""EXPLORATORY side curiosity (not part of AF-BB or Focus 1; no criteria, no pass / fail).

Can a 2 x 2 box of four VL53L5CX tell (a) an edge from a faulty sensor and (b) a vertical edge from a horizontal one,
using only which sensor pairs disagree? Compared with Study A's row of three.

Study A / A2 code is imported read-only (sensor model, scenes, calibration, sloped reprojection, data edge flag); nothing
in agreed_scene/ is changed. Sensor model: Study A, dark, rho = 0, N = 2, 60 frames per scene, misalignment U(-1, 1) deg
per sensor, per-sensor flat-wall calibration (healthy; faults arise after calibration).

Layouts (rig frame: x forward, y left, z up):
  box  2 x 2, centre spacing s: A top-left (0, +s/2, +s/2), B top-right (0, -s/2, +s/2), C bottom-left (0, +s/2, -s/2),
       D bottom-right (0, -s/2, -s/2); s = 2.5 cm (also 1.5 cm). Reference grid: A's.
  row  Study A's row of three: A middle, B 2.5 cm left, C 2.5 cm right. Reference grid: A's.
The sensor model simulates three sensors per call; the box's D comes from a second call (its own rig and rng).

Rule (per A-grid zone, non-overlapping windows of W frames, W in {1, 5, 15}; first targets): every sensor's reading is
reprojected into A's grid with Study A2's sloped reprojection (normals from A's data and A2's data-derived edge flag).
Pair (i, j): z = mean(d_i - d_j) / sqrt(mean(sigma_i^2 + sigma_j^2) / n) over the window's frames where both are valid
(evaluable if n >= ceil(W / 2)); exceeds if |z| > k. k: per layout and W, the 99th percentile of the zone-window maximum
|z| over pairs on healthy flat boards (calibration trials with their own seeds), then frozen.
  fault s: every evaluable pair with s exceeds (>= 2 such pairs) and every evaluable pair without s does not (>= 1).
  box: vertical edge = some horizontally-offset pair (AB, CD) exceeds and neither vertically-offset pair (AC, BD) does;
       horizontal edge = the reverse; diagonal pairs (AD, BC) are not used for orientation.
  row: edge = some pair exceeds without the fault pattern.
  clear = no evaluable pair exceeds; ambiguous = anything else; not evaluated = no evaluable pair.

Faults (one sensor, all zones, whole recording; plus no fault): offset +5% of range; noise x3 (extra N(0, 8 sigma^2));
stuck (every zone and frame reports the median of its first frame's readings); dropout (no returns).

  python3 curiosity/box_edges/box_edges.py [--trials 100] [--cal-trials 30] [--jobs 4]
"""

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from agreed_scene import a2 as A2  # noqa: E402
from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

SEED, CAL_SEED = 20266000, 20266900          # fresh (not found in this repo)
LAYOUTS = {"box25": ("box", 0.025), "box15": ("box", 0.015), "row25": ("row", 0.025)}
WINDOWS = (1, 5, 15)
FAULTS = ("offset", "noise", "stuck", "dropout")
GROUPS = ("flat", "step_v", "step_h", "angled", "desk", "table_edge")
VERDICTS = ("clear", "fault_A", "fault_B", "fault_C", "fault_D", "vertical", "horizontal", "edge", "ambiguous", "not_eval")
TRUTH = ("none", "vertical", "horizontal", "both")
JUMP = 0.05                                    # truth edge: neighbouring sub-rays of a footprint differ by more than this
OUT = os.path.join(HERE, "results")


# --- scenes --------------------------------------------------------------------------------------------------------------

def step_h(d):
    """Study A's step target rotated 90 deg: top half at d, bottom half 0.30 m farther (a horizontal edge)."""
    w = SC.ALBEDO["white"]
    return SC.Scene(f"steph_{int(round(d * 100))}",
                    [SC.Rect([d, 0.0, SC.BOARD_HALF / 2], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], SC.BOARD_HALF, SC.BOARD_HALF / 2, w, 1),
                     SC.Rect([d + SC.STEP_DEPTH, 0.0, -SC.BOARD_HALF / 2], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], SC.BOARD_HALF,
                             SC.BOARD_HALF / 2, w, 2)])


def table_edge():
    """The desk's tabletop alone (no box, no mug), edge at 0.5 m; sensors 8 cm above it, pitched 5 deg down."""
    from usecases import desk as DK
    room, boxes, _ = DK.layout(dict(edge=0.5, box=(0.45, -0.1), mug=(0.3, 0.45), wall=1.3), 0.0, static=True)
    pos = np.array([0.0, 0.0, DK.TABLE_Z + DK.H_SENS])
    return SC.Scene("table_edge", desk_layout=(room, boxes[:1], []), base=(pos, GM.ry_up(-math.degrees(DK.PITCH))))


def scenes():
    return SC.study_scenes() + [step_h(0.5), step_h(1.0), table_edge()]


def group(name):
    if name.startswith("steph"):
        return "step_h"
    if name.startswith("step"):
        return "step_v"
    if name.startswith("angled"):
        return "angled"
    return name if name in ("desk", "table_edge") else "flat"


# --- layouts -------------------------------------------------------------------------------------------------------------

def sensor_names(kind):
    return ["A", "B", "C", "D"] if kind == "box" else ["A", "B", "C"]


def offsets(kind, s):
    if kind == "row":
        return {"A": np.zeros(3), "B": np.array([0.0, s, 0.0]), "C": np.array([0.0, -s, 0.0])}
    h = s / 2
    return {"A": np.array([0.0, h, h]), "B": np.array([0.0, -h, h]), "C": np.array([0.0, h, -h]), "D": np.array([0.0, -h, -h])}


def rigs(kind, s, mis, base=(np.zeros(3), np.eye(3))):
    """Sensor-model rigs: [(rig, {cam in rig: sensor name})]. The box needs a second rig for D."""
    off = offsets(kind, s)
    r1 = GM.Rig(s, {c: mis[c] for c in GM.CAMS}, base)
    r1.off = {c: off[c] for c in GM.CAMS}
    out = [(r1, {"A": "A", "B": "B", "C": "C"})]
    if kind == "box":
        r2 = GM.Rig(s, {c: mis["D"] for c in GM.CAMS}, base)
        r2.off = {c: off["D"] for c in GM.CAMS}
        out.append((r2, {"A": "D"}))
    return out


# --- one recording --------------------------------------------------------------------------------------------------------

def record(sc, kind, s, mis_true, seed_key):
    """-> {sensor: dict(dist, sigma, signal (F, 8, 8, 4)), truth dist (8, 8, n), rig, cam}."""
    out = {}
    for ri, (rig, names) in enumerate(rigs(kind, s, mis_true, sc.base)):
        rows, truth = SN.simulate(sc, rig, RN.FRAMES, rho=0.0, light="dark", n_max=2, dist_kind="radial",
                                  rng=np.random.default_rng(list(seed_key) + [ri]))
        fr = PL.parse(rows)
        for ci, cam in enumerate(GM.CAMS):
            if cam in names:
                out[names[cam]] = dict(dist=fr.dist[ci], sigma=fr.sigma[ci], signal=fr.signal[ci],
                                       truth=truth["dist"][cam], rig=rig, cam=cam)
    return out


def calibrate(kind, s, mis_true, seed_key):
    est, kind_d = {}, None
    for ri, (rig0, names) in enumerate(rigs(kind, s, mis_true)):
        cell = dict(rho=0.0, light="dark", n_max=2, merge=RN.PR.MERGE_M)
        _, kd, m = RN.calibrate(rig0, cell, np.random.default_rng(list(seed_key) + [ri]))
        kind_d = kind_d or kd
        for cam, nm in names.items():
            est[nm] = m[cam]
    return kind_d, est


def apply_fault(d, fault, rng):
    d = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in d.items()}
    if fault == "offset":
        d["dist"] = d["dist"] * 1.05
    elif fault == "noise":
        d["dist"] = d["dist"] + d["sigma"] * math.sqrt(8.0) * rng.standard_normal(d["dist"].shape)
    elif fault == "stuck":
        v0, s0 = np.nanmedian(d["dist"][0, ..., 0]), np.nanmedian(d["sigma"][0, ..., 0])
        d["dist"] = np.full_like(d["dist"], np.nan); d["sigma"] = np.full_like(d["sigma"], np.nan)
        d["dist"][..., 0], d["sigma"][..., 0] = v0, s0
    elif fault == "dropout":
        d["dist"] = np.full_like(d["dist"], np.nan); d["sigma"] = np.full_like(d["sigma"], np.nan)
    return d


def _frames_with(slot_index, d):
    shape = (3,) + d["dist"].shape
    dist, sig, sgn = np.full(shape, np.nan), np.full(shape, np.nan), np.full(shape, np.nan)
    dist[slot_index], sig[slot_index], sgn[slot_index] = d["dist"], d["sigma"], d["signal"]
    return PL.Frames(dist, sig, sgn, 0, 0)


def in_A_grid(data, names, kd, mis_est, kind, s):
    """Every sensor's first targets in A's grid with the sloped reprojection. -> values, sigmas (S, F, 8, 8), alignment."""
    frA = _frames_with(0, data["A"])
    N, _ = A2.slope_normals(frA, kd, A2.data_edge_flag(frA, kd))
    off = offsets(kind, s)
    V, Sg, als = [], [], {}
    for nm in names:
        al = A2.SlopeAlignment(kd, {c: mis_est["A"] for c in GM.CAMS}, s, "line", N)
        al.rot = {"A": GM.mis_rot(*mis_est["A"]), "B": GM.mis_rot(*mis_est[nm])}
        al.off = {"A": off["A"], "B": off[nm]}
        als[nm] = al
        if nm == "A":
            V.append(data["A"]["dist"][..., 0]); Sg.append(data["A"]["sigma"][..., 0])
        else:
            v, sg = PL.reproject(_frames_with(1, data[nm]), al, "B", 0)
            V.append(v); Sg.append(sg)
    return np.stack(V), np.stack(Sg), als


def truth_edges(sc, data, names, als):
    """Oriented truth edges in A's grid: (vertical, horizontal) flags, from every sensor's footprint (jumps > JUMP between
    neighbouring sub-rays: along a row -> vertical edge, along a column -> horizontal edge), mapped into A's grid."""
    vert, hor = np.zeros((8, 8), bool), np.zeros((8, 8), bool)
    for nm in names:
        d = data[nm]
        r, _, _, _ = SN.footprint(sc, d["rig"], d["cam"])
        rr = np.where(np.isfinite(r), r, 1e3).reshape(8, 8, 8, 8).transpose(0, 2, 1, 3)
        v = np.abs(np.diff(rr, axis=3)).max((2, 3)) > JUMP
        h = np.abs(np.diff(rr, axis=2)).max((2, 3)) > JUMP
        if nm == "A":
            vert |= v; hor |= h
            continue
        pA = als[nm].to_A("B", PL.points(d["truth"][..., 0], "radial"))
        rw, cl, ok = GM.to_zone_image(pA)
        for flag, tgt in ((v, vert), (h, hor)):
            m = ok & flag & np.isfinite(pA).all(-1)
            tgt[rw[m], cl[m]] = True
    return vert, hor


# --- the rule -------------------------------------------------------------------------------------------------------------

def pair_z(V, Sg, W):
    """-> z (P, B, 8, 8), evaluable (P, B, 8, 8), pairs list. B = number of windows."""
    S_, F_ = V.shape[:2]
    nb = F_ // W
    need = max(1, math.ceil(W / 2))
    pairs = [(i, j) for i in range(S_) for j in range(i + 1, S_)]
    Z, E = [], []
    for i, j in pairs:
        both = np.isfinite(V[i]) & np.isfinite(V[j])
        dd = np.where(both, V[i] - V[j], 0.0)[: nb * W].reshape(nb, W, 8, 8)
        ss = np.where(both, Sg[i] ** 2 + Sg[j] ** 2, 0.0)[: nb * W].reshape(nb, W, 8, 8)
        n = both[: nb * W].reshape(nb, W, 8, 8).sum(1)
        with np.errstate(all="ignore"):
            z = (dd.sum(1) / n) / np.sqrt(ss.sum(1) / n / n)
        Z.append(z); E.append((n >= need) & np.isfinite(z))
    return np.stack(Z), np.stack(E), pairs


def classify(Z, E, pairs, k, kind):
    ex, ok = E & (np.abs(Z) > k), E & (np.abs(Z) <= k)
    S_ = 4 if kind == "box" else 3
    shape = Z.shape[1:]
    verdict = np.full(shape, VERDICTS.index("ambiguous"))
    nev = E.sum(0)
    anyex = ex.any(0)
    fault = np.full(shape, -1)
    for s in range(S_):
        w = [p for p, (i, j) in enumerate(pairs) if s in (i, j)]
        wo = [p for p, (i, j) in enumerate(pairs) if s not in (i, j)]
        cond = (E[w].sum(0) >= 2) & (ex[w].sum(0) == E[w].sum(0)) & (E[wo].sum(0) >= 1) & (ok[wo].sum(0) == E[wo].sum(0))
        fault = np.where(cond & (fault < 0), s, fault)
    if kind == "box":
        hp, vp = [pairs.index((0, 1)), pairs.index((2, 3))], [pairs.index((0, 2)), pairs.index((1, 3))]
        vert = ex[hp].any(0) & ~ex[vp].any(0)
        hor = ex[vp].any(0) & ~ex[hp].any(0)
        verdict = np.where(vert, VERDICTS.index("vertical"), verdict)
        verdict = np.where(hor, VERDICTS.index("horizontal"), verdict)
    else:
        verdict = np.where(anyex, VERDICTS.index("edge"), verdict)
    verdict = np.where(fault >= 0, 1 + np.maximum(fault, 0), verdict)
    verdict = np.where(~anyex & (nev > 0), VERDICTS.index("clear"), verdict)
    verdict = np.where(nev == 0, VERDICTS.index("not_eval"), verdict)
    return verdict


# --- calibration of k -----------------------------------------------------------------------------------------------------

def max_abs_z(layout, trial):
    kind, s = LAYOUTS[layout]
    names = sensor_names(kind)
    m = np.random.default_rng([CAL_SEED, trial, 9]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (4, 2))
    mis = {nm: tuple(m[i]) for i, nm in enumerate(["A", "B", "C", "D"])}
    kd, mis_est = calibrate(kind, s, mis, (CAL_SEED, trial, 0))
    out = {W: [] for W in WINDOWS}
    for k, sc in enumerate(SC.study_scenes()):
        if group(sc.name) != "flat":
            continue
        data = record(sc, kind, s, mis, (CAL_SEED, trial, k + 1))
        V, Sg, _ = in_A_grid(data, names, kd, mis_est, kind, s)
        for W in WINDOWS:
            Z, E, _ = pair_z(V, Sg, W)
            mz = np.where(E, np.abs(Z), -1.0).max(0)
            out[W].append(mz[E.any(0)])
    return {W: np.concatenate(v) for W, v in out.items()}


# --- one trial ------------------------------------------------------------------------------------------------------------

def run_trial(layout, trial, kvals):
    kind, s = LAYOUTS[layout]
    names = sensor_names(kind)
    m = np.random.default_rng([SEED, trial, 9]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (4, 2))
    mis = {nm: tuple(m[i]) for i, nm in enumerate(["A", "B", "C", "D"])}
    kd, mis_est = calibrate(kind, s, mis, (SEED, trial, 0))
    cases = [("none", None)] + [(f, nm) for f in FAULTS for nm in names]
    C = np.zeros((len(WINDOWS), len(cases), len(GROUPS), len(TRUTH), len(VERDICTS)), np.int64)
    for k, sc in enumerate(scenes()):
        g = GROUPS.index(group(sc.name))
        data = record(sc, kind, s, mis, (SEED, trial, k + 1))
        for ci, (fault, who) in enumerate(cases):
            dd = dict(data)
            if fault != "none":
                dd[who] = apply_fault(data[who], fault, np.random.default_rng([SEED, trial, k + 1, 7, ci]))
            V, Sg, als = in_A_grid(dd, names, kd, mis_est, kind, s)
            if ci == 0:
                vert, hor = truth_edges(sc, data, names, als)
                tclass = np.where(vert & hor, 3, np.where(hor, 2, np.where(vert, 1, 0)))
            for wi, W in enumerate(WINDOWS):
                Z, E, pairs = pair_z(V, Sg, W)
                ver = classify(Z, E, pairs, kvals[W], kind)
                tc = np.broadcast_to(tclass, ver.shape)
                np.add.at(C[wi, ci, g], (tc.ravel(), ver.ravel()), 1)
    return C


def cal_job(args):
    layout, trials = args
    res = [max_abs_z(layout, t) for t in range(trials)]
    return layout, {W: float(np.percentile(np.concatenate([r[W] for r in res]), 99)) for W in WINDOWS}, \
        {W: int(sum(len(r[W]) for r in res)) for W in WINDOWS}


def main_job(args):
    layout, trials, kvals, lo, hi = args
    t0 = time.time()
    C = sum(run_trial(layout, t, kvals) for t in range(lo, hi))
    return layout, C, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--cal-trials", type=int, default=30)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    with ProcessPoolExecutor(min(4, a.jobs)) as ex:
        cal = {lay: (k, n) for lay, k, n in ex.map(cal_job, [(lay, a.cal_trials) for lay in LAYOUTS])}
    t_cal = time.time() - t0
    kvals = {lay: cal[lay][0] for lay in LAYOUTS}
    print(json.dumps(dict(k=kvals, cal_seconds=round(t_cal, 1))), flush=True)
    chunks = 4
    jobs = [(lay, a.trials, kvals[lay], i * a.trials // chunks, (i + 1) * a.trials // chunks) for lay in LAYOUTS
            for i in range(chunks)]
    acc, secs = {}, {}
    with ProcessPoolExecutor(min(4, a.jobs)) as ex:
        for lay, C, dt in ex.map(main_job, jobs):
            acc[lay] = acc.get(lay, 0) + C
            secs[lay] = secs.get(lay, 0) + dt
    for lay in LAYOUTS:
        np.save(os.path.join(OUT, f"{lay}_counts.npy"), acc[lay])
    meta = dict(k=kvals, k_cal_units={lay: cal[lay][1] for lay in LAYOUTS}, cal_trials=a.cal_trials, trials=a.trials,
                cal_seconds=t_cal, cpu_seconds=secs, wall_seconds=time.time() - t0, seed=SEED, cal_seed=CAL_SEED,
                windows=list(WINDOWS), groups=list(GROUPS), truth=list(TRUTH), verdicts=list(VERDICTS), faults=list(FAULTS),
                cases={lay: ["none"] + [f"{f}_{nm}" for f in FAULTS for nm in sensor_names(LAYOUTS[lay][0])] for lay in LAYOUTS})
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k in ("k", "cpu_seconds", "wall_seconds")}), flush=True)


if __name__ == "__main__":
    main()
