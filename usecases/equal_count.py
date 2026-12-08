"""AF-BB Study E (criteria/equal_count.yaml): three 4-sensor designs on the same scenes, faults and draws.

  4tof          ToF A, B, C, D (2 x 2 box, identical: camera A's noise), arbiter-4 (four_tof: the frozen rule generalised)
  3tof+1sonar   ToF A, B, C (the box's A, B, C) with the frozen arbiter (k recalibrated for them) + one sonar coaxial with
                A (30 deg cone, 15 Hz) as a witness (sonar_witness's rule)
  2tof+2sonar   ToF A, B + two sonars (30 deg cones, axes turned 12 deg left / right of A's axis) that alternate pings
                (each at half rate). The ToF pair's disagreement is detection only (flagged). Inside a sonar cone, a
                disagreement is resolved by the ToF whose nearest reading agrees with the sonar; if neither agrees with it
                the whole cone is flagged with a lean-safe output (min(value, sonar)). Outside both cones, disagreeing cells
                output min(A, B) (lean-safe). CTC (docs/ctc_reference.md) per sonar: the ToF pair as the correlated pair,
                the sonar as the independent third. The two sonars' disagreement is detection only (their overlap flagged).
Every design sees the same readings (one set of draws per trial: common random numbers). Modes legacy and zone8
(usecases/multisensor.py). Metrics per design: silent errors, coverage, flags, phantom stops, RMSE on the intersection
of the three designs' coverage; regions: image, inside the 2-sonar cones (their union), outside.
Run:  python3 -m usecases.equal_count --calibrate
      python3 -m usecases.equal_count --run --jobs setting:seed:cond,...     (--dry --trials N: smoke test, timing only)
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
from usecases import four_tof as FT  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import multisensor as M  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import sonar_witness as SW  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402

H, W, NY, NX = M.H, M.W, M.NY, M.NX
CAMS4 = FT.CAMS4
CAMS3 = FT.CAMS3
OFFS = M.LAYOUTS["box"]
BASE4 = FT.BASE4
E_CRIT = os.path.join(ROOT, "criteria", "equal_count.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "equal_count_calibration.json")
MODES = ("legacy", "zone8")
SETTINGS = ["legacy", "desk-dark", "desk-5klx", "desk-dark-lowsonar", "room-zone8"]      # multisensor.SETTINGS
DESIGNS = ["4tof", "3tof+1sonar", "3tof+1sonar-3d", "2tof+2sonar", "2tof+2sonar-3d"]   # -3d: the witness-3d arm
THETA = 30
SONARS = {"S0": (0.0, THETA), "SL": (12.0, THETA), "SR": (-12.0, THETA)}
CTC_N = 15                                           # readings per sonar in the CTC window
Q_PAIR, Q_SON = 0.999, 0.9975                        # calibration quantiles: per cell (ToF pair), per reading (sonar)
STOP_D = SW.STOP_D
REGIONS = ["image", "inside", "outside"]

CONDS = {
    "healthy": M.NO_FAULT,
    "noise_ind": M.fault_spec({"A": "noise"}), "specular_ind": M.fault_spec({"A": "specular"}),
    "scatter_ind": M.fault_spec({"A": "scatter"}), "sun_ind": M.fault_spec({"A": "sun"}),
    "contamination": M.fault_spec({"A": "contam"}), "internal": M.fault_spec({"A": "internal"}),
    "wet_cm": M.fault_spec({c: "wet" for c in CAMS4}), "glass_cm": M.fault_spec(scene="glass"),
    "sun_all_cm": M.fault_spec({c: "sun_all" for c in CAMS4}), "absorber_cm": M.fault_spec(scene="absorber"),
    "sonar_soft": M.fault_spec(scene="soft"), "sonar_steep": M.fault_spec(scene="steep"),
    "sonar_xtalk": M.fault_spec(scene="xtalk"),
    "overhang": M.fault_spec(scene="overhang"), "overhang_glass_cm": M.fault_spec(scene="overhang_glass"),
}
DESK_ONLY = SW.DESK_ONLY
IND = SW.IND
CM = SW.CM
SONAR_F = SW.SONAR_F
FAULTED_SONAR = {"S0", "SL"}                         # the sonar faults hit sonar 1 of each sonar design


def masks(setting):
    mode, pu = M.SETTINGS[setting]["mode"], M.sonar_geom(setting)[1]
    K = {nm: M.cone_mask_axis(mode, yo, th, pu) for nm, (yo, th) in SONARS.items()}
    inside = K["SL"] | K["SR"]
    return K, {"image": np.ones(inside.shape, bool), "inside": inside, "outside": ~inside}


def lean(val, ok, r, cone):
    """Lean-safe value on the cone cells: min(value, sonar reading); where there is no ToF output, the sonar reading."""
    rr = r[:, None, None]
    return np.where(cone[None], np.where(ok, np.minimum(val, rr), rr), val), ok | cone[None]


def pings(mode, k):
    """Sonar ticks at 15 Hz (legacy: every 2nd frame; zone8: every frame). S0 (3tof+1sonar) pings on every tick; SL and
    SR (2tof+2sonar) alternate: SL on even ticks, SR on odd ticks (each at 7.5 Hz). -> set of sonars that ping at frame k."""
    if mode == "legacy" and k % 2:
        return set()
    tick = k // 2 if mode == "legacy" else k
    return {"S0", "SL" if tick % 2 == 0 else "SR"}


def tie_break(val, dis, Kj, A_, B_, okA, okB):
    """Inside cone Kj, disagreeing cells take the ToF whose nearest reading agrees with the sonar (okA / okB per trial);
    if both or neither agree they keep val (min(A, B), lean-safe). Cells outside the cone are unchanged."""
    inK = Kj[None] & dis
    pickA = (okA & ~okB)[:, None, None]
    pickB = (okB & ~okA)[:, None, None]
    return np.where(inK & pickA, A_, np.where(inK & pickB, B_, val))


def run_condition(setting, cond, trials, seed, th, chunk=50, collect=False, timing=None):
    sset = M.SETTINGS[setting]
    mode, scene, light = sset["mode"], sset["scene"], sset["light"]
    cl = M.CLOCK[mode]
    f0, f1, NF = cl["f0"], cl["f1"], cl["n"]
    fault = CONDS[cond]
    assert cond not in DESK_ONLY or scene == "desk", f"{cond} is a desk-scene condition"
    variants = M.scene_variants(scene, seed)
    K, RG = masks(setting)
    robot_top = M.DK.ROBOT_TOP if scene == "desk" else M.ROBOT_TOP_ROOM
    s_dz, s_pu = M.sonar_geom(setting)
    AX = {nm: M.sonar_axis_camera(yo, s_pu) for nm, (yo, th) in SONARS.items()}
    t_ = th[setting] if th is not None else None
    z = lambda: np.zeros(trials)
    acc = {(d, r): dict(n_cell=z(), n_use=z(), n_sil=z(), n_flag=z(), n_unsafe=z(), sse=z(), sse_common=z(), n_common=z(),
                        frames=z(), flag_frames=z(), phantom=z()) for d in DESIGNS for r in REGIONS}
    cal = dict(w0=[], pair=[], wL=[], wR=[], ctcL=[], ctcR=[], ss=[], w3d0=[], w3dL=[], w3dR=[])
    w3d_status = {nm: [0, 0, 0] for nm in SONARS}
    ctc_unres = {"SL": 0, "SR": 0, "n": 0}
    timing = timing if timing is not None else {}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        rng = np.random.default_rng([seed, c0])
        srng = np.random.default_rng([seed, c0, 41])
        if mode == "legacy":
            cams = M.LegacyCams(fault, BASE4, f0, f1)
            tc3, pe4 = X.TripleCollocation(), M.PairEWMA(CAMS4)
        else:
            cams = M.ZoneCams(fault, CAMS4, f0, f1, light)
            zw3 = M.ZoneWindow(CAMS3, 4, 1)
            zw4 = M.ZoneWindow(CAMS4, 4, 1)
        read = {nm: np.full(Tc, M.SONAR["r_max"]) for nm in SONARS}
        hist = {nm: dict(x1=[], x2=[], x3=[]) for nm in ("SL", "SR")}
        for k in range(NF):
            t = M.frame_time(scene, mode, k)
            pos, yaw, pitch = M.scene_pose(scene, t)
            act = f0 <= k < f1
            tr = M.truths(mode, t, variants, row_var, OFFS, fault, scene=scene, active=act)
            dr = FT.LDraws(rng, Tc, pos, yaw, pitch) if mode == "legacy" else SW.ZDraws(rng, Tc, pos, yaw, pitch, CAMS4)
            sd = {nm: dict(z=srng.standard_normal(Tc), ux=srng.random(Tc), ur=srng.random(Tc)) for nm in SONARS}
            st = SW.stripes(mode, dr, CAMS4)
            pinged = pings(mode, k)
            new_tick = bool(pinged)
            if new_tick:
                strue = M.sonar_truth_axes(t, variants, row_var, fault, {nm: SONARS[nm] for nm in pinged}, scene,
                                             M.sonar_geom(setting), act)
                for nm in pinged:
                    fl = fault if nm in FAULTED_SONAR else M.NO_FAULT
                    read[nm] = M.sonar_read(strue[nm], fl, act, sd[nm]["z"], sd[nm]["ux"], sd[nm]["ur"], True)
            t0 = time.perf_counter()
            if mode == "legacy":
                m_raw, std, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.legacy_view(m_raw, std, dr.pose, OFFS)
                truth = tr["A"]["depth"]
                ok_raw = {c: np.ones(truth.shape, bool) for c in CAMS4}
            else:
                m_raw, ok_raw, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.zone_view(m_raw, ok_raw, dr.pose, OFFS)
                truth = tr["A"]["zdepth"]
            timing["sense"] = timing.get("sense", 0.0) + time.perf_counter() - t0
            ones = np.ones(truth.shape, bool)
            outs = {}
            # --- 4tof: arbiter-4 (switched regions flagged as detections) ---
            t0 = time.perf_counter()
            if mode == "legacy":
                o4, s4 = M.arbiter_n(m, valid, M.ls_variances(pe4.step(m), list(CAMS4)), t_["k4"], list(CAMS4), FT.NEED["arbiter-4"])
                ok4 = ones
                f4 = F.untile(s4.astype(float)) > 0
            else:
                o4, ok4, s4 = M.zone_arbiter(m, valid, zw4.step(m, valid), t_["k4"], list(CAMS4), 4, FT.NEED["arbiter-4"])
                f4 = np.repeat(np.repeat(s4, 4, -2), 4, -1)
            outs["4tof"] = (o4, ok4, f4)
            timing["4tof"] = timing.get("4tof", 0.0) + time.perf_counter() - t0
            # --- 3tof+1sonar: arbiter-3 on A, B, C + coaxial witness ---
            t0 = time.perf_counter()
            if mode == "legacy":
                o3, _, s3 = G.arbiter(m, valid, tc3.variances(m), t_["k3"], 1.0)
                ok3 = ones
                f3 = F.untile(s3.astype(float)) > 0
                creg = F.tiles(K["S0"][None].astype(float), NY, NX)[0].sum(-1) > 0
            else:
                o3, ok3, s3 = M.zone_arbiter(m, valid, zw3.step(m, valid), t_["k3"], list(CAMS3), 4)
                f3 = np.repeat(np.repeat(s3, 4, -2), 4, -1)
                creg = K["S0"].reshape(2, 4, 2, 4).any((1, 3))
            agree = ~(s3 & creg[None]).any((1, 2))
            n0 = M.nearest_in_cone(mode, o3, ok3, K["S0"])
            gap0 = np.abs(read["S0"] - n0) / n0                                  # a fraction of the ToF nearest range
            gap0 = np.where(np.isfinite(gap0), gap0, np.inf)
            wit = agree & (gap0 > t_["tau_w0"])
            cone0 = K["S0"][None] & wit[:, None, None]
            v3, u3 = lean(o3, ok3, np.where(wit, read["S0"], np.inf), K["S0"])
            v3 = np.where(cone0, v3, o3); u3 = np.where(cone0, u3, ok3)
            outs["3tof+1sonar"] = (v3, u3, f3 | cone0)
            tau3 = lambda nm: float(t_.get("tau_3d", {}).get(nm, np.inf))
            w3, st3, b3 = M.witness3d(mode, {c: m_raw[c] for c in CAMS3}, {c: ok_raw[c] for c in CAMS3},
                                      {c: OFFS[c] for c in CAMS3}, dr.pose, read["S0"], s_dz, AX["S0"], THETA, tau3("S0"),
                                      robot_top)
            cone3 = K["S0"][None] & w3[:, None, None]
            lv3, lu3 = lean(o3, ok3, read["S0"], K["S0"])
            outs["3tof+1sonar-3d"] = (np.where(cone3, lv3, o3), np.where(cone3, lu3, ok3), f3 | cone3)
            if act and not collect:
                for q_ in range(3):
                    w3d_status["S0"][q_] += int((st3 == q_).sum())
            if collect and "S0" in pinged:
                cal["w3d0"].append(b3)
            timing["3tof+1sonar"] = timing.get("3tof+1sonar", 0.0) + time.perf_counter() - t0
            # --- 2tof+2sonar (and its witness-3d variant) ---
            t0 = time.perf_counter()
            vA, vB = valid["A"], valid["B"]
            A_, B_ = m["A"], m["B"]
            base = np.where(vA, A_, B_)
            dis = vA & vB & (np.abs(A_ - B_) > t_["tau_pair"])
            st2 = {}
            for var2 in ("2tof+2sonar", "2tof+2sonar-3d"):
                st2[var2] = dict(val=np.where(dis, np.minimum(A_, B_), base), ok=vA | vB, flag=dis.copy())
            for nm in ("SL", "SR"):
                Kj = K[nm]
                nA = M.nearest_in_cone(mode, A_, vA, Kj); nB = M.nearest_in_cone(mode, B_, vB, Kj)
                gA = np.abs(read[nm] - nA) / nA; gB = np.abs(read[nm] - nB) / nB       # fractions of range
                gA = np.where(np.isfinite(gA), gA, np.inf); gB = np.where(np.isfinite(gB), gB, np.inf)
                okA, okB = gA <= t_["tau_w"][nm], gB <= t_["tau_w"][nm]
                if nm in pinged:
                    for key, x in (("x1", nA), ("x2", nB), ("x3", read[nm])):
                        hist[nm][key].append(np.where(np.isfinite(x), x, M.SONAR["r_max"]))
                        if len(hist[nm][key]) > CTC_N:
                            hist[nm][key].pop(0)
                if len(hist[nm]["x1"]) == CTC_N:
                    d1, d2, _, _, okc = M.ctc(*(np.stack(hist[nm][q], -1) for q in ("x1", "x2", "x3")))
                    ctc_fl = okc & (np.maximum(d1, d2) > t_["tau_ctc"][nm])
                    if collect and nm in pinged:
                        cal["ctc" + nm[1]].append(np.where(okc, np.maximum(d1, d2), -np.inf))
                    if act and nm in pinged:
                        ctc_unres[nm] += int((~okc).sum())
                else:
                    ctc_fl = np.zeros(Tc, bool)
                w3j, st3j, b3j = M.witness3d(mode, {c: m_raw[c] for c in ("A", "B")}, {c: ok_raw[c] for c in ("A", "B")},
                                             {c: OFFS[c] for c in ("A", "B")}, dr.pose, read[nm], s_dz, AX[nm], THETA,
                                             tau3(nm), robot_top)
                if act and not collect:
                    for q_ in range(3):
                        w3d_status[nm][q_] += int((st3j == q_).sum())
                if collect and nm in pinged:
                    cal["w" + nm[1]].append(np.minimum(gA, gB))
                    cal["w3d" + nm[1]].append(b3j)
                for var2, cone_fl in (("2tof+2sonar", ~okA & ~okB), ("2tof+2sonar-3d", w3j)):
                    sv = st2[var2]
                    sv["val"] = tie_break(sv["val"], dis, Kj, A_, B_, okA, okB)       # cross-modality tie-break
                    cK = Kj[None] & (cone_fl | ctc_fl)[:, None, None]
                    lv, lu = lean(sv["val"], sv["ok"], read[nm], Kj)
                    sv["val"] = np.where(cK, lv, sv["val"]); sv["ok"] = np.where(cK, lu, sv["ok"])
                    sv["flag"] = sv["flag"] | cK
            ss = np.abs(read["SL"] - read["SR"]) > t_["tau_ss"]
            for var2, sv in st2.items():
                outs[var2] = (sv["val"], sv["ok"], sv["flag"] | ((K["SL"] & K["SR"])[None] & ss[:, None, None]))
            timing["2tof+2sonar"] = timing.get("2tof+2sonar", 0.0) + time.perf_counter() - t0
            if act:
                ctc_unres["n"] += Tc
            if collect:
                cal["w0"].append(np.where(agree, gap0, -np.inf))
                both = vA & vB
                cal["pair"].append(np.abs(A_ - B_)[both][::7])                   # a 1-in-7 subsample of the cells
                if new_tick:
                    cal["ss"].append(np.abs(read["SL"] - read["SR"]))
                continue
            if not act:
                continue
            # --- metrics ---
            for rg, R_ in RG.items():
                common = np.logical_and.reduce([np.broadcast_to(u, truth.shape) for _, u, _ in outs.values()]) & R_[None]
                tnear = np.where(R_[None], truth, np.inf).min((1, 2))
                for d, (val, use, flg) in outs.items():
                    a = acc[(d, rg)]
                    use = np.broadcast_to(use, truth.shape) & R_[None]
                    fl = flg & R_[None]
                    e = val - truth
                    a["n_cell"][ti] += R_.sum()
                    a["n_use"][ti] += use.sum((1, 2))
                    a["n_sil"][ti] += (use & ~fl & (np.abs(e) > M.SAFE)).sum((1, 2))
                    a["n_flag"][ti] += fl.sum((1, 2))
                    a["n_unsafe"][ti] += (fl & use & (e > M.SAFE)).sum((1, 2))
                    a["sse"][ti] += np.where(use, e ** 2, 0.0).sum((1, 2))
                    a["sse_common"][ti] += np.where(common, e ** 2, 0.0).sum((1, 2)); a["n_common"][ti] += common.sum((1, 2))
                    a["frames"][ti] += 1
                    a["flag_frames"][ti] += fl.any((1, 2))
                    nr = M.nearest_in_cone(mode, val, use, R_)
                    a["phantom"][ti] += (nr < STOP_D) & (tnear >= STOP_D)
    if collect:
        return cal
    rows = {f"{d}|{r}": {k_: v_.tolist() for k_, v_ in a.items()} for (d, r), a in acc.items()}
    return dict(rows=rows, ctc_unresolved=ctc_unres, witness3d_status=w3d_status, window_frames=f1 - f0)


# --- calibration (healthy data only) -------------------------------------------------------------------------------------

def calibrate(trials=200, seed=31):
    """Per setting. k3 (A, B, C of the box) and k4 (A-D, the primary rule: A worse than at least 2 of 3): the frozen rule,
    as four_tof.calibrate (legacy: four_tof.legacy_k; zone8: sonar_witness.zone_k, quadrant, the setting's static scene).
    On the setting's healthy scene (moving obstacle), seed 31, 200 trials: tau_w0 = 99.75th percentile of the coaxial
    witness gap as a fraction of the ToF nearest range (frames with no switch in the cone); tau_pair = 99.9th percentile
    over valid cell pairs of |A - B| (a 1-in-7 cell subsample); tau_w (SL, SR) = 99.75th percentile over pings of
    min(|sonar - A nearest| / A nearest, |sonar - B nearest| / B nearest); tau_ctc (SL, SR) = 99.75th percentile of
    max(var_d1, var_d2); tau_ss = 99.75th percentile of |SL - SR| over ticks."""
    th = {}
    for setting in SETTINGS:
        sset = M.SETTINGS[setting]
        if setting == "legacy":
            k3, k4, _ = FT.legacy_k(OFFS, trials, seed)
        else:
            kw = dict(scene=sset["scene"], light=sset["light"])
            kz3, _ = SW.zone_k(trials, seed, CAMS3, {c: OFFS[c] for c in CAMS3}, **kw)
            kz4, _ = SW.zone_k(trials, seed, CAMS4, OFFS, need=FT.NEED["arbiter-4"], **kw)
            k3, k4 = kz3["quadrant"], kz4["quadrant"]
        th[setting] = dict(k3=k3, k4=k4, tau_w0=np.inf, tau_pair=np.inf, tau_w={"SL": np.inf, "SR": np.inf},
                           tau_ctc={"SL": np.inf, "SR": np.inf}, tau_ss=np.inf,
                           tau_3d={"S0": np.inf, "SL": np.inf, "SR": np.inf})
        cal = run_condition(setting, "healthy", trials, seed, th, collect=True)
        q = lambda xs, qq: (lambda v: float(np.quantile(v[np.isfinite(v)], qq)) if np.isfinite(v).any() else float("inf"))(
            np.concatenate([np.ravel(x) for x in xs]) if xs else np.array([np.inf]))
        th[setting].update(tau_w0=q(cal["w0"], Q_SON), tau_pair=q(cal["pair"], Q_PAIR),
                           tau_w={"SL": q(cal["wL"], Q_SON), "SR": q(cal["wR"], Q_SON)},
                           tau_ctc={"SL": q(cal["ctcL"], Q_SON), "SR": q(cal["ctcR"], Q_SON)}, tau_ss=q(cal["ss"], Q_SON),
                           tau_3d={"S0": q(cal["w3d0"], Q_SON), "SL": q(cal["w3dL"], Q_SON), "SR": q(cal["w3dR"], Q_SON)})
    return th


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(E_CRIT) if os.path.exists(E_CRIT) else None
    code, dirty = X.code_state()
    if args.dry:
        crit_hash = "dry-run"
        th = M.fix_inf(json.load(open(CAL_FILE))["thresholds"]) if os.path.exists(CAL_FILE) else None
        seeds = [{"trials": 99999201 + i} for i in range(3)]
    else:
        crit_hash = report.criteria_commit(E_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same, "calibration from other criteria/code"
        th, seeds = M.fix_inf(cal["thresholds"]), crit["seeds"]
    trials = args.trials or (crit["trials_per_seed"] if crit else 50)
    for j in args.jobs.split(","):
        setting, si, cond = j.split(":")
        si = int(si)
        mode = M.SETTINGS[setting]["mode"]
        timing = {}
        t0 = time.time()
        res = run_condition(setting, cond, trials, seeds[si]["trials"], th, timing=timing)
        wall = time.time() - t0
        per_frame = {k_: 1000.0 * v_ / (trials * M.CLOCK[mode]["n"]) for k_, v_ in timing.items()}
        print(f"[{setting} seed {si}] {cond}: {wall:.0f} s; ms per frame per trial: "
              + ", ".join(f"{k_} {v_:.3f}" for k_, v_ in per_frame.items()), flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"equal_count_{setting}_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=seeds[si], trials=trials, setting=setting,
                             condition=cond, ms_per_frame=per_frame, wall_s=wall, **res))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--jobs", default="legacy:0:healthy")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.calibrate:
        from harness import report
        code, dirty = X.code_state()
        th = calibrate()
        report.save(CAL_FILE, dict(criteria_commit=None if args.dry else report.criteria_commit(E_CRIT), code_commit=code,
                                   dirty=dirty, thresholds=th))
    if args.run:
        run(args)


if __name__ == "__main__":
    main()
