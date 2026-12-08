"""AF-BB fault-management cycle (criteria/fdi_cycle.yaml): detect, isolate, exclude, monitor, recover, against the
frozen soft-weighting arbiter (REPORT_ARBITER.md), on the arbiter confirmation's seeds.

Setup as the arbiter confirmation (usecases/arbiter.py, gate.py, reused unchanged): cameras A, B, C, no confidence
outputs, drop-invalid fusion, triple collocation (TC) on 8x8 regions, change-triggered CNN scheduling on 8x8 tiles.

fdi-cycle, per 8x8 region:
  nominal     camera A alone (the arbiter's default)
  detect/isolate  A: v_A > k_arb v_B and v_A > k_arb v_C (the arbiter's statistic and k); B, C: the same statistic on
              variances normalised by each camera's healthy TC level, n_X = v_X / v_X,ref, with factor k_bc
              (calibrated like k_arb). Several candidates: the largest normalised variance. One camera excluded at a time.
  exclude     inverse-variance fusion of the two remaining cameras (TC estimates; drop-invalid; if neither is valid
              at a pixel, the excluded camera's value)
  monitor     the remaining pair's normalised disagreement d_YZ / (ref_Y + ref_Z) > tau_YZ -> "degraded" flag; output
              the remaining camera with the lower TC variance (if invalid at a pixel: the other, then the excluded one)
  recover     readmit the excluded camera after P = 10 consecutive frames without its isolation condition

Run:  python3 -m usecases.fdi --calibrate
      python3 -m usecases.fdi --run --jobs i:cond,i:cond,...
      python3 -m usecases.fdi --combine
      --dry (with --trials): smoke test / regression check; prints timing and the arbiter regression check only.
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

from usecases import arbiter as K  # noqa: E402
from usecases import blackbox as X  # noqa: E402
from usecases import blackbox2 as Y  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = G.H, G.W, G.NY, G.NX, G.CAMS
LEVEL = G.LEVEL
P_READMIT = 10
EVAL_FROM = K.EVAL_FROM                           # RMSE over frames 10-39
_ONES = np.ones((H, W))
PAIRS = {"A": ("B", "C"), "B": ("A", "C"), "C": ("A", "B")}      # excluded camera -> remaining pair
PKEY = {("A", "B"): "ab", ("A", "C"): "ac", ("B", "C"): "bc"}
# condition -> (faults {cam: level map}, sunlight on A or None, fault frames [start, end), intermittent cameras)
CONDS = {
    "healthy": ({}, None, (10, 30), ()),
    "silent_A": ({"A": LEVEL * _ONES}, None, (10, 30), ()),
    "sun_A": ({}, (LEVEL, "right_half"), (10, 30), ()),
    "silent_B": ({"B": LEVEL * _ONES}, None, (10, 30), ()),
    "silent_C": ({"C": LEVEL * _ONES}, None, (10, 30), ()),
    "two_faults": ({"A": LEVEL * S.LEFT_THIRD, "B": LEVEL * S.GRAD_RIGHT}, None, (10, 30), ()),
    "double_same_region": ({"A": LEVEL * S.LEFT_THIRD, "B": LEVEL * S.LEFT_THIRD}, None, (10, 30), ()),
    "intermittent_A": ({"A": LEVEL * _ONES}, None, (10, 30), ("A",)),
    "recovery": ({"A": LEVEL * _ONES}, None, (10, 20), ()),
}
SHARED = ["healthy", "silent_A", "sun_A", "silent_B", "silent_C", "two_faults"]    # identical to the arbiter confirmation
SINGLE = {"silent_A": "A", "sun_A": "A", "silent_B": "B", "silent_C": "C", "intermittent_A": "A", "recovery": "A"}
FAULTED = [c for c in CONDS if c != "healthy"]
ARMS = ["arbiter", "fdi"]
D_CRIT = os.path.join(ROOT, "criteria", "fdi_cycle.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "fdi_calibration.json")


# --- sensors ---------------------------------------------------------------------------------------------------

def frame(cond, k, truths, rng, pose_a_est, on_sched):
    """gate.frame (same noise model, same random draws in the same order) with fault windows per condition, an
    intermittent A fault, and the fault pixel masks in A's view. -> m, valid, fault pixels {cam}."""
    faults, sun, (f0, f1), inter = CONDS[cond]
    Tc = truths["A"][0].shape[0]
    active = f0 <= k < f1
    z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS}
    pe, ye, pie = pose_a_est
    m, valid, fpix = {}, {}, {}
    for c in CAMS:
        smap = (faults[c] if (c in faults and active) else np.zeros((H, W)))[None]
        if c in inter and active:
            smap = smap * on_sched[:, k][:, None, None]
        s_now, reg = (sun[0], S.REGION[sun[1]]) if (sun and c == "A" and active) else (0.0, S.REGION["none"])
        mc, stdc = X.sense_cam(*truths[c], X.BASE[c], s_now, reg, smap, z[c])
        fp = np.broadcast_to((smap > 0) | (reg & (s_now > 0))[None], (Tc, H, W))
        if c == "A":
            m[c], valid[c], fpix[c] = mc, np.ones((Tc, H, W), bool), fp.copy()
            continue
        pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], c) for i in range(Tc)]), ye, pie)
        r, _, ok, f2 = S.reproject(mc, stdc, pose_c, pose_a_est, fp.astype(float))
        m[c] = np.where(ok, r, m["A"]); valid[c] = ok; fpix[c] = np.where(ok, f2, 0.0) > 0.5
    return m, valid, fpix


# --- the fault-management cycle ----------------------------------------------------------------------------------

def candidates(v, ref, k_arb, k_bc):
    """Isolation candidate per region: 0 = A, 1 = B, 2 = C, -1 = none."""
    n = {c: v[c] / ref[c] for c in CAMS}
    iso = {"A": (v["A"] > k_arb * v["B"]) & (v["A"] > k_arb * v["C"]),
           "B": (n["B"] > k_bc * n["A"]) & (n["B"] > k_bc * n["C"]),
           "C": (n["C"] > k_bc * n["A"]) & (n["C"] > k_bc * n["B"])}
    score = np.stack([np.where(iso[c], n[c], -np.inf) for c in CAMS])
    return np.where(np.isfinite(score).any(0), score.argmax(0), -1), iso


class FDI:
    def __init__(self, shape, th):
        self.excl = np.full(shape, -1)
        self.cnt = np.zeros(shape, int)
        self.th = th

    def step(self, m, valid, v, d):
        """v: TC variances per region; d: pairwise EWMAs {"ab", "ac", "bc"} per region.
        -> fused, CNN noise input, excluded camera per region (after this frame's update), degraded flag."""
        th, ref = self.th, self.th["tc_ref"]
        cand, iso = candidates(v, ref, th["k_arb"], th["k_bc"])
        still = np.zeros(self.excl.shape, bool)
        for j, c in enumerate(CAMS):
            still |= (self.excl == j) & iso[c]
        self.cnt = np.where(self.excl >= 0, np.where(still, 0, self.cnt + 1), 0)
        readmit = (self.excl >= 0) & (self.cnt >= P_READMIT)
        self.excl = np.where(readmit, -1, self.excl)
        self.cnt = np.where(readmit, 0, self.cnt)
        new = (self.excl < 0) & (cand >= 0)
        self.excl = np.where(new, cand, self.excl)
        self.cnt = np.where(new, 0, self.cnt)
        flag = np.zeros(self.excl.shape, bool)
        fused = m["A"].copy()
        sig = np.full(fused.shape, math.sqrt(th["static"]["A"]))
        for j, c in enumerate(CAMS):
            here = self.excl == j
            if not here.any():
                continue
            y, z = PAIRS[c]
            pair_stat = d[PKEY[(y, z)]] / (ref[y] + ref[z])
            deg = here & (pair_stat > th["tau_pair"][PKEY[(y, z)]])
            flag |= deg
            # exclusion: inverse-variance fusion of the remaining pair (drop-invalid; neither valid -> excluded camera)
            py = np.where(valid[y], F.untile(1 / v[y]), 0.0); pz = np.where(valid[z], F.untile(1 / v[z]), 0.0)
            ps = py + pz
            pair = np.where(ps > 0, (py * m[y] + pz * m[z]) / np.where(ps > 0, ps, 1), m[c])
            pair_sig = np.where(ps > 0, np.sqrt(1 / np.where(ps > 0, ps, 1)), math.sqrt(th["static"][c]))
            # degraded: the remaining camera with the lower TC variance (invalid -> the other -> the excluded one)
            first = F.untile((v[y] <= v[z]).astype(float)) > 0
            a_, b_ = np.where(first, 0, 1), np.where(first, 1, 0)
            mm, vv = np.stack([m[y], m[z]]), np.stack([valid[y], valid[z]])
            sv = np.stack([np.full(fused.shape, math.sqrt(th["static"][y])), np.full(fused.shape, math.sqrt(th["static"][z]))])
            pick = lambda arr, idx: np.take_along_axis(arr, idx[None], 0)[0]
            ok1, ok2 = pick(vv, a_), pick(vv, b_)
            single = np.where(ok1, pick(mm, a_), np.where(ok2, pick(mm, b_), m[c]))
            single_sig = np.where(ok1, pick(sv, a_), np.where(ok2, pick(sv, b_), math.sqrt(th["static"][c])))
            hp, dp = F.untile(here.astype(float)) > 0, F.untile(deg.astype(float)) > 0
            fused = np.where(hp, np.where(dp, single, pair), fused)
            sig = np.where(hp, np.where(dp, single_sig, pair_sig), sig)
        return fused, sig, self.excl.copy(), flag


# --- calibration (healthy only, frozen procedure) ------------------------------------------------------------------

def calibrate(seed=31, trials=200):
    """gate.calibrate (k_arb, tau_d, static, tc_ref) unchanged, plus on the same healthy data (static scene, seed 31,
    200 trials, frames k >= 5), each the 99th percentile of the per-frame max over regions (1% per-frame target):
      k_bc: max over X in {B, C} of min over Y != X of n_X / n_Y (normalised TC variances)
      tau_pair[XY]: d_XY / (ref_X + ref_Y) for each pair."""
    th = G.calibrate(seed, trials)
    ref = th["tc_ref"]
    rng = np.random.default_rng(seed)
    tc = X.TripleCollocation()
    kb, tp = [], {"ab": [], "ac": [], "bc": []}
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        truths = {}
        for c in CAMS:
            q = X.cam_pose(pos, yaw, pitch, c)
            truths[c] = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                              T.render(q[None], np.array([yaw]), np.array([pitch]))[:3])
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        m, valid = G.frame({}, None, k, truths, rng, pose)
        v = tc.variances(m)
        if k < 5:
            continue
        n = {c: v[c] / ref[c] for c in CAMS}
        s = np.maximum(np.minimum(n["B"] / n["A"], n["B"] / n["C"]), np.minimum(n["C"] / n["A"], n["C"] / n["B"]))
        kb.append(s.max((1, 2)))
        for key, (x, y) in (("ab", ("A", "B")), ("ac", ("A", "C")), ("bc", ("B", "C"))):
            tp[key].append((tc.ag.est[key].ewma / (ref[x] + ref[y])).max((1, 2)))
    th["k_bc"] = float(np.quantile(np.concatenate(kb), 0.99))
    th["tau_pair"] = {key: float(np.quantile(np.concatenate(x), 0.99)) for key, x in tp.items()}
    return th


# --- one condition ------------------------------------------------------------------------------------------------

def run_condition(cond, net, trials, seed, th, chunk=50):
    faults, sun, (f0, f1), inter = CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {a: dict(sse_trial=np.zeros(trials), sse_edge=np.zeros(trials), sse_int=np.zeros(trials), cnn=np.zeros(NF))
           for a in ARMS}
    npx = dict(edge=np.zeros(trials), int=np.zeros(trials))
    # per region-frame bookkeeping
    st = dict(state=np.zeros((trials, NF, NY, NX), np.int8), sw=np.zeros((trials, NF, NY, NX), bool),
              flag=np.zeros((trials, NF, NY, NX), bool), fault=np.zeros((trials, NF, 3, NY, NX), bool))
    timers = {"tc": 0.0, "arbiter": 0.0, "fdi": 0.0}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        on_sched = S.intermittent_schedule(np.random.default_rng([seed, c0, 3]), Tc) if inter else None
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        tc, fdi = X.TripleCollocation(), FDI((Tc, NY, NX), th)
        prev = {a: None for a in ARMS}
        for k in range(NF):
            truths, _ = G.truths_at("moving", variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid, fpix = frame(cond, k, truths, rng, pose, on_sched)
            t0 = time.perf_counter(); v = tc.variances(m); timers["tc"] += time.perf_counter() - t0
            d = {key: tc.ag.est[key].ewma for key in ("ab", "ac", "bc")}
            t0 = time.perf_counter()
            fa, sa, sw = G.arbiter(m, valid, v, th["k_arb"], th["static"]["A"])
            timers["arbiter"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            ff, sf, excl, flag = fdi.step(m, valid, v, d)
            timers["fdi"] += time.perf_counter() - t0
            st["state"][ti, k] = excl; st["sw"][ti, k] = sw; st["flag"][ti, k] = flag
            for j, c in enumerate(CAMS):
                st["fault"][ti, k, j] = F.tiles(fpix[c], NY, NX).any(-1)
            near = R.dilate(T.edge_mask(depth))
            if k >= EVAL_FROM:
                npx["edge"][ti] += near.sum((1, 2)); npx["int"][ti] += (~near).sum((1, 2))
            for a, f, sg in (("arbiter", fa, sa), ("fdi", ff, sf)):
                dstat = F.tiles(np.abs(f - prev[a]), NY, NX).mean(-1) if prev[a] is not None \
                    else np.full((Tc, NY, NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[a] = f
                out = np.where(F.untile(mask.astype(float)) > 0, S._cnn(net, f, sg), f)
                r = acc[a]
                r["cnn"][k] += float(mask.sum())
                if k >= EVAL_FROM:
                    e2 = (out - depth) ** 2
                    r["sse_trial"][ti] += e2.sum((1, 2))
                    r["sse_edge"][ti] += (e2 * near).sum((1, 2)); r["sse_int"][ti] += (e2 * ~near).sum((1, 2))
    rows = {a: dict(sse_trial=acc[a]["sse_trial"].tolist(), sse_edge=acc[a]["sse_edge"].tolist(),
                    sse_int=acc[a]["sse_int"].tolist(), cnn_per_frame=(acc[a]["cnn"] / trials).tolist()) for a in ARMS}
    return dict(rows=rows, npx_trial=(NF - EVAL_FROM) * H * W, npx_edge=npx["edge"].tolist(), npx_int=npx["int"].tolist(),
                timers_us_per_frame={k_: 1e6 * t / (trials * NF) for k_, t in timers.items()},
                bookkeeping=summarise(cond, st))


def summarise(cond, st):
    """Region-frame counts and per-trial timing from the per-region states (no per-region arrays are saved)."""
    faults, sun, (f0, f1), inter = CONDS[cond]
    state, sw, flag, fault = st["state"], st["sw"], st["flag"], st["fault"]
    n_tr, NF = state.shape[:2]
    out = dict(region_frames=int(state.size), excluded_region_frames=int((state >= 0).sum()),
               switched_region_frames=int(sw.sum()), flagged_region_frames=int(flag.sum()),
               excluded_by_camera={c: int((state == j).sum()) for j, c in enumerate(CAMS)})
    # isolation: region-frames where exactly one camera is faulted
    only = {c: fault[:, :, j] & ~fault[:, :, [i for i in range(3) if i != j]].any(2) for j, c in enumerate(CAMS)}
    out["iso"] = {c: dict(n=int(only[c].sum()), fdi_ok=int((only[c] & (state == j)).sum()),
                          arbiter_ok=int((only[c] & sw).sum()) if c == "A" else None) for j, c in enumerate(CAMS)}
    both = fault[:, :, 0] & fault[:, :, 1]                       # A and B faulted in the same region
    out["double"] = dict(n=int(both.sum()), flagged=int((both & flag).sum()),
                         fdi_excl_A_or_B=int((both & ((state == 0) | (state == 1))).sum()), arbiter_sw=int((both & sw).sum()))
    # timing: frames to isolate (>= 50% of the faulted camera's affected regions) and to readmit
    if cond in SINGLE:
        j = CAMS.index(SINGLE[cond])
        aff = fault[:, :, j]
        iso_f, iso_a, readm_f, readm_a = [], [], [], []
        for t in range(n_tr):
            def first(cond_fn, frames):
                for kk in frames:
                    if cond_fn(kk):
                        return kk
                return None
            fr = range(f0, f1)
            k_f = first(lambda kk: aff[t, kk].sum() > 0 and (aff[t, kk] & (state[t, kk] == j)).sum() >= 0.5 * aff[t, kk].sum(), fr)
            iso_f.append(None if k_f is None else k_f - f0)
            if SINGLE[cond] == "A":
                k_a = first(lambda kk: aff[t, kk].sum() > 0 and (aff[t, kk] & sw[t, kk]).sum() >= 0.5 * aff[t, kk].sum(), fr)
                iso_a.append(None if k_a is None else k_a - f0)
            after = range(f1, NF)
            r_f = first(lambda kk: not (state[t, kk] == j).any(), after)
            readm_f.append(None if r_f is None else r_f - f1)
            if SINGLE[cond] == "A":
                r_a = first(lambda kk: not sw[t, kk].any(), after)
                readm_a.append(None if r_a is None else r_a - f1)
        out["timing"] = dict(isolate_fdi=iso_f, isolate_arbiter=iso_a or None, readmit_fdi=readm_f,
                             readmit_arbiter=readm_a or None, frames_after_end=NF - f1)
    return out


# --- compute estimates ----------------------------------------------------------------------------------------------

def flops_per_frame():
    """Hand counts per frame (64 x 48, 48 regions); one multiply-add = 2 FLOPs. Shared TC estimator as gate.flops_estimate."""
    fl = G.flops_estimate()
    HW, NR = H * W, NY * NX
    tc = fl["triple_collocation"]
    arb = fl["arbiter"]
    fdi = (NR * (3 + 6 + 6 + 4 + 4)                              # normalise, A/B/C isolation tests, candidate, counters
           + NR * 3                                              # pair statistic
           + HW * 8                                              # pair fusion (2 cameras)
           + HW * 4)                                             # degraded single-camera selection
    return {"tc_shared": tc, "arbiter_checks": tc + arb, "fdi_checks": tc + fdi, "cnn_per_tile_interior": fl["cnn_per_tile_interior"]}


# --- runner -------------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = "dry-run" if args.dry else report.criteria_commit(D_CRIT)
    code, dirty = X.code_state()
    if dirty and not args.dry:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    if not args.dry:
        os.makedirs(RES, exist_ok=True)
        report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(D_CRIT)
    torch.set_num_threads(1)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else calibrate()
        cal_code = None
    else:
        crit_hash = report.criteria_commit(D_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th, cal_code = cal["thresholds"], cal["code_commit"]
    jobs = [(int(j.split(":")[0]), j.split(":")[1]) for j in args.jobs.split(",")]
    nets = {}
    for si, cond in jobs:
        sd = crit["seeds"][si]
        if si not in nets:
            nets[si] = F.load_cnn(sd["cnn"])
        t0 = time.time()
        res = run_condition(cond, nets[si], trials, sd["trials"], th)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s", flush=True)          # no metrics printed
        if cond in SHARED and trials in (50, 300):
            ref = json.load(open(os.path.join(RES, f"arbiter_seed{si}_{cond}.json")))
            same = np.array_equal(np.asarray(res["rows"]["arbiter"]["sse_trial"]),
                                  np.asarray(ref["rows"]["arbiter"]["sse_trial"][:trials]))
            res["regression_check_arbiter_identical"] = bool(same)
            if args.dry:
                print(f"  regression check: arbiter per-trial SSE identical to the arbiter confirmation: {same}", flush=True)
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"fdi_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, **res))


# --- pooling, criteria, report tables ---------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"fdi_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        cat = lambda a, key: np.concatenate([np.asarray(d["rows"][a][key]) for d in fs])
        bk = [d["bookkeeping"] for d in fs]
        D[c] = dict(arms={a: {key: cat(a, key) for key in ("sse_trial", "sse_edge", "sse_int")} for a in ARMS},
                    npx_trial=fs[0]["npx_trial"], npx_edge=np.concatenate([np.asarray(d["npx_edge"]) for d in fs]),
                    npx_int=np.concatenate([np.asarray(d["npx_int"]) for d in fs]), n=sum(d["trials"] for d in fs),
                    cnn={a: float(np.mean([np.mean(d["rows"][a]["cnn_per_frame"]) for d in fs])) for a in ARMS},
                    timers={t: float(np.mean([d["timers_us_per_frame"][t] for d in fs])) for t in fs[0]["timers_us_per_frame"]},
                    bk=bk, code=sorted({d["code_commit"] for d in fs}),
                    regression=[d.get("regression_check_arbiter_identical") for d in fs])
    return D


def rmse(D, c, a, key="sse_trial"):
    den = {"sse_trial": D[c]["n"] * D[c]["npx_trial"], "sse_edge": D[c]["npx_edge"].sum(), "sse_int": D[c]["npx_int"].sum()}[key]
    return math.sqrt(D[c]["arms"][a][key].sum() / den)


def ratio(D, c, key="sse_trial"):
    return S.boot_ratio(D[c]["arms"]["fdi"][key], D[c]["arms"]["arbiter"][key])


def bsum(D, c, fn):
    return sum(fn(b) for b in D[c]["bk"])


def timing(D, c, key):
    vals = [x for b in D[c]["bk"] for x in (b["timing"][key] or [])]
    got = [x for x in vals if x is not None]
    return vals, got


def evaluate(D):
    from harness.metrics import wilson
    res = []
    det, ok = [], True
    for c in FAULTED:
        x, lo, hi = ratio(D, c); ok &= x <= 1.0
        det.append(f"{c}: fdi/arbiter {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.0")
    x, lo, hi = ratio(D, "healthy"); ok &= x <= 1.02
    det.append(f"healthy: fdi/arbiter {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.02")
    res.append(dict(id="F1-rmse", passed=bool(ok), detail=det))
    k = bsum(D, "healthy", lambda b: b["excluded_region_frames"]); n = bsum(D, "healthy", lambda b: b["region_frames"])
    p, lo, hi = wilson(k, n)
    res.append(dict(id="F2-false-exclusions", passed=bool(p <= 0.01),
                    detail=[f"healthy: {k} / {n} region-frames excluded = {p:.5f} (95% CI {lo:.5f}-{hi:.5f}) <= 0.01"]))
    k = bsum(D, "double_same_region", lambda b: b["double"]["flagged"]); n = bsum(D, "double_same_region", lambda b: b["double"]["n"])
    p, lo, hi = wilson(k, n)
    det, ok = [f"double_same_region: flagged {k} / {n} affected region-frames = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.9"], p >= 0.9
    for c in CONDS:
        if c == "double_same_region":
            continue
        kf = bsum(D, c, lambda b: b["flagged_region_frames"]); nf = bsum(D, c, lambda b: b["region_frames"])
        q = kf / nf; ok &= q <= 0.01
        det.append(f"{c}: flag false positives {kf} / {nf} = {q:.5f} <= 0.01")
    res.append(dict(id="F3-flag", passed=bool(ok), detail=det))
    vals, got = timing(D, "recovery", "readmit_fdi")
    k = sum(1 for x in vals if x is not None and x <= P_READMIT + 5); n = len(vals)
    p, lo, hi = wilson(k, n)
    res.append(dict(id="F4-recovery", passed=bool(p >= 0.95), detail=[
        f"recovery: A readmitted in every region within {P_READMIT + 5} frames of the fault ending in {k} / {n} trials = "
        f"{p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.95; not readmitted by frame 39 in {n - len(got)}"]))
    x, lo, hi = ratio(D, "intermittent_A")
    res.append(dict(id="F5-intermittent", passed=bool(x <= 1.0),
                    detail=[f"intermittent_A: fdi/arbiter {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.0"]))
    return res


def combine(args):
    from harness import report
    crit = report.load_criteria(D_CRIT)
    crit_hash = report.criteria_commit(D_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    pooled = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    outcome = evaluate(pooled)
    ps_out = [evaluate(P) for P in per_seed]
    conds = list(CONDS)
    codes = sorted({x for c in conds for x in pooled[c]["code"]})
    reg = [x for c in SHARED for x in pooled[c]["regression"]]
    L = [f"# Fault-management cycle vs arbiter (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, "
         f"calibration code {cal['code_commit'][:7]}, {pooled['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         f"Regression check (arbiter arm identical to the arbiter confirmation, shared conditions): {sum(bool(x) for x in reg)} / {len(reg)} files\n",
         "## Criteria (pooled)\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Per seed\n", "| seed | " + " | ".join(o["id"] for o in outcome) + " |", "|---|" + "---|" * len(outcome)]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"| {sd['cnn']} / {sd['trials']} | " + " | ".join("PASS" if o["passed"] else "FAIL" for o in ps) + " |")
    L += ["\n## Per-seed detail\n"]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"- **{sd['cnn']}:** " + "; ".join(f"{o['id']}: {' | '.join(o['detail'])}" for o in ps))
    L += ["\n## RMSE by condition, frames 10-39 (m), pooled\n",
          "| condition | arbiter | fdi | fdi / arbiter (95% CI) | arbiter edge | fdi edge | edge ratio | arbiter interior | fdi interior | interior ratio |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in conds:
        x, lo, hi = ratio(pooled, c); xe, le, he = ratio(pooled, c, "sse_edge"); xi, li, hi_ = ratio(pooled, c, "sse_int")
        L.append(f"| {c} | {rmse(pooled, c, 'arbiter'):.4f} | {rmse(pooled, c, 'fdi'):.4f} | {x:.3f} ({lo:.3f}-{hi:.3f}) | "
                 f"{rmse(pooled, c, 'arbiter', 'sse_edge'):.4f} | {rmse(pooled, c, 'fdi', 'sse_edge'):.4f} | {xe:.3f} ({le:.3f}-{he:.3f}) | "
                 f"{rmse(pooled, c, 'arbiter', 'sse_int'):.4f} | {rmse(pooled, c, 'fdi', 'sse_int'):.4f} | {xi:.3f} ({li:.3f}-{hi_:.3f}) |")
    L += ["\n## Isolation during faults (region-frames where exactly one camera is faulted; pooled)\n",
          "| condition | camera | region-frames | fdi excluded that camera | arbiter switched (A only) |", "|---|---|---|---|---|"]
    for c in FAULTED:
        for cam in CAMS:
            n = bsum(pooled, c, lambda b: b["iso"][cam]["n"])
            if n == 0:
                continue
            kf = bsum(pooled, c, lambda b: b["iso"][cam]["fdi_ok"])
            ka = bsum(pooled, c, lambda b: b["iso"][cam]["arbiter_ok"] or 0) if cam == "A" else None
            L.append(f"| {c} | {cam} | {n} | {kf / n:.4f} | {'-' if ka is None else f'{ka / n:.4f}'} |")
    n = bsum(pooled, "double_same_region", lambda b: b["double"]["n"])
    L.append(f"| double_same_region | A and B | {n} | excluded A or B {bsum(pooled, 'double_same_region', lambda b: b['double']['fdi_excl_A_or_B']) / n:.4f} | "
             f"{bsum(pooled, 'double_same_region', lambda b: b['double']['arbiter_sw']) / n:.4f} |")
    L += ["\n## Timing (frames; per trial, pooled)\n",
          "| condition | frames to isolate: fdi median / 90th pct / never | arbiter (A faults) | frames to readmit after the fault ends: fdi median / 90th pct / not by frame 39 | arbiter (switch back) |",
          "|---|---|---|---|---|"]
    def desc(vals):
        if not vals:
            return "-"
        got = [x for x in vals if x is not None]
        if not got:
            return f"- / - / {len(vals)}"
        return f"{np.median(got):.0f} / {np.percentile(got, 90):.0f} / {len(vals) - len(got)}"
    for c in SINGLE:
        L.append(f"| {c} | {desc(timing(pooled, c, 'isolate_fdi')[0])} | {desc(timing(pooled, c, 'isolate_arbiter')[0])} | "
                 f"{desc(timing(pooled, c, 'readmit_fdi')[0])} (of {pooled[c]['bk'][0]['timing']['frames_after_end']} frames after) | "
                 f"{desc(timing(pooled, c, 'readmit_arbiter')[0])} |")
    L += ["\n## Exclusions, switches and flags (share of region-frames, all frames; pooled)\n",
          "| condition | fdi excluded (A / B / C) | arbiter switched | fdi flagged |", "|---|---|---|---|"]
    for c in conds:
        n = bsum(pooled, c, lambda b: b["region_frames"])
        ex = [bsum(pooled, c, lambda b, cam=cam: b["excluded_by_camera"][cam]) / n for cam in CAMS]
        L.append(f"| {c} | {ex[0]:.4f} / {ex[1]:.4f} / {ex[2]:.4f} | {bsum(pooled, c, lambda b: b['switched_region_frames']) / n:.4f} | "
                 f"{bsum(pooled, c, lambda b: b['flagged_region_frames']) / n:.5f} |")
    fl = flops_per_frame()
    L += ["\n## Compute\n", f"Estimated FLOPs per frame of the checks: arbiter {fl['arbiter_checks']:,}; fdi-cycle {fl['fdi_checks']:,} "
          f"(shared TC estimator {fl['tc_shared']:,}; one CNN tile {fl['cnn_per_tile_interior']:,}).",
          "\nCNN tiles per frame (change-triggered, mean over frames 0-39): " + "; ".join(
              f"{c} arbiter {pooled[c]['cnn']['arbiter']:.2f} / fdi {pooled[c]['cnn']['fdi']:.2f}" for c in conds),
          "\nWall-clock (us per frame per trial, numpy, secondary): " + ", ".join(
              f"{t} {pooled['healthy']['timers'][t]:.0f}" for t in pooled["healthy"]["timers"])]
    th = cal["thresholds"]
    L += ["\n## Calibration (healthy static, seed 31, 200 trials)\n",
          f"k_arb {th['k_arb']:.4g}; k_bc {th['k_bc']:.4g}; tau_pair " + ", ".join(f"{k_} {v_:.4g}" for k_, v_ in th["tau_pair"].items()) +
          f"; tau_d {th['tau_d']:.4g} m"]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "fdi.json"), dict(criteria_commit=crit_hash, code_commits=codes, calibration=cal,
                                                     outcome=outcome, per_seed=ps_out, regression=reg,
                                                     rmse={c: {a: rmse(pooled, c, a) for a in ARMS} for c in conds}))
    with open(os.path.join(RES, "fdi.md"), "w") as f:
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
