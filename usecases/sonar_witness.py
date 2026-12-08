"""AF-BB Study S (criteria/sonar_witness.yaml): three ToF cameras plus one ultrasonic sonar as a non-optical witness.

Cameras A, B, C (the cheap triple: A reference 1x, B 5 cm left 2x, C 5 cm right 1.5x) in two resolution modes
(usecases/multisensor.py: legacy, zone8); a sonar coaxial with camera A (cone of total angle 15 or 30 deg, the nearest
surface in the cone, 15 Hz; speed-of-sound error with and without temperature correction).
Methods (one set of sensor readings per trial: common random numbers):
  arbiter-3      the frozen arbiter (legacy: gate.arbiter unchanged; zone8: the rule on decision regions, primary quadrant)
  vote-3         2-of-3 median within 100 mm (validity.vote's rule)
  witness-<th>-<c/u>  arbiter-3; when no arbiter region overlapping the cone switched and |sonar - ToF nearest in cone| > tau_w,
                 the cone cells are flagged and output min(value, sonar)  (lean-safe)
  ctc-<th>-<c/u> arbiter-3; correlated triple collocation (multisensor.ctc) over the last 15 sonar readings of
                 x1 = A's nearest in cone, x2 = B's (reprojected), x3 = sonar; the cone is flagged (lean-safe output) when
                 A's estimated error variance exceeds tau_ctc
  oracle-<th>    per cone cell, the reading closest to the truth among A, B, C (valid) and the corrected sonar
Run:  python3 -m usecases.sonar_witness --calibrate
      python3 -m usecases.sonar_witness --run --jobs mode:seed:cond,...     (--dry --trials N: smoke test, timing only)
"""

import json
import math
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
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import validity as V  # noqa: E402

H, W, NY, NX = M.H, M.W, M.NY, M.NX
CAMS = ("A", "B", "C")
OFFS = M.OFF_TRIO
BASE = X.BASE
S_CRIT = os.path.join(ROOT, "criteria", "sonar_witness.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "sonar_witness_calibration.json")
MODES = ("legacy", "zone8")
SETTINGS = ["legacy", "desk-dark", "desk-5klx", "desk-dark-lowsonar", "room-zone8"]      # multisensor.SETTINGS
VOTE_TOL = 0.1
STOP_D = 1.0                                         # m: phantom stop = the method's nearest in the cone below this, truth not
CTC_N = 15                                           # sonar readings in the CTC window (1 s)
CAL_Q = 0.9975                                       # witness / CTC thresholds: healthy per-frame 99.75th percentile
SONAR_VARIANTS = [(th, cor) for th in M.THETAS for cor in (True, False)]


def svname(th, cor):
    return f"{th}-{'c' if cor else 'u'}"


CONDS = {
    "healthy": M.NO_FAULT,
    # the existing independent single-ToF faults (premium.py's definitions, on camera A)
    "noise_ind": M.fault_spec({"A": "noise"}), "specular_ind": M.fault_spec({"A": "specular"}),
    "scatter_ind": M.fault_spec({"A": "scatter"}), "sun_ind": M.fault_spec({"A": "sun"}),
    "contamination": M.fault_spec({"A": "contam"}), "internal": M.fault_spec({"A": "internal"}),
    # optical common-mode faults (every ToF camera the same way)
    "wet_cm": M.fault_spec({c: "wet" for c in CAMS}), "glass_cm": M.fault_spec(scene="glass"),
    "sun_all_cm": M.fault_spec({c: "sun_all" for c in CAMS}), "absorber_cm": M.fault_spec(scene="absorber"),
    # the sonar's own faults (ToF healthy)
    "sonar_soft": M.fault_spec(scene="soft"), "sonar_steep": M.fault_spec(scene="steep"),
    "sonar_xtalk": M.fault_spec(scene="xtalk"),
    # desk settings only: an overhang (a monitor edge 25 cm above the table; scene content, no fault) and the overhang in
    # front of a glass pane (the pane is the fault: the sonar's first echo is the overhang)
    "overhang": M.fault_spec(scene="overhang"), "overhang_glass_cm": M.fault_spec(scene="overhang_glass"),
}
DESK_ONLY = ["overhang", "overhang_glass_cm"]
IND = ["noise_ind", "specular_ind", "scatter_ind", "sun_ind", "contamination", "internal"]
CM = ["wet_cm", "glass_cm", "sun_all_cm", "absorber_cm"]
SONAR_F = ["sonar_soft", "sonar_steep", "sonar_xtalk"]


def method_names():
    return (["arbiter-3", "vote-3"] + [f"witness-{svname(*s)}" for s in SONAR_VARIANTS]
            + [f"witness3d-{svname(*s)}" for s in SONAR_VARIANTS]
            + [f"ctc-{svname(*s)}" for s in SONAR_VARIANTS] + [f"oracle-{th}" for th in M.THETAS])


REGIONS = [f"cone{th}" for th in M.THETAS] + ["image"]


# --- draws --------------------------------------------------------------------------------------------------------------

class ZDraws:
    """zone8: one frame's draws in a fixed order (pose noise; zone noise per camera; interference rows per camera)."""

    def __init__(self, rng, Tc, pos, yaw, pitch, cams):
        self.pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                     pitch + T.POSE_ANG * rng.standard_normal(Tc))
        self.z = {c: rng.standard_normal((Tc, M.ZN, M.ZN)) for c in cams}
        self.row_u = {c: rng.random((Tc, M.ZN)) for c in cams}
        self.row_off = {c: P.INTERF_SIG * rng.standard_normal((Tc, M.ZN)) for c in cams}


def stripes(mode, dr, cams):
    n = W if mode == "legacy" else M.ZN
    out = {}
    for c in cams:
        rows = dr.row_u[c] < P.INTERF_P_ROW
        out[c] = (np.where(rows, dr.row_off[c], 0.0)[:, :, None] * np.ones((1, 1, n)), rows, dr.row_off[c])
    return out


# --- geometry helpers ------------------------------------------------------------------------------------------------------

CONE = {(st, th): M.cone_mask_axis(M.SETTINGS[st]["mode"], 0.0, th, M.sonar_geom(st)[1]) for st in M.SETTINGS
        for th in M.THETAS}                           # cone cells per setting (the desk's raised sonar is tilted up)


def cone_regions(setting, th, size=None):
    """Decision regions overlapping the cone: legacy 8 x 8-pixel tiles (NY, NX); zone8 regions of `size` zones."""
    if M.SETTINGS[setting]["mode"] == "legacy":
        return F.tiles(CONE[(setting, th)][None].astype(float), NY, NX)[0].sum(-1) > 0
    n = M.ZN // size
    return CONE[(setting, th)].reshape(n, size, n, size).any((1, 3))


def edge_cells(mode, tr):
    """Cells near a true depth edge: legacy region.dilate(edge_mask) (the earlier studies' edge pixels); zone8 zones
    whose footprint holds an edge sub-ray."""
    if mode == "legacy":
        return R.dilate(T.edge_mask(tr["A"]["depth"]))
    return M.zmean(T.edge_mask(tr["A"]["depth"]).astype(float)) > 0


# --- one condition ------------------------------------------------------------------------------------------------------

def _z(trials):
    return np.zeros(trials)


def new_acc(trials):
    acc = {}
    for mth in method_names():
        for rg in REGIONS:
            if mth.startswith("oracle") and rg != f"cone{mth.split('-')[1]}":
                continue
            acc[(mth, rg)] = dict(n_cell=_z(trials), n_use=_z(trials), n_sil=_z(trials), sse=_z(trials), n_flag=_z(trials),
                                  n_unsafe=_z(trials), frames=_z(trials), flag_frames=_z(trials), phantom=_z(trials),
                                  sse_edge=_z(trials), n_edge=_z(trials), sse_int=_z(trials), n_int=_z(trials),
                                  sse_common=_z(trials), n_common=_z(trials))
    return acc


def run_condition(setting, cond, trials, seed, th, chunk=50, collect=False, static=False, timing=None):
    """One condition in one setting (multisensor.SETTINGS: mode, scene, light). th: calibrated thresholds per setting
    (k per arbiter; tau_w (a fraction of the ToF nearest range) and tau_ctc per cone angle).
    collect=True: calibration statistics instead of metrics (healthy)."""
    sset = M.SETTINGS[setting]
    mode, scene, light = sset["mode"], sset["scene"], sset["light"]
    cl = M.CLOCK[mode]
    f0, f1, NF = cl["f0"], cl["f1"], cl["n"]
    fault = CONDS[cond]
    assert cond not in DESK_ONLY or scene == "desk", f"{cond} is a desk-scene condition"
    variants = M.scene_variants(scene, seed)
    robot_top = M.DK.ROBOT_TOP if scene == "desk" else M.ROBOT_TOP_ROOM
    s_dz, s_pu = M.sonar_geom(setting)
    s_ax = M.sonar_axis_camera(0.0, s_pu)
    acc = new_acc(trials)
    zarbs = M.ZONE_ARB if mode == "zone8" else []
    iso = {a: dict(aff_rf=0, aff_sw=0, un_rf=0, un_sw=0, un_edge_rf=0, un_edge_sw=0)
           for a in (["arbiter-3"] + [z[0] for z in zarbs])}
    par = {c: dict(n_e=0, s_e=0.0, b_e=0, n_i=0, s_i=0.0, b_i=0) for c in CAMS if c != "A"}
    near_bias = {thv: dict(n=0, s=0.0, s2=0.0) for thv in M.THETAS}
    cal = dict(wit={thv: [] for thv in M.THETAS}, ctc={thv: [] for thv in M.THETAS}, ctc_none={thv: 0 for thv in M.THETAS},
               w3d={thv: [] for thv in M.THETAS})
    w3d_status = {svname(*s): [0, 0, 0] for s in SONAR_VARIANTS}
    ctc_stats = {svname(*s): dict(none=0, n=0) for s in SONAR_VARIANTS}
    timing = timing if timing is not None else {}
    thm = th[setting]
    kA = thm["k"]
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        rng = np.random.default_rng([seed, c0])
        srng = np.random.default_rng([seed, c0, 31])
        if mode == "legacy":
            rng.uniform(-1, 1, Tc); rng.uniform(-1, 1, Tc)      # premium.run_condition's premium bias draws: same ToF stream
            cams = M.LegacyCams(fault, BASE, f0, f1)
            tc = X.TripleCollocation()
        else:
            cams = M.ZoneCams(fault, CAMS, f0, f1, light)
            zw = {name: M.ZoneWindow(CAMS, size, Wn) for name, size, Wn in zarbs}
        hist = {s: dict(x1=[], x2=[], x3=[]) for s in SONAR_VARIANTS}
        sread = {s: None for s in SONAR_VARIANTS}
        for k in range(NF):
            t = M.frame_time(scene, mode, k)
            pos, yaw, pitch = M.scene_pose(scene, t)
            act = f0 <= k < f1
            tr = M.truths(mode, t, variants, row_var, OFFS, fault, static=static, scene=scene, active=act)
            dr = P.Draws(rng, Tc, pos, yaw, pitch) if mode == "legacy" else ZDraws(rng, Tc, pos, yaw, pitch, CAMS)
            sd = dict(z=srng.standard_normal(Tc), ux=srng.random(Tc), ur=srng.random(Tc))
            st = stripes(mode, dr, CAMS)
            new_sonar = (mode == "zone8") or (k % 2 == 0)
            if new_sonar:
                strue = M.sonar_truth(t, variants, row_var, fault, scene=scene, geom=M.sonar_geom(setting), active=act)
            t0 = time.perf_counter()
            if mode == "legacy":
                m_raw, std, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.legacy_view(m_raw, std, dr.pose, OFFS)
                truth = tr["A"]["depth"]
                ok_all = np.ones(truth.shape, bool)
                ok_raw = {c: ok_all for c in CAMS}
            else:
                m_raw, ok_raw, aff = cams.frame(k, tr, dr.z, st)
                m, valid = M.zone_view(m_raw, ok_raw, dr.pose, OFFS)
                truth = tr["A"]["zdepth"]
            timing["sense"] = timing.get("sense", 0.0) + time.perf_counter() - t0
            # arbiter-3
            t0 = time.perf_counter()
            if mode == "legacy":
                v = tc.variances(m)
                out3, _, sw = G.arbiter(m, valid, v, kA, thm["static_A"])
                ok3 = ok_all
                regsw = {"arbiter-3": (sw, None)}
            else:
                regsw = {}
                for name, size, Wn in zarbs:
                    d = zw[name].step(m, valid)
                    o_, k_, s_ = M.zone_arbiter(m, valid, d, thm["k_zone"][name], CAMS, size)
                    regsw[name] = (s_, size, o_, k_)
                out3, ok3 = regsw[M.ZONE_PRIMARY][2], regsw[M.ZONE_PRIMARY][3]
                regsw["arbiter-3"] = (regsw[M.ZONE_PRIMARY][0], regsw[M.ZONE_PRIMARY][1])
            timing["arbiter-3"] = timing.get("arbiter-3", 0.0) + time.perf_counter() - t0
            t0 = time.perf_counter()
            vv, vu = M.vote_n([m[c] for c in CAMS], [valid[c] for c in CAMS], VOTE_TOL, 2)
            timing["vote-3"] = timing.get("vote-3", 0.0) + time.perf_counter() - t0
            # sonar readings (15 Hz; legacy: held on odd frames) and nearest ToF readings in the cone
            t0 = time.perf_counter()
            if new_sonar:
                for s in SONAR_VARIANTS:
                    sread[s] = M.sonar_read(strue[s[0]], fault, act, sd["z"], sd["ux"], sd["ur"], s[1])
            near = {}
            for thv in M.THETAS:
                cm = CONE[(setting, thv)]
                near[thv] = dict(out3=M.nearest_in_cone(mode, out3, ok3, cm),
                                 A=M.nearest_in_cone(mode, m["A"], valid["A"], cm),
                                 B=M.nearest_in_cone(mode, m["B"], valid["B"], cm))
                cr = cone_regions(setting, thv, regsw["arbiter-3"][1])
                near[thv]["agree"] = ~(regsw["arbiter-3"][0] & cr[None]).any((1, 2))
            flags, lean = {}, {}
            for s in SONAR_VARIANTS:
                thv, cor = s
                nr = near[thv]
                gap = np.abs(sread[s] - nr["out3"]) / nr["out3"]              # a fraction of the ToF nearest range
                gap = np.where(np.isfinite(gap), gap, np.inf)
                flags[("witness", s)] = nr["agree"] & (gap > float(thm["tau_w"][str(thv)]))
                if new_sonar:
                    for key, val in (("x1", nr["A"]), ("x2", nr["B"]), ("x3", sread[s])):
                        hist[s][key].append(np.where(np.isfinite(val), val, M.SONAR["r_max"]))
                        if len(hist[s][key]) > CTC_N:
                            hist[s][key].pop(0)
                if len(hist[s]["x1"]) == CTC_N:
                    v1, v2, v3, phi, okc = M.ctc(*(np.stack(hist[s][key], -1) for key in ("x1", "x2", "x3")))
                    flags[("ctc", s)] = okc & (v1 > float(thm["tau_ctc"][str(thv)]))
                    if act:
                        ctc_stats[svname(*s)]["none"] += int((~okc).sum()); ctc_stats[svname(*s)]["n"] += Tc
                    if collect and cor and new_sonar:
                        cal["ctc"][thv].append(np.where(okc, v1, -np.inf)); cal["ctc_none"][thv] += int((~okc).sum())
                else:
                    flags[("ctc", s)] = np.zeros(Tc, bool)
                if collect and cor:
                    cal["wit"][thv].append(np.where(nr["agree"], gap, -np.inf))
                # witness-3d: the ToF cells' 3D points against the sonar cone and reading
                tau3 = float(thm["tau_3d"][str(thv)]) if "tau_3d" in thm else np.inf
                f3, st3, best3 = M.witness3d(mode, m_raw, ok_raw, OFFS, dr.pose, sread[s], s_dz, s_ax, thv, tau3, robot_top)
                flags[("witness3d", s)] = f3
                if act and not collect:
                    for q_ in range(3):
                        w3d_status[svname(*s)][q_] += int((st3 == q_).sum())
                if collect and cor and new_sonar:
                    cal["w3d"][thv].append(best3)
            timing["sonar-methods"] = timing.get("sonar-methods", 0.0) + time.perf_counter() - t0
            if collect or not act:
                continue
            # --- metrics over the fault window ---
            edge = edge_cells(mode, tr)
            for thv in M.THETAS:
                cm = CONE[(setting, thv)]
                rs = sread[(thv, True)]
                dnear = rs - near[thv]["out3"]
                ok_ = np.isfinite(dnear) & (near[thv]["out3"] < M.SONAR["r_max"])
                near_bias[thv]["n"] += int(ok_.sum()); near_bias[thv]["s"] += float(dnear[ok_].sum())
                near_bias[thv]["s2"] += float((dnear[ok_] ** 2).sum())
            outs = {"arbiter-3": (out3, ok3, None, None), "vote-3": (vv, vu, None, None)}
            for (kind, s), fl in flags.items():
                thv = s[0]
                cm = CONE[(setting, thv)][None] & fl[:, None, None]
                rs_ = sread[s][:, None, None]
                val = np.where(cm, np.where(ok3, np.minimum(out3, rs_), rs_), out3)   # lean-safe; no ToF output: the sonar
                use = ok3 | cm
                outs[f"{kind}-{svname(*s)}"] = (val, use, cm, thv)
            for thv in M.THETAS:
                cands = [(m[c], valid[c]) for c in CAMS]
                rs = np.broadcast_to(sread[(thv, True)][:, None, None], truth.shape)
                cands.append((rs, np.broadcast_to(CONE[(setting, thv)][None], truth.shape)))
                err = np.stack([np.where(u, np.abs(x - truth), np.inf) for x, u in cands])
                best = np.argmin(err, 0)
                val = np.take_along_axis(np.stack([np.broadcast_to(x, truth.shape) for x, _ in cands]), best[None], 0)[0]
                outs[f"oracle-{thv}"] = (val, np.isfinite(err.min(0)), None, thv)
            common = np.logical_and.reduce([np.broadcast_to(u_, truth.shape) for _, u_, _, _ in outs.values()])
            for mth, (val, use, fl, thv_m) in outs.items():
                use = np.broadcast_to(use, truth.shape)
                e = val - truth
                for rg in REGIONS:
                    if (mth, rg) not in acc:
                        continue
                    a = acc[(mth, rg)]
                    reg = np.ones(truth.shape[1:], bool) if rg == "image" else CONE[(setting, int(rg[4:]))]
                    flg = np.zeros(truth.shape, bool) if fl is None else fl
                    u_ = use & reg[None]
                    a["n_cell"][ti] += reg.sum()
                    a["n_use"][ti] += u_.sum((1, 2))
                    a["n_sil"][ti] += (u_ & ~flg & (np.abs(e) > M.SAFE)).sum((1, 2))
                    a["n_flag"][ti] += (flg & reg[None]).sum((1, 2))
                    a["n_unsafe"][ti] += (flg & reg[None] & (e > M.SAFE)).sum((1, 2))
                    e2 = np.where(u_, e ** 2, 0.0)
                    a["sse"][ti] += e2.sum((1, 2))
                    cm_ = common & reg[None]
                    a["sse_common"][ti] += np.where(cm_, e ** 2, 0.0).sum((1, 2)); a["n_common"][ti] += cm_.sum((1, 2))
                    a["sse_edge"][ti] += (e2 * edge).sum((1, 2)); a["n_edge"][ti] += (u_ & edge).sum((1, 2))
                    a["sse_int"][ti] += (e2 * ~edge).sum((1, 2)); a["n_int"][ti] += (u_ & ~edge).sum((1, 2))
                    if rg != "image":
                        thv = int(rg[4:])
                        cmk = CONE[(setting, thv)]
                        a["frames"][ti] += 1
                        a["flag_frames"][ti] += (flg & cmk[None]).any((1, 2))
                        nr_out = M.nearest_in_cone(mode, val, use, cmk)
                        tn = strue[thv]["near"]
                        a["phantom"][ti] += (nr_out < STOP_D) & (tn >= STOP_D)
            # isolation (Z1) and false switches; regions: A-faulted when at least half their cells are affected
            for name, rec in iso.items():
                sw_, size = regsw[name][0], regsw[name][1]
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
            if cond == "healthy":                          # parallax-driven disagreement (healthy frames)
                for c in par:
                    d = np.abs(m[c] - m["A"])
                    ve = valid[c] & (valid["A"] if mode == "zone8" else True)
                    for tag, msk in (("e", edge), ("i", ~edge)):
                        sel = ve & msk
                        par[c]["n_" + tag] += int(sel.sum()); par[c]["s_" + tag] += float(d[sel].sum())
                        par[c]["b_" + tag] += int((sel & (d > M.SAFE)).sum())
    if collect:
        return cal
    rows = {f"{mth}|{rg}": {k_: v_.tolist() for k_, v_ in a.items()} for (mth, rg), a in acc.items()}
    return dict(rows=rows, isolation=iso, parallax=par, near_bias=near_bias, ctc_unresolved=ctc_stats,
                witness3d_status=w3d_status, window_frames=f1 - f0)


# --- calibration (healthy data only; frozen procedures) -----------------------------------------------------------------

def calibrate(trials=200, seed=31):
    """legacy: k_arb and static_A from results/premium_calibration.json (the same sensors, clock and path; premium.calibrate's
    frozen procedure). zone8 settings: k per decision size by the frozen rule (zone_k: the setting's healthy static scene,
    seed 31, 200 trials, 60 frames at 15 Hz; frames with a decidable region). Witness tau_w (a fraction of the ToF
    nearest range) and CTC tau_ctc per setting and cone angle: the 99.75th percentile over healthy frames (the setting's
    healthy scene with its moving obstacle, seed 31, 200 trials, corrected sonar, the arbiter-3 of the setting) of the
    per-frame statistic (witness: |sonar - ToF nearest| / ToF nearest on frames where the cone's regions did not switch;
    CTC: A's estimated error variance)."""
    pc = json.load(open(P.CAL_FILE))["thresholds"]
    th = {}
    for setting in SETTINGS:
        sset = M.SETTINGS[setting]
        if setting == "legacy":
            th[setting] = dict(k=pc["k_arb"], static_A=pc["static_A"])
        else:
            kz, fr = zone_k(trials, seed, scene=sset["scene"], light=sset["light"])
            th[setting] = dict(k=None, k_zone=kz, k_zone_decidable_frames=fr)
        th[setting].update(tau_w={str(x): np.inf for x in M.THETAS}, tau_ctc={str(x): np.inf for x in M.THETAS},
                           tau_3d={str(x): np.inf for x in M.THETAS})
        cal = run_condition(setting, "healthy", trials, seed, th, collect=True)
        for x in M.THETAS:
            w = np.concatenate(cal["wit"][x]); c = np.concatenate(cal["ctc"][x]) if cal["ctc"][x] else np.array([np.inf])
            th[setting]["tau_w"][str(x)] = float(np.quantile(w[np.isfinite(w)], CAL_Q))
            th[setting]["tau_ctc"][str(x)] = float(np.quantile(c[np.isfinite(c)], CAL_Q)) if np.isfinite(c).any() else float("inf")
            th[setting].setdefault("ctc_unresolved_cal", {})[str(x)] = cal["ctc_none"][x]
            b3 = np.concatenate(cal["w3d"][x])
            th[setting]["tau_3d"][str(x)] = float(np.quantile(b3[np.isfinite(b3)], CAL_Q)) if np.isfinite(b3).any() else float("inf")
            th[setting].setdefault("w3d_no_point_cal", {})[str(x)] = int((~np.isfinite(b3)).sum())
    return th


def zone_k(trials=200, seed=31, cams=CAMS, offs=OFFS, n_frames=60, scene="room", light="dark", need=None):
    """The frozen rule for zone8 decision sizes on the setting's healthy static scene (room: no chair, premium.calibrate's
    4 s path segment from path time 0; desk: no mug, the desk path's first 4 s, the layout variants of seed + 11).
    need: the switch rule (multisensor.switch_rule). -> {size: k}, {size: share of frames with a decidable region}."""
    rng = np.random.default_rng(seed)
    zc = M.ZoneCams(M.NO_FAULT, cams, 10 ** 9, 10 ** 9, light)
    cal_var = [None] if scene == "room" else M.scene_variants(scene, seed)
    zw = {name: M.ZoneWindow(cams, size, Wn) for name, size, Wn in M.ZONE_ARB}
    rat = {name: [] for name, _, _ in M.ZONE_ARB}
    n_dec = {name: 0 for name in rat}; n_all = {name: 0 for name in rat}
    rv = np.zeros(trials, int) if scene == "room" else np.arange(trials) % len(cal_var)
    for k in range(n_frames):
        t = k * 10.0 / 15.0 if scene == "room" else k / 15.0   # room: premium.calibrate's path segment, at 15 Hz
        pos, yaw, pitch = M.scene_pose(scene, t)
        tr = M.truths("zone8", t, cal_var, rv, offs, M.NO_FAULT, static=True, scene=scene)
        dr = ZDraws(rng, trials, pos, yaw, pitch, cams)
        m_raw, ok_raw, _ = zc.frame(k, tr, dr.z, stripes("zone8", dr, cams))
        m, valid = M.zone_view(m_raw, ok_raw, dr.pose, offs)
        for name, size, Wn in M.ZONE_ARB:
            d = zw[name].step(m, valid)
            if k >= 5 + Wn - 1:
                v = M.ls_variances({p: np.nan_to_num(x, nan=0.0) for p, x in d.items()}, list(cams))
                have = np.all([np.isfinite(x) for x in d.values()], 0)
                r = np.where(have, M.ratio_stat(v, list(cams), need), -np.inf).reshape(trials, -1).max(-1)
                rat[name].append(r[np.isfinite(r)])          # frames with at least one decidable region only
                n_dec[name] += int(np.isfinite(r).sum()); n_all[name] += trials
    return ({name: M.k_from_ratios(r) for name, r in rat.items()},
            {name: n_dec[name] / n_all[name] for name in rat})


# --- runner -----------------------------------------------------------------------------------------------------------

def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(S_CRIT) if os.path.exists(S_CRIT) else None
    code, dirty = X.code_state()
    if args.dry:
        crit_hash = "dry-run"
        th = M.fix_inf(json.load(open(CAL_FILE))["thresholds"]) if os.path.exists(CAL_FILE) else None
        seeds = [{"trials": 99999001 + i} for i in range(3)]              # smoke-test seeds, never study seeds
    else:
        crit_hash = report.criteria_commit(S_CRIT)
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
        frames = trials * M.CLOCK[mode]["n"]
        per_frame = {k_: 1000.0 * v_ / frames for k_, v_ in timing.items()}
        print(f"[{setting} seed {si}] {cond}: {wall:.0f} s; ms per frame per trial: "
              + ", ".join(f"{k_} {v_:.3f}" for k_, v_ in per_frame.items()), flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"sonar_witness_{setting}_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=seeds[si], trials=trials, setting=setting,
                             condition=cond, ms_per_frame=per_frame, wall_s=wall, **res))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--jobs", default="legacy:0:healthy", help="setting:seed:condition,...")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.calibrate:
        from harness import report
        code, dirty = X.code_state()
        th = calibrate()
        report.save(CAL_FILE, dict(criteria_commit=None if args.dry else report.criteria_commit(S_CRIT), code_commit=code,
                                   dirty=dirty, thresholds=th))
    if args.run:
        run(args)


if __name__ == "__main__":
    main()
