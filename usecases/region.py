"""AF-BB arbiter region-size sensitivity (criteria/arbiter_region.yaml). Exploratory; not a confirmation.

Frozen arbiter (usecases/gate.py, REPORT_ARBITER.md) with ONLY its decision region changed:
  fixed tiles 4x4, 8x8 (the confirmed design), 16x16; sliding windows 3x3, 5x5, 9x9 (a decision per pixel from
  the window centred on it; samples outside the image are ignored).
Every region size uses the frozen triple-collocation (TC) estimator: per region and camera pair, the winsorized
EWMA of (X - Y)^2 of tof_followup.Relay (cap = CLIP x the region's EWMA, burst rule scaled to the region's sample
count, per-frame rate a_n = 1 - (1 - ALPHA)^64 for every size, first frame = the region mean). Switch factor k is
recalibrated per arm with the frozen procedure. CNN scheduling: change-triggered on 8x8 tiles with the frozen
tau_d for every arm. Add-on arms (on 8x8 and 3x3): edge-masked, startup-baseline, both.

Run:  python3 -m usecases.region --calibrate                                 (once; results/region_calibration.json)
      python3 -m usecases.region --run --seed-index I --conds c1,c2,...
      python3 -m usecases.region --combine
      --dry (with --trials): smoke test / regression check; prints timing (and the 8x8 regression check) only.
"""

import json
import math
import os
import sys
import time
import warnings

import numpy as np
import torch
from numpy.lib.stride_tricks import sliding_window_view

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import arbiter as K  # noqa: E402
from usecases import blackbox as X  # noqa: E402
from usecases import blackbox2 as Y  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, CAMS = G.H, G.W, G.CAMS
PAIRS = (("A", "B"), ("A", "C"), ("B", "C"))
A_N = 1 - (1 - F.ALPHA) ** (T.TILE * T.TILE)     # the relay's per-frame EWMA rate, the same for every size
CONDS = K.CONDS                                  # healthy, silent_A, sun_A, silent_B, silent_C, two_faults (+ moving chair)
EVAL_FROM = K.EVAL_FROM                          # RMSE over frames 10-39
ONSET, ONSET_FRAMES = T.ONSET, 3                 # onset leak: frames 10, 11, 12
STARTUP = (0, T.ONSET)                           # startup baseline: frames 0-9 (before the earliest fault onset, 10)
EDGE_PX = 2
MAIN = ["tile4", "tile8", "tile16", "win3", "win5", "win9"]
ADDON = ["tile8+edge", "tile8+startup", "tile8+edge+startup", "win3+edge", "win3+startup", "win3+edge+startup"]
ARMS = MAIN + ADDON
R_CRIT = os.path.join(ROOT, "criteria", "arbiter_region.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "region_calibration.json")


def parse(arm):
    base, *mods = arm.split("+")
    kind, size = ("tile", int(base[4:])) if base.startswith("tile") else ("win", int(base[3:]))
    return kind, size, "edge" in mods, "startup" in mods


# --- regions --------------------------------------------------------------------------------------------------

def samples(x, kind, s):
    """(B, H, W) -> per-region samples: tiles (B, H/s, W/s, s*s); windows (B, H, W, s*s), NaN outside the image."""
    if kind == "tile":
        return F.tiles(x, H // s, W // s)
    p = s // 2
    xp = np.pad(x, ((0, 0), (p, p), (p, p)), constant_values=np.nan)
    return sliding_window_view(xp, (s, s), axis=(1, 2)).reshape(x.shape + (s * s,))


def to_pixels(r, kind, s):
    return np.repeat(np.repeat(r, s, 1), s, 2) if kind == "tile" else r


class RegionEWMA:
    """The frozen winsorized EWMA of tof_followup.Relay for one camera pair, on any region set. Without a mask on
    8x8 tiles it performs exactly Agreement._update's arithmetic (unit-tested). With a sample mask, only unmasked
    samples count; a region with fewer than half of its in-image samples unmasked holds its EWMA (hold = True)."""

    def __init__(self, kind, s):
        self.kind, self.s, self.ewma = kind, s, None

    def update(self, r2img, mask=None):
        r2 = samples(r2img, self.kind, self.s)
        if mask is None and self.kind == "tile":
            if self.ewma is None:
                self.ewma = r2.mean(-1)
            else:
                n = r2.shape[-1]
                cap = F.CLIP * self.ewma[..., None]
                burst = (r2 > cap).sum(-1) > F.BURST * n / (T.TILE * T.TILE)
                r2c = np.where(burst[..., None], r2, np.minimum(r2, cap))
                self.ewma = (1 - A_N) * self.ewma + A_N * r2c.mean(-1)
            return np.zeros(self.ewma.shape, bool)
        inimg = ~np.isnan(r2)
        ok = inimg if mask is None else inimg & samples(mask.astype(float), self.kind, self.s).astype(bool)
        n_ok, n_in = ok.sum(-1), inimg.sum(-1)
        hold = (n_ok < 0.5 * n_in) if mask is not None else np.zeros(n_ok.shape, bool)
        r2z = np.where(ok, r2, 0.0)
        if self.ewma is None:
            use = np.where(hold[..., None], inimg, ok)            # frame 0: all in-image samples where too few remain
            self.ewma = np.where(use, np.nan_to_num(r2), 0.0).sum(-1) / np.maximum(use.sum(-1), 1)
            return np.zeros(hold.shape, bool)
        cap = F.CLIP * self.ewma[..., None]
        burst = (ok & (r2z > cap)).sum(-1) > F.BURST * n_ok / (T.TILE * T.TILE)
        r2c = np.where(burst[..., None], r2z, np.minimum(r2z, cap)) * ok
        new = (1 - A_N) * self.ewma + A_N * r2c.sum(-1) / np.maximum(n_ok, 1)
        self.ewma = np.where(hold, self.ewma, new)
        return hold


def edge_exclusion(m, valid, tau_e):
    """Pixels within EDGE_PX px of an edge of the per-pixel median of the three cameras' reprojected depth (invalid
    B/C pixels left out of the median); edge = max 4-neighbour |difference| > tau_e."""
    st = np.stack([m["A"], np.where(valid["B"], m["B"], np.nan), np.where(valid["C"], m["C"], np.nan)])
    med = np.nanmedian(st, 0)
    return dilate(neighbour_gradient(med) > tau_e)


def neighbour_gradient(d):
    p = np.pad(d, ((0, 0), (1, 1), (1, 1)), mode="edge")
    c = p[:, 1:-1, 1:-1]
    return np.max(np.stack([np.abs(c - p[:, :-2, 1:-1]), np.abs(c - p[:, 2:, 1:-1]),
                            np.abs(c - p[:, 1:-1, :-2]), np.abs(c - p[:, 1:-1, 2:])]), 0)


def dilate(mask, r=EDGE_PX):
    x = mask.astype(float)
    for _ in range(r):
        x = T._minmax3(x, np.maximum)
    return x > 0.5


class Arm:
    """One arbiter variant. step() -> fused depth, CNN noise input, per-pixel switched map, and the calibration
    statistic (per-frame max over deciding regions of min(v_A / v_B, v_A / v_C))."""

    def __init__(self, name, k, th, Tc):
        self.name = name
        self.kind, self.s, self.edge, self.startup = parse(name)
        self.k, self.th = k, th
        self.est = {p: RegionEWMA(self.kind, self.s) for p in PAIRS}
        self.sw = None
        self.base = {p: np.zeros((Tc, H, W)) for p in PAIRS}
        self.use_base = np.zeros(Tc, bool)
        self.refused = np.zeros(Tc, bool)

    def step(self, m, valid, k_frame):
        r2 = {p: (m[p[0]] - m[p[1]]) ** 2 for p in PAIRS}
        if self.startup:
            if STARTUP[0] <= k_frame < STARTUP[1]:
                for p in PAIRS:
                    self.base[p] += r2[p]
            if k_frame == STARTUP[1]:
                for p in PAIRS:
                    self.base[p] /= STARTUP[1] - STARTUP[0]
                self.refused = refuse(self.base, self.th)
                self.use_base = ~self.refused
            if k_frame >= STARTUP[1]:
                r2 = {p: np.where(self.use_base[:, None, None], np.maximum(r2[p] - self.base[p], 0.0), r2[p]) for p in PAIRS}
        mask = ~edge_exclusion(m, valid, self.th["tau_e"]) if self.edge else None
        hold = None
        d = {}
        for p in PAIRS:
            d[p] = self.est[p].update(r2[p], mask)
            hold = d[p] if hold is None else (hold | d[p])
        e = {p: self.est[p].ewma for p in PAIRS}
        v = {"A": (e[("A", "B")] + e[("A", "C")] - e[("B", "C")]) / 2,
             "B": (e[("A", "B")] + e[("B", "C")] - e[("A", "C")]) / 2,
             "C": (e[("A", "C")] + e[("B", "C")] - e[("A", "B")]) / 2}
        v = {c: np.maximum(x, 1e-6) for c, x in v.items()}
        new = (v["A"] > self.k * v["B"]) & (v["A"] > self.k * v["C"])
        self.sw = new if self.sw is None else np.where(hold, self.sw, new)
        ratio = np.minimum(v["A"] / v["B"], v["A"] / v["C"])
        stat = np.where(hold, -np.inf, ratio).reshape(ratio.shape[0], -1).max(1)
        swp = to_pixels(self.sw, self.kind, self.s)
        tcf, tcs = Y.fuse_valid(m, {c: to_pixels(1 / v[c], self.kind, self.s) for c in CAMS}, valid)
        fused = np.where(swp, tcf, m["A"])
        sig = np.where(swp, tcs, math.sqrt(self.th["static"]["A"]))
        return fused, sig, swp, stat


def refuse(base, th):
    """Startup refusal per trial: TC variances from the image means of the startup disagreement, each normalised by
    its camera's healthy TC level; refuse if one camera exceeds both others by the calibrated factor k_ref."""
    b = {p: base[p].reshape(base[p].shape[0], -1).mean(1) for p in PAIRS}
    v = {"A": (b[("A", "B")] + b[("A", "C")] - b[("B", "C")]) / 2,
         "B": (b[("A", "B")] + b[("B", "C")] - b[("A", "C")]) / 2,
         "C": (b[("A", "C")] + b[("B", "C")] - b[("A", "B")]) / 2}
    return refusal_stat(v, th["tc_ref"]) > th["k_ref"]


def refusal_stat(v, tc_ref):
    n = {c: np.maximum(v[c], 1e-9) / tc_ref[c] for c in CAMS}
    return np.max([np.minimum(n[c] / n[o[0]], n[c] / n[o[1]]) for c, o in
                   (("A", ("B", "C")), ("B", ("A", "C")), ("C", ("A", "B")))], 0)


# --- calibration (healthy data only, frozen procedure) ----------------------------------------------------------

def calibrate(seed=31, trials=200):
    """Healthy static scene, seed 31, 200 trials, frames k >= 5, as gate.calibrate.
      tau_d, k_arb(8x8), static, tc_ref: gate.calibrate unchanged (tau_d is used for every arm's CNN schedule).
      tau_e: 99th percentile of the median image's max 4-neighbour |difference| over pixels NOT within 2 px of a
             true depth edge (tof.edge_mask of A's true depth, dilated 2 px): 1% false-edge rate.
      k_ref: 99th percentile over trials of the startup refusal statistic (1% false refusals on healthy data).
      k per arm: 99th percentile over frames of the per-frame max over deciding regions of min(v_A/v_B, v_A/v_C)
             (1% per-frame false-switch rate), the frozen procedure."""
    th = G.calibrate(seed, trials)

    def frames():
        rng = np.random.default_rng(seed)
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
            yield k, m, valid, truths["A"][0]
    g = []
    for k, m, valid, depth in frames():
        if k >= 5:
            st = np.stack([m["A"], np.where(valid["B"], m["B"], np.nan), np.where(valid["C"], m["C"], np.nan)])
            grad = neighbour_gradient(np.nanmedian(st, 0))
            g.append(grad[~dilate(T.edge_mask(depth))])
    th["tau_e"] = float(np.quantile(np.concatenate(g), 0.99))
    th["k_ref"] = np.inf                                   # refusal statistic first, then k_ref
    arms = {a: Arm(a, np.inf, th, trials) for a in ARMS}
    stats = {a: [] for a in ARMS}
    for k, m, valid, _ in frames():
        for a, arm in arms.items():
            st = arm.step(m, valid, k)[3]
            if k >= 5:
                stats[a].append(st)
    base = arms["tile8+startup"].base
    b = {p: base[p].reshape(trials, -1).mean(1) for p in PAIRS}
    v = {"A": (b[("A", "B")] + b[("A", "C")] - b[("B", "C")]) / 2,
         "B": (b[("A", "B")] + b[("B", "C")] - b[("A", "C")]) / 2,
         "C": (b[("A", "C")] + b[("B", "C")] - b[("A", "B")]) / 2}
    th["k_ref"] = float(np.quantile(refusal_stat(v, th["tc_ref"]), 0.99))
    # k per arm. Startup arms apply their baseline from frame 10 in calibration too; their k is computed with the
    # refusal rule at the calibrated k_ref, so a second pass is needed for them.
    th["k"] = {a: float(np.quantile(np.concatenate(stats[a]), 0.99)) for a in ARMS if "startup" not in a}
    arms = {a: Arm(a, np.inf, th, trials) for a in ARMS if "startup" in a}
    stats = {a: [] for a in arms}
    for k, m, valid, _ in frames():
        for a, arm in arms.items():
            st = arm.step(m, valid, k)[3]
            if k >= 5:
                stats[a].append(st)
    th["k"].update({a: float(np.quantile(np.concatenate(stats[a]), 0.99)) for a in arms})
    th["calibration_refusals"] = int(arms["tile8+startup"].refused.sum())
    return th


# --- one condition ---------------------------------------------------------------------------------------------

def run_condition(cond, net, trials, seed, th, arms=ARMS, chunk=50):
    faults, sun = CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {a: dict(sse_trial=np.zeros(trials), sse_edge=np.zeros(trials), sse_int=np.zeros(trials),
                   sse_onset=np.zeros(trials), cnn=np.zeros(NF), sw=0, sw_n=0, fa_sw=0, fa_n=0, refused=0)
           for a in arms}
    npx = dict(edge=np.zeros(trials), int=np.zeros(trials))
    timers = {a: 0.0 for a in arms}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        objs = {a: Arm(a, th["k"][a], th, Tc) for a in arms}
        prev = {a: None for a in arms}
        for k in range(NF):
            truths, _ = G.truths_at("moving", variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid = G.frame(faults, sun, k, truths, rng, pose)
            near = dilate(T.edge_mask(depth))                           # evaluation only: TRUE depth edges +- 2 px
            if k >= EVAL_FROM:
                npx["edge"][ti] += near.sum((1, 2)); npx["int"][ti] += (~near).sum((1, 2))
            fa = K.a_fault_pixels(cond, k)
            for a in arms:
                t0 = time.perf_counter()
                fused, sig, swp, _ = objs[a].step(m, valid, k)
                timers[a] += time.perf_counter() - t0
                f = fused
                dstat = F.tiles(np.abs(f - prev[a]), G.NY, G.NX).mean(-1) if prev[a] is not None \
                    else np.full((Tc, G.NY, G.NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[a] = f
                out = np.where(F.untile(mask.astype(float)) > 0, S._cnn(net, f, sig), f)
                r = acc[a]
                r["cnn"][k] += float(mask.sum())
                r["sw"] += int(swp.sum()); r["sw_n"] += swp.size
                if fa.any():
                    r["fa_sw"] += int((swp & fa[None]).sum()); r["fa_n"] += int(fa.sum()) * Tc
                e2 = (out - depth) ** 2
                if k >= EVAL_FROM:
                    r["sse_trial"][ti] += e2.sum((1, 2))
                    r["sse_edge"][ti] += (e2 * near).sum((1, 2)); r["sse_int"][ti] += (e2 * ~near).sum((1, 2))
                if ONSET <= k < ONSET + ONSET_FRAMES:
                    r["sse_onset"][ti] += e2.sum((1, 2))
        for a in arms:
            acc[a]["refused"] += int(objs[a].refused.sum())
    rows = {a: dict(sse_trial=acc[a]["sse_trial"].tolist(), sse_edge=acc[a]["sse_edge"].tolist(),
                    sse_int=acc[a]["sse_int"].tolist(), sse_onset=acc[a]["sse_onset"].tolist(),
                    cnn_per_frame=(acc[a]["cnn"] / trials).tolist(), switched=acc[a]["sw"], pixel_frames=acc[a]["sw_n"],
                    a_fault_switched=acc[a]["fa_sw"], a_fault_pixel_frames=acc[a]["fa_n"], refused=acc[a]["refused"],
                    estimator_us_per_frame=1e6 * timers[a] / (trials * NF)) for a in arms}
    return dict(rows=rows, npx_trial=(NF - EVAL_FROM) * H * W, npx_edge=npx["edge"].tolist(), npx_int=npx["int"].tolist(),
                npx_onset=ONSET_FRAMES * H * W)


# --- compute estimates ------------------------------------------------------------------------------------------

def flops_per_frame(arm):
    """Hand counts per frame (64 x 48 image, HW = 3072) of the arbiter's checks for one arm; one multiply-add = 2 FLOPs.
    Per pair: difference + square (2 HW); per sample of each region: compare with cap, clip, add (3); per region: EWMA
    (4) and TC combination + switch test (10, per region). Windows: every pixel owns a region of s*s samples. Fusion:
    12 HW. Edge mask: 3-camera median (3 HW), 4-neighbour gradient (12 HW), 2-px dilation (18 HW), masked samples
    (+1 per sample). Startup: subtract and clamp (2 HW per pair), accumulation over 10 startup frames amortised."""
    kind, s, edge, startup = parse(arm)
    HW = H * W
    n_reg = HW // (s * s) if kind == "tile" else HW
    per_reg = s * s
    f = 3 * (2 * HW + 3 * n_reg * per_reg + 4 * n_reg) + 10 * n_reg + 12 * HW
    if edge:
        f += 33 * HW + 3 * n_reg * per_reg
    if startup:
        f += 3 * 2 * HW + 3 * HW
    return int(f)


# --- runner, criteria --------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = "dry-run" if args.dry else report.criteria_commit(R_CRIT)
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
    crit = report.load_criteria(R_CRIT)
    torch.set_num_threads(1)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = calibrate() if not os.path.exists(CAL_FILE) else json.load(open(CAL_FILE))["thresholds"]
    else:
        crit_hash = report.criteria_commit(R_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th = cal["thresholds"]
    arms = args.arms.split(",") if args.arms else ARMS
    # jobs "i:cond,i:cond,..." (one process, the code commit read once at its start) or --seed-index with --conds
    jobs = [(int(j.split(":")[0]), j.split(":")[1]) for j in args.jobs.split(",")] if args.jobs else \
        [(args.seed_index, c) for c in (args.conds.split(",") if args.conds else list(CONDS))]
    nets = {}
    for si, cond in jobs:
        sd = crit["seeds"][si]
        if si not in nets:
            nets[si] = F.load_cnn(sd["cnn"])
        t0 = time.time()
        res = run_condition(cond, nets[si], trials, sd["trials"], th, arms)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s", flush=True)          # no metrics printed
        if args.dry and "tile8" in arms:
            ref = json.load(open(os.path.join(RES, f"arbiter_seed{si}_{cond}.json")))
            a = np.asarray(res["rows"]["tile8"]["sse_trial"]); b = np.asarray(ref["rows"]["arbiter"]["sse_trial"][:trials])
            print(f"  regression check: tile8 per-trial SSE identical to the arbiter confirmation: {bool(np.array_equal(a, b))}",
                  flush=True)
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"region_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal["code_commit"],
                             seed=sd, trials=trials, condition=cond, **res))


def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"region_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        cat = lambda a, key: np.concatenate([np.asarray(d["rows"][a][key]) for d in fs])
        D[c] = dict(arms={a: {key: cat(a, key) for key in ("sse_trial", "sse_edge", "sse_int", "sse_onset")} for a in ARMS},
                    sums={a: {key: sum(d["rows"][a][key] for d in fs) for key in
                              ("switched", "pixel_frames", "a_fault_switched", "a_fault_pixel_frames", "refused")} for a in ARMS},
                    cnn={a: float(np.mean([np.mean(d["rows"][a]["cnn_per_frame"]) for d in fs])) for a in ARMS},
                    est_us={a: float(np.mean([d["rows"][a]["estimator_us_per_frame"] for d in fs])) for a in ARMS},
                    npx_trial=fs[0]["npx_trial"], npx_onset=fs[0]["npx_onset"],
                    npx_edge=np.concatenate([np.asarray(d["npx_edge"]) for d in fs]),
                    npx_int=np.concatenate([np.asarray(d["npx_int"]) for d in fs]),
                    n=sum(d["trials"] for d in fs), code=sorted({d["code_commit"] for d in fs}))
    return D


def rmse(D, c, a, key="sse_trial"):
    tot = D[c]["arms"][a][key].sum()
    den = {"sse_trial": D[c]["n"] * D[c]["npx_trial"], "sse_onset": D[c]["n"] * D[c]["npx_onset"],
           "sse_edge": D[c]["npx_edge"].sum(), "sse_int": D[c]["npx_int"].sum()}[key]
    return math.sqrt(tot / den)


def ratio(D, c, a, b, key="sse_trial"):
    return S.boot_ratio(D[c]["arms"][a][key], D[c]["arms"][b][key])


def fs_rate(D, a):
    s = D["healthy"]["sums"][a]
    return s["switched"] / s["pixel_frames"]


def iso(D, a, conds=("silent_A", "sun_A", "two_faults")):
    k = sum(D[c]["sums"][a]["a_fault_switched"] for c in conds)
    n = sum(D[c]["sums"][a]["a_fault_pixel_frames"] for c in conds)
    return k / n


def r1(D, a, base="tile8"):
    parts = {}
    for c in ("silent_A", "sun_A"):
        parts[c] = ratio(D, c, a, base)[0] <= 0.95
    for c in ("healthy", "silent_B", "silent_C"):
        parts[c] = ratio(D, c, a, base)[0] <= 1.02
    parts["false_switches"] = fs_rate(D, a) <= 0.01
    return all(parts.values()), parts


def evaluate(D):
    res = []
    det, meets = [], []
    for a in MAIN:
        if a == "tile8":
            continue
        ok, parts = r1(D, a)
        det.append(f"{a}: {'meets' if ok else 'does not meet'} R1 (" + ", ".join(
            f"{p} {'ok' if v else 'FAIL'}" for p, v in parts.items()) + ")")
        if ok:
            meets.append(a)
    res.append(dict(id="R1-improves", passed=bool(meets), detail=det + [f"sizes meeting R1: {meets or 'none'}"]))
    ok, parts = r1(D, "win3")
    diag = [f"win3 meets R1: {ok}"]
    diag.append(f"noise: healthy false switches win3 {fs_rate(D, 'win3'):.5f} vs tile8 {fs_rate(D, 'tile8'):.5f}; "
                f"k win3 {D['_th']['k']['win3']:.4g} vs tile8 {D['_th']['k']['tile8']:.4g}")
    for key, lab in (("sse_edge", "edges"), ("sse_int", "interior")):
        x, lo, hi = ratio(D, "healthy", "win3", "tile8", key)
        diag.append(f"{lab}: healthy RMSE near edges win3/tile8 {x:.3f} ({lo:.3f}-{hi:.3f})" if key == "sse_edge"
                    else f"{lab}: healthy interior RMSE win3/tile8 {x:.3f} ({lo:.3f}-{hi:.3f})")
    diag.append(f"isolation: A-faulted pixel-frames switched win3 {iso(D, 'win3'):.4f} vs tile8 {iso(D, 'tile8'):.4f}")
    for c in ("silent_A", "sun_A", "silent_B", "silent_C", "two_faults"):
        x, lo, hi = ratio(D, c, "win3", "tile8", "sse_onset")
        diag.append(f"onset: {c} frames 10-12 RMSE win3/tile8 {x:.3f} ({lo:.3f}-{hi:.3f})")
    res.append(dict(id="R2-3x3", passed=bool(ok), detail=diag))
    if meets:
        best = min(meets, key=lambda a: (ratio(D, "silent_A", a, "tile8")[0] + ratio(D, "sun_A", a, "tile8")[0]) / 2)
        res.append(dict(id="R3-best", passed=True, detail=[f"best size by R1: {best} (lowest mean silent_A / sun_A ratio to tile8)"]))
    else:
        res.append(dict(id="R3-best", passed=False, detail=["no size beats 8x8 by the R1 rule"]))
    # predictions (checked, reported)
    x_e = ratio(D, "healthy", "win3", "tile8", "sse_edge")[0]
    p1 = (fs_rate(D, "win3") > fs_rate(D, "tile8") or D["_th"]["k"]["win3"] > D["_th"]["k"]["tile8"]) and x_e > 1.0
    res.append(dict(id="prediction-1", passed=bool(p1), detail=[
        f"3x3 noisiest: (false switches {fs_rate(D, 'win3'):.5f} > {fs_rate(D, 'tile8'):.5f} OR k {D['_th']['k']['win3']:.4g} > "
        f"{D['_th']['k']['tile8']:.4g}) AND healthy edge RMSE ratio {x_e:.3f} > 1"]))
    cand = [a for a in ("win5", "win9", "tile16")
            if ratio(D, "silent_A", a, "tile8")[0] < 1.0 and ratio(D, "sun_A", a, "tile8")[0] < 1.0]
    res.append(dict(id="prediction-2", passed=bool(cand), detail=[
        f"sizes among win5, win9, tile16 with RMSE < tile8 in both silent_A and sun_A: {cand or 'none'}"]))
    # add-ons
    for base in ("tile8", "win3"):
        a = f"{base}+edge"
        parts = {c: ratio(D, c, a, base)[0] <= 0.95 for c in ("silent_A", "sun_A")}
        parts["false_switches"] = fs_rate(D, a) <= fs_rate(D, base) + 0.001
        res.append(dict(id=f"E1-{base}", passed=bool(all(parts.values())), detail=[
            f"{a} vs {base}: silent_A {ratio(D, 'silent_A', a, base)[0]:.3f}, sun_A {ratio(D, 'sun_A', a, base)[0]:.3f} (<= 0.95); "
            f"healthy false switches {fs_rate(D, a):.5f} vs {fs_rate(D, base):.5f} (+ <= 0.001)"]))
    det = []
    closes = True
    for c in ("healthy", "silent_A", "sun_A"):
        x0 = ratio(D, c, "win3", "tile8")[0]; x1 = ratio(D, c, "win3+edge", "tile8")[0]
        closes &= x1 <= 1.0
        det.append(f"{c}: win3/tile8 {x0:.3f} -> win3+edge/tile8 {x1:.3f}")
    res.append(dict(id="E2-edge-closes-gap", passed=bool(closes), detail=det + ["closes = win3+edge <= tile8 in all three"]))
    det = []
    for base in ("tile8", "win3", "tile8+edge", "win3+edge"):
        a = base.replace("+edge", "") + ("+edge+startup" if "edge" in base else "+startup")
        cells = [f"{c} {ratio(D, c, a, base)[0]:.3f}" for c in CONDS]
        ref = sum(D[c]["sums"][a]["refused"] for c in CONDS); n = sum(D[c]["n"] for c in CONDS)
        det.append(f"{a} / {base}: " + ", ".join(cells) + f"; refused {ref} / {n} trials")
    res.append(dict(id="E3-startup", passed=None, detail=det))
    return res


def combine(args):
    from harness import report
    crit = report.load_criteria(R_CRIT)
    crit_hash = report.criteria_commit(R_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    pooled = load(idx, crit_hash); pooled["_th"] = cal["thresholds"]
    per_seed = []
    for i in idx:
        P = load([i], crit_hash); P["_th"] = cal["thresholds"]; per_seed.append(P)
    outcome = evaluate(pooled)
    ps_out = [evaluate(P) for P in per_seed]
    conds = list(CONDS)
    codes = sorted({x for c in conds for x in pooled[c]["code"]})
    L = [f"# Arbiter region-size sensitivity (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, "
         f"calibration code {cal['code_commit'][:7]}, {pooled['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         "## Criteria and predictions (pooled)\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        res = "-" if o["passed"] is None else ("YES" if o["passed"] else "NO")
        L.append(f"| {o['id']} | {res} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Per seed (R1 / R2 / R3 / predictions / E1 / E2)\n", "| seed | " + " | ".join(o["id"] for o in outcome) + " |",
          "|---|" + "---|" * len(outcome)]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"| {sd['cnn']} / {sd['trials']} | " + " | ".join(
            "-" if o["passed"] is None else ("YES" if o["passed"] else "NO") for o in ps) + " |")
    L += ["\n## Per-seed R1 detail\n"]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"- {sd['cnn']}: " + " | ".join(ps[0]["detail"]))
    for lab, key in (("RMSE, frames 10-39 (m)", "sse_trial"), ("RMSE within 2 px of a true depth edge, frames 10-39 (m)", "sse_edge"),
                     ("RMSE of interior pixels, frames 10-39 (m)", "sse_int"), ("onset leak: RMSE over frames 10-12 (m)", "sse_onset")):
        L += [f"\n## {lab}, pooled\n", "| arm | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
        for a in ARMS:
            L.append(f"| {a} | " + " | ".join(f"{rmse(pooled, c, a, key):.4f}" for c in conds) + " |")
    L += ["\n## Ratio to 8x8 (tile8), pooled (paired bootstrap 95% CI)\n", "| arm | " + " | ".join(conds) + " |",
          "|---|" + "---|" * len(conds)]
    for a in ARMS:
        if a == "tile8":
            continue
        cells = []
        for c in conds:
            x, lo, hi = ratio(pooled, c, a, "tile8"); cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} | " + " | ".join(cells) + " |")
    L += ["\n## Add-ons vs their own base, pooled (paired bootstrap 95% CI)\n", "| arm / base | " + " | ".join(conds) + " |",
          "|---|" + "---|" * len(conds)]
    for a in ADDON:
        base = a.split("+")[0]
        cells = []
        for c in conds:
            x, lo, hi = ratio(pooled, c, a, base); cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {base} | " + " | ".join(cells) + " |")
    L += ["\n## Switching, k, compute (pooled)\n",
          "| arm | k | healthy false switches (pixel-frames) | A-faulted pixel-frames switched | startup refusals (trials) | "
          "est. FLOPs/frame (checks) | estimator wall-clock us/frame | CNN tiles/frame healthy |", "|---|---|---|---|---|---|---|---|"]
    for a in ARMS:
        ref = sum(pooled[c]["sums"][a]["refused"] for c in conds)
        n = sum(pooled[c]["n"] for c in conds)
        L.append(f"| {a} | {cal['thresholds']['k'][a]:.4g} | {fs_rate(pooled, a):.5f} | {iso(pooled, a):.4f} | "
                 f"{ref} / {n if 'startup' in a else '-'} | {flops_per_frame(a):,} | {pooled['healthy']['est_us'][a]:.0f} | "
                 f"{pooled['healthy']['cnn'][a]:.2f} |")
    th = cal["thresholds"]
    L += ["\n## Calibration (healthy static, seed 31, 200 trials)\n",
          f"tau_d {th['tau_d']:.4g} m (frozen, gate.calibrate); k_arb (gate.calibrate) {th['k_arb']:.4g}; tau_e {th['tau_e']:.4g} m; "
          f"k_ref {th['k_ref']:.4g}; startup refusals in calibration {th['calibration_refusals']} / 200"]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "region.json"),
                dict(criteria_commit=crit_hash, code_commits=codes, calibration=cal, outcome=outcome, per_seed=ps_out,
                     rmse={c: {a: rmse(pooled, c, a) for a in ARMS} for c in conds},
                     rmse_edge={c: {a: rmse(pooled, c, a, "sse_edge") for a in ARMS} for c in conds},
                     rmse_int={c: {a: rmse(pooled, c, a, "sse_int") for a in ARMS} for c in conds},
                     rmse_onset={c: {a: rmse(pooled, c, a, "sse_onset") for a in ARMS} for c in conds},
                     false_switches={a: fs_rate(pooled, a) for a in ARMS}, isolation={a: iso(pooled, a) for a in ARMS},
                     flops={a: flops_per_frame(a) for a in ARMS}))
    with open(os.path.join(RES, "region.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--seed-index", type=int, default=0)
    ap.add_argument("--conds", default=None)
    ap.add_argument("--jobs", default=None, help="i:cond,i:cond,... run in one process")
    ap.add_argument("--arms", default=None, help="dry runs only")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.arms and not args.dry:
        raise SystemExit("--arms is for dry runs only")
    if args.calibrate:
        return do_calibrate(args)
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
