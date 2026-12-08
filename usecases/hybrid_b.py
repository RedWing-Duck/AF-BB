"""AF-BB hybrid follow-up, arms 6-9 (criteria/premium_arbiter_b.yaml).

REPORT_HYBRID.md's setup exactly (usecases/premium.py and usecases/hybrid.py, unchanged; the same random draws in the
same order), so premium-single and premium-dual reproduce REPORT_HYBRID.md per trial. A third premium camera P3 (camera
C's pose, 5 cm right) draws from its own generator ([trial seed, chunk start, 7]) so the existing stream is untouched.
Arms (raw depth, no CNN):
  premium-single, premium-dual-f*    as REPORT_HYBRID.md (regression check)
  dual-arbiter-f*       P1 + P2. Both safety-valid and within 50 mm: their mean (as premium-dual). Raw values more than
                        50 mm apart (P2 reprojected): (a) exactly one safety-valid -> that camera; (b) both valid -> the
                        camera whose warped frame-to-frame residual is <= tau_cons while the other's is > tau_cons; otherwise
                        withheld (as premium-dual). A camera-level error marks that camera invalid everywhere (no stop).
  premium-triple-ref-f*     P1 alone, safety-valid pixels, in the three-premium layout (A, B, C poses); stops on a
                            camera-level error on P1 (as premium-single)
  premium-triple-vote-f*    per pixel, the median of the valid cameras (safety-valid and reprojected), used only if at least
                            two valid cameras agree within 50 mm
  premium-triple-arbiter-f* the frozen arbiter on P1, P2, P3: P1 where P1 is valid and its region not switched; otherwise
                            (switched region, or P1 invalid) TC-weighted fusion of the valid cameras; withheld if none
  cheap-A, cheap-triple-vote, cheap-arbiter   the cheap cameras A, B, C (no validity output; B, C reprojection gaps
                            invalid); cheap-arbiter = gate.arbiter with the premium study's k_arb (= its cheap-arbiter-raw)
f: the safety map's interference catch fraction (0, 0.5, 1); variants differ only under interference.

Run:  python3 -m usecases.hybrid_b --calibrate
      python3 -m usecases.hybrid_b --run --jobs i:cond,...
      python3 -m usecases.hybrid_b --combine
      --dry (with --trials): smoke test / regression check; prints timing and the regression checks only.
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
from usecases import hybrid as HY  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX = P.H, P.W, P.NY, P.NX
F0, F1, N_FR, DUAL_F, SAFE_ACC = P.F0, P.F1, P.N_FR, P.DUAL_F, P.SAFE_ACC
CONDS = P.CONDS
AGREE = 0.05
FTAG = HY.FTAG
FBASES = ["dual-arbiter", "premium-triple-ref", "premium-triple-vote", "premium-triple-arbiter"]
FARMS = [f"{b}-{FTAG[f]}" for b in FBASES for f in DUAL_F]
CHEAP_ARMS = ["cheap-A", "cheap-triple-vote", "cheap-arbiter"]
PREM = HY.PREM
ARMS = PREM + FARMS + CHEAP_ARMS
PRI = lambda b: f"{b}-f0" if b in FBASES else b
IND_SILENT = ["noise_ind", "specular_ind", "scatter_ind"]
CAMFAULT = ["contamination", "internal"]
CM = ["noise_cm", "specular_cm", "scatter_cm", "sun_cm"]
CATS = ("moving_object", "depth_edge", "elsewhere")
B_CRIT = os.path.join(ROOT, "criteria", "premium_arbiter_b.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "hybrid_b_calibration.json")
PREMIUM_CAL = os.path.join(RES, "premium_calibration.json")


# --- the third premium camera --------------------------------------------------------------------------------------

class Draws3:
    """P3's draws for one frame from its own generator, in a fixed order."""

    def __init__(self, rng3, Tc):
        self.z = rng3.standard_normal((Tc, H, W))
        self.row_u = rng3.random((Tc, H))
        self.row_off = P.INTERF_SIG * rng3.standard_normal((Tc, H))
        self.catch_u = rng3.random((Tc, H))


def sense_p3(cond, k, tr, d3, bias3):
    """P3 at camera C's pose, as premium.Sim.frame would simulate a premium camera there: faulted only in the
    common-mode ('cm') conditions and under interference ('multi'). -> measured, std, {f: invalid}."""
    kind, scope = CONDS[cond]
    active = F0 <= k < F1
    on = lambda what: active and kind == what and scope in ("cm", "multi")
    tv = tr["C"]
    r, cs, al = P.signal(tv, on("specular"), active and kind == "scatter")
    st, rows = None, None
    if on("interf"):
        rows = d3.row_u < P.INTERF_P_ROW
        st = np.where(rows, d3.row_off, 0.0)[:, :, None] * np.ones((1, 1, W))
    sun_on = on("sun")
    m, sd, info = P.sense("premium", r, cs, al, tv["obj"], d3.z, bias=bias3, sun=P.LEVEL if sun_on else 0.0,
                          sun_reg=S.REGION["right_half"] if sun_on else None,
                          noise_abs=(P.LEVEL * np.ones((H, W))[None] if on("noise") else None),
                          scatter_on=on("scatter"), contam_on=on("contam"), stripes=st)
    inv = {f: P.safety_map(m, info, sun_on, S.REGION["right_half"], None if rows is None else rows & (d3.catch_u < f)) for f in DUAL_F}
    return m, sd, inv


def reproj_flags(m, sd, inv, pose_est, as_cam):
    """A premium camera's image into P1's view with its three safety maps. -> range (nan where none), ok, {f: invalid}."""
    code = sum((2 ** i) * inv[f].astype(float) for i, f in enumerate(DUAL_F))
    pe, ye, pie = pose_est
    pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], as_cam) for i in range(len(ye))]), ye, pie)
    r, _, ok, c2 = S.reproject(m, sd, pose_c, pose_est, code)
    c2 = np.where(ok, c2, 0.0).astype(int)
    return r, ok, {f: ((c2 >> i) & 1).astype(bool) for i, f in enumerate(DUAL_F)}


def vote(vals, valid):
    """Median of the valid cameras where >= 2 valid cameras agree within AGREE. -> value, usable, index chosen (-1 mean)."""
    Vv = np.stack([np.where(v, x, np.nan) for x, v in zip(vals, valid)])
    n = np.stack(valid).sum(0)
    agree = np.zeros(n.shape, bool)
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            agree |= valid[i] & valid[j] & (np.abs(vals[i] - vals[j]) <= AGREE)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(Vv, 0)
    use = (n >= 2) & agree
    return np.where(use, med, 0.0), use, n


def fuse_valid(vals, prec, valid):
    p = [np.where(v, q, 0.0) for q, v in zip(prec, valid)]
    ps = sum(p)
    return np.where(ps > 0, sum(q * x for q, x in zip(p, vals)) / np.where(ps > 0, ps, 1.0), 0.0), ps > 0


# --- calibration -------------------------------------------------------------------------------------------------------

def calibrate(seed=31, trials=200, n_frames=120):
    """The frozen procedure on the healthy static scene (the map, no chair), seed 31, 200 trials, the 30 Hz clock over the
    premium study's calibration path segment (120 frames):
      k_3P: 99th percentile over frames k >= 5 of the per-frame max over regions of min(v_A / v_B, v_A / v_C) for P1, P2, P3
            (P2, P3 invalid pixels hold P1's value, the frozen fill rule)
      tau_cons: 99th percentile over pixels, frames k >= 6, of each premium camera's (P1; P2 in P1's view) warped
            frame-to-frame residual |z_k - warp(z_k-1)| where both are defined (histogram, 10 um bins up to 2 m)."""
    rng = np.random.default_rng(seed)
    rng3 = np.random.default_rng([seed, 7])
    bias = {"P1": rng.uniform(-1, 1, trials), "P2": rng.uniform(-1, 1, trials)}
    bias3 = rng3.uniform(-1, 1, trials)
    sim = P.Sim("healthy", trials, bias)
    tc = X.TripleCollocation()
    rat = []
    edges = np.linspace(0, 2.0, 200001)
    hist = np.zeros(len(edges) - 1)
    over = 0
    prev = None
    for k in range(n_frames):
        pos, yaw, pitch = F.path_pose(k / 3.0)
        tr = {}
        for c in P.CHEAP:
            q = X.cam_pose(pos, yaw, pitch, c)
            d, cs, al, ob = T.render(q[None], np.array([yaw]), np.array([pitch]))
            tr[c] = {key: np.broadcast_to(x, (trials,) + x.shape[1:]) for key, x in zip(("depth", "cos", "alb", "obj"), (d, cs, al, ob))}
        dr = P.Draws(rng, trials, pos, yaw, pitch)
        d3 = Draws3(rng3, trials)
        fr = sim.frame(k, tr, dr)
        z1 = fr["m"]["P1d"]
        r2, ok2, i2 = reproj_flags(fr["m"]["P2"], fr["std"]["P2"], fr["inv"]["P2"], dr.pose, "B")
        m3, s3, inv3 = sense_p3("healthy", k, tr, d3, bias3)
        r3, ok3, i3 = reproj_flags(m3, s3, inv3, dr.pose, "C")
        v2, v3 = ok2 & ~i2[0.0], ok3 & ~i3[0.0]
        v = tc.variances({"A": z1, "B": np.where(v2, r2, z1), "C": np.where(v3, r3, z1)})
        if k >= 5:
            rat.append(np.minimum(v["A"] / v["B"], v["A"] / v["C"]).max((1, 2)))
        cur = (z1, np.where(ok2, r2, np.nan), dr.pose)
        if prev is not None and k >= 6:
            for a, b in ((prev[0], cur[0]), (prev[1], cur[1])):
                wv = S.warp_values(a, a, prev[2], cur[2], np.nan)
                res = np.abs(b - wv)
                res = res[np.isfinite(res)]
                over += int((res >= edges[-1]).sum())
                hist += np.histogram(res, edges)[0]
        prev = cur
    cum = np.cumsum(hist) / (hist.sum() + over)
    return dict(k_3P=float(np.quantile(np.concatenate(rat), 0.99)), tau_cons=float(edges[1:][np.searchsorted(cum, 0.99)]))


# --- one condition -------------------------------------------------------------------------------------------------------

def _acc(trials):
    a = P._acc(trials)
    del a["cnn"]
    return a


def run_condition(cond, trials, seed, th, chunk=50):
    variants = P.O.moving_variants(np.random.default_rng(seed + 11), 10)
    kind = CONDS[cond][0]
    spec_cams = (("A",) if CONDS[cond][1] == "ind" else P.CHEAP) if kind == "specular" else ()
    acc = {a: _acc(trials) for a in ARMS}
    dec = {f: {s: {c: [0, 0, 0] for c in CATS} for s in ("a", "b")} for f in DUAL_F}   # decided, wrong, worse camera chosen
    per_f = kind == "interf"
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        rng3 = np.random.default_rng([seed, c0, 7])
        bias = {"P1": rng.uniform(-1, 1, Tc), "P2": rng.uniform(-1, 1, Tc)}
        bias3 = rng3.uniform(-1, 1, Tc)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        sim = P.Sim(cond, Tc, bias)
        tc_cheap = X.TripleCollocation()
        tc3 = {f: X.TripleCollocation() for f in (DUAL_F if per_f else DUAL_F[:1])}
        prev = None
        for k in range(N_FR):
            t = P.path_t(k)
            tr = P.truths_at(t, variants, row_var, spec_cams)
            depth = tr["A"]["depth"]
            pos, yaw, pitch = F.path_pose(t)
            dr = P.Draws(rng, Tc, pos, yaw, pitch)
            d3 = Draws3(rng3, Tc)
            fr = sim.frame(k, tr, dr)
            m3, s3, inv3 = sense_p3(cond, k, tr, d3, bias3)
            # cheap
            m, valid = P.cheap_view(fr, dr.pose)
            v = tc_cheap.variances(m)
            fused_c, _, sw_c = G.arbiter(m, valid, v, th["k_cheap"], 1e-4)
            swp_c = F.untile(sw_c.astype(float)) > 0
            # premium views
            z1 = fr["m"]["P1d"]
            r2, ok2, i2 = reproj_flags(fr["m"]["P2"], fr["std"]["P2"], fr["inv"]["P2"], dr.pose, "B")
            r3, ok3, i3 = reproj_flags(m3, s3, inv3, dr.pose, "C")
            lost1 = bool(fr["camlevel"]["P1d"])
            tri = {}
            for f in tc3:
                v1 = ~fr["inv"]["P1d"][f] & (not lost1)
                v2, v3 = ok2 & ~i2[f], ok3 & ~i3[f]
                vv = tc3[f].variances({"A": z1, "B": np.where(v2, r2, z1), "C": np.where(v3, r3, z1)})
                sw = (vv["A"] > th["k_3P"] * vv["B"]) & (vv["A"] > th["k_3P"] * vv["C"])
                tri[f] = (sw, vv)
            cur = (z1, np.where(ok2, r2, np.nan), dr.pose)
            wres = None
            if prev is not None:
                wres = [np.abs(cur[i] - S.warp_values(prev[i], prev[i], prev[2], cur[2], np.nan)) for i in (0, 1)]
            prev = cur
            if not (F0 <= k < F1):
                continue
            dual = P.dual_view(fr, dr.pose)
            stop1 = np.full(Tc, bool(fr["camlevel"]["P1"]))
            stopd = np.full(Tc, bool(fr["camlevel"]["P1d"] or fr["camlevel"]["P2"]))
            stop_ref = np.full(Tc, lost1)
            nostop = np.zeros(Tc, bool)
            none = np.zeros((Tc, H, W), bool)
            chair = tr["A"]["obj"] == P.CHAIR
            near = R.dilate(T.edge_mask(depth))
            cat = {"moving_object": chair, "depth_edge": near & ~chair, "elsewhere": ~near & ~chair}
            arm = {"premium-single": (fr["m"]["P1"], ~fr["inv"]["P1"][0.0], stop1, fr["aff"]["P1"], none)}
            for f, name in zip(DUAL_F, P.DUALS):
                arm[name] = (dual[f][0], dual[f][1], stopd, fr["aff"]["P1d"], none)
            aff = fr["aff"]["P1d"]
            for f in DUAL_F:
                v1 = ~fr["inv"]["P1d"][f] & (not lost1)
                v2, v3 = ok2 & ~i2[f], ok3 & ~i3[f]
                r2z, r3z = np.where(ok2, r2, 0.0), np.where(ok3, r3, 0.0)
                # dual-arbiter
                diff = np.abs(z1 - r2z)
                both = v1 & v2 & (diff <= AGREE)
                dis = ok2 & (diff > AGREE)
                a1, a2 = dis & v1 & ~v2, dis & v2 & ~v1
                if wres is not None:
                    e1, e2 = wres
                    fin = np.isfinite(e1) & np.isfinite(e2)
                    b1 = dis & v1 & v2 & fin & (e1 <= th["tau_cons"]) & (e2 > th["tau_cons"])
                    b2 = dis & v1 & v2 & fin & (e2 <= th["tau_cons"]) & (e1 > th["tau_cons"])
                else:
                    b1 = b2 = none
                ch1, ch2 = a1 | b1, a2 | b2
                val = np.where(ch1, z1, np.where(ch2, r2z, (z1 + r2z) / 2))
                use = both | ch1 | ch2
                arm[f"dual-arbiter-{FTAG[f]}"] = (val, use, nostop, aff, ch2)
                e_1, e_2 = np.abs(z1 - depth), np.abs(r2z - depth)
                for s, (x1, x2) in (("a", (a1, a2)), ("b", (b1, b2))):
                    for cn, cm_ in cat.items():
                        for chosen, e_c, e_o in ((x1, e_1, e_2), (x2, e_2, e_1)):
                            sel = chosen & cm_
                            dec[f][s][cn][0] += int(sel.sum())
                            dec[f][s][cn][1] += int((sel & (e_c > SAFE_ACC)).sum())
                            dec[f][s][cn][2] += int((sel & (e_c > e_o)).sum())
                # triples
                arm[f"premium-triple-ref-{FTAG[f]}"] = (z1, ~fr["inv"]["P1d"][f], stop_ref, aff, none)
                vval, vuse, n = vote([z1, r2z, r3z], [v1, v2, v3])
                arm[f"premium-triple-vote-{FTAG[f]}"] = (vval, vuse, nostop, aff, ~v1 | ((n == 3) & (vval != z1)))
                sw, vv = tri[f if per_f else DUAL_F[0]]
                swp = F.untile(sw.astype(float)) > 0
                fz, fany = fuse_valid([z1, r2z, r3z], [F.untile(1 / vv[c]) for c in ("A", "B", "C")], [v1, v2, v3])
                keep = v1 & ~swp
                arm[f"premium-triple-arbiter-{FTAG[f]}"] = (np.where(keep, z1, fz), keep | fany, nostop, aff, ~keep)
            # cheap
            ones = np.ones((Tc, H, W), bool)
            arm["cheap-A"] = (m["A"], ones, nostop, fr["aff"]["A"], none)
            cval, cuse, cn = vote([m["A"], m["B"], m["C"]], [ones, valid["B"], valid["C"]])
            arm["cheap-triple-vote"] = (cval, cuse, nostop, fr["aff"]["A"], (cn == 3) & (cval != m["A"]))
            arm["cheap-arbiter"] = (fused_c, ones, nostop, fr["aff"]["A"], swp_c)
            for a, (val, use, stop, af, repl) in arm.items():
                r_ = acc[a]
                use = use & ~stop[:, None, None]
                e2 = (val - depth) ** 2
                e2u = np.where(use, e2, 0.0)
                r_["n_use"][ti] += use.sum((1, 2))
                r_["n_sil"][ti] += (use & (e2 > SAFE_ACC ** 2)).sum((1, 2))
                r_["sse"][ti] += e2u.sum((1, 2))
                r_["n_edge"][ti] += (use & near).sum((1, 2)); r_["sse_edge"][ti] += (e2u * near).sum((1, 2))
                r_["n_int"][ti] += (use & ~near).sum((1, 2)); r_["sse_int"][ti] += (e2u * ~near).sum((1, 2))
                r_["n_op"][ti] += ~stop
                r_["n_opx"][ti] += np.where(stop, 0, H * W)
                if a == "cheap-arbiter":
                    handled = repl                              # as the premium study's cheap-arbiter-raw
                elif a == "cheap-A":
                    handled = none
                else:                                           # withheld, or the output does not take the reference's value
                    handled = ~use | (repl & use)
                r_["n_unaff"][ti] += (~af).sum((1, 2)); r_["n_unaff_h"][ti] += (handled & ~af).sum((1, 2))
                na = af.sum((1, 2)); nh = (af & handled).sum((1, 2))
                r_["n_aff"][ti] += na; r_["n_aff_h"][ti] += nh
                newly = (r_["det"][ti] < 0) & (na > 0) & (nh >= 0.5 * na)
                r_["det"][ti] = np.where(newly, k - F0, r_["det"][ti])
    rows = {a: {key: val.tolist() for key, val in acc[a].items()} for a in ARMS}
    return dict(rows=rows, window_frames=F1 - F0, px_per_frame=H * W,
                decisions={FTAG[f]: dec[f] for f in DUAL_F})


def regression(res, si, cond, n=None):
    """premium-single, premium-dual-f* rows equal REPORT_HYBRID.md's; cheap-arbiter equals the premium study's
    cheap-arbiter-raw."""
    ref_h = json.load(open(os.path.join(RES, f"hybrid_seed{si}_{cond}.json")))["rows"]
    ref_p = json.load(open(os.path.join(RES, f"premium_seed{si}_{cond}.json")))["rows"]
    out = {}
    for name, pairs in (("premium", [(a, ref_h[a]) for a in PREM]), ("cheap_arbiter", [("cheap-arbiter", ref_p["cheap-arbiter-raw"])])):
        ok = True
        for a, ref in pairs:
            for key in HY.PREM_KEYS:
                x, y = np.asarray(res["rows"][a][key], float), np.asarray(ref[key], float)
                if n is not None:
                    y = y[:n]
                ok &= bool(len(x) == len(y) and np.array_equal(x, y))
        out[name] = ok
    return out


# --- runner -----------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(B_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    th["k_cheap"] = json.load(open(PREMIUM_CAL))["thresholds"]["k_arb"]
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(B_CRIT)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else \
            dict(k_3P=1.0, tau_cons=0.05, k_cheap=json.load(open(PREMIUM_CAL))["thresholds"]["k_arb"])
        cal_code = None
    else:
        crit_hash = report.criteria_commit(B_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th, cal_code = cal["thresholds"], cal["code_commit"]
    for j in args.jobs.split(","):
        si, cond = int(j.split(":")[0]), j.split(":")[1]
        sd = crit["seeds"][si]
        t0 = time.time()
        res = run_condition(cond, trials, sd["trials"], th)
        reg = regression(res, si, cond, n=trials if trials != crit["trials_per_seed"] else None)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s; regression {reg}", flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"hybrid_b_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, regression=reg, **res))


# --- pooling and criteria ---------------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"hybrid_b_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        decs = {}
        for tag in FTAG.values():
            decs[tag] = {s: {cn: [sum(d["decisions"][tag][s][cn][j] for d in fs) for j in range(3)] for cn in CATS} for s in ("a", "b")}
        D[c] = dict(arms={a: {key: np.concatenate([np.asarray(d["rows"][a][key], float) for d in fs]) for key in HY.PREM_KEYS} for a in ARMS},
                    n=sum(d["trials"] for d in fs), frames=fs[0]["window_frames"], px=fs[0]["px_per_frame"], dec=decs,
                    reg={k_: all(d["regression"][k_] for d in fs) for k_ in ("premium", "cheap_arbiter")},
                    code=sorted({d["code_commit"] for d in fs}))
    return D


def evaluate(D):
    M = lambda c, a: P.metrics(D, c, a)
    out = []
    # H6
    det, ok = [], True
    for c in ("noise_ind", "contamination"):
        a, b = M(c, PRI("dual-arbiter"))["coverage"], M(c, "premium-dual-f0")["coverage"]
        g = a >= 1.5 * b; ok &= g
        det.append(f"coverage {c}: {a:.4f} vs 1.5 x {b:.4f} = {1.5 * b:.4f} -> {'pass' if g else 'fail'}")
    for c in CONDS:
        a, b = M(c, PRI("dual-arbiter"))["silent"][0], M(c, "premium-dual-f0")["silent"][0]
        g = a <= 1.1 * b; ok &= g
        det.append(f"silent {c}: {a:.4f} vs 1.1 x {b:.4f} = {1.1 * b:.4f} -> {'pass' if g else 'fail'}")
    out.append(dict(id="H6-dual-arbiter", passed=bool(ok), detail=det))
    # L1
    det, ok = [], True
    for c in IND_SILENT:
        A_, B_ = PRI("premium-triple-arbiter"), PRI("premium-triple-ref")
        r = P.boot(D[c]["arms"][A_], D[c]["arms"][B_], "n_sil", "n_use")
        ca, cb = M(c, A_)["coverage"], M(c, B_)["coverage"]
        g = r[0] <= 1.0 and ca >= 0.98 * cb; ok &= g
        det.append(f"{c}: silent ratio {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}); coverage {ca:.4f} vs 0.98 x {cb:.4f} -> {'pass' if g else 'fail'}")
    out.append(dict(id="L1-triple-arbiter-vs-ref", passed=bool(ok), detail=det))
    # L2
    det = []
    for c in CONDS:
        A_, V_ = PRI("premium-triple-arbiter"), PRI("premium-triple-vote")
        ma, mv = M(c, A_), M(c, V_)
        det.append(f"{c}: silent {ma['silent'][0]:.4f} vs vote {mv['silent'][0]:.4f}; coverage {ma['coverage']:.4f} vs {mv['coverage']:.4f}")
    out.append(dict(id="L2-triple-arbiter-vs-vote", passed=None, detail=det))
    # L3
    det, ok = [], True
    for c in CAMFAULT:
        ma, ms = M(c, PRI("premium-triple-arbiter")), M(c, "premium-single")
        g = ma["availability"] >= ms["availability"] and ma["silent"][0] <= ms["silent"][0]; ok &= g
        det.append(f"{c}: availability {ma['availability']:.3f} vs {ms['availability']:.3f}; silent {ma['silent'][0]:.4f} vs "
                   f"{ms['silent'][0]:.4f} -> {'pass' if g else 'fail'}")
    out.append(dict(id="L3-camera-fault", passed=bool(ok), detail=det))
    # L5
    det, held = [], True
    for c in CM:
        for a, b in (("cheap-arbiter", "cheap-A"), (PRI("premium-triple-arbiter"), PRI("premium-triple-ref"))):
            r = P.boot(D[c]["arms"][a], D[c]["arms"][b], "n_sil", "n_use")
            h = M(c, a)["handled"]
            prot = r[2] < 1.0
            held &= not prot
            det.append(f"{c} {a} / {b}: {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}), handled {h:.3f} -> {'protection' if prot else 'no protection'}")
    out.append(dict(id="L5-common-mode", passed=None, expectation_held=bool(held), detail=det))
    return out


def fmt(t, d=3):
    return f"{t[0]:.{d}f} ({t[1]:.{d}f}-{t[2]:.{d}f})"


def combine(args):
    from harness import report
    crit = report.load_criteria(B_CRIT)
    crit_hash = report.criteria_commit(B_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    ev = evaluate(D)
    reg_p = all(D[c]["reg"]["premium"] for c in CONDS); reg_c = all(D[c]["reg"]["cheap_arbiter"] for c in CONDS)
    L = [f"# Hybrid follow-up, arms 6-9 (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code "
         f"{cal['code_commit'][:7]}, {D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         f"Regression checks (all {len(idx) * len(CONDS)} files): premium-single and premium-dual-f0/f50/f100 equal REPORT_HYBRID.md's "
         f"per-trial rows: **{'PASS' if reg_p else 'FAIL'}**; cheap-arbiter equals the premium study's cheap-arbiter-raw: "
         f"**{'PASS' if reg_c else 'FAIL'}**\n", "## Criteria\n", "| criterion | result | detail |", "|---|---|---|"]
    for o in ev:
        res = ("PASS" if o["passed"] else "FAIL") if o["passed"] is not None else \
            ("reported; expectation " + ("held" if o["expectation_held"] else "did not hold") if "expectation_held" in o else "reported")
        L.append(f"| {o['id']} | {res} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Criteria per seed\n", "| seed | H6 | L1 | L3 | L5 expectation |", "|---|---|---|---|---|"]
    for i, Q in enumerate(per_seed):
        e = {o["id"]: o for o in evaluate(Q)}
        cell = lambda o: ("PASS" if o["passed"] else "FAIL") + ": " + "; ".join(x for x in o["detail"] if "fail" in x or o["id"] != "H6-dual-arbiter")
        L.append(f"| {crit['seeds'][i]['cnn']} | {cell(e['H6-dual-arbiter'])} | {cell(e['L1-triple-arbiter-vs-ref'])} | "
                 f"{cell(e['L3-camera-fault'])} | {'held' if e['L5-common-mode']['expectation_held'] else 'did not hold'} |")
    show = ["premium-single", "premium-dual-f0"] + [PRI(b) for b in FBASES] + CHEAP_ARMS
    for c in CONDS:
        arms = show if c != "interference" else ["premium-single"] + P.DUALS + FARMS + CHEAP_ARMS
        L += [f"\n## {c}\n", "| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | "
              "handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |", "|---|" + "---|" * 9]
        for a in arms:
            Mx = P.metrics(D, c, a)
            dm = "-" if Mx["det_trials"] == 0 else (f"{Mx['det_median']:.0f} ({Mx['det_median'] * P.MS_PER_FRAME:.0f} ms)" if Mx["det_found"] else "never")
            hd = "-" if not np.isfinite(Mx["handled"]) else f"{Mx['handled']:.3f}"
            L.append(f"| {a} | {Mx['silent'][0]:.4f} ({Mx['silent'][1]:.4f}-{Mx['silent'][2]:.4f}) | {Mx['coverage']:.4f} | "
                     f"{Mx['availability']:.3f} | {Mx['rmse']:.4f} | {Mx['rmse_edge']:.4f} | {Mx['rmse_int']:.4f} | {hd} | "
                     f"{Mx['det_found']}/{Mx['det_trials']} | {dm} |")
    L += ["\n## H7: dual-arbiter decisions (f0; pixel-frames where it trusted one camera)\n",
          "| condition | step | category | decided | wrong (chosen camera error > 50 mm) | share wrong | chose the camera with the larger error |",
          "|---|---|---|---|---|---|---|"]
    for c in CONDS:
        for s, lab in (("a", "(a) safety map"), ("b", "(b) consistency")):
            for cn in CATS:
                n_, w_, x_ = D[c]["dec"]["f0"][s][cn]
                L.append(f"| {c} | {lab} | {cn} | {n_} | {w_} | {w_ / n_:.3f} | {x_ / n_:.3f} |" if n_ else f"| {c} | {lab} | {cn} | 0 | 0 | - | - |")
    L += ["\n## L4: layering table (silent error rate ratio, paired bootstrap 95% CI; coverage)\n",
          "| condition | cheap arbiter / cheap A | cheap arbiter / cheap vote | premium arbiter / premium ref | premium arbiter / premium vote | "
          "coverage cheap arb / A / vote | coverage premium arb / ref / vote |", "|---|---|---|---|---|---|---|"]
    for c in CONDS:
        g = lambda a: D[c]["arms"][a]
        pa, pr, pv = PRI("premium-triple-arbiter"), PRI("premium-triple-ref"), PRI("premium-triple-vote")
        cv = lambda a: P.metrics(D, c, a)["coverage"]
        L.append(f"| {c} | {fmt(P.boot(g('cheap-arbiter'), g('cheap-A'), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g('cheap-arbiter'), g('cheap-triple-vote'), 'n_sil', 'n_use'))} | {fmt(P.boot(g(pa), g(pr), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g(pa), g(pv), 'n_sil', 'n_use'))} | {cv('cheap-arbiter'):.3f} / {cv('cheap-A'):.3f} / {cv('cheap-triple-vote'):.3f} | "
                 f"{cv(pa):.3f} / {cv(pr):.3f} / {cv(pv):.3f} |")
    L += ["\n## Silent error rate / coverage per seed\n", "| condition | arm | " + " | ".join(str(crit["seeds"][i]["cnn"]) for i in idx) + " |",
          "|---|---|" + "---|" * len(idx)]
    for c in CONDS:
        for a in show:
            L.append(f"| {c} | {a} | " + " | ".join(f"{P.metrics(Q, c, a)['silent'][0]:.4f} / {P.metrics(Q, c, a)['coverage']:.4f}" for Q in per_seed) + " |")
    HW = H * W
    fl = P.flops_per_frame()
    L += ["\n## Check cost per frame (hand counts, FLOPs)\n",
          f"- dual-arbiter: dual check {fl['dual_check']:,} + two warps {2 * HW * 50:,} + decisions {HW * 10:,} = {fl['dual_check'] + 2 * HW * 50 + HW * 10:,}",
          f"- premium-triple-vote: two reprojections {2 * fl['reprojection_per_camera']:,} + vote {HW * 20:,} = {2 * fl['reprojection_per_camera'] + HW * 20:,}",
          f"- premium-triple-arbiter: {fl['cheap_check_with_reprojection']:,} (as the cheap arbiter: TC, switch, two reprojections)",
          "- premium internal diagnostics: not documented"]
    th = cal["thresholds"]
    L.append(f"\nCalibration (frozen procedure, 30 Hz clock): k_3P {th['k_3P']:.4g}; tau_cons {th['tau_cons']:.4g} m; k_cheap {th['k_cheap']:.4g} (the premium study's)")
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "hybrid_b.json"), dict(criteria_commit=crit_hash, code_commits=codes, regression=dict(premium=reg_p, cheap_arbiter=reg_c),
                                                         criteria=ev, metrics={c: {a: P.metrics(D, c, a) for a in ARMS} for c in CONDS},
                                                         decisions={c: D[c]["dec"] for c in CONDS}))
    with open(os.path.join(RES, "hybrid_b.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--jobs", default="0:healthy")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.calibrate:
        return do_calibrate(args)
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
