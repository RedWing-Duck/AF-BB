"""AF-BB Phase C: agreement as arbiter and as a compute / model-update gate (criteria/agree_gate.yaml).

Reuses Phase B2 (usecases/blackbox.py, usecases/blackbox2.py, unchanged): cameras A (reference view), B (5 cm
left, 2x noise), C (5 cm right, 1.5x noise), no confidence outputs, reprojection with the RA1 leak filter, the
drop-invalid fill rule, triple collocation (TC). The map renderer is tof.render (the map boxes, no chair) at A's
estimated pose, as in the precision-relay ToF follow-up.

New here:
  arbiter         camera A alone by default; per tile, if TC's v_A > k v_B and v_A > k v_C, that tile uses TC
                  fusion of the valid cameras (re-evaluated every frame, so it switches back when it clears).
  updatable map   the map prediction P_k is the previous map image forward-warped to the current estimated pose;
                  pixels never rewritten take the static map render. Tiles can be rewritten.
  decision table  per tile each frame: (c) sensors disagree (TC) -> CNN on the arbiter output, no map update;
                  (b) sensors agree but not with the map -> CNN; after M consecutive frames write the CNN output
                  into the map; (a) sensors agree with each other and with the map -> no CNN, arbiter raw depth.
Methods, conditions, metrics and criteria: criteria/agree_gate.yaml.

Run:  python3 -m usecases.gate --first-pass --conds c1,c2,...     (any split over processes)
      python3 -m usecases.gate --combine                          (criteria, results/gate_first_pass.{json,md})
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

from usecases import blackbox as X  # noqa: E402
from usecases import blackbox2 as Y  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = X.H, X.W, X.NY, X.NX, X.CAMS
NT = NY * NX
LEVEL = X.LEVEL
APPEAR = T.ONSET                                  # frame the moved chair appears (and stays)
EVAL_FROM = T.ONSET                               # RMSE and map error over frames 10-39
M_CONSEC = 3                                      # frames of "sensors agree, map does not" before a write
LEARN_WITHIN = 10
_ONES = np.ones((H, W))
# condition -> (scene kind, silent faults {camera: level map}, sunlight on A (s, region) or None); faults in frames 10-29
CONDS = {
    "healthy_static": ("static", {}, None),
    "chair_moved": ("moved", {}, None),
    "chair_moving": ("moving", {}, None),
    "silent_A": ("static", {"A": LEVEL * _ONES}, None),
    "silent_B": ("static", {"B": LEVEL * _ONES}, None),
    "sun_A": ("static", {}, (LEVEL, "right_half")),
    "silent_A_chair_moved": ("moved", {"A": LEVEL * _ONES}, None),
}
SENSOR_FAULT = ["silent_A", "silent_B", "sun_A", "silent_A_chair_moved"]
A_FAULT = ["silent_A", "sun_A", "silent_A_chair_moved"]
CHAIR_MOVED = ["chair_moved", "silent_A_chair_moved"]
BASE = ["always-on", "always-on-A", "change-triggered", "model-gate", "decision-table", "dt-never", "dt-naive"]
MATCHED = ["always-on@m", "change-triggered@m", "model-gate@m", "dt-never@m", "dt-naive@m"]
METHODS = BASE + MATCHED
MAPPED = ["decision-table", "dt-never", "dt-naive"]
G_CRIT = os.path.join(ROOT, "criteria", "agree_gate.yaml")
RES = os.path.join(ROOT, "results")


# --- scene and sensors ------------------------------------------------------------------------------------

def boxes_at(kind, variant, k):
    if kind == "static" or (kind == "moved" and k < APPEAR):
        return T.BOXES
    if kind == "moving":
        return S.chair_boxes("slow", variant, k)
    D, _ = variant                                # moved: D ahead of the camera's true pose at APPEAR, then fixed
    pos, yaw, _ = F.path_pose(APPEAR)
    c = pos[:2] + D * np.array([math.cos(yaw), math.sin(yaw)])
    lo = [c[0] - O.MOVE_SIZE[0] / 2, c[1] - O.MOVE_SIZE[1] / 2, 0.0]
    hi = [c[0] + O.MOVE_SIZE[0] / 2, c[1] + O.MOVE_SIZE[1] / 2, O.MOVE_SIZE[2]]
    return T.BOXES + [(lo, hi, O.MOVE_ALB)]


def truths_at(kind, variants, row_var, k):
    """-> {cam: (depth, cos, alb)} per trial from each camera's own true pose, and A's object ids."""
    pos, yaw, pitch = F.path_pose(k)
    out, obj = {}, None
    for c in CAMS:
        p = X.cam_pose(pos, yaw, pitch, c)
        rend = [T.render(p[None], np.array([yaw]), np.array([pitch]), boxes=boxes_at(kind, v, k)) for v in variants]
        out[c] = tuple(np.concatenate([r[j] for r in rend])[row_var] for j in range(3))
        if c == "A":
            obj = np.concatenate([r[3] for r in rend])[row_var]
    return out, obj


def frame(faults, sun, k, truths, rng, pose_a_est):
    """Phase B's blackbox.frame with the faults passed in (same noise model, same draws in the same order).
    -> m {cam: depth in A's view; B, C hold A's value where invalid}, valid {cam}."""
    Tc = truths["A"][0].shape[0]
    active = T.ONSET <= k < T.ONSET + T.DURATION
    z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS}
    pe, ye, pie = pose_a_est
    m, valid = {}, {}
    for c in CAMS:
        smap = (faults[c] if (c in faults and active) else np.zeros((H, W)))[None]
        s_now, reg = (sun[0], S.REGION[sun[1]]) if (sun and c == "A" and active) else (0.0, S.REGION["none"])
        mc, stdc = X.sense_cam(*truths[c], X.BASE[c], s_now, reg, smap, z[c])
        if c == "A":
            m[c], valid[c] = mc, np.ones((Tc, H, W), bool)
            continue
        pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], c) for i in range(Tc)]), ye, pie)
        r, _, ok = S.reproject(mc, stdc, pose_c, pose_a_est)
        m[c] = np.where(ok, r, m["A"]); valid[c] = ok
    return m, valid


# --- arbiter, map, decision table -------------------------------------------------------------------------

def arbiter(m, valid, v, k_arb, static_a):
    """-> fused, CNN noise input, switched tiles (Tc, NY, NX)."""
    sw = (v["A"] > k_arb * v["B"]) & (v["A"] > k_arb * v["C"])
    tcf, tcs = Y.fuse_valid(m, {c: F.untile(1 / v[c]) for c in CAMS}, valid)
    swp = F.untile(sw.astype(float)) > 0
    return np.where(swp, tcf, m["A"]), np.where(swp, tcs, math.sqrt(static_a)), sw


class Map:
    """mode 'dt' (rewritten by the decision table), 'never' (static render), 'naive' (every frame, all tiles,
    rewritten with the arbiter's raw fused depth)."""

    def __init__(self, mode):
        self.mode, self.M, self.ovr, self.pose = mode, None, None, None

    def predict(self, static_k, pose_now):
        if self.mode == "never" or self.M is None:
            self.P, self.ovr_now = static_k, np.zeros(static_k.shape, bool)
            return self.P
        w1 = S.warp_values(self.M, self.M, self.pose, pose_now, static_k)
        w2 = S.warp_values(self.M, self.M + 1000.0 * self.ovr, self.pose, pose_now, static_k)
        self.ovr_now = (w2 - w1) > 500.0          # carried "rewritten" flag (holes -> not rewritten)
        self.P = np.where(self.ovr_now, w1, static_k)
        return self.P

    def update(self, pose_now, write_tiles=None, values=None):
        """-> number of tiles rewritten per trial."""
        self.pose = pose_now
        if self.mode == "never":
            return np.zeros(self.P.shape[0], int)
        if self.mode == "naive":
            self.M, self.ovr = values, np.ones(self.P.shape, bool)
            return np.full(self.P.shape[0], NT)
        pix = F.untile(write_tiles.astype(float)) > 0
        self.M, self.ovr = np.where(pix, values, self.P), self.ovr_now | pix
        return write_tiles.sum((1, 2))


def tile_median_abs(a, b):
    return np.median(F.tiles(np.abs(a - b), NY, NX), -1)


class Decision:
    """Per-tile decision table. -> CNN tiles, write tiles, codes (0 = a, 1 = b pending, 2 = b write, 3 = c)."""

    def __init__(self, shape):
        self.cnt = np.zeros(shape, int)

    def step(self, s_dis, map_stat, th):
        dis = s_dis > th["tau_s"]
        mdis = ~dis & (map_stat > th["tau_m"])
        self.cnt = np.where(mdis, self.cnt + 1, 0)
        write = mdis & (self.cnt >= M_CONSEC)
        self.cnt = np.where(write, 0, self.cnt)
        code = np.where(dis, 3, np.where(write, 2, np.where(mdis, 1, 0)))
        return dis | mdis, write, code


def topk_var(score, K):
    """score (Tc, NY, NX), K (Tc,) ints -> mask with exactly K[t] highest-score tiles per trial."""
    Tc = score.shape[0]
    order = np.argsort(-score.reshape(Tc, NT), axis=1, kind="stable")
    rank = np.empty_like(order); np.put_along_axis(rank, order, np.arange(NT)[None].repeat(Tc, 0), 1)
    return (rank < K[:, None]).reshape(Tc, NY, NX)


# --- calibration (healthy data only, frozen procedure) --------------------------------------------------------

def calibrate(seed=31, trials=200):
    """Healthy static scene (the map, no chair), seed 31, 200 trials, frames k >= 5 (statistics that need a
    previous frame: k >= 6). Two passes over the same data (same seed): pass 1 fixes k_arb, pass 2 the rest.
      static, tc_ref: Phase B's calibration (blackbox.calibrate: static variances, TC healthy levels)
      k_arb:  99th percentile over frames of the per-frame max over tiles of min(v_A / v_B, v_A / v_C)
              -> the arbiter switches a tile in 1% of healthy frames
      tau_s:  99th pct of the per-frame max over tiles of max_X v_X / v_X,ref   (sensors disagree)
      tau_m:  99th pct of the per-frame max over tiles of median |arbiter - static map render|  (map disagrees)
      tau_mg: 99th pct of the per-frame max over tiles of median |arbiter_k - warp(arbiter_k-1)|  (model-gate)
      tau_d:  median over tile-frames of the tile mean |arbiter_k - arbiter_k-1| (change-triggered: about half
              the tiles on healthy frames, the earlier studies' 50% budget)."""
    static, tc_ref = X.calibrate(seed, trials)
    out = {"static": static, "tc_ref": tc_ref}
    for p in (1, 2):
        rng = np.random.default_rng(seed)
        tc = X.TripleCollocation()
        rat, sdis, mstat, mg, ch = [], [], [], [], []
        prev = None
        for k in range(T.N_FRAMES):
            pos, yaw, pitch = F.path_pose(k)
            truths = {}
            for c in CAMS:
                q = X.cam_pose(pos, yaw, pitch, c)
                truths[c] = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                                  T.render(q[None], np.array([yaw]), np.array([pitch]))[:3])
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                    pitch + T.POSE_ANG * rng.standard_normal(trials))
            m, valid = frame({}, None, k, truths, rng, pose)
            v = tc.variances(m)
            if p == 1:
                if k >= 5:
                    rat.append(np.minimum(v["A"] / v["B"], v["A"] / v["C"]).max((1, 2)))
                continue
            fused = arbiter(m, valid, v, out["k_arb"], static["A"])[0]
            static_k = T.render(*pose)[0]
            if k >= 5:
                sdis.append(np.max([v[c] / tc_ref[c] for c in CAMS], 0).max((1, 2)))
                mstat.append(tile_median_abs(fused, static_k).max((1, 2)))
            if prev is not None and k >= 6:
                pf, pp = prev
                mg.append(tile_median_abs(fused, S.warp_values(pf, pf, pp, pose, fused)).max((1, 2)))
                ch.append(F.tiles(np.abs(fused - pf), NY, NX).mean(-1).ravel())
            prev = (fused, pose)
        if p == 1:
            out["k_arb"] = float(np.quantile(np.concatenate(rat), 0.99))
    out.update(tau_s=float(np.quantile(np.concatenate(sdis), 0.99)), tau_m=float(np.quantile(np.concatenate(mstat), 0.99)),
               tau_mg=float(np.quantile(np.concatenate(mg), 0.99)), tau_d=float(np.median(np.concatenate(ch))))
    return out


# --- one condition ------------------------------------------------------------------------------------------

def run_condition(cond, net, trials, seed, th, chunk=50):
    kind, faults, sun = CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {m: dict(sse=0.0, npx=0, sse_trial=np.zeros(trials), chair_miss=np.zeros(trials, bool),
                   cnn=np.zeros(NF)) for m in METHODS}
    mp = {m: dict(sse_frame=np.zeros(NF), writes=np.zeros(NF), learned=np.full(trials, -1),
                  chair_err=np.zeros(NF), chair_n=np.zeros(NF)) for m in MAPPED}
    codes = np.zeros(4)
    switched = np.zeros(NF)
    visible_at_appear = np.zeros(trials, bool)
    timers = {k: 0.0 for k in ("tc", "arbiter", "map_render", "map_update_dt", "stats_dt", "change_stat", "mg_stat")}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        rr = np.random.default_rng([seed, c0, 5])             # random tile choice for always-on@m
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        tc = X.TripleCollocation()
        maps = {"decision-table": Map("dt"), "dt-never": Map("never"), "dt-naive": Map("naive")}
        dec = {mm: Decision((Tc, NY, NX)) for mm in MAPPED}
        prev_fused, prev_pose = None, None
        prev_out = {"model-gate": None, "model-gate@m": None}
        for k in range(NF):
            truths, obj = truths_at(kind, variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid = frame(faults, sun, k, truths, rng, pose)
            # --- robot-side estimators (timed) ---
            t0 = time.perf_counter(); v = tc.variances(m); timers["tc"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused, sig, sw = arbiter(m, valid, v, th["k_arb"], th["static"]["A"])
            timers["arbiter"] += time.perf_counter() - t0
            switched[k] += sw.sum()
            t0 = time.perf_counter(); static_k = T.render(*pose)[0]; timers["map_render"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            s_dis = np.max([v[c] / th["tc_ref"][c] for c in CAMS], 0)
            timers["stats_dt"] += time.perf_counter() - t0
            with torch.no_grad():
                cnn = S._cnn(net, fused, sig)
                cnn_A = S._cnn(net, m["A"], np.full((Tc, H, W), math.sqrt(th["static"]["A"])))
            out, masks = {}, {}
            # decision-table family
            for mm in MAPPED:
                t0 = time.perf_counter()
                P = maps[mm].predict(static_k, pose)
                t_upd = time.perf_counter() - t0
                t0 = time.perf_counter()
                mstat = tile_median_abs(fused, P)
                cm, wr, code = dec[mm].step(s_dis, mstat, th)
                t_st = time.perf_counter() - t0
                if mm == "decision-table":
                    codes += np.bincount(code.ravel(), minlength=4)
                cpix = F.untile(cm.astype(float)) > 0
                out[mm], masks[mm] = np.where(cpix, cnn, fused), cm
                maps[mm].mstat = mstat
                # map error and chair learning use the prediction P_k (what the map says before this frame's write)
                e2 = (P - depth) ** 2
                mp[mm]["sse_frame"][k] += float(e2.mean((1, 2)).sum())
                chair_px = obj == S.CHAIR
                nch = chair_px.sum((1, 2))
                if kind == "moved" and k >= APPEAR:
                    with np.errstate(all="ignore"):
                        med = np.nanmedian(np.where(chair_px, np.abs(P - depth), np.nan).reshape(Tc, -1), 1)
                    vis = nch >= 20
                    if k == APPEAR and mm == "decision-table":
                        visible_at_appear[ti] = vis
                    newly = (mp[mm]["learned"][ti] < 0) & vis & (med <= T.DETECT_TOL)
                    mp[mm]["learned"][ti] = np.where(newly, k - APPEAR, mp[mm]["learned"][ti])
                if nch.sum():
                    mp[mm]["chair_err"][k] += float((e2 * chair_px).sum()); mp[mm]["chair_n"][k] += int(nch.sum())
                t0 = time.perf_counter()
                vals = fused if mm == "dt-naive" else cnn
                mp[mm]["writes"][k] += float(maps[mm].update(pose, wr, vals).sum())
                t_upd += time.perf_counter() - t0
                if mm == "decision-table":
                    timers["map_update_dt"] += t_upd; timers["stats_dt"] += t_st
            K = masks["decision-table"].sum((1, 2))                       # matched budget per trial and frame
            # always-on (arbiter), always-on with A alone
            out["always-on"], masks["always-on"] = cnn, np.ones((Tc, NY, NX), bool)
            out["always-on-A"], masks["always-on-A"] = cnn_A, np.ones((Tc, NY, NX), bool)
            # change-triggered: tile mean |arbiter_k - arbiter_k-1| (no warp) > tau_d
            t0 = time.perf_counter()
            dstat = F.tiles(np.abs(fused - prev_fused), NY, NX).mean(-1) if prev_fused is not None \
                else np.full((Tc, NY, NX), np.inf)
            timers["change_stat"] += time.perf_counter() - t0
            masks["change-triggered"] = dstat > th["tau_d"]
            masks["change-triggered@m"] = topk_var(dstat, K)
            # model-gate: median |arbiter_k - warp(own previous output)| > tau_mg; no cross-check, no map update
            for mm in ("model-gate", "model-gate@m"):
                t0 = time.perf_counter()
                po = prev_out[mm]
                gstat = tile_median_abs(fused, S.warp_values(po, po, prev_pose, pose, fused)) if po is not None \
                    else np.full((Tc, NY, NX), np.inf)
                if mm == "model-gate":
                    timers["mg_stat"] += time.perf_counter() - t0
                masks[mm] = gstat > th["tau_mg"] if mm == "model-gate" else topk_var(gstat, K)
            masks["always-on@m"] = topk_var(rr.random((Tc, NY, NX)), K)
            for mm in ("dt-never", "dt-naive"):
                masks[f"{mm}@m"] = topk_var(1e6 * masks[mm] + maps[mm].mstat, K)
            for mm in ("change-triggered", "change-triggered@m", "model-gate", "model-gate@m", "always-on@m",
                       "dt-never@m", "dt-naive@m"):
                out[mm] = np.where(F.untile(masks[mm].astype(float)) > 0, cnn, fused)
            prev_out = {mm: out[mm] for mm in prev_out}
            prev_fused, prev_pose = fused, pose
            # accuracy
            chair_px = obj == S.CHAIR
            n_chair = chair_px.sum((1, 2))
            for mm in METHODS:
                a = acc[mm]
                e = np.abs(out[mm] - depth)
                a["cnn"][k] += float(masks[mm].sum())
                if k >= EVAL_FROM:
                    a["sse"] += float((e ** 2).sum()); a["npx"] += e.size
                    a["sse_trial"][ti] += (e ** 2).sum((1, 2))
                with np.errstate(all="ignore"):
                    med = np.nanmedian(np.where(chair_px, e, np.nan).reshape(Tc, -1), 1)
                a["chair_miss"][ti] |= (n_chair >= 20) & (med > T.DETECT_TOL)
    rows = {mm: dict(n=trials, sse=acc[mm]["sse"], npx=acc[mm]["npx"], sse_trial=acc[mm]["sse_trial"].tolist(),
                     npx_trial=(NF - EVAL_FROM) * H * W, chair_miss_k=int(acc[mm]["chair_miss"].sum()),
                     cnn_per_frame=(acc[mm]["cnn"] / trials).tolist()) for mm in METHODS}
    maprows = {mm: dict(map_mse_frame=(mp[mm]["sse_frame"] / trials).tolist(), writes_per_frame=(mp[mm]["writes"] / trials).tolist(),
                        learned=mp[mm]["learned"].tolist(),
                        chair_map_mse_frame=(mp[mm]["chair_err"] / np.maximum(mp[mm]["chair_n"], 1)).tolist())
               for mm in MAPPED}
    return dict(rows=rows, maps=maprows, dt_codes=codes.tolist(), switched_per_frame=(switched / trials).tolist(),
                visible_at_appear=visible_at_appear.tolist(),
                timers_us_per_frame={k_: 1e6 * t / (trials * NF) for k_, t in timers.items()})


# --- compute estimates (per frame, one trial) ------------------------------------------------------------------

def flops_estimate():
    """Hand counts per frame for a 64 x 48 image (HW = 3072 pixels), multiply-adds counted as 2 FLOPs."""
    HW = H * W
    cnn_px = 2 * (2 * 24 * 9 + 24 * 24 * 9 * 2 + 24 * 9)            # 3x3 convs 2->24->24->24->1
    return {
        "cnn_per_tile_interior": cnn_px * 64,
        "cnn_per_tile_with_halo": cnn_px * (8 + 8) ** 2,          # 4 conv layers: 4-pixel halo each side
        "triple_collocation": 3 * HW * 5 + 3 * NT * 10,           # 3 pair diffs, square, winsorize, tile sums; EWMA
        "arbiter": 2 * NT + HW * 12,                              # ratio tests; renormalised 3-camera fusion
        "map_render": HW * (6 * 8 + len(T.BOXES) * 30),           # ray cast: 6 room planes + slab tests per box
        "map_warp_x2": 2 * HW * 50,                               # value + rewritten-flag warps (rotations, projection)
        "map_stat": 2 * HW + NT * 64 * 6,                         # |diff|, tile median (64-sample selection)
        "sensor_stat": 3 * NT * 2,
        "change_stat": 3 * HW,
        "model_gate_warp_and_stat": HW * 50 + 2 * HW + NT * 64 * 6,
    }


# --- runner, criteria ------------------------------------------------------------------------------------------

def first_pass(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(G_CRIT)
    torch.set_num_threads(1)
    sd = crit["seed"]
    code, dirty = X.code_state()
    if args.dry:
        crit_hash, cnn_seed = "dry-run", args.cnn_override or sd["cnn"]
    else:
        crit_hash, cnn_seed = report.criteria_commit(G_CRIT), sd["cnn"]
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    net = F.load_cnn(cnn_seed)
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)            # values saved, not printed
    trials = args.trials or crit["trials"]
    for cond in (args.conds.split(",") if args.conds else list(CONDS)):
        t0 = time.time()
        res = run_condition(cond, net, trials, sd["trials"], th)
        print(f"{cond}: {time.time() - t0:.0f} s", flush=True)              # no metrics printed
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"gate_first_pass_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, thresholds=th,
                             condition=cond, **res))


def _rmse(D, c, m):
    r = D[c]["rows"][m]
    return math.sqrt(r["sse"] / r["npx"])


def _ratio(D, c, a, b):
    return S.boot_ratio(np.asarray(D[c]["rows"][a]["sse_trial"]), np.asarray(D[c]["rows"][b]["sse_trial"]))


def _cnn(D, c, m):
    return float(np.mean(D[c]["rows"][m]["cnn_per_frame"]))


def _map_rmse(D, c, m):
    return math.sqrt(float(np.mean(D[c]["maps"][m]["map_mse_frame"][EVAL_FROM:])))


def evaluate(D):
    from harness.metrics import wilson
    res = []
    r, lo, hi = _ratio(D, "healthy_static", "decision-table", "always-on")
    u = _cnn(D, "healthy_static", "decision-table") / _cnn(D, "healthy_static", "always-on")
    res.append(dict(id="P1-healthy-static", passed=bool(r <= 1.05 and u <= 0.6),
                    detail=[f"RMSE decision-table/always-on {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.05",
                            f"CNN evaluations {_cnn(D, 'healthy_static', 'decision-table'):.2f} / "
                            f"{_cnn(D, 'healthy_static', 'always-on'):.2f} per frame = {u:.3f} <= 0.6"]))
    det, ok = [], True
    for c in CONDS:
        r, lo, hi = _ratio(D, c, "decision-table", "change-triggered@m"); ok &= r <= 1.0
        det.append(f"{c}: decision-table/change-triggered@m {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.0")
    res.append(dict(id="P2-matched-compute", passed=bool(ok), detail=det))
    lr = np.asarray(D["chair_moved"]["maps"]["decision-table"]["learned"])
    vis = np.asarray(D["chair_moved"]["visible_at_appear"], bool)
    k = int(((lr >= 0) & (lr <= LEARN_WITHIN) & vis).sum()); n = int(vis.sum())
    p, plo, phi = wilson(k, n)
    res.append(dict(id="P3-chair-learned", passed=bool(p >= 0.95),
                    detail=[f"chair_moved: learned within {LEARN_WITHIN} frames in {k} / {n} trials with the chair "
                            f"visible at frame {APPEAR} = {p:.3f} (95% CI {plo:.3f}-{phi:.3f}) >= 0.95 "
                            f"({len(vis) - n} trials: chair not visible at appearance, excluded)"]))
    det, ok = [], True
    for c in SENSOR_FAULT:
        q = _map_rmse(D, c, "decision-table") / _map_rmse(D, c, "dt-never"); ok &= q <= 1.1
        det.append(f"{c}: map RMSE decision-table {_map_rmse(D, c, 'decision-table'):.4f} / never-update "
                   f"{_map_rmse(D, c, 'dt-never'):.4f} = {q:.3f} <= 1.1 (naive-update {_map_rmse(D, c, 'dt-naive'):.4f})")
    res.append(dict(id="P4-no-map-corruption", passed=bool(ok), detail=det))
    det, ok = [], True
    for c in CONDS:
        n = D[c]["rows"]["always-on"]["n"]
        a_, b_ = D[c]["rows"]["decision-table"]["chair_miss_k"] / n, D[c]["rows"]["always-on"]["chair_miss_k"] / n
        ok &= a_ <= b_ + 0.02
        det.append(f"{c}: decision-table {a_:.3f} <= always-on {b_:.3f} + 0.02")
    res.append(dict(id="P5-chair-misses", passed=bool(ok), detail=det))
    r, lo, hi = _ratio(D, "healthy_static", "always-on", "always-on-A")
    det, ok = [f"healthy_static: always-on (arbiter)/always-on-A {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.02"], r <= 1.02
    for c in A_FAULT:
        r, lo, hi = _ratio(D, c, "always-on", "always-on-A"); ok &= r <= 0.6
        det.append(f"{c}: always-on (arbiter)/always-on-A {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 0.6")
    res.append(dict(id="P6-arbiter", passed=bool(ok), detail=det))
    return res


def combine(args):
    from harness import report
    crit_hash = report.criteria_commit(G_CRIT)
    D = {}
    for c in CONDS:
        d = json.load(open(os.path.join(RES, f"gate_first_pass_{c}.json")))
        assert d["criteria_commit"] == crit_hash, "a condition ran under different criteria"
        D[c] = d
    outcome = evaluate(D)
    conds = list(CONDS)
    L = [f"# Phase C first-pass results (criteria {crit_hash[:7]}, code "
         f"{', '.join(sorted({D[c]['code_commit'][:7] for c in conds}))}, {D['healthy_static']['trials']} trials per condition)\n",
         "## Pre-registered criteria\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Depth RMSE, frames 10-39 (m)\n", "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{_rmse(D, c, m):.4f}" for c in conds) + " |")
    L += ["\n## CNN tile evaluations per frame (mean over frames 0-39; always-on = 48)\n",
          "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{_cnn(D, c, m):.2f}" for c in conds) + " |")
    L += ["\n## RMSE ratios (paired bootstrap 95% CI over trials)\n", "| ratio | " + " | ".join(conds) + " |",
          "|---|" + "---|" * len(conds)]
    for a, b in (("decision-table", "always-on"), ("decision-table", "change-triggered@m"), ("decision-table", "model-gate@m"),
                 ("decision-table", "always-on@m"), ("decision-table", "dt-never"), ("decision-table", "dt-naive"),
                 ("decision-table", "dt-never@m"), ("decision-table", "dt-naive@m"), ("decision-table", "change-triggered"),
                 ("decision-table", "model-gate"), ("always-on", "always-on-A")):
        cells = []
        for c in conds:
            x, lo, hi = _ratio(D, c, a, b); cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {b} | " + " | ".join(cells) + " |")
    L += ["\n## Chair misses (trials)\n", "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{D[c]['rows'][m]['chair_miss_k']} / {D[c]['trials']}" for c in conds) + " |")
    L += ["\n## Map: RMSE of the map prediction vs truth, frames 10-39 (m); tiles rewritten per frame\n",
          "| map | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in MAPPED:
        L.append(f"| {m} RMSE | " + " | ".join(f"{_map_rmse(D, c, m):.4f}" for c in conds) + " |")
    for m in MAPPED:
        L.append(f"| {m} writes/frame | " + " | ".join(f"{np.mean(D[c]['maps'][m]['writes_per_frame']):.2f}" for c in conds) + " |")
    fr = [0, 5, 9, 10, 12, 15, 20, 25, 29, 30, 32, 35, 39]
    L += ["\n## Map RMSE over time (m), selected frames\n", "| condition / map | " + " | ".join(str(f) for f in fr) + " |",
          "|---|" + "---|" * len(fr)]
    for c in conds:
        for m in MAPPED:
            L.append(f"| {c} / {m} | " + " | ".join(f"{math.sqrt(D[c]['maps'][m]['map_mse_frame'][f]):.4f}" for f in fr) + " |")
    L += ["\n## Frames to learn the moved chair into the map (trials with the chair visible at frame 10)\n",
          "| condition / map | n visible | learned <= 10 frames | median frames | never learned |", "|---|---|---|---|---|"]
    for c in CHAIR_MOVED:
        vis = np.asarray(D[c]["visible_at_appear"], bool)
        for m in MAPPED:
            lr = np.asarray(D[c]["maps"][m]["learned"])[vis]
            ok = lr >= 0
            med = f"{np.median(lr[ok]):.0f}" if ok.any() else "-"
            L.append(f"| {c} / {m} | {vis.sum()} | {int((ok & (lr <= LEARN_WITHIN)).sum())} | {med} | {int((~ok).sum())} |")
    L += ["\n## Decision-table cases (share of tile-frames, all frames) and arbiter switches\n",
          "| condition | a: skip | b: pending | b: write | c: sensor fault | arbiter-switched tiles/frame |", "|---|---|---|---|---|---|"]
    for c in conds:
        cc = np.asarray(D[c]["dt_codes"]); s = cc.sum()
        L.append(f"| {c} | " + " | ".join(f"{x / s:.4f}" for x in cc) + f" | {np.mean(D[c]['switched_per_frame']):.2f} |")
    L += ["\n## Robot-side estimator wall-clock (us per frame per trial; numpy, batched over 50 trials; secondary)\n",
          "| timer | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for t in D["healthy_static"]["timers_us_per_frame"]:
        L.append(f"| {t} | " + " | ".join(f"{D[c]['timers_us_per_frame'][t]:.0f}" for c in conds) + " |")
    fl = flops_estimate()
    L += ["\n## Estimated FLOPs per frame (hand counts; see gate.flops_estimate)\n", "| item | FLOPs |", "|---|---|"]
    for k_, v_ in fl.items():
        L.append(f"| {k_} | {v_:,} |")
    th = D["healthy_static"]["thresholds"]
    L += ["\n## Calibration (healthy static, seed 31, 200 trials)\n",
          f"k_arb {th['k_arb']:.4g}; tau_s {th['tau_s']:.4g}; tau_m {th['tau_m']:.4g} m; tau_mg {th['tau_mg']:.4g} m; "
          f"tau_d {th['tau_d']:.4g} m; static variances " + ", ".join(f"{c} {th['static'][c]:.3g}" for c in CAMS)]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "gate_first_pass.json"),
                dict(criteria_commit=crit_hash, code_commits=sorted({D[c]["code_commit"] for c in conds}), criteria=outcome,
                     rmse={c: {m: _rmse(D, c, m) for m in METHODS} for c in conds},
                     cnn_per_frame={c: {m: _cnn(D, c, m) for m in METHODS} for c in conds},
                     map_rmse={c: {m: _map_rmse(D, c, m) for m in MAPPED} for c in conds}, thresholds=th, flops=fl))
    with open(os.path.join(RES, "gate_first_pass.md"), "w") as f:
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
