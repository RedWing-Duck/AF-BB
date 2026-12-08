"""AF-BB Phase B: black-box sensors with no confidence output (criteria/agree_blackbox.yaml).

Three ToF cameras: A (reference view), B 5 cm to A's left and C 5 cm to A's right (same orientation), each
rendered from its own pose, B and C reprojected into A's view with tof_twosensor.reproject (RA1 leak filter;
invalid pixels take A's value, as in the realism study). No amplitude or ambient reaches any method: fusion
sees depth only. Every fault is silent. Scheduling as Phase A: change-triggered on the method's own fused
image, CNN on 24 of 48 tiles, fused raw depth on skipped tiles; the CNN's noise input is each method's own
estimate of its fused noise (it has no amplitude image).

Run:  python3 -m usecases.blackbox --first-pass --conds c1,c2,...     (one process per condition group)
      python3 -m usecases.blackbox --combine                          (criteria, results/blackbox_first_pass.{json,md})
      --dry (with --trials, --cnn-override): smoke test; prints timing only, saves nothing.
"""

import json
import math
import os
import sys
import time
import warnings

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX = S.H, S.W, S.NY, S.NX
CAMS = ("A", "B", "C")
OFFSET = {"A": np.zeros(3), "B": np.array([0.0, 0.05, 0.0]), "C": np.array([0.0, -0.05, 0.0])}
BASE = {"A": 1.0, "B": 2.0, "C": 1.5}             # healthy noise, x camera A's model noise
LEVEL = 16.0                                       # moderate level (x K_N / amplitude; sunlight s)
METHODS = ["equal", "static", "agree-2", "grubbs-2", "tc-3", "oracle"]
N_CAMS = {"equal": 3, "static": 3, "agree-2": 2, "grubbs-2": 2, "tc-3": 3, "oracle": 3}
_ONES = np.ones((H, W))
# condition -> {camera: (silent level map in that camera's own image, intermittent)}, sunlight on A (s, region)
CONDS = {
    "healthy": ({}, None),
    "silent_A": ({"A": (LEVEL * _ONES, False)}, None),
    "silent_B": ({"B": (LEVEL * _ONES, False)}, None),
    "silent_C": ({"C": (LEVEL * _ONES, False)}, None),
    "sun_A": ({}, (LEVEL, "right_half")),
    "intermittent_B": ({"B": (LEVEL * _ONES, True)}, None),
    "two_faults": ({"A": (LEVEL * S.LEFT_THIRD, False), "B": (LEVEL * S.GRAD_RIGHT, False)}, None),
}
SINGLE = {"silent_A": "A", "silent_B": "B", "silent_C": "C", "sun_A": "A", "intermittent_B": "B"}
B_CRIT = os.path.join(ROOT, "criteria", "agree_blackbox.yaml")
RES = os.path.join(ROOT, "results")


# --- sensors -----------------------------------------------------------------------------------------

def cam_pose(pos, yaw, pitch, cam):
    R = T.rot(np.atleast_1d(yaw), np.atleast_1d(pitch))
    return pos + np.einsum("bij,j->bi", R, OFFSET[cam]).reshape(np.shape(pos))


def truth_cam(kind, variants, k, cam):
    pos, yaw, pitch = F.path_pose(k)
    p = cam_pose(pos, yaw, pitch, cam)
    return [tuple(x[0] for x in T.render(p[None], np.array([yaw]), np.array([pitch]),
                                         boxes=S.chair_boxes(kind, v, k)))[:3] for v in variants]


def sense_cam(depth, cos_inc, alb, base, sun_s, sun_region, silent_map, z):
    """Measured depth and TRUE noise std (never shown to the methods except the oracle)."""
    A = T.amplitude(depth, cos_inc, alb)
    amb = np.where(sun_region, sun_s ** 2, 0.0)
    std = np.sqrt((base * T.noise_std(A)) ** 2 + (T.K_N * np.sqrt(amb) / np.maximum(A, 1e-6)) ** 2
                  + (silent_map * T.K_N / np.maximum(A, 1e-6)) ** 2)
    return np.clip(depth + std * z, 0.05, F.DEPTH_MAX), std


def intermittent_schedule(rng, Tc):
    return S.intermittent_schedule(rng, Tc)


def frame(cond, k, truths, rng, on_sched, pose_a_est):
    """All three cameras for one frame, in A's view. truths: {cam: (depth, cos, alb)} from each camera's own pose.
    -> m {cam: depth}, std {cam: true std, inf where invalid}, fault pixel masks {cam}, valid {cam}."""
    faults, sun = CONDS[cond]
    Tc = truths["A"][0].shape[0]
    active = T.ONSET <= k < T.ONSET + T.DURATION
    z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS}
    pe, ye, pie = pose_a_est
    m, sd, fpix, valid = {}, {}, {}, {}
    for c in CAMS:
        smap = np.zeros((1, H, W))
        if c in faults and active:
            lvl, inter = faults[c]
            on = on_sched[:, k] if inter else np.ones(Tc, bool)
            smap = lvl[None] * on[:, None, None]
        s_now, reg = (sun[0], S.REGION[sun[1]]) if (sun and c == "A" and active) else (0.0, S.REGION["none"])
        mc, stdc = sense_cam(*truths[c], BASE[c], s_now, reg, smap, z[c])
        fc = np.broadcast_to((smap > 0) | (reg & (s_now > 0))[None], (Tc, H, W)).astype(float)
        if c == "A":
            m[c], sd[c], fpix[c], valid[c] = mc, stdc, fc > 0.5, np.ones((Tc, H, W), bool)
            continue
        pose_c = (np.stack([cam_pose(pe[i], ye[i], pie[i], c) for i in range(Tc)]), ye, pie)
        r, e, ok, f2 = S.reproject(mc, stdc, pose_c, pose_a_est, fc)
        m[c] = np.where(ok, r, m["A"]); sd[c] = np.where(ok, e, np.inf)
        fpix[c] = np.where(ok, f2, 0.0) > 0.5; valid[c] = ok
    return m, sd, fpix, valid


# --- fusion methods (depth only, except the oracle) -----------------------------------------------------

class TripleCollocation:
    """Each camera's error variance from the three pairwise difference variances (triple collocation):
    v_A = (d_AB + d_AC - d_BC) / 2, etc., where d_XY is the per-tile winsorized EWMA of (X - Y)^2 from the
    same estimator and windows as Agreement (Agreement._update: tof_followup.Relay, first frame = tile mean).
    Floored at 1e-6; per-tile inverse-variance weights over the three cameras."""

    def __init__(self):
        self.ag = S.Agreement()                        # only its _update (the EWMA estimator) is used

    def variances(self, m):
        d_ab = self.ag._update("ab", m["A"] - m["B"])
        d_ac = self.ag._update("ac", m["A"] - m["C"])
        d_bc = self.ag._update("bc", m["B"] - m["C"])
        v = {"A": (d_ab + d_ac - d_bc) / 2, "B": (d_ab + d_bc - d_ac) / 2, "C": (d_ac + d_bc - d_ab) / 2}
        return {c: np.maximum(x, 1e-6) for c, x in v.items()}

    def step(self, m):
        v = self.variances(m)
        p = {c: 1 / v[c] for c in CAMS}
        ps = sum(p.values())
        fused = sum(F.untile(p[c] / ps) * m[c] for c in CAMS)
        return fused, np.sqrt(F.untile(1 / ps)), v


def fuse_fixed(m, var):
    """Per-pixel or scalar inverse-variance weights from fixed variances var {cam}."""
    p = {c: 1 / var[c] for c in CAMS}
    ps = sum(p.values())
    return sum(p[c] / ps * m[c] for c in CAMS), np.sqrt(1 / ps)


# --- calibration (healthy data only, frozen procedure) --------------------------------------------------

def calibrate(seed=31, trials=200):
    """Healthy run, seed 31, 200 trials, frames k >= 5, no chair (the map only):
    static[c] = mean squared error of camera c vs A's truth, in A's view, over all pixels (B, C: after
    reprojection, invalid pixels excluded) -> the static-calibration variances;
    tc_ref[c] = mean over tiles and frames of triple collocation's v_c -> the healthy level used to name the
    faulted camera (B3)."""
    rng = np.random.default_rng(seed)
    tc = TripleCollocation()
    se = {c: 0.0 for c in CAMS}; n = {c: 0 for c in CAMS}
    vsum = {c: 0.0 for c in CAMS}; vn = 0
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        truths = {}
        for c in CAMS:
            p = cam_pose(pos, yaw, pitch, c)
            truths[c] = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                              T.render(p[None], np.array([yaw]), np.array([pitch]))[:3])
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        m, sd, _, valid = frame("healthy", k, truths, rng, None, pose)
        v = tc.variances(m)
        if k >= 5:
            for c in CAMS:
                e2 = (m[c] - truths["A"][0]) ** 2
                se[c] += float(e2[valid[c]].sum()); n[c] += int(valid[c].sum())
                vsum[c] += float(v[c].sum())
            vn += v["A"].size
    return {c: se[c] / n[c] for c in CAMS}, {c: vsum[c] / vn for c in CAMS}


# --- one condition -------------------------------------------------------------------------------------

def run_condition(cond, net, trials, seed, static, tc_ref, chunk=50):
    kind = "slow"
    variants = S.chair_variants(kind, seed)
    NF = T.N_FRAMES
    acc = {m: dict(sse=0.0, npx=0, sse_trial=np.zeros(trials), chair_miss=np.zeros(trials, bool), cpu=0.0,
                   wmin=[]) for m in METHODS}
    ident = dict(n=0, ok=0, named={c: 0 for c in CAMS})
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        on_sched = intermittent_schedule(np.random.default_rng([seed, c0, 3]), Tc)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        ag, gr, tc = S.Agreement(), S.GrubbsFusion(), TripleCollocation()
        prev = {m: None for m in METHODS}
        for k in range(NF):
            pos, yaw, pitch = F.path_pose(k)
            rend = S.truth(kind, variants, k)
            depth, _, _, obj = (np.stack([r[j] for r in rend])[row_var] for j in range(4))
            truths = {"A": tuple(np.stack([r[j] for r in rend])[row_var] for j in range(3))}
            for c in ("B", "C"):
                tb = truth_cam(kind, variants, k, c)
                truths[c] = tuple(np.stack([r[j] for r in tb])[row_var] for j in range(3))
            pose_now = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                        pitch + T.POSE_ANG * rng.standard_normal(Tc))
            active = T.ONSET <= k < T.ONSET + T.DURATION
            m, sd, fpix, valid = frame(cond, k, truths, rng, on_sched, pose_now)
            fused, sig = {}, {}
            t0 = time.perf_counter()
            fused["equal"] = (m["A"] + m["B"] + m["C"]) / 3
            sig["equal"] = np.full((Tc, H, W), math.sqrt(sum(static.values())) / 3)
            acc["equal"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["static"], s_ = fuse_fixed(m, static); sig["static"] = np.full((Tc, H, W), s_)
            acc["static"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["agree-2"], sig["agree-2"], _ = ag.step(m["A"], m["B"], pose_now)
            acc["agree-2"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["grubbs-2"], sig["grubbs-2"], _ = gr.step(m["A"], m["B"], pose_now)
            acc["grubbs-2"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["tc-3"], sig["tc-3"], v = tc.step(m)
            acc["tc-3"]["cpu"] += time.perf_counter() - t0
            fused["oracle"], sig["oracle"] = fuse_fixed(m, {c: sd[c] ** 2 for c in CAMS})
            if active and cond in SINGLE:                # B3: which camera does triple collocation name?
                fc = SINGLE[cond]
                truth_t = F.tiles(fpix[fc], NY, NX).any(-1)
                others = [c for c in CAMS if c != fc]
                only = truth_t & ~F.tiles(fpix[others[0]], NY, NX).any(-1) & ~F.tiles(fpix[others[1]], NY, NX).any(-1)
                rel = np.stack([v[c] / tc_ref[c] for c in CAMS])            # (3, Tc, NY, NX)
                named = rel.argmax(0)
                ident["n"] += int(only.sum()); ident["ok"] += int((only & (named == CAMS.index(fc))).sum())
                for j, c in enumerate(CAMS):
                    ident["named"][c] += int((only & (named == j)).sum())
            chair_px = obj == S.CHAIR
            n_chair = chair_px.sum((1, 2))
            for meth in METHODS:
                with torch.no_grad():
                    cnn = S._cnn(net, fused[meth], sig[meth])
                mask = S.sched_change(fused[meth], prev[meth], k)
                prev[meth] = fused[meth]
                out = np.where(F.untile(mask.astype(float)) > 0, cnn, fused[meth])
                e = np.abs(out - depth)
                a = acc[meth]
                if active:
                    a["sse"] += float((e ** 2).sum()); a["npx"] += e.size
                    a["sse_trial"][ti] += (e ** 2).sum((1, 2))
                with np.errstate(all="ignore"):
                    med = np.nanmedian(np.where(chair_px, e, np.nan).reshape(Tc, -1), 1)
                a["chair_miss"][ti] |= (n_chair >= 20) & (med > T.DETECT_TOL)
    rows = []
    for meth in METHODS:
        a = acc[meth]
        rows.append(dict(method=meth, n=trials, sse=a["sse"], npx=a["npx"], sse_trial=a["sse_trial"].tolist(),
                         npx_trial=T.DURATION * H * W, chair_miss_k=int(a["chair_miss"].sum()),
                         cpu_us=1e6 * a["cpu"] / (trials * NF)))
    return rows, ident


# --- runner, criteria --------------------------------------------------------------------------------------

def code_state():
    from harness import report
    dirty = report.git("status", "--porcelain", "usecases", "harness", cwd=ROOT)
    return report.git("rev-parse", "HEAD", cwd=ROOT), bool(dirty)


def first_pass(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(B_CRIT)
    torch.set_num_threads(1)
    sd = crit["seed"]
    code, dirty = code_state()
    if args.dry:
        crit_hash, cnn_seed = "dry-run", args.cnn_override or sd["cnn"]
    else:
        crit_hash, cnn_seed = report.criteria_commit(B_CRIT), sd["cnn"]
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    net = F.load_cnn(cnn_seed)
    t0 = time.time()
    static, tc_ref = calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)          # values saved, not printed
    trials = args.trials or crit["trials"]
    conds = args.conds.split(",") if args.conds else list(CONDS)
    for cond in conds:
        t0 = time.time()
        rows, ident = run_condition(cond, net, trials, sd["trials"], static, tc_ref)
        print(f"{cond}: {time.time() - t0:.0f} s", flush=True)            # no metrics printed
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"blackbox_first_pass_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, static=static,
                             tc_ref=tc_ref, condition=cond, rows=rows, ident=ident))


def evaluate(D):
    """D: {cond: {"rows": {method: row}, "ident": ...}} -> criteria list."""
    def r(c, a, b):
        return S.boot_ratio(np.asarray(D[c]["rows"][a]["sse_trial"]), np.asarray(D[c]["rows"][b]["sse_trial"]))
    res = []

    def crit(cid, pairs):
        det, ok = [], True
        for c, a, b, thr in pairs:
            x, lo, hi = r(c, a, b); ok &= x <= thr
            det.append(f"{c}: {a}/{b} {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= {thr}")
        res.append(dict(id=cid, passed=bool(ok), detail=det))
    faulted = [c for c in CONDS if c != "healthy"]
    crit("B1-faults", [(c, "tc-3", b, 0.8) for c in faulted for b in ("equal", "static")])
    crit("B2-healthy", [("healthy", "tc-3", "static", 1.05)])
    from harness.metrics import wilson
    n = sum(D[c]["ident"]["n"] for c in SINGLE); k = sum(D[c]["ident"]["ok"] for c in SINGLE)
    p, lo, hi = wilson(k, n)
    det = [f"pooled over {', '.join(SINGLE)}: {k} / {n} = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.9"]
    for c in SINGLE:
        i = D[c]["ident"]; q = wilson(i["ok"], i["n"])
        det.append(f"(reported) {c}: {i['ok']} / {i['n']} = {q[0]:.3f}; named A/B/C {i['named']['A']}/{i['named']['B']}/{i['named']['C']}")
    res.append(dict(id="B3-identify", passed=bool(p >= 0.9), detail=det))
    crit("B4-two-faults", [("two_faults", "tc-3", "agree-2", 1.0)])
    crit("B5-vs-oracle", [(c, "tc-3", "oracle", 1.2) for c in CONDS])
    return res


def combine(args):
    from harness import report
    crit_hash = report.criteria_commit(B_CRIT)
    D = {}
    for c in CONDS:
        d = json.load(open(os.path.join(RES, f"blackbox_first_pass_{c}.json")))
        assert d["criteria_commit"] == crit_hash, "a condition ran under different criteria"
        D[c] = dict(rows={r["method"]: r for r in d["rows"]}, ident=d["ident"], code=d["code_commit"],
                    static=d["static"], tc_ref=d["tc_ref"])
    outcome = evaluate(D)
    L = [f"# Phase B first-pass results (criteria {crit_hash[:7]}, code "
         f"{', '.join(sorted({D[c]['code'][:7] for c in CONDS}))}, {D['healthy']['rows']['tc-3']['n']} trials per condition)\n",
         "## Pre-registered criteria\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    rm = lambda c, m: math.sqrt(D[c]["rows"][m]["sse"] / D[c]["rows"][m]["npx"])
    L += ["\n## Per-pixel RMSE, frames 10-29 (m)\n", "| method | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{rm(c, m):.4f}" for c in CONDS) + " |")
    L += ["\n## RMSE ratios (paired bootstrap 95% CI over trials)\n", "| ratio | " + " | ".join(CONDS) + " |",
          "|---|" + "---|" * len(CONDS)]
    for a, b in (("tc-3", "equal"), ("tc-3", "static"), ("tc-3", "agree-2"), ("tc-3", "grubbs-2"), ("tc-3", "oracle"),
                 ("agree-2", "grubbs-2"), ("agree-2", "static"), ("static", "equal"), ("oracle", "static")):
        cells = []
        for c in CONDS:
            x, lo, hi = S.boot_ratio(np.asarray(D[c]["rows"][a]["sse_trial"]), np.asarray(D[c]["rows"][b]["sse_trial"]))
            cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {b} | " + " | ".join(cells) + " |")
    L += ["\n## Chair misses (trials)\n", "| method | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{D[c]['rows'][m]['chair_miss_k']} / {D[c]['rows'][m]['n']}" for c in CONDS) + " |")
    L += ["\n## Calibration (healthy, seed 31, 200 trials)\n",
          "static variances (m^2): " + ", ".join(f"{c} {D['healthy']['static'][c]:.3g}" for c in CAMS),
          "\ntriple-collocation healthy levels (m^2): " + ", ".join(f"{c} {D['healthy']['tc_ref'][c]:.3g}" for c in CAMS)]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "blackbox_first_pass.json"),
                dict(criteria_commit=crit_hash, code_commits=sorted({D[c]["code"] for c in CONDS}), criteria=outcome,
                     rmse={c: {m: rm(c, m) for m in METHODS} for c in CONDS},
                     ident={c: D[c]["ident"] for c in CONDS}, static=D["healthy"]["static"], tc_ref=D["healthy"]["tc_ref"]))
    with open(os.path.join(RES, "blackbox_first_pass.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-pass", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--conds", default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.first_pass:
        return first_pass(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
