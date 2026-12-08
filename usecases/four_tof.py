"""AF-BB Study F (criteria/four_tof.yaml): four identical ToF sensors instead of the cheap trio.

Sensors A, B, C, D, all with camera A's noise (1x), in a 2 x 2 box (primary) or a 1 x 4 row, centre-to-centre spacing
multisensor.SPACING; A is the reference view in both. Modes legacy and zone8 (usecases/multisensor.py).
Methods (one set of readings per trial):
  arbiter-3  the frozen arbiter on A, B, C only (legacy: gate.arbiter with blackbox.TripleCollocation, unchanged;
             zone8: the rule on decision regions, primary quadrant), k recalibrated for this sensor set
  arbiter-4  the frozen rule generalised: keep A by default; a region switches when A's error variance exceeds k4 times
             each other sensor's (least-squares variances from the six pairwise mean squared differences, the frozen
             estimator per pair); switched cells output the inverse-variance fusion of the valid sensors. k4: the frozen
             healthy per-frame false-alarm rule. No other tuning.
  vote-4     median of the valid sensors, used where at least 3 lie within 100 mm of it
  oracle     per cell, the valid reading closest to the truth
  qc         (exploratory, no output) quadruple collocation with scales fixed at 1 (identical sensors): within-region
             covariances; phi_AB and phi_CD estimated separately; scales checked on healthy data; a free-scale version
             reported for comparison only
Run:  python3 -m usecases.four_tof --calibrate
      python3 -m usecases.four_tof --run --jobs setting:layout:seed:cond,...   (--dry --trials N: smoke test, timing only)
"""

import json
import os
import sys
import time
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import multisensor as M  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import sonar_witness as SW  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402

H, W, NY, NX = M.H, M.W, M.NY, M.NX
CAMS4 = ("A", "B", "C", "D")
CAMS3 = ("A", "B", "C")
BASE4 = {c: 1.0 for c in CAMS4}
LAYOUTS = ("box", "row")
MODES = ("legacy", "zone8")
SETTINGS = ["legacy", "desk-dark", "desk-5klx", "room-zone8"]      # multisensor.SETTINGS
NEED = {"arbiter-4": 2, "arbiter-4-all": None}      # primary: A worse than at least 2 of the 3 others; arm: than all 3
KKEY = {"arbiter-4": "4", "arbiter-4-all": "4-all"}  # calibration keys: k4 / k4-all, k_zone_4 / k_zone_4-all
F_CRIT = os.path.join(ROOT, "criteria", "four_tof.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "four_tof_calibration.json")
VOTE_TOL = 0.1
QC_Q = 0.99
PAIRS4 = M.pairs(list(CAMS4))

CONDS = {
    "healthy": M.NO_FAULT,
    # each existing single-sensor fault, on the primary A
    "noise_A": M.fault_spec({"A": "noise"}), "specular_A": M.fault_spec({"A": "specular"}),
    "scatter_A": M.fault_spec({"A": "scatter"}), "sun_A": M.fault_spec({"A": "sun"}),
    "contam_A": M.fault_spec({"A": "contam"}), "internal_A": M.fault_spec({"A": "internal"}),
    # two simultaneous independent faults on different sensors
    "two_noise_AB": M.fault_spec({"A": "noise", "B": "noise"}),
    "two_mixed_AB": M.fault_spec({"A": "noise", "B": "contam"}),
    # a shared fault on two sensors (correlated pair)
    "pair_wet_AB": M.fault_spec({"A": "wet", "B": "wet"}), "pair_sun_AB": M.fault_spec({"A": "sun_all", "B": "sun_all"}),
    "pair_contam_AB": M.fault_spec({"A": "contam", "B": "contam"}),
    # common-mode on all four
    "cm_wet": M.fault_spec({c: "wet" for c in CAMS4}), "cm_sun_all": M.fault_spec({c: "sun_all" for c in CAMS4}),
    "cm_contam": M.fault_spec({c: "contam" for c in CAMS4}), "cm_glass": M.fault_spec(scene="glass"),
    "cm_absorber": M.fault_spec(scene="absorber"),
}
SINGLE = ["noise_A", "specular_A", "scatter_A", "sun_A", "contam_A", "internal_A"]
TWO = ["two_noise_AB", "two_mixed_AB"]
PAIR = ["pair_wet_AB", "pair_sun_AB", "pair_contam_AB"]
CM4 = ["cm_wet", "cm_sun_all", "cm_contam", "cm_glass", "cm_absorber"]
METHODS = ["arbiter-3", "arbiter-4", "arbiter-4-all", "vote-4", "oracle"]
ARB4 = ["arbiter-4", "arbiter-4-all"]


class LDraws:
    """legacy, four sensors: one frame's draws in a fixed order (pose noise; noise per sensor; interference rows)."""

    def __init__(self, rng, Tc, pos, yaw, pitch):
        self.pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                     pitch + T.POSE_ANG * rng.standard_normal(Tc))
        self.z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS4}
        self.row_u = {c: rng.random((Tc, H)) for c in CAMS4}
        self.row_off = {c: P.INTERF_SIG * rng.standard_normal((Tc, H)) for c in CAMS4}


# --- quadruple collocation (exploratory) -------------------------------------------------------------------------------
# Model per region (scales fixed at 1: the sensors are identical): x_X = theta + b_X + e_X. Within a region, centred
# covariances over the cells where all four sensors are valid: Var(x_X) = s + v_X; Cov(x_X, x_Y) = s + phi_XY, with
# s the region's signal variance, v_X the error variances, phi_XY an error covariance. For a partition (P | P'), e.g.
# (AB | CD), the four cross-pair covariances carry no phi (assumed): s = their mean, phi_P = Cov_P - s and
# phi_P' = Cov_P' - s, separately (unlike pairwise differences, which only identify the partition). Score of pair P:
# phi_P / (mean over the four sensors of Var(x_X)) (scale-free, about 0 with independent errors).

QC_MIN = {"legacy": 16, "zone8": 4}                 # minimum jointly valid cells per region (of 64 px / 16 zones)


def qc_moments(m, valid, mode):
    """-> C (Tc, R, 4, 4): centred covariances within each region (legacy: 8 x 8-px regions; zone8: quadrants) over the
    cells where all four sensors are valid; n (Tc, R): the number of those cells (C is nan below QC_MIN)."""
    allv = np.logical_and.reduce([valid[c] for c in CAMS4])
    if mode == "legacy":
        reg = lambda x: F.tiles(x, NY, NX).reshape(x.shape[0], NY * NX, -1)
    else:
        reg = lambda x: x.reshape(x.shape[0], 2, 4, 2, 4).transpose(0, 1, 3, 2, 4).reshape(x.shape[0], 4, 16)
    w = reg(allv.astype(float))
    n = w.sum(-1)
    xs = []
    for c in CAMS4:
        x = reg(np.where(allv, m[c], 0.0))
        mu = x.sum(-1) / np.maximum(n, 1)
        xs.append((x - mu[..., None]) * w)
    X_ = np.stack(xs, -2)                                                  # (Tc, R, 4, cells)
    C = np.einsum("trik,trjk->trij", X_, X_) / np.maximum(n, 1)[..., None, None]
    C = np.where((n >= QC_MIN[mode])[..., None, None], C, np.nan)
    return C, n


def qc_fixed(C):
    """Scales fixed at 1. -> {pair: phi} and {pair: score} per region (nan where no estimate)."""
    idx = {c: i for i, c in enumerate(CAMS4)}
    tot = np.mean([C[..., i, i] for i in range(4)], 0)
    phi, score = {}, {}
    for (p1, p2) in PARTITIONS:
        cross = [(a, b) for a in p1 for b in p2]
        s_ = np.mean([C[..., idx[a], idx[b]] for a, b in cross], 0)
        for pp in (p1, p2):
            phi[pp] = C[..., idx[pp[0]], idx[pp[1]]] - s_
            score[pp] = phi[pp] / np.where(tot > 0, tot, np.nan)
    return phi, score


def scales(Cp):
    """Scale factors relative to A from pooled covariances (the reference's alpha_12 = s13 / s23, averaged over the two
    possible third sensors): alpha_X = mean_Y Cov(X, Y) / Cov(A, Y), Y not A or X. -> {cam: alpha}."""
    idx = {c: i for i, c in enumerate(CAMS4)}
    out = {"A": np.ones(Cp.shape[:-2])}
    for x in CAMS4[1:]:
        ys = [y for y in CAMS4 if y not in ("A", x)]
        out[x] = np.mean([Cp[..., idx[x], idx[y]] / Cp[..., idx["A"], idx[y]] for y in ys], 0)
    return out


def qc_free(Cp):
    """Comparison only (free scales): rescale the pooled covariances by the estimated scales, then qc_fixed."""
    a = scales(Cp)
    av = np.stack([a[c] for c in CAMS4], -1)
    return qc_fixed(Cp / (av[..., :, None] * av[..., None, :]))


PARTITIONS = [(("A", "B"), ("C", "D")), (("A", "C"), ("B", "D")), (("A", "D"), ("B", "C"))]


def run_condition(setting, layout, cond, trials, seed, th, chunk=50, collect=False, timing=None):
    sset = M.SETTINGS[setting]
    mode, scene, light = sset["mode"], sset["scene"], sset["light"]
    cl = M.CLOCK[mode]
    f0, f1, NF = cl["f0"], cl["f1"], cl["n"]
    offs = M.LAYOUTS[layout]
    fault = CONDS[cond]
    variants = M.scene_variants(scene, seed)
    thl = th[setting][layout]
    z = lambda: np.zeros(trials)
    acc = {m_: dict(n_cell=z(), n_use=z(), n_sil=z(), sse=z(), sse_edge=z(), n_edge=z(), sse_int=z(), n_int=z(),
                    sse_common=z(), n_common=z()) for m_ in METHODS}
    arbs = ["arbiter-3"] + ARB4 + ([f"{a}:{n}" for a in ["arbiter-3"] + ARB4 for n, _, _ in M.ZONE_ARB]
                                   if mode == "zone8" else [])
    iso = {a: dict(aff_rf=0, aff_sw=0, un_rf=0, un_sw=0, un_edge_rf=0, un_edge_sw=0) for a in arbs}
    qc = dict(rf=0, rf_est=0, det={f"{a}{b}": 0 for a, b in PAIRS4})
    qc_trial = dict(Csum=np.zeros((trials, 4, 4)), n=z(), phi_AB=z(), phi_CD=z(), score_AB=z(), score_CD=z(), n_est=z())
    qc_cal = []
    timing = timing if timing is not None else {}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        rng = np.random.default_rng([seed, c0])
        if mode == "legacy":
            cams = M.LegacyCams(fault, BASE4, f0, f1)
            tc3, pe4 = X.TripleCollocation(), M.PairEWMA(CAMS4)
        else:
            cams = M.ZoneCams(fault, CAMS4, f0, f1, light)
            zw3 = {n: M.ZoneWindow(CAMS3, s, w) for n, s, w in M.ZONE_ARB}
            zw4 = {n: M.ZoneWindow(CAMS4, s, w) for n, s, w in M.ZONE_ARB}
        for k in range(NF):
            t = M.frame_time(scene, mode, k)
            pos, yaw, pitch = M.scene_pose(scene, t)
            tr = M.truths(mode, t, variants, row_var, offs, fault, scene=scene)
            dr = LDraws(rng, Tc, pos, yaw, pitch) if mode == "legacy" else SW.ZDraws(rng, Tc, pos, yaw, pitch, CAMS4)
            st = SW.stripes(mode, dr, CAMS4)
            act = f0 <= k < f1
            t0 = time.perf_counter()
            if mode == "legacy":
                m_raw, std, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.legacy_view(m_raw, std, dr.pose, offs)
                truth = tr["A"]["depth"]
            else:
                m_raw, ok_raw, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.zone_view(m_raw, ok_raw, dr.pose, offs)
                truth = tr["A"]["zdepth"]
            timing["sense"] = timing.get("sense", 0.0) + time.perf_counter() - t0
            regsw, outs = {}, {}
            if mode == "legacy":
                t0 = time.perf_counter()
                v3 = tc3.variances(m)
                o3, _, s3 = G.arbiter(m, valid, v3, thl["k3"], 1.0)
                timing["arbiter-3"] = timing.get("arbiter-3", 0.0) + time.perf_counter() - t0
                t0 = time.perf_counter()
                d4 = pe4.step(m)
                v4 = M.ls_variances(d4, list(CAMS4))
                ones = np.ones(truth.shape, bool)
                outs["arbiter-3"], regsw["arbiter-3"] = (o3, ones), (s3, None)
                for a4 in ARB4:
                    o4, s4 = M.arbiter_n(m, valid, v4, thl["k" + KKEY[a4]], list(CAMS4), NEED[a4])
                    outs[a4], regsw[a4] = (o4, ones), (s4, None)
                timing["arbiter-4"] = timing.get("arbiter-4", 0.0) + time.perf_counter() - t0
            else:
                t0 = time.perf_counter()
                for n, s, w in M.ZONE_ARB:
                    d = zw3[n].step(m, valid)
                    o_, k_, s_ = M.zone_arbiter(m, valid, d, thl["k_zone_3"][n], list(CAMS3), s)
                    regsw[f"arbiter-3:{n}"] = (s_, s)
                    if n == M.ZONE_PRIMARY:
                        outs["arbiter-3"], regsw["arbiter-3"] = (o_, k_), (s_, s)
                timing["arbiter-3"] = timing.get("arbiter-3", 0.0) + time.perf_counter() - t0
                t0 = time.perf_counter()
                for n, s, w in M.ZONE_ARB:
                    d = zw4[n].step(m, valid)
                    for a4 in ARB4:
                        o_, k_, s_ = M.zone_arbiter(m, valid, d, thl["k_zone_" + KKEY[a4]][n], list(CAMS4), s, NEED[a4])
                        regsw[f"{a4}:{n}"] = (s_, s)
                        if n == M.ZONE_PRIMARY:
                            outs[a4], regsw[a4] = (o_, k_), (s_, s)
                timing["arbiter-4"] = timing.get("arbiter-4", 0.0) + time.perf_counter() - t0
            t0 = time.perf_counter()
            vv, vu = M.vote_n([m[c] for c in CAMS4], [valid[c] for c in CAMS4], VOTE_TOL, 3)
            outs["vote-4"] = (vv, vu)
            timing["vote-4"] = timing.get("vote-4", 0.0) + time.perf_counter() - t0
            t0 = time.perf_counter()
            Cq, nq = qc_moments(m, valid, mode)
            phi, score = qc_fixed(Cq)
            sc = np.stack([score[p] for p in PAIRS4])                        # (6, Tc, R)
            smax = np.where(np.isfinite(sc), sc, -np.inf).max(0)
            timing["qc"] = timing.get("qc", 0.0) + time.perf_counter() - t0
            if collect:
                if k >= 5:
                    qc_cal.append(smax.max(-1))
                continue
            if not act:
                continue
            err = np.stack([np.where(valid[c], np.abs(m[c] - truth), np.inf) for c in CAMS4])
            best = np.argmin(err, 0)
            outs["oracle"] = (np.take_along_axis(np.stack([m[c] for c in CAMS4]), best[None], 0)[0], np.isfinite(err.min(0)))
            edge = SW.edge_cells(mode, tr)
            common = np.logical_and.reduce([np.broadcast_to(u, truth.shape) for _, u in outs.values()])
            for mth, (val, use) in outs.items():
                a = acc[mth]
                use = np.broadcast_to(use, truth.shape)
                a["sse_common"][ti] += np.where(common, (val - truth) ** 2, 0.0).sum((1, 2))
                a["n_common"][ti] += common.sum((1, 2))
                e = val - truth
                e2 = np.where(use, e ** 2, 0.0)
                a["n_cell"][ti] += truth[0].size
                a["n_use"][ti] += use.sum((1, 2))
                a["n_sil"][ti] += (use & (np.abs(e) > M.SAFE)).sum((1, 2))
                a["sse"][ti] += e2.sum((1, 2))
                a["sse_edge"][ti] += (e2 * edge).sum((1, 2)); a["n_edge"][ti] += (use & edge).sum((1, 2))
                a["sse_int"][ti] += (e2 * ~edge).sum((1, 2)); a["n_int"][ti] += (use & ~edge).sum((1, 2))
            for name, rec in iso.items():
                sw_, size = regsw[name]
                if mode == "legacy":
                    af = F.tiles(aff.astype(float), NY, NX).mean(-1) >= 0.5
                    ed = F.tiles(edge.astype(float), NY, NX).max(-1) > 0
                else:
                    n = M.ZN // size
                    af = aff.reshape(Tc, n, size, n, size).mean((2, 4)) >= 0.5
                    ed = edge.reshape(Tc, n, size, n, size).any((2, 4))
                rec["aff_rf"] += int(af.sum()); rec["aff_sw"] += int((af & sw_).sum())
                rec["un_rf"] += int((~af).sum()); rec["un_sw"] += int((~af & sw_).sum())
                rec["un_edge_rf"] += int((~af & ed).sum()); rec["un_edge_sw"] += int((~af & ed & sw_).sum())
            est = np.isfinite(smax)
            arg = np.argmax(np.where(np.isfinite(sc), sc, -np.inf), 0)
            over = est & (smax > float(thl["tau_qc"]))
            qc["rf"] += int(smax.size); qc["rf_est"] += int(est.sum())
            for i, (a_, b_) in enumerate(PAIRS4):
                qc["det"][f"{a_}{b_}"] += int((over & (arg == i)).sum())
            w = np.where(est, nq, 0.0)
            qc_trial["Csum"][ti] += np.nansum(np.where(est[..., None, None], Cq, 0.0) * w[..., None, None], 1)
            qc_trial["n"][ti] += w.sum(-1)
            qc_trial["n_est"][ti] += est.sum(-1)
            for key, arr in (("phi_AB", phi[("A", "B")]), ("phi_CD", phi[("C", "D")]), ("score_AB", score[("A", "B")]),
                             ("score_CD", score[("C", "D")])):
                qc_trial[key][ti] += np.where(est, arr, 0.0).sum(-1)
    if collect:
        return qc_cal
    rows = {m_: {k_: v_.tolist() for k_, v_ in a.items()} for m_, a in acc.items()}
    qc["trial"] = {k_: v_.tolist() for k_, v_ in qc_trial.items()}
    return dict(rows=rows, isolation=iso, qc=qc, window_frames=f1 - f0)


# --- calibration --------------------------------------------------------------------------------------------------------

def legacy_k(offs, trials=200, seed=31, n_frames=120):
    """The frozen rule (gate.calibrate pass 1 / premium.calibrate) for four identical sensors: healthy static scene, seed
    31, 200 trials, 120 frames at 30 Hz from path time 0, frames k >= 5; k3 from A, B, C (triple collocation), k4 from A-D
    (least-squares variances)."""
    rng = np.random.default_rng(seed)
    cams = M.LegacyCams(M.NO_FAULT, BASE4, 10 ** 9, 10 ** 9)
    tc3, pe4 = X.TripleCollocation(), M.PairEWMA(CAMS4)
    r3, r4, r4a = [], [], []
    rv = np.zeros(trials, int)
    for k in range(n_frames):
        t = k / 3.0
        pos, yaw, pitch = F.path_pose(t)
        tr = M.truths("legacy", t, [None], rv, offs, M.NO_FAULT, static=True)
        dr = LDraws(rng, trials, pos, yaw, pitch)
        m_raw, std, _ = cams.frame(k, tr, dr.z, SW.stripes("legacy", dr, CAMS4))
        m, valid = M.legacy_view(m_raw, std, dr.pose, offs)
        v3 = tc3.variances(m)
        v4 = M.ls_variances(pe4.step(m), list(CAMS4))
        if k >= 5:
            r3.append(M.min_ratio(v3, list(CAMS3)).reshape(trials, -1).max(-1))
            r4.append(M.ratio_stat(v4, list(CAMS4), NEED["arbiter-4"]).reshape(trials, -1).max(-1))
            r4a.append(M.ratio_stat(v4, list(CAMS4), NEED["arbiter-4-all"]).reshape(trials, -1).max(-1))
    return M.k_from_ratios(r3), M.k_from_ratios(r4), M.k_from_ratios(r4a)


def calibrate(trials=200, seed=31):
    """Per setting and layout: k3, k4 (primary rule), k4-all (literal rule) by the frozen rule (legacy: legacy_k; zone8:
    sonar_witness.zone_k on the setting's healthy static scene, per decision size); tau_qc (fixed scales) on the
    setting's healthy scene with its moving obstacle, seed 31, 200 trials."""
    th = {}
    for setting in SETTINGS:
        sset = M.SETTINGS[setting]
        th[setting] = {}
        for layout in LAYOUTS:
            offs = M.LAYOUTS[layout]
            if setting == "legacy":
                k3, k4, k4a = legacy_k(offs, trials, seed)
                th[setting][layout] = dict(k3=k3, k4=k4, **{"k4-all": k4a})
            else:
                kw = dict(scene=sset["scene"], light=sset["light"])
                k3z, f3 = SW.zone_k(trials, seed, CAMS3, {c: offs[c] for c in CAMS3}, **kw)
                k4z, f4 = SW.zone_k(trials, seed, CAMS4, offs, need=NEED["arbiter-4"], **kw)
                k4az, _ = SW.zone_k(trials, seed, CAMS4, offs, need=NEED["arbiter-4-all"], **kw)
                th[setting][layout] = dict(k_zone_3=k3z, k_zone_4=k4z, **{"k_zone_4-all": k4az},
                                           decidable_frames_3=f3, decidable_frames_4=f4)
            th[setting][layout]["tau_qc"] = np.inf
            q = np.concatenate(run_condition(setting, layout, "healthy", trials, seed, th, collect=True))
            th[setting][layout]["tau_qc"] = float(np.quantile(q[np.isfinite(q)], QC_Q)) if np.isfinite(q).any() else np.inf
    return th


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(F_CRIT) if os.path.exists(F_CRIT) else None
    code, dirty = X.code_state()
    if args.dry:
        crit_hash = "dry-run"
        th = M.fix_inf(json.load(open(CAL_FILE))["thresholds"]) if os.path.exists(CAL_FILE) else None
        seeds = [{"trials": 99999101 + i} for i in range(3)]
    else:
        crit_hash = report.criteria_commit(F_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same, "calibration from other criteria/code"
        th, seeds = M.fix_inf(cal["thresholds"]), crit["seeds"]
    trials = args.trials or (crit["trials_per_seed"] if crit else 50)
    for j in args.jobs.split(","):
        setting, layout, si, cond = j.split(":")
        si = int(si)
        mode = M.SETTINGS[setting]["mode"]
        timing = {}
        t0 = time.time()
        res = run_condition(setting, layout, cond, trials, seeds[si]["trials"], th, timing=timing)
        wall = time.time() - t0
        per_frame = {k_: 1000.0 * v_ / (trials * M.CLOCK[mode]["n"]) for k_, v_ in timing.items()}
        print(f"[{setting} {layout} seed {si}] {cond}: {wall:.0f} s; ms per frame per trial: "
              + ", ".join(f"{k_} {v_:.3f}" for k_, v_ in per_frame.items()), flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"four_tof_{setting}_{layout}_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=seeds[si], trials=trials, setting=setting,
                             layout=layout, condition=cond, ms_per_frame=per_frame, wall_s=wall, **res))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--jobs", default="legacy:box:0:healthy")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.calibrate:
        from harness import report
        code, dirty = X.code_state()
        th = calibrate()
        report.save(CAL_FILE, dict(criteria_commit=None if args.dry else report.criteria_commit(F_CRIT), code_commit=code,
                                   dirty=dirty, thresholds=th))
    if args.run:
        run(args)


if __name__ == "__main__":
    main()
