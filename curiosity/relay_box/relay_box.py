"""EXPLORATORY, CURIOSITY ONLY. The original precision-gated relay (fixed-gain Eq. 2, usecases/tof_followup.py) as the
fusion rule for a 2 x 2 box of four VL53L5CX; see NOTES.md for the adaptation choices. Everything imported read-only:
Study A / A2 (sensor model, scenes, sloped reprojection), curiosity/box_edges (box layout, faults, added scenes, rule),
usecases/tof_followup (eq2, solve_gain, opt_gain, relay constants).

  python3 curiosity/relay_box/relay_box.py [--trials 100] [--cal-trials 30] [--jobs 4]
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
sys.path.insert(0, os.path.join(ROOT, "curiosity", "box_edges"))

import box_edges as BE  # noqa: E402
from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import params as PR  # noqa: E402
from agreed_scene import run as RN  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from usecases import tof_followup as F  # noqa: E402

SEED, CAL_SEED = 20267000, 20267900       # fresh (not found in this repo)
KIND, S = "box", 0.025
NAMES = ["A", "B", "C", "D"]
DT = 1.0 / PR.FPS                          # NOTES 2.4
A_N = 1 - (1 - F.ALPHA) ** (F.T.TILE * F.T.TILE)    # original: 64 samples per tile-frame whatever the tile size
BOX_W = 5
BOX_K = json.load(open(os.path.join(ROOT, "curiosity", "box_edges", "results", "meta.json")))["k"]["box25"][str(BOX_W)]
METHODS = ("relay", "ablation", "median4", "box_rule", "A_alone")
CASES = [("none", None)] + [(f, nm) for f in BE.FAULTS for nm in NAMES]
GROUPS = BE.GROUPS
ONSET = 30
OUT = os.path.join(HERE, "results")


# --- the relay, original equations, one zone = one tile with one sample -------------------------------------------------

def relay_run(xA, ref, m, vfun):
    """xA, ref (F, 8, 8) -> output (F, 8, 8), weight (F, 8, 8). Original Relay.step logic per zone (n = 1 sample)."""
    ewma = np.full(xA.shape[1:], m["ewma0"])
    out, wts = np.full(xA.shape, np.nan), np.full(xA.shape, np.nan)
    for f in range(xA.shape[0]):
        r2 = (xA[f] - ref[f]) ** 2
        ok = np.isfinite(r2)
        cap = F.CLIP * ewma
        burst = (r2 > cap).astype(int) > F.BURST * 1 / (F.T.TILE * F.T.TILE)     # n = 1 sample per zone
        r2c = np.where(burst, r2, np.minimum(r2, cap))
        ewma = np.where(ok, (1 - A_N) * ewma + A_N * np.where(ok, r2c, 0.0), ewma)
        V = vfun(ewma)
        w = np.minimum(1.0, 2 * m["R2"] / (V + m["R2"]))
        o = w * xA[f] + (1 - w) * ref[f]
        o = np.where(np.isfinite(xA[f]) & ~np.isfinite(ref[f]), xA[f], o)
        o = np.where(~np.isfinite(xA[f]) & np.isfinite(ref[f]), ref[f], o)
        out[f], wts[f] = o, w
    return out, wts


def eq2_vfun(m):
    """Original eq2_vfun with DT = the sensor's frame period (NOTES 2.4)."""
    def f(ewma):
        n = np.maximum(ewma - m["R2"], 0.1 * ewma)
        return F.eq2(m["G"], 1.0 / (n * DT), m["lam"], m["Sigma"])
    return f


def methods(V, m):
    """V (4, F, 8, 8) values in A's grid -> {method: output (F, 8, 8)}, timing per method (s)."""
    out, tm = {}, {}
    xA = V[0]
    with np.errstate(all="ignore"):
        ref = np.nanmedian(V[1:], 0)
    t = time.perf_counter(); out["relay"], _ = relay_run(xA, ref, m, eq2_vfun(m)); tm["relay"] = time.perf_counter() - t
    t = time.perf_counter(); out["ablation"], _ = relay_run(xA, ref, m, F.thresh_vfun(m["R2"], m["tau"]))
    tm["ablation"] = time.perf_counter() - t
    t = time.perf_counter()
    with np.errstate(all="ignore"):
        out["median4"] = np.nanmedian(V, 0)
    tm["median4"] = time.perf_counter() - t
    out["A_alone"] = xA.copy(); tm["A_alone"] = 0.0
    return out, tm, ref


def box_rule(V, Sg, ref):
    """Causal trailing window of BOX_W frames; A flagged -> median(B, C, D), else A."""
    t = time.perf_counter()
    F_ = V.shape[1]
    need = math.ceil(BOX_W / 2)
    pairs = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    Z, E = [], []
    for i, j in pairs:
        both = np.isfinite(V[i]) & np.isfinite(V[j])
        d = np.cumsum(np.where(both, V[i] - V[j], 0.0), 0)
        s = np.cumsum(np.where(both, Sg[i] ** 2 + Sg[j] ** 2, 0.0), 0)
        n = np.cumsum(both, 0).astype(float)
        sh = lambda x: np.concatenate([np.zeros((BOX_W,) + x.shape[1:]), x[:-BOX_W]])
        dw, sw, nw = d - sh(d), s - sh(s), n - sh(n)
        with np.errstate(all="ignore"):
            z = (dw / nw) / np.sqrt(sw / nw / nw)
        Z.append(z); E.append((nw >= need) & np.isfinite(z))
    Z, E = np.stack(Z), np.stack(E)
    ver = BE.classify(Z, E, pairs, BOX_K, "box")
    out = np.where(ver == BE.VERDICTS.index("fault_A"), ref, V[0])
    return out, time.perf_counter() - t


# --- calibration (healthy flat boards) -----------------------------------------------------------------------------------

def cal_trial(trial):
    m = np.random.default_rng([CAL_SEED, trial, 9]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (4, 2))
    mis = {nm: tuple(m[i]) for i, nm in enumerate(NAMES)}
    kd, mis_est = BE.calibrate(KIND, S, mis, (CAL_SEED, trial, 0))
    rec = dict(e=[], sA=[], eA=[], resid=[])
    for k, sc in enumerate(SC.study_scenes()):
        if BE.group(sc.name) != "flat":
            continue
        data = BE.record(sc, KIND, S, mis, (CAL_SEED, trial, k + 1))
        V, Sg, _ = BE.in_A_grid(data, NAMES, kd, mis_est, KIND, S)
        truth = data["A"]["truth"][..., 0][None]
        with np.errstate(all="ignore"):
            ref = np.nanmedian(V[1:], 0)
        rec["e"].append(truth - ref); rec["eA"].append(V[0] - truth); rec["sA"].append(Sg[0]); rec["resid"].append(V[0] - ref)
    return rec


def calibrate_relay(trials, jobs):
    with ProcessPoolExecutor(jobs) as ex:
        recs = list(ex.map(cal_trial, range(trials)))
    e = np.stack([x for r in recs for x in r["e"]])                       # (recordings, F, 8, 8)
    ok = np.isfinite(e)
    R2 = float(np.nanmean(e ** 2))
    pair = ok[:, 1:] & ok[:, :-1]
    rho1 = float((e[:, 1:] * e[:, :-1])[pair].sum() / (e ** 2)[ok].sum())
    lam = -math.log(max(rho1, 1e-3)) / DT
    Sigma = lam * R2
    sA = np.stack([x for r in recs for x in r["sA"]])
    var_h = float(np.nanmean(sA ** 2))
    pi_h = 1.0 / (var_h * DT)
    V_probe = float(np.nanmean(np.stack([x for r in recs for x in r["eA"]]) ** 2))
    G_root = F.solve_gain(V_probe, pi_h, lam, Sigma)
    G = F.opt_gain(pi_h, lam, Sigma) if G_root is None else G_root
    m = dict(R2=R2, rho1=rho1, lam=lam, Sigma=Sigma, var_h=var_h, pi_h=pi_h, V_probe=V_probe, G_root=G_root, G=G,
             V_healthy_eq2=F.eq2(G, pi_h, lam, Sigma), dt=DT, a_n=A_N)
    # healthy EWMA: seed with the first-frame mean, run, keep frames >= 5 (as the original)
    res = np.stack([x for r in recs for x in r["resid"]])
    ewma = np.full(res.shape[2:], float(np.nanmean(res[:, 0] ** 2)))
    ewma = np.broadcast_to(ewma, (res.shape[0],) + res.shape[2:]).copy()
    hist = []
    for f in range(res.shape[1]):
        r2 = res[:, f] ** 2
        okf = np.isfinite(r2)
        cap = F.CLIP * ewma
        burst = (r2 > cap).astype(int) > F.BURST / (F.T.TILE * F.T.TILE)
        r2c = np.where(burst, r2, np.minimum(r2, cap))
        ewma = np.where(okf, (1 - A_N) * ewma + A_N * np.where(okf, r2c, 0.0), ewma)
        if f >= 5:
            hist.append(np.where(okf, ewma, np.nan))
    hist = np.array(hist)
    m.update(ewma0=float(np.nanmean(hist)), tau=float(np.nanquantile(hist, F.TAU_Q)), cal_trials=trials,
             cal_recordings=int(res.shape[0]))
    return m


# --- one trial ------------------------------------------------------------------------------------------------------------

def dyn_scenes():
    w = SC.ALBEDO["white"]
    board = SC.Rect([1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], SC.BOARD_HALF, SC.BOARD_HALF, w, 1)
    box = SC.Rect([0.5, 0.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], 0.1, 0.1, w, 2)      # 20 x 20 cm front face
    return SC.Scene("dyn_before", [board]), SC.Scene("dyn_after", [box, board])


def stats(out, truth, sig3):
    """-> [truth zone-frames, output zone-frames, sse, sum |e|, silent]."""
    tv = np.isfinite(truth)
    e = out - truth
    sig3 = np.broadcast_to(sig3, truth.shape)
    ov = tv & np.isfinite(e)
    return np.array([tv.sum(), ov.sum(), (e[ov] ** 2).sum(), np.abs(e[ov]).sum(), (np.abs(e[ov]) > sig3[ov]).sum()], float)


def run_trial(trial, m):
    mm = np.random.default_rng([SEED, trial, 9]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (4, 2))
    mis = {nm: tuple(mm[i]) for i, nm in enumerate(NAMES)}
    kd, mis_est = BE.calibrate(KIND, S, mis, (SEED, trial, 0))
    R = np.zeros((len(CASES), len(GROUPS), len(METHODS), 5))
    tsum = {mt: 0.0 for mt in METHODS}
    tsum["reprojection"] = 0.0
    nframes = 0
    for k, sc in enumerate(BE.scenes()):
        g = GROUPS.index(BE.group(sc.name))
        data = BE.record(sc, KIND, S, mis, (SEED, trial, k + 1))
        truth = np.broadcast_to(data["A"]["truth"][..., 0], (RN.FRAMES, 8, 8))
        for ci, (fault, who) in enumerate(CASES):
            dd = dict(data)
            if fault != "none":
                dd[who] = BE.apply_fault(data[who], fault, np.random.default_rng([SEED, trial, k + 1, 7, ci]))
            t = time.perf_counter()
            V, Sg, _ = BE.in_A_grid(dd, NAMES, kd, mis_est, KIND, S)
            tsum["reprojection"] += time.perf_counter() - t
            outs, tm, ref = methods(V, m)
            outs["box_rule"], tm["box_rule"] = box_rule(V, Sg, ref)
            for mt in METHODS:
                tsum[mt] += tm[mt]
            nframes += RN.FRAMES
            sig3 = 3 * data["sig_true"]
            for mi, mt in enumerate(METHODS):
                R[ci, g, mi] += stats(outs[mt], truth, sig3)
    return R, tsum, nframes


def run_dyn(trial, m):
    """No fault. Board at 1 m; at frame ONSET a 20 x 20 cm box face appears at 0.5 m. -> frames to reach within 3 sigma of
    the new truth, per method, for zones whose truth changed by more than 3 sigma."""
    mm = np.random.default_rng([SEED, trial, 19]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (4, 2))
    mis = {nm: tuple(mm[i]) for i, nm in enumerate(NAMES)}
    kd, mis_est = BE.calibrate(KIND, S, mis, (SEED, trial, 50))
    before, after = dyn_scenes()
    d0 = BE.record(before, KIND, S, mis, (SEED, trial, 51))
    d1 = BE.record(after, KIND, S, mis, (SEED, trial, 52))
    data = {}
    for nm in NAMES:
        x = dict(d1[nm])
        for key in ("dist", "sigma", "signal"):
            x[key] = np.concatenate([d0[nm][key][:ONSET], d1[nm][key][ONSET:]])
        data[nm] = x
    V, Sg, _ = BE.in_A_grid(data, NAMES, kd, mis_est, KIND, S)
    outs, _, ref = methods(V, m)
    outs["box_rule"], _ = box_rule(V, Sg, ref)
    t0, t1 = d0["A"]["truth"][..., 0], d1["A"]["truth"][..., 0]
    s1 = d1["sig_true"]
    changed = np.isfinite(t0) & np.isfinite(t1) & (np.abs(t1 - t0) > 3 * s1)
    res = {}
    for mt in METHODS:
        ok = np.abs(outs[mt][ONSET:] - t1[None]) <= 3 * s1[None]                 # (F - ONSET, 8, 8)
        first = np.where(ok.any(0), ok.argmax(0), RN.FRAMES - ONSET)            # censored at the end
        res[mt] = first[changed]
    return res, int(changed.sum())


def record_with_sigma(sc, kind, s, mis_true, seed_key):
    """BE.record plus the datasheet sigma of A's true first target (image grid), from the simulator's truth."""
    from agreed_scene import sensor as SN
    from agreed_scene import pipeline as PL
    out = {}
    for ri, (rig, names) in enumerate(BE.rigs(kind, s, mis_true, sc.base)):
        rows, truth = SN.simulate(sc, rig, RN.FRAMES, rho=0.0, light="dark", n_max=2, dist_kind="radial",
                                  rng=np.random.default_rng(list(seed_key) + [ri]))
        fr = PL.parse(rows)
        for ci, cam in enumerate(GM.CAMS):
            if cam in names:
                out[names[cam]] = dict(dist=fr.dist[ci], sigma=fr.sigma[ci], signal=fr.signal[ci],
                                       truth=truth["dist"][cam], rig=rig, cam=cam)
        if ri == 0:
            sig_dev = truth["sigma"]["A"][:, 0]                                   # (64,) device order
            out["sig_true"] = sig_dev[GM.DEV_OF_IMG]
    return out


BE.record = record_with_sigma        # rebinds the name in this process only (same simulation and seeds as box_edges'
#                                      record, plus A's true sigma); box_edges.py on disk is unchanged


def main_job(args):
    lo, hi, m = args
    R, ts, nf = None, None, 0
    for t in range(lo, hi):
        r, tsum, n = run_trial(t, m)
        R = r if R is None else R + r
        ts = tsum if ts is None else {k: ts[k] + tsum[k] for k in ts}
        nf += n
    return lo, hi, R, ts, nf


def per_trial_job(args):
    t, m = args
    r, _, _ = run_trial(t, m)
    return t, r


def dyn_job(args):
    lo, hi, m = args
    out = {mt: [] for mt in METHODS}
    nz = []
    for t in range(lo, hi):
        res, n = run_dyn(t, m)
        for mt in METHODS:
            out[mt].append(res[mt])
        nz.append(n)
    return {mt: np.concatenate(v) for mt, v in out.items()}, nz


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--cal-trials", type=int, default=30)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    m = calibrate_relay(a.cal_trials, a.jobs)
    m["cal_seconds"] = time.time() - t0
    print(json.dumps(m), flush=True)
    t1 = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        per = dict(ex.map(per_trial_job, [(t, m) for t in range(a.trials)]))
    t_main = time.time() - t1
    R = np.stack([per[t] for t in range(a.trials)])                         # (T, cases, groups, methods, 5)
    # timing: re-run 5 trials in one process
    ts, nf = None, 0
    for t in range(5):
        _, tsum, n = run_trial(t, m)
        ts = tsum if ts is None else {k: ts[k] + tsum[k] for k in ts}
        nf += n
    t2 = time.time()
    chunks = [(i * a.trials // a.jobs, (i + 1) * a.trials // a.jobs, m) for i in range(a.jobs)]
    with ProcessPoolExecutor(a.jobs) as ex:
        parts = list(ex.map(dyn_job, chunks))
    dyn = {mt: np.concatenate([p[0][mt] for p in parts]) for mt in METHODS}
    dyn_nz = [n for p in parts for n in p[1]]
    np.save(os.path.join(OUT, "static.npy"), R)
    np.savez_compressed(os.path.join(OUT, "dynamic.npz"), **dyn, zones=np.array(dyn_nz))
    meta = dict(relay_calibration=m, box_k=BOX_K, box_w=BOX_W, trials=a.trials, seed=SEED, cal_seed=CAL_SEED,
                methods=list(METHODS), cases=[f"{f}_{w}" if w else f for f, w in CASES], groups=list(GROUPS),
                stats=["truth_zone_frames", "output_zone_frames", "sse", "sum_abs", "silent"],
                main_wall_seconds=t_main, dyn_wall_seconds=time.time() - t2,
                timing_seconds_5_trials=ts, timing_frames_5_trials=nf, onset=ONSET)
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1, default=float)
    print("done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
