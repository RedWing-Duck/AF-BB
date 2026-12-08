"""AF-BB premium + arbiter hybrid (criteria/premium_arbiter.yaml): does adding cheap cameras and the arbiter to premium
cameras reduce silent errors below what premium cameras achieve alone?

REPORT_PREMIUM.md's setup exactly (usecases/premium.py, unchanged: premium model, 30 Hz clock, conditions, trial seeds,
the same random draws in the same order), so premium-single and premium-dual reproduce the premium study per trial.
Arms (raw depth, no CNN, like the premium arms):
  premium-single, premium-dual-f*   as REPORT_PREMIUM.md (regression check)
  hybrid-P2C-respect-f*   the premium camera (P1, as it is in a multi-camera system: P1d) is the arbiter's reference A;
                          cheap cameras B, C (the premium study's B and C). Safety-map-invalid P1 pixels stay withheld; a
                          camera-level error on P1 stops the system. On P1-valid pixels the frozen switch test (TC per 8x8
                          region, v_A > k v_B and v_A > k v_C) moves switched pixels to TC-weighted fusion of the valid
                          ones of B, C (withheld if neither is valid).
  hybrid-P2C-fill-f*      as respect, but P1-invalid pixels (all of them after a camera-level error: fall back, no stop)
                          are output as the B/C fusion where B and C are both valid and agree within 50 mm.
  hybrid-2P1C-f*          P1 as A, the second premium camera P2 (5 cm left) as B, cheap C (5 cm right) as C; P2's
                          safety-map-invalid pixels are invalid (like reprojection gaps); otherwise as respect.
  f = the safety map's interference catch fraction (0, 0.5, 1): the arms differ only in the interference condition.
TC statistics: the frozen fill rule (an invalid B/C pixel holds A's value); P1's flagged pixels enter with their
measured value (the frozen statistic has no invalid reference pixels). k per camera set from the frozen calibration
procedure on the 30 Hz clock.

Run:  python3 -m usecases.hybrid --calibrate
      python3 -m usecases.hybrid --run --jobs i:cond,...
      python3 -m usecases.hybrid --combine
      --dry (with --trials): smoke test / regression check; prints timing and the regression check only.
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
from usecases import blackbox2 as Y  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX = P.H, P.W, P.NY, P.NX
F0, F1, N_FR, DUAL_F, SAFE_ACC = P.F0, P.F1, P.N_FR, P.DUAL_F, P.SAFE_ACC
CONDS, FAULTED = P.CONDS, P.FAULTED
FILL_AGREE = 0.05
FTAG = {f: f"f{int(round(100 * f))}" for f in DUAL_F}
BASES = ["hybrid-P2C-respect", "hybrid-P2C-fill", "hybrid-2P1C"]
HYB = [f"{b}-{FTAG[f]}" for b in BASES for f in DUAL_F]
PREM = ["premium-single"] + P.DUALS
ARMS = PREM + HYB
PRIMARY = {"premium-single": "premium-single", "premium-dual": "premium-dual-f0", "hybrid-P2C-respect": "hybrid-P2C-respect-f0",
           "hybrid-P2C-fill": "hybrid-P2C-fill-f0", "hybrid-2P1C": "hybrid-2P1C-f0"}
H1_CONDS = ["noise_ind", "specular_ind", "scatter_ind"]
H5_CONDS = ["noise_cm", "specular_cm", "scatter_cm", "sun_cm"]
H_CRIT = os.path.join(ROOT, "criteria", "premium_arbiter.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "hybrid_calibration.json")


# --- views and arbiter ---------------------------------------------------------------------------------------------

def reproj(fr, cam, pose_est, as_cam, flags=None):
    """Camera `cam`'s image into A's view from the pose of `as_cam` (B: 5 cm left, C: 5 cm right). -> range, valid."""
    pe, ye, pie = pose_est
    pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], as_cam) for i in range(len(ye))]), ye, pie)
    if flags is None:
        r, _, ok = S.reproject(fr["m"][cam], fr["std"][cam], pose_c, pose_est)
        return r, ok
    r, _, ok, fl = S.reproject(fr["m"][cam], fr["std"][cam], pose_c, pose_est, flags.astype(float))
    return r, ok & ~(np.where(ok, fl, 1.0) > 0.5)


def switch_step(tc, ref, rb, vb, rc, vc, k_arb):
    """The frozen arbiter's statistic and switch test with reference `ref` and others (value, valid); the B/C fusion
    with TC weights over the valid ones. -> switched pixels, B/C fused value, B/C any valid, TC variances."""
    m = {"A": ref, "B": np.where(vb, rb, ref), "C": np.where(vc, rc, ref)}
    v = tc.variances(m)
    sw = (v["A"] > k_arb * v["B"]) & (v["A"] > k_arb * v["C"])
    pb = np.where(vb, F.untile(1 / v["B"]), 0.0); pc = np.where(vc, F.untile(1 / v["C"]), 0.0)
    ps = pb + pc
    bc = np.where(ps > 0, (pb * m["B"] + pc * m["C"]) / np.where(ps > 0, ps, 1.0), ref)
    return F.untile(sw.astype(float)) > 0, bc, ps > 0, sw


# --- calibration: the frozen procedure, per camera set -------------------------------------------------------------

def calibrate(seed=31, trials=200, n_frames=120):
    """For each camera set (P2C: P1 + cheap B, C; 2P1C: P1 + P2 + cheap C): k_arb = 99th percentile over frames k >= 5 of
    the per-frame max over regions of min(v_A / v_B, v_A / v_C), on the healthy static scene (the map, no chair), seed
    31, 200 trials, the 30 Hz clock over the same path segment as premium.calibrate (120 frames). Cameras as in the
    study (premium.Sim, healthy; premium systematic factors drawn per trial first)."""
    rng = np.random.default_rng(seed)
    bias = {"P1": rng.uniform(-1, 1, trials), "P2": rng.uniform(-1, 1, trials)}
    sim = P.Sim("healthy", trials, bias)
    tcs = {"P2C": X.TripleCollocation(), "2P1C": X.TripleCollocation()}
    rat = {"P2C": [], "2P1C": []}
    for k in range(n_frames):
        t = k / 3.0
        pos, yaw, pitch = F.path_pose(t)
        tr = {}
        for c in P.CHEAP:
            q = X.cam_pose(pos, yaw, pitch, c)
            d, cs, al, ob = T.render(q[None], np.array([yaw]), np.array([pitch]))
            tr[c] = {key: np.broadcast_to(x, (trials,) + x.shape[1:]) for key, x in zip(("depth", "cos", "alb", "obj"), (d, cs, al, ob))}
        dr = P.Draws(rng, trials, pos, yaw, pitch)
        fr = sim.frame(k, tr, dr)
        rb, vb = reproj(fr, "B", dr.pose, "B"); rc, vc = reproj(fr, "C", dr.pose, "C")
        r2, v2 = reproj(fr, "P2", dr.pose, "B", fr["inv"]["P2"][0.0])
        for key, (xb, xvb) in (("P2C", (rb, vb)), ("2P1C", (r2, v2))):
            v = tcs[key].variances({"A": fr["m"]["P1d"], "B": np.where(xvb, xb, fr["m"]["P1d"]), "C": np.where(vc, rc, fr["m"]["P1d"])})
            if k >= 5:
                rat[key].append(np.minimum(v["A"] / v["B"], v["A"] / v["C"]).max((1, 2)))
    return {f"k_{key}": float(np.quantile(np.concatenate(x), 0.99)) for key, x in rat.items()}


# --- one condition ---------------------------------------------------------------------------------------------------

def run_condition(cond, trials, seed, th, chunk=50):
    variants = P.O.moving_variants(np.random.default_rng(seed + 11), 10)
    kind = CONDS[cond][0]
    spec_cams = (("A",) if CONDS[cond][1] == "ind" else P.CHEAP) if kind == "specular" else ()
    acc = {a: P._acc(trials) for a in ARMS}
    for a in ARMS:
        del acc[a]["cnn"]
    extra = {a: dict(sw_px=np.zeros(trials), fill_px=np.zeros(trials)) for a in HYB}
    per_f = kind == "interf"                          # the f variants differ only here
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        bias = {"P1": rng.uniform(-1, 1, Tc), "P2": rng.uniform(-1, 1, Tc)}
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        sim = P.Sim(cond, Tc, bias)
        tc_p2c = X.TripleCollocation()
        tc_2p1c = {f: X.TripleCollocation() for f in (DUAL_F if per_f else DUAL_F[:1])}
        for k in range(N_FR):
            t = P.path_t(k)
            tr = P.truths_at(t, variants, row_var, spec_cams)
            depth = tr["A"]["depth"]
            pos, yaw, pitch = F.path_pose(t)
            dr = P.Draws(rng, Tc, pos, yaw, pitch)
            fr = sim.frame(k, tr, dr)
            ref = fr["m"]["P1d"]
            rb, vb = reproj(fr, "B", dr.pose, "B"); rc, vc = reproj(fr, "C", dr.pose, "C")
            swp_p2c, bc_p2c, bcany_p2c, _ = switch_step(tc_p2c, ref, rb, vb, rc, vc, th["k_P2C"])
            s2 = {}
            for f in tc_2p1c:
                r2, v2 = reproj(fr, "P2", dr.pose, "B", fr["inv"]["P2"][f])
                s2[f] = switch_step(tc_2p1c[f], ref, r2, v2, rc, vc, th["k_2P1C"])
            if not (F0 <= k < F1):
                continue
            dual = P.dual_view(fr, dr.pose)
            stop1 = np.full(Tc, bool(fr["camlevel"]["P1"]))
            stopd = np.full(Tc, bool(fr["camlevel"]["P1d"] or fr["camlevel"]["P2"]))
            stoph = np.full(Tc, bool(fr["camlevel"]["P1d"]))
            none = np.zeros((Tc, H, W), bool)
            arm = {"premium-single": (fr["m"]["P1"], ~fr["inv"]["P1"][0.0], stop1, fr["aff"]["P1"], none, none)}
            for f, name in zip(DUAL_F, P.DUALS):
                arm[name] = (dual[f][0], dual[f][1], stopd, fr["aff"]["P1d"], none, none)
            agree_bc = vb & vc & (np.abs(rb - rc) <= FILL_AGREE)
            for f in DUAL_F:
                ok1 = ~fr["inv"]["P1d"][f]
                val = np.where(swp_p2c, bc_p2c, ref)
                use = ok1 & (~swp_p2c | bcany_p2c)
                aff = fr["aff"]["P1d"]
                arm[f"hybrid-P2C-respect-{FTAG[f]}"] = (val, use, stoph, aff, swp_p2c & ok1, none)
                lost = ~ok1 | stoph[:, None, None]                  # P1-invalid, or every pixel after a camera-level error
                fill = lost & agree_bc
                use_f = np.where(lost, fill, use)
                arm[f"hybrid-P2C-fill-{FTAG[f]}"] = (np.where(lost, bc_p2c, val), use_f, np.zeros(Tc, bool), aff,
                                                     swp_p2c & ~lost, fill)
                swp2, bc2, bcany2, _ = s2[f if per_f else DUAL_F[0]]
                arm[f"hybrid-2P1C-{FTAG[f]}"] = (np.where(swp2, bc2, ref), ok1 & (~swp2 | bcany2), stoph, aff, swp2 & ok1, none)
            near = R.dilate(T.edge_mask(depth))
            for a, (val, use, stop, aff, swu, fil) in arm.items():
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
                # handled: the output does not take P1's value there (withheld, switched or filled)
                handled = ~use | (swu & use) | (fil & use)
                r_["n_unaff"][ti] += (~aff).sum((1, 2)); r_["n_unaff_h"][ti] += (handled & ~aff).sum((1, 2))
                na = aff.sum((1, 2)); nh = (aff & handled).sum((1, 2))
                r_["n_aff"][ti] += na; r_["n_aff_h"][ti] += nh
                newly = (r_["det"][ti] < 0) & (na > 0) & (nh >= 0.5 * na)
                r_["det"][ti] = np.where(newly, k - F0, r_["det"][ti])
                if a in extra:
                    extra[a]["sw_px"][ti] += (swu & use & ~stop[:, None, None]).sum((1, 2))
                    extra[a]["fill_px"][ti] += (fil & use).sum((1, 2))
    rows = {a: {key: val.tolist() for key, val in acc[a].items()} for a in ARMS}
    for a in HYB:
        rows[a].update({key: val.tolist() for key, val in extra[a].items()})
    return dict(rows=rows, window_frames=F1 - F0, px_per_frame=H * W)


PREM_KEYS = ("n_use", "n_sil", "sse", "n_edge", "sse_edge", "n_int", "sse_int", "n_op", "n_opx", "n_aff", "n_aff_h", "det",
             "n_unaff", "n_unaff_h")


def regression(res, si, cond, n=None):
    """premium-single and premium-dual-f* per-trial rows equal the premium study's (first n trials if n)."""
    ref = json.load(open(os.path.join(RES, f"premium_seed{si}_{cond}.json")))["rows"]
    ok = True
    for a in PREM:
        for key in PREM_KEYS:
            x, y = np.asarray(res["rows"][a][key], float), np.asarray(ref[a][key], float)
            if n is not None:
                y = y[:n]
            ok &= bool(len(x) == len(y) and np.array_equal(x, y))
    return ok


# --- runner -----------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(H_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(H_CRIT)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else dict(k_P2C=0.86, k_2P1C=0.86)
        cal_code = None
    else:
        crit_hash = report.criteria_commit(H_CRIT)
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
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s; premium arms reproduce REPORT_PREMIUM.md: {reg}", flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"hybrid_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, regression_premium=reg, **res))


# --- pooling and criteria ---------------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"hybrid_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        keys = lambda a: PREM_KEYS + (("sw_px", "fill_px") if a in HYB else ())
        D[c] = dict(arms={a: {key: np.concatenate([np.asarray(d["rows"][a][key], float) for d in fs]) for key in keys(a)} for a in ARMS},
                    n=sum(d["trials"] for d in fs), frames=fs[0]["window_frames"], px=fs[0]["px_per_frame"],
                    reg=all(d["regression_premium"] for d in fs), code=sorted({d["code_commit"] for d in fs}))
    return D


def evaluate(D):
    out = []
    M = lambda c, a: P.metrics(D, c, a)
    # H1
    det, ok = [], True
    for c in H1_CONDS:
        a, b = D[c]["arms"][PRIMARY["hybrid-P2C-respect"]], D[c]["arms"]["premium-single"]
        r = P.boot(a, b, "n_sil", "n_use")
        cov_a, cov_b = M(c, PRIMARY["hybrid-P2C-respect"])["coverage"], M(c, "premium-single")["coverage"]
        good = r[0] <= 1.0 and cov_a >= 0.98 * cov_b
        ok &= good
        det.append(f"{c}: silent ratio {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}); coverage {cov_a:.4f} vs 0.98 x {cov_b:.4f} = {0.98 * cov_b:.4f}"
                   f" -> {'pass' if good else 'fail'}")
    out.append(dict(id="H1-respect-vs-single", passed=bool(ok), detail=det))
    # H2
    r = P.boot(D["healthy"]["arms"][PRIMARY["hybrid-P2C-respect"]], D["healthy"]["arms"]["premium-single"], "sse", "n_use", sqrt=True)
    out.append(dict(id="H2-healthy-rmse", passed=bool(r[0] <= 1.02), detail=[f"{r[0]:.4f} ({r[1]:.4f}-{r[2]:.4f}) vs <= 1.02"]))
    # H3
    det, ok = [], True
    for c in CONDS:
        a, b = PRIMARY["hybrid-2P1C"], PRIMARY["premium-dual"]
        ma, mb = M(c, a), M(c, b)
        good = ma["silent"][0] <= mb["silent"][0] and ma["coverage"] >= mb["coverage"]
        ok &= good
        det.append(f"{c}: silent {ma['silent'][0]:.4f} vs {mb['silent'][0]:.4f}; coverage {ma['coverage']:.4f} vs {mb['coverage']:.4f}"
                   f" -> {'pass' if good else 'fail'}")
    out.append(dict(id="H3-2P1C-vs-dual", passed=bool(ok), detail=det))
    # H4
    det = []
    for c in CONDS:
        fi, re = M(c, PRIMARY["hybrid-P2C-fill"]), M(c, PRIMARY["hybrid-P2C-respect"])
        det.append(f"{c}: coverage {re['coverage']:.4f} -> {fi['coverage']:.4f} (+{fi['coverage'] - re['coverage']:.4f}); "
                   f"silent {re['silent'][0]:.4f} -> {fi['silent'][0]:.4f} ({fi['silent'][0] - re['silent'][0]:+.4f}); "
                   f"availability {re['availability']:.3f} -> {fi['availability']:.3f}")
    out.append(dict(id="H4-fill-gain-and-cost", passed=None, detail=det))
    # H5
    det, held = [], True
    for c in H5_CONDS:
        for a, b in (("hybrid-P2C-respect", "premium-single"), ("hybrid-P2C-fill", "premium-single"), ("hybrid-2P1C", "premium-dual")):
            r = P.boot(D[c]["arms"][PRIMARY[a]], D[c]["arms"][PRIMARY[b]], "n_sil", "n_use")
            protects = r[2] < 1.0
            held &= not protects
            det.append(f"{c} {a} / {b}: {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) {'protection' if protects else 'no protection'}")
    out.append(dict(id="H5-common-mode", passed=None, expectation_held=bool(held), detail=det))
    return out


def fmt(t, d=3):
    return f"{t[0]:.{d}f} ({t[1]:.{d}f}-{t[2]:.{d}f})"


def flops_per_frame():
    fl = P.flops_per_frame()
    HW = H * W
    return dict(p2c_respect_check=fl["cheap_check_with_reprojection"] + HW * 8,
                p2c_fill_check=fl["cheap_check_with_reprojection"] + HW * 12,
                h2p1c_check=fl["cheap_check_with_reprojection"] + HW * 8,
                dual_check=fl["dual_check"], premium_internal_diagnostics="not documented")


def combine(args):
    from harness import report
    crit = report.load_criteria(H_CRIT)
    crit_hash = report.criteria_commit(H_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    reg_all = all(D[c]["reg"] for c in CONDS)
    ev = evaluate(D)
    L = [f"# Premium + arbiter hybrid (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code "
         f"{cal['code_commit'][:7]}, {D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         f"Regression check (premium-single and premium-dual-f0/f50/f100 per-trial rows equal the premium study's, all "
         f"{len(idx) * len(CONDS)} files): **{'PASS' if reg_all else 'FAIL'}**\n",
         "## Criteria\n", "| criterion | result | detail |", "|---|---|---|"]
    for o in ev:
        if o["passed"] is not None:
            res = "PASS" if o["passed"] else "FAIL"
        elif "expectation_held" in o:
            res = "reported; expectation " + ("held" if o["expectation_held"] else "did not hold")
        else:
            res = "reported"
        L.append(f"| {o['id']} | {res} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Criteria per seed\n", "| seed | " + " | ".join(o["id"] for o in ev if o["passed"] is not None or "expectation_held" in o) + " |",
          "|---|" + "---|" * sum(1 for o in ev if o["passed"] is not None or "expectation_held" in o)]
    for i, Q in enumerate(per_seed):
        cells = []
        for o in evaluate(Q):
            if o["passed"] is not None:
                cells.append(("PASS" if o["passed"] else "FAIL") + ": " + "; ".join(o["detail"]))
            elif "expectation_held" in o:
                cells.append("expectation " + ("held" if o["expectation_held"] else "did not hold"))
        L.append(f"| {crit['seeds'][i]['cnn']} | " + " | ".join(cells) + " |")
    show = ["premium-single", "premium-dual-f0", "hybrid-P2C-respect-f0", "hybrid-P2C-fill-f0", "hybrid-2P1C-f0"]
    for c in CONDS:
        arms = show if c != "interference" else ["premium-single"] + P.DUALS + HYB
        L += [f"\n## {c}\n", "| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | "
              "handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) | switched px share of usable | filled px share of usable |",
              "|---|" + "---|" * 11]
        for a in arms:
            Mx = P.metrics(D, c, a)
            dm = "-" if Mx["det_trials"] == 0 else (f"{Mx['det_median']:.0f} ({Mx['det_median'] * P.MS_PER_FRAME:.0f} ms)" if Mx["det_found"] else "never")
            hd = "-" if not np.isfinite(Mx["handled"]) else f"{Mx['handled']:.3f}"
            x = D[c]["arms"][a]
            swf = f"{x['sw_px'].sum() / max(x['n_use'].sum(), 1):.4f}" if a in HYB else "-"
            flf = f"{x['fill_px'].sum() / max(x['n_use'].sum(), 1):.4f}" if a in HYB else "-"
            L.append(f"| {a} | {Mx['silent'][0]:.4f} ({Mx['silent'][1]:.4f}-{Mx['silent'][2]:.4f}) | {Mx['coverage']:.4f} | "
                     f"{Mx['availability']:.3f} | {Mx['rmse']:.4f} | {Mx['rmse_edge']:.4f} | {Mx['rmse_int']:.4f} | {hd} | "
                     f"{Mx['det_found']}/{Mx['det_trials']} | {dm} | {swf} | {flf} |")
    L += ["\n## Silent error rate ratios (paired bootstrap 95% CI)\n",
          "| condition | respect / single | fill / single | 2P1C / dual | 2P1C / single | respect RMSE / single |", "|---|---|---|---|---|---|"]
    for c in CONDS:
        g = lambda a: D[c]["arms"][PRIMARY[a]]
        L.append(f"| {c} | {fmt(P.boot(g('hybrid-P2C-respect'), g('premium-single'), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g('hybrid-P2C-fill'), g('premium-single'), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g('hybrid-2P1C'), g('premium-dual'), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g('hybrid-2P1C'), g('premium-single'), 'n_sil', 'n_use'))} | "
                 f"{fmt(P.boot(g('hybrid-P2C-respect'), g('premium-single'), 'sse', 'n_use', sqrt=True))} |")
    L += ["\n## Silent error rate and coverage per seed\n", "| condition | arm | " + " | ".join(str(crit["seeds"][i]["cnn"]) for i in idx) + " |",
          "|---|---|" + "---|" * len(idx)]
    for c in CONDS:
        for a in show:
            L.append(f"| {c} | {a} | " + " | ".join(f"{P.metrics(Q, c, a)['silent'][0]:.4f} / {P.metrics(Q, c, a)['coverage']:.4f}" for Q in per_seed) + " |")
    L += ["\n## False handling on unaffected pixels\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a in show:
        L.append(f"| {a} | " + " | ".join(f"{P._rate(D[c]['arms'][a], 'n_unaff_h', 'n_unaff'):.4f}" for c in CONDS) + " |")
    fl = flops_per_frame()
    L.append("\n## Check cost per frame (hand counts, FLOPs)\n")
    L += [f"- {k}: {v if isinstance(v, str) else f'{v:,}'}" for k, v in fl.items()]
    th = cal["thresholds"]
    L.append(f"\nCalibration (frozen procedure, 30 Hz clock, per camera set): k_P2C {th['k_P2C']:.4g}; k_2P1C {th['k_2P1C']:.4g}")
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "hybrid.json"), dict(
        criteria_commit=crit_hash, code_commits=codes, regression_premium=reg_all, criteria=ev,
        metrics={c: {a: P.metrics(D, c, a) for a in ARMS} for c in CONDS}, flops=fl))
    with open(os.path.join(RES, "hybrid.md"), "w") as f:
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
