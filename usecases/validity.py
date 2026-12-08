"""AF-BB validity output vs voting (criteria/validity.yaml): with a validity output, does the arbiter offer a better
trade-off than 2-of-3 voting (more coverage at the same silent error rate)?

REPORT_HYBRID_B.md's setup exactly (usecases/premium.py, hybrid.py, hybrid_b.py unchanged; the same random draws; the
third premium camera from its own generator). Two triples: cheap (A, B, C) and premium (P1, P2, P3 in the cheap layout;
the interference catch fraction f0 only). Arms per triple (raw depth, no CNN):
  ref                     the reference camera alone (cheap-A; premium-triple-ref)
  vote-t<mm>              median of the valid cameras, used only if >= 2 valid cameras agree within t (25, 50, 100, 200 mm)
  arbiter                 the frozen arbiter as in REPORT_HYBRID_B.md (cheap: gate.arbiter; premium: P1 where valid and not
                          switched, else TC-weighted fusion of the valid cameras)
  arbiter-validity-t<mm>  the arbiter's output with (1) a pixel validity output and (2) a camera-level flag:
    (1) per 8x8 region, the isolated camera: A if the frozen switch test fires; else B or C if the same test (same k) fires
        for it (both: the larger variance); else none. Per pixel, the cameras the arbiter trusts: output fused (A isolated,
        or A unusable) -> the usable ones of B, C: invalid if none, or if two and they differ by > t; B or C isolated ->
        A and the other one: invalid if the other is usable and differs from A by > t; none isolated -> invalid if >= 2
        cameras are usable and no two of them agree within t.
    (2) camera c is flagged after 3 consecutive frames (from frame 5) on which v_c > k_c ref_c in >= 50% of regions, and
        unflagged after 3 consecutive frames on which it is not; a flagged camera is unusable (dropped from output and
        trust); fewer than two unflagged cameras -> degraded: the system stops for that frame.
  Baselines premium-single, premium-dual-f0/f50/f100 (regression check).

Run:  python3 -m usecases.validity --calibrate
      python3 -m usecases.validity --run --jobs i:cond,...
      python3 -m usecases.validity --combine          (tables, criteria, trade-off plots)
      --dry (with --trials): smoke test / regression check; prints timing and the regression checks only.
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
from usecases import hybrid as HY  # noqa: E402
from usecases import hybrid_b as HB  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402

H, W, NY, NX = P.H, P.W, P.NY, P.NX
F0, F1, N_FR, SAFE_ACC = P.F0, P.F1, P.N_FR, P.SAFE_ACC
CONDS = P.CONDS
TOLS = (0.025, 0.05, 0.1, 0.2)
TT = {t: f"t{int(round(1000 * t))}" for t in TOLS}
TRIPLES = ("cheap", "premium")
REF = {"cheap": "cheap-A", "premium": "premium-triple-ref"}
ARB = {"cheap": "cheap-arbiter", "premium": "premium-triple-arbiter"}
VOTE = lambda tri, t: f"{tri}-vote-{TT[t]}"
AV = lambda tri, t: f"{tri}-arbiter-validity-{TT[t]}"
PREM = HY.PREM
ARMS = PREM + [a for tri in TRIPLES for a in [REF[tri], ARB[tri]] + [VOTE(tri, t) for t in TOLS] + [AV(tri, t) for t in TOLS]]
POOL = ["noise_ind", "specular_ind", "scatter_ind", "contamination", "internal"]
CAMFAULT = ["contamination", "internal"]
FLAG_FROM, FLAG_RUN, FLAG_SHARE = 5, 3, 0.5
REGRESS_HB = {"cheap-A": "cheap-A", "cheap-arbiter": "cheap-arbiter", "cheap-vote-t50": "cheap-triple-vote",
              "premium-triple-ref": "premium-triple-ref-f0", "premium-triple-arbiter": "premium-triple-arbiter-f0",
              "premium-vote-t50": "premium-triple-vote-f0", **{a: a for a in PREM}}
V_CRIT = os.path.join(ROOT, "criteria", "validity.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "validity_calibration.json")


# --- building blocks ---------------------------------------------------------------------------------------------------

def vote(vals, valid, tol):
    """HB.vote with tolerance tol (HB.vote is tol = 50 mm). -> value, usable, number valid."""
    Vv = np.stack([np.where(v, x, np.nan) for x, v in zip(vals, valid)])
    n = np.stack(valid).sum(0)
    agree = np.zeros(n.shape, bool)
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            agree |= valid[i] & valid[j] & (np.abs(vals[i] - vals[j]) <= tol)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(Vv, 0)
    use = (n >= 2) & agree
    return np.where(use, med, 0.0), use, n


class Flags:
    """Camera-level flag per camera (Tc,) from the TC variances per region."""

    def __init__(self, Tc, ref, k_c):
        self.ref, self.k_c = ref, k_c
        self.hi = np.zeros((3, Tc), int); self.lo = np.zeros((3, Tc), int)
        self.flag = np.zeros((3, Tc), bool)

    def step(self, k, v):
        if k < FLAG_FROM:
            return self.flag
        for j, c in enumerate(("A", "B", "C")):
            high = (v[c] > self.k_c * self.ref[c]).mean((1, 2)) >= FLAG_SHARE
            self.hi[j] = np.where(high, self.hi[j] + 1, 0)
            self.lo[j] = np.where(high, 0, self.lo[j] + 1)
            self.flag[j] = np.where(self.hi[j] >= FLAG_RUN, True, np.where(self.lo[j] >= FLAG_RUN, False, self.flag[j]))
        return self.flag


def isolated(v, k, sw):
    """Per region: 0 = A (the frozen switch), 1 = B, 2 = C, -1 = none."""
    pb = (v["B"] > k * v["A"]) & (v["B"] > k * v["C"])
    pc = (v["C"] > k * v["A"]) & (v["C"] > k * v["B"])
    iso_b = ~sw & pb & (~pc | (v["B"] >= v["C"]))
    iso_c = ~sw & pc & ~iso_b
    return np.where(sw, 0, np.where(iso_b, 1, np.where(iso_c, 2, -1)))


def validity(vals, usable, fused, iso_px, tol):
    """Pixel invalid mask from the cameras the arbiter trusts (module docstring)."""
    a, b, c = vals
    ua, ub, uc = usable
    dbc, dab, dac = np.abs(b - c), np.abs(a - b), np.abs(a - c)
    inv_s = ~(ub | uc) | (ub & uc & (dbc > tol))
    inv_x = np.where(iso_px == 1, uc & (dac > tol), ub & (dab > tol))
    n = ua.astype(int) + ub + uc
    agree = (ua & ub & (dab <= tol)) | (ua & uc & (dac <= tol)) | (ub & uc & (dbc <= tol))
    inv_n = (n >= 2) & ~agree
    return np.where(fused, inv_s, np.where(iso_px >= 1, inv_x, inv_n))


def fuse(vals, prec, usable):
    return HB.fuse_valid(vals, prec, usable)


# --- calibration -------------------------------------------------------------------------------------------------------

def calibrate(seed=31, trials=200, n_frames=120):
    """hybrid_b.calibrate's healthy data (static scene, seed 31, 200 trials, 30 Hz clock, 120 frames, the same generators
    and draws), for each triple: ref_c = mean TC variance of camera c over region-frames k >= 5; k_c = 99th percentile over
    trials of the per-trial max over cameras and frames of the 3-frame running minimum (frames >= 5) of the lower median
    over the 48 regions of v_c / ref_c (the 24th largest: 'exceeds in >= 50% of regions') -> about 1% of healthy
    calibration trials flag a camera. k_3P is recomputed and must equal hybrid_b's."""
    rng = np.random.default_rng(seed)
    rng3 = np.random.default_rng([seed, 7])
    bias = {"P1": rng.uniform(-1, 1, trials), "P2": rng.uniform(-1, 1, trials)}
    bias3 = rng3.uniform(-1, 1, trials)
    sim = P.Sim("healthy", trials, bias)
    tcs = {"cheap": X.TripleCollocation(), "premium": X.TripleCollocation()}
    V = {tri: {c: [] for c in "ABC"} for tri in TRIPLES}
    rat = []
    k_3p = json.load(open(HB.CAL_FILE))["thresholds"]["k_3P"]
    for k in range(n_frames):
        pos, yaw, pitch = F.path_pose(k / 3.0)
        tr = {}
        for c in P.CHEAP:
            q = X.cam_pose(pos, yaw, pitch, c)
            d, cs, al, ob = T.render(q[None], np.array([yaw]), np.array([pitch]))
            tr[c] = {key: np.broadcast_to(x, (trials,) + x.shape[1:]) for key, x in zip(("depth", "cos", "alb", "obj"), (d, cs, al, ob))}
        dr = P.Draws(rng, trials, pos, yaw, pitch)
        d3 = HB.Draws3(rng3, trials)
        fr = sim.frame(k, tr, dr)
        z1 = fr["m"]["P1d"]
        r2, ok2, i2 = HB.reproj_flags(fr["m"]["P2"], fr["std"]["P2"], fr["inv"]["P2"], dr.pose, "B")
        m3, s3, inv3 = HB.sense_p3("healthy", k, tr, d3, bias3)
        r3, ok3, i3 = HB.reproj_flags(m3, s3, inv3, dr.pose, "C")
        v2, v3 = ok2 & ~i2[0.0], ok3 & ~i3[0.0]
        vp = tcs["premium"].variances({"A": z1, "B": np.where(v2, r2, z1), "C": np.where(v3, r3, z1)})
        m, _ = P.cheap_view(fr, dr.pose)
        vc = tcs["cheap"].variances(m)
        if k >= FLAG_FROM:
            rat.append(np.minimum(vp["A"] / vp["B"], vp["A"] / vp["C"]).max((1, 2)))
            for tri, v in (("cheap", vc), ("premium", vp)):
                for c in "ABC":
                    V[tri][c].append(v[c].reshape(trials, -1).astype(np.float32))
    out = {"k_3P_recomputed": float(np.quantile(np.concatenate(rat), 0.99)), "k_3P": k_3p,
           "k_cheap": json.load(open(P.CAL_FILE))["thresholds"]["k_arb"]}
    for tri in TRIPLES:
        ref = {c: float(np.mean([x.mean() for x in V[tri][c]])) for c in "ABC"}
        worst = np.zeros(trials)
        for c in "ABC":
            r24 = np.stack([np.sort(x / ref[c], axis=1)[:, -24] for x in V[tri][c]], 1)     # (trials, frames)
            m3 = np.minimum(np.minimum(r24[:, 2:], r24[:, 1:-1]), r24[:, :-2])
            worst = np.maximum(worst, m3.max(1))
        out[tri] = dict(ref=ref, k_c=float(np.quantile(worst, 0.99)))
    return out


# --- one condition -------------------------------------------------------------------------------------------------------

def run_condition(cond, trials, seed, th, chunk=50):
    variants = P.O.moving_variants(np.random.default_rng(seed + 11), 10)
    kind = CONDS[cond][0]
    spec_cams = (("A",) if CONDS[cond][1] == "ind" else P.CHEAP) if kind == "specular" else ()
    acc = {a: HB._acc(trials) for a in ARMS}
    fl_rec = {tri: dict(first_ref_flag=np.full(trials, -1), any_flag=np.zeros(trials, bool), degraded=np.zeros(trials),
                        flagged_frames=np.zeros((3, trials))) for tri in TRIPLES}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        rng3 = np.random.default_rng([seed, c0, 7])
        bias = {"P1": rng.uniform(-1, 1, Tc), "P2": rng.uniform(-1, 1, Tc)}
        bias3 = rng3.uniform(-1, 1, Tc)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        sim = P.Sim(cond, Tc, bias)
        tcs = {"cheap": X.TripleCollocation(), "premium": X.TripleCollocation()}
        flags = {tri: Flags(Tc, th[tri]["ref"], th[tri]["k_c"]) for tri in TRIPLES}
        for k in range(N_FR):
            t = P.path_t(k)
            tr = P.truths_at(t, variants, row_var, spec_cams)
            depth = tr["A"]["depth"]
            pos, yaw, pitch = F.path_pose(t)
            dr = P.Draws(rng, Tc, pos, yaw, pitch)
            d3 = HB.Draws3(rng3, Tc)
            fr = sim.frame(k, tr, dr)
            m3, s3, inv3 = HB.sense_p3(cond, k, tr, d3, bias3)
            # cheap triple (as hybrid_b)
            m, valid = P.cheap_view(fr, dr.pose)
            vc = tcs["cheap"].variances(m)
            fused_c, _, sw_c = G.arbiter(m, valid, vc, th["k_cheap"], 1e-4)
            # premium triple, f0 (as hybrid_b)
            z1 = fr["m"]["P1d"]
            r2, ok2, i2 = HB.reproj_flags(fr["m"]["P2"], fr["std"]["P2"], fr["inv"]["P2"], dr.pose, "B")
            r3, ok3, i3 = HB.reproj_flags(m3, s3, inv3, dr.pose, "C")
            lost1 = bool(fr["camlevel"]["P1d"])
            v1 = ~fr["inv"]["P1d"][0.0] & (not lost1)
            v2, v3 = ok2 & ~i2[0.0], ok3 & ~i3[0.0]
            vp = tcs["premium"].variances({"A": z1, "B": np.where(v2, r2, z1), "C": np.where(v3, r3, z1)})
            sw_p = (vp["A"] > th["k_3P"] * vp["B"]) & (vp["A"] > th["k_3P"] * vp["C"])
            fl = {"cheap": flags["cheap"].step(k, vc).copy(), "premium": flags["premium"].step(k, vp).copy()}
            for tri in TRIPLES:
                rec = fl_rec[tri]
                if k >= FLAG_FROM:
                    rec["any_flag"][ti] |= fl[tri].any(0)
                if k >= F0:
                    newly = (rec["first_ref_flag"][ti] < 0) & fl[tri][0]
                    rec["first_ref_flag"][ti] = np.where(newly, k, rec["first_ref_flag"][ti])
                if F0 <= k < F1:
                    rec["flagged_frames"][:, ti] += fl[tri]
            if not (F0 <= k < F1):
                continue
            dual = P.dual_view(fr, dr.pose)
            nostop = np.zeros(Tc, bool)
            none = np.zeros((Tc, H, W), bool)
            ones = np.ones((Tc, H, W), bool)
            near = R.dilate(T.edge_mask(depth))
            arm = {"premium-single": (fr["m"]["P1"], ~fr["inv"]["P1"][0.0], np.full(Tc, bool(fr["camlevel"]["P1"])), fr["aff"]["P1"], none)}
            stopd = np.full(Tc, bool(fr["camlevel"]["P1d"] or fr["camlevel"]["P2"]))
            for f, name in zip(P.DUAL_F, P.DUALS):
                arm[name] = (dual[f][0], dual[f][1], stopd, fr["aff"]["P1d"], none)
            aff_c, aff_p = fr["aff"]["A"], fr["aff"]["P1d"]
            r2z, r3z = np.where(ok2, r2, 0.0), np.where(ok3, r3, 0.0)
            views = {"cheap": dict(vals=[m["A"], m["B"], m["C"]], valid=[ones, valid["B"], valid["C"]], v=vc, sw=sw_c,
                                   k=th["k_cheap"], aff=aff_c),
                     "premium": dict(vals=[z1, r2z, r3z], valid=[v1, v2, v3], v=vp, sw=sw_p, k=th["k_3P"], aff=aff_p)}
            arm["cheap-A"] = (m["A"], ones, nostop, aff_c, none)
            arm["cheap-arbiter"] = (fused_c, ones, nostop, aff_c, F.untile(sw_c.astype(float)) > 0)
            arm["premium-triple-ref"] = (z1, ~fr["inv"]["P1d"][0.0], np.full(Tc, lost1), aff_p, none)
            swp_p = F.untile(sw_p.astype(float)) > 0
            fz, fany = fuse(views["premium"]["vals"], [F.untile(1 / vp[c]) for c in "ABC"], views["premium"]["valid"])
            keep = v1 & ~swp_p
            arm["premium-triple-arbiter"] = (np.where(keep, z1, fz), keep | fany, nostop, aff_p, ~keep)
            for tri in TRIPLES:
                V_ = views[tri]
                for tol in TOLS:
                    vv, vu, n = vote(V_["vals"], V_["valid"], tol)
                    repl = ((n == 3) & (vv != V_["vals"][0])) if tri == "cheap" else (~V_["valid"][0] | ((n == 3) & (vv != V_["vals"][0])))
                    arm[VOTE(tri, tol)] = (vv, vu, nostop, V_["aff"], repl)
                # arbiter + validity
                fl_t = fl[tri]
                usable = [V_["valid"][j] & ~fl_t[j][:, None, None] for j in range(3)]
                degraded = (~fl_t).sum(0) < 2
                swp = F.untile(V_["sw"].astype(float)) > 0
                fzv, fanyv = fuse(V_["vals"], [F.untile(1 / V_["v"][c]) for c in "ABC"], usable)
                keepv = usable[0] & ~swp
                if tri == "cheap":
                    base_out = np.where(fl_t.any(0)[:, None, None], np.where(keepv, V_["vals"][0], fzv), fused_c)
                else:
                    base_out = np.where(keepv, V_["vals"][0], fzv)
                has = keepv | fanyv
                iso_px = F.untile(isolated(V_["v"], V_["k"], V_["sw"]).astype(float)).astype(int)
                fused = ~keepv
                for tol in TOLS:
                    inv = validity(V_["vals"], usable, fused, iso_px, tol)
                    arm[AV(tri, tol)] = (base_out, has & ~inv, degraded, V_["aff"], fused)
                fl_rec[tri]["degraded"][ti] += degraded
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
                    handled = repl
                elif a == "cheap-A":
                    handled = none
                else:
                    handled = ~use | (repl & use)
                r_["n_unaff"][ti] += (~af).sum((1, 2)); r_["n_unaff_h"][ti] += (handled & ~af).sum((1, 2))
                na = af.sum((1, 2)); nh = (af & handled).sum((1, 2))
                r_["n_aff"][ti] += na; r_["n_aff_h"][ti] += nh
                newly = (r_["det"][ti] < 0) & (na > 0) & (nh >= 0.5 * na)
                r_["det"][ti] = np.where(newly, k - F0, r_["det"][ti])
    rows = {a: {key: val.tolist() for key, val in acc[a].items()} for a in ARMS}
    return dict(rows=rows, window_frames=F1 - F0, px_per_frame=H * W,
                flags={tri: {key: val.tolist() for key, val in fl_rec[tri].items()} for tri in TRIPLES})


def regression(res, si, cond, n=None):
    """The baselines, the reference cameras, the plain arbiters and the 50 mm votes equal REPORT_HYBRID_B.md's rows."""
    ref = json.load(open(os.path.join(RES, f"hybrid_b_seed{si}_{cond}.json")))["rows"]
    ok = True
    for a, b in REGRESS_HB.items():
        for key in HY.PREM_KEYS:
            x, y = np.asarray(res["rows"][a][key], float), np.asarray(ref[b][key], float)
            if n is not None:
                y = y[:n]
            ok &= bool(len(x) == len(y) and np.array_equal(x, y))
    return ok


# --- runner ---------------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(V_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s; k_3P recomputed equals hybrid_b's: {th['k_3P_recomputed'] == th['k_3P']}", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(V_CRIT)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        if os.path.exists(CAL_FILE):
            th = json.load(open(CAL_FILE))["thresholds"]
        else:
            th = dict(k_cheap=json.load(open(P.CAL_FILE))["thresholds"]["k_arb"], k_3P=json.load(open(HB.CAL_FILE))["thresholds"]["k_3P"],
                      cheap=dict(ref=dict(A=1e-3, B=1e-3, C=1e-3), k_c=5.0), premium=dict(ref=dict(A=1e-4, B=1e-4, C=1e-4), k_c=5.0))
        cal_code = None
    else:
        crit_hash = report.criteria_commit(V_CRIT)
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
            report.save(os.path.join(RES, f"validity_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, regression=reg, **res))


# --- pooling, criteria, plots ---------------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"validity_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        D[c] = dict(arms={a: {key: np.concatenate([np.asarray(d["rows"][a][key], float) for d in fs]) for key in HY.PREM_KEYS} for a in ARMS},
                    n=sum(d["trials"] for d in fs), frames=fs[0]["window_frames"], px=fs[0]["px_per_frame"],
                    flags={tri: {key: np.concatenate([np.asarray(d["flags"][tri][key], float) for d in fs], axis=-1)
                                 for key in ("first_ref_flag", "any_flag", "degraded", "flagged_frames")} for tri in TRIPLES},
                    reg=all(d["regression"] for d in fs), code=sorted({d["code_commit"] for d in fs}))
    return D


def pooled(D, conds):
    """Trial x condition units pooled over conds, in the structure premium.metrics / boot expect."""
    return {"arms": {a: {key: np.concatenate([D[c]["arms"][a][key] for c in conds]) for key in HY.PREM_KEYS} for a in ARMS},
            "n": sum(D[c]["n"] for c in conds), "frames": D[conds[0]]["frames"]}


def point(Dp, a):
    x = Dp["arms"][a]
    return P._rate(x, "n_sil", "n_use"), P._rate(x, "n_use", "n_opx")


def above_curve(pt, vpts):
    """True if pt = (silent, coverage) lies above the vote curve: its coverage exceeds the vote curve's coverage at pt's
    silent rate (piecewise linear between vote points sorted by silent rate; flat beyond the last point); below the
    lowest vote silent rate, only if it beats that point's coverage (equal or lower silent, more coverage)."""
    vs = sorted(vpts)
    s, c = pt
    xs = [p[0] for p in vs]; ys = [p[1] for p in vs]
    if s < xs[0]:
        return c > ys[0]
    if s >= xs[-1]:
        return c > max(ys)
    return c > float(np.interp(s, xs, ys))


def evaluate(D):
    Dp = pooled(D, POOL)
    out = []
    sel = {}
    for tri in TRIPLES:
        vs, vc = point(Dp, VOTE(tri, 0.05))
        pts = {t: point(Dp, AV(tri, t)) for t in TOLS}
        tau = min(TOLS, key=lambda t: abs(pts[t][0] - vs))
        sel[tri] = tau
        r = P.boot(Dp["arms"][AV(tri, tau)], Dp["arms"][VOTE(tri, 0.05)], "n_use", "n_opx")
        out.append(dict(id=f"W1-{tri}", passed=bool(r[0] >= 1.05), tau=tau,
                        detail=[f"closest tau_v {int(1000 * tau)} mm: silent {pts[tau][0]:.4f} vs vote-50 {vs:.4f}; coverage "
                                f"{pts[tau][1]:.4f} vs {vc:.4f}; ratio {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) vs >= 1.05"]))
    for tri in TRIPLES:
        det, ok = [], True
        for c in CAMFAULT:
            first = D[c]["flags"][tri]["first_ref_flag"]
            share = float(np.mean((first >= F0) & (first - F0 <= 3)))
            ok &= share >= 0.95
            det.append(f"{c}: reference camera flagged within 3 frames of onset in {share:.3f} of trials")
        fa = float(np.mean(D["healthy"]["flags"][tri]["any_flag"] > 0))
        ok &= fa <= 0.01
        det.append(f"healthy: trials with any camera flag {fa:.4f} vs <= 0.01")
        out.append(dict(id=f"W2-{tri}", passed=bool(ok), detail=det))
    for tri in TRIPLES:
        tau = sel[tri]
        r = P.boot(D["healthy"]["arms"][AV(tri, tau)], D["healthy"]["arms"][REF[tri]], "sse", "n_use", sqrt=True)
        others = "; ".join(f"{int(1000 * t)} mm {P.boot(D['healthy']['arms'][AV(tri, t)], D['healthy']['arms'][REF[tri]], 'sse', 'n_use', sqrt=True)[0]:.4f}" for t in TOLS)
        out.append(dict(id=f"W3-{tri}", passed=bool(r[0] <= 1.02),
                        detail=[f"at tau_v {int(1000 * tau)} mm: {r[0]:.4f} ({r[1]:.4f}-{r[2]:.4f}) vs <= 1.02; all tau_v: {others}"]))
    for tri in TRIPLES:
        vpts = [point(Dp, VOTE(tri, t)) for t in TOLS]
        ab = {t: above_curve(point(Dp, AV(tri, t)), vpts) for t in TOLS}
        out.append(dict(id=f"W4-{tri}", passed=None, any_above=bool(any(ab.values())),
                        detail=[f"tau_v {int(1000 * t)} mm: {'above' if ab[t] else 'not above'} the vote curve" for t in TOLS]))
    return out, Dp


def plots(D, Dp, path_pooled, path_conds):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid, surf = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
    col = {"vote": "#2a78d6", "av": "#eb6834", "arb": "#1baf7a"}          # categorical slots 1-3 (validated all-pairs)
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": ink2, "axes.labelcolor": ink, "xtick.color": ink2,
                         "ytick.color": ink2, "figure.facecolor": surf, "axes.facecolor": surf})

    def panel(ax, Dx, tri, title, labels=True):
        vp = [point(Dx, VOTE(tri, t)) for t in TOLS]
        ap = [point(Dx, AV(tri, t)) for t in TOLS]
        fl = lambda s: max(s, 1e-5)
        ax.plot([fl(p[0]) for p in vp], [p[1] for p in vp], "-o", color=col["vote"], lw=2, ms=6, label="vote (tolerance)",
                markeredgecolor=surf, markeredgewidth=1.5)
        ax.plot([fl(p[0]) for p in ap], [p[1] for p in ap], "-s", color=col["av"], lw=2, ms=6, label="arbiter + validity (tau_v)",
                markeredgecolor=surf, markeredgewidth=1.5)
        s, c = point(Dx, ARB[tri])
        ax.plot([fl(s)], [c], "D", color=col["arb"], ms=7, label="arbiter (no validity)", markeredgecolor=surf, markeredgewidth=1.5)
        s, c = point(Dx, REF[tri])
        ax.plot([fl(s)], [c], "^", color=ink2, ms=7, label="reference camera alone", markeredgecolor=surf, markeredgewidth=1.5)
        if labels:
            for t, p in zip(TOLS, vp):
                ax.annotate(f"{int(1000 * t)}", (fl(p[0]), p[1]), textcoords="offset points", xytext=(6, -11), fontsize=7, color=ink2)
            for i, (t, p) in enumerate(zip(TOLS, ap)):
                ax.annotate(f"{int(1000 * t)}", (fl(p[0]), p[1]), textcoords="offset points",
                            xytext=(-22, 2) if i % 2 else (6, 2), fontsize=7, color=ink2)
        ax.set_xscale("log")
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.grid(True, color=grid, lw=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.set_title(title, color=ink, fontsize=9, loc="left")

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, tri in zip(axes, TRIPLES):
        panel(ax, Dp, tri, f"{tri} triple")
        ax.set_xlabel("silent error rate (usable pixels with |error| > 50 mm; log scale)")
        ax.set_ylabel("coverage (usable share of pixels)")
    axes[0].legend(frameon=False, fontsize=8, labelcolor=ink, loc="lower right")
    fig.suptitle("Coverage against silent error rate, pooled over " + ", ".join(POOL) +
                 "\nlabels: agreement tolerance (vote) or tau_v (arbiter + validity), mm", color=ink, fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path_pooled, dpi=150)
    plt.close(fig)
    for tri, path in zip(TRIPLES, path_conds):
        fig, axes = plt.subplots(4, 4, figsize=(13, 11))
        for ax, c in zip(axes.flat, CONDS):
            panel(ax, {"arms": D[c]["arms"], "n": D[c]["n"], "frames": D[c]["frames"]}, tri, c, labels=False)
        for ax in list(axes.flat)[len(CONDS):]:
            ax.axis("off")
        axes.flat[0].legend(frameon=False, fontsize=7, labelcolor=ink, loc="lower right")
        fig.suptitle(f"{tri} triple, per condition: coverage (y) against silent error rate (x, log; zero plotted at 1e-5); "
                     f"points in order of tolerance 25, 50, 100, 200 mm", color=ink, fontsize=10, x=0.01, ha="left")
        fig.tight_layout()
        fig.savefig(path, dpi=120)
        plt.close(fig)


def combine(args):
    from harness import report
    crit = report.load_criteria(V_CRIT)
    crit_hash = report.criteria_commit(V_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    reg = all(D[c]["reg"] for c in CONDS)
    ev, Dp = evaluate(D)
    L = [f"# Validity output vs voting (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code "
         f"{cal['code_commit'][:7]}, {D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         f"Regression check (premium-single, premium-dual-f0/f50/f100, cheap-A, cheap-arbiter, cheap-vote-t50, premium-triple-ref, "
         f"premium-triple-arbiter, premium-vote-t50 equal REPORT_HYBRID_B.md's per-trial rows, all {len(idx) * len(CONDS)} files): "
         f"**{'PASS' if reg else 'FAIL'}**\n", "## Criteria\n", "| criterion | result | detail |", "|---|---|---|"]
    for o in ev:
        res = ("PASS" if o["passed"] else "FAIL") if o["passed"] is not None else ("some setting above the vote curve" if o["any_above"] else "no setting above the vote curve")
        L.append(f"| {o['id']} | {res} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Criteria per seed\n", "| seed | " + " | ".join(o["id"] for o in ev) + " |", "|---|" + "---|" * len(ev)]
    for i, Q in enumerate(per_seed):
        e, _ = evaluate(Q)
        L.append(f"| {crit['seeds'][i]['cnn']} | " + " | ".join(
            (("PASS" if o["passed"] else "FAIL") if o["passed"] is not None else ("above" if o["any_above"] else "none above")) + ": " + "; ".join(o["detail"])
            for o in e) + " |")
    L += ["\n## Trade-off points, pooled over " + ", ".join(POOL) + " (silent error rate / coverage)\n",
          "| triple | ref | arbiter | " + " | ".join(f"vote {int(1000 * t)}" for t in TOLS) + " | " + " | ".join(f"arb+val {int(1000 * t)}" for t in TOLS) + " |",
          "|---|" + "---|" * (2 + 2 * len(TOLS))]
    for tri in TRIPLES:
        cells = [point(Dp, REF[tri]), point(Dp, ARB[tri])] + [point(Dp, VOTE(tri, t)) for t in TOLS] + [point(Dp, AV(tri, t)) for t in TOLS]
        L.append(f"| {tri} | " + " | ".join(f"{s:.4f} / {c:.4f}" for s, c in cells) + " |")
    L += ["\n## Silent error rate (95% CI) / coverage / availability per condition\n"]
    for tri in TRIPLES:
        arms = [REF[tri], ARB[tri]] + [VOTE(tri, t) for t in TOLS] + [AV(tri, t) for t in TOLS]
        L += [f"\n### {tri} triple\n", "| condition | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
        for c in CONDS:
            cells = []
            for a in arms:
                M = P.metrics(D, c, a)
                cells.append(f"{M['silent'][0]:.4f} ({M['silent'][1]:.4f}-{M['silent'][2]:.4f}) / {M['coverage']:.3f} / {M['availability']:.3f}")
            L.append(f"| {c} | " + " | ".join(cells) + " |")
    L += ["\n## Healthy RMSE (m, usable pixels) and edge / interior\n", "| arm | RMSE | edge | interior |", "|---|---|---|---|"]
    for tri in TRIPLES:
        for a in [REF[tri], ARB[tri]] + [VOTE(tri, t) for t in TOLS] + [AV(tri, t) for t in TOLS]:
            M = P.metrics(D, "healthy", a)
            L.append(f"| {a} | {M['rmse']:.4f} | {M['rmse_edge']:.4f} | {M['rmse_int']:.4f} |")
    L += ["\n## Camera-level flags (arbiter + validity; independent of tau_v)\n",
          "| triple | condition | reference flagged within 3 frames of onset | reference ever flagged in frames 15-59 | any camera flagged (frames 5-59) | mean flagged frames in 15-44 (A / B / C) | degraded frames per trial |",
          "|---|---|---|---|---|---|---|"]
    for tri in TRIPLES:
        for c in CONDS:
            f_ = D[c]["flags"][tri]
            first = f_["first_ref_flag"]
            L.append(f"| {tri} | {c} | {np.mean((first >= F0) & (first - F0 <= 3)):.3f} | {np.mean(first >= F0):.3f} | "
                     f"{np.mean(f_['any_flag'] > 0):.3f} | " + " / ".join(f"{x:.2f}" for x in f_["flagged_frames"].mean(1)) +
                     f" | {f_['degraded'].mean():.2f} |")
    L += ["\n## Baselines (premium-single, premium-dual-f0): silent error rate / coverage\n", "| condition | premium-single | premium-dual-f0 |", "|---|---|---|"]
    for c in CONDS:
        L.append(f"| {c} | " + " | ".join(f"{P.metrics(D, c, a)['silent'][0]:.4f} / {P.metrics(D, c, a)['coverage']:.4f}" for a in ("premium-single", "premium-dual-f0")) + " |")
    th = cal["thresholds"]
    L.append(f"\nCalibration: k_cheap {th['k_cheap']:.4g}; k_3P {th['k_3P']:.4g} (recomputed {th['k_3P_recomputed']:.4g}); "
             + "; ".join(f"{tri}: k_c {th[tri]['k_c']:.4g}, ref " + ", ".join(f"{c} {th[tri]['ref'][c]:.3g}" for c in "ABC") for tri in TRIPLES))
    md = "\n".join(L) + "\n"
    plots(D, Dp, os.path.join(RES, "validity_tradeoff.png"),
          [os.path.join(RES, f"validity_tradeoff_{tri}_conditions.png") for tri in TRIPLES])
    report.save(os.path.join(RES, "validity.json"), dict(
        criteria_commit=crit_hash, code_commits=codes, regression=reg, criteria=ev,
        pooled={a: point(Dp, a) for a in ARMS}, metrics={c: {a: P.metrics(D, c, a) for a in ARMS} for c in CONDS}))
    with open(os.path.join(RES, "validity.md"), "w") as f:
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
