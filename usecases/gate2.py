"""AF-BB Phase C2: arbiter + compute gate with motion-corrected reuse (criteria/agree_gate2.yaml).

Kept from Phase C (usecases/gate.py, reused unchanged): cameras A, B, C with no confidence outputs, the arbiter,
the frozen healthy calibration (k_arb, tau_s, tau_m, tau_d), the scene / sensor model, FLOP counting.
Changes (only these):
  - agreeing tiles output the previous frame's output (a CNN output, possibly itself reused), forward-warped
    by the robot's estimated motion (tof_twosensor.warp_values along its own geometry; warp holes take the
    current arbiter depth), instead of raw depth;
  - refresh: every tile gets a fresh CNN evaluation at least every N frames, N in {4, 8, 16};
  - no map updating: the static map render is used only for the agreement check;
  - chair-miss metric dropped; chair-moved conditions dropped; moving chair kept.
Methods: always-on, always-on-A (for G4), change-triggered (as Phase C), decision-table with reuse (N = 4, 8, 16),
keyframe reuse (CNN on every tile every N frames, warped reuse in between; N = 4, 8, 16).

Run:  python3 -m usecases.gate2 --first-pass --conds c1,c2,...
      python3 -m usecases.gate2 --combine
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
from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS, NT = G.H, G.W, G.NY, G.NX, G.CAMS, G.NT
NS = (4, 8, 16)
EVAL_FROM = G.EVAL_FROM                           # RMSE over frames 10-39, as Phase C
LEVEL = G.LEVEL
_ONES = np.ones((H, W))
CONDS = {
    "healthy_static": ("static", {}, None),
    "chair_moving": ("moving", {}, None),
    "silent_A": ("static", {"A": LEVEL * _ONES}, None),
    "silent_B": ("static", {"B": LEVEL * _ONES}, None),
    "sun_A": ("static", {}, (LEVEL, "right_half")),
    "silent_A_chair_moving": ("moving", {"A": LEVEL * _ONES}, None),
}
FAULTS = ["silent_A", "silent_B", "sun_A", "silent_A_chair_moving"]
A_FAULT = ["silent_A", "sun_A", "silent_A_chair_moving"]
DT = [f"dt-reuse-N{n}" for n in NS]
KF = [f"keyframe-N{n}" for n in NS]
METHODS = ["always-on", "always-on-A", "change-triggered"] + DT + KF
G2_CRIT = os.path.join(ROOT, "criteria", "agree_gate2.yaml")
RES = os.path.join(ROOT, "results")


def warp_reuse(prev_out, prev_pose, pose_now, fill):
    """The previous output forward-warped by the robot's estimated motion (along its own geometry); holes = fill."""
    return S.warp_values(prev_out, prev_out, prev_pose, pose_now, fill)


class ReuseGate:
    """Decision table with reuse. Per tile: sensors disagree (c) or disagree with the static map (b) -> CNN;
    otherwise (a) reuse the warped previous output, unless the tile's last CNN evaluation is N frames old
    (refresh) -> CNN. Frame 0: CNN everywhere. -> CNN tiles, codes (0 reuse, 1 refresh, 2 map, 3 sensors)."""

    def __init__(self, shape, n):
        self.n, self.age = n, None
        self.shape = shape

    def step(self, dis, mdis):
        if self.age is None:
            cnn = np.ones(self.shape, bool)
            code = np.where(dis, 3, np.where(mdis, 2, 1))
        else:
            age = self.age + 1
            refresh = ~dis & ~mdis & (age >= self.n)
            cnn = dis | mdis | refresh
            code = np.where(dis, 3, np.where(mdis, 2, np.where(refresh, 1, 0)))
        self.age = np.where(cnn, 0, (self.age + 1) if self.age is not None else 0)
        return cnn, code


def run_condition(cond, net, trials, seed, th, chunk=50):
    kind, faults, sun = CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {m: dict(sse=0.0, npx=0, sse_trial=np.zeros(trials), cnn=np.zeros(NF)) for m in METHODS}
    codes = {m: np.zeros(4) for m in DT}
    switched = np.zeros(NF)
    timers = {k: 0.0 for k in ("tc", "arbiter", "map_render", "checks_dt", "warp_reuse", "change_stat")}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        tc = X.TripleCollocation()
        gates = {m: ReuseGate((Tc, NY, NX), n) for m, n in zip(DT, NS)}
        prev_out = {m: None for m in DT + KF}
        prev_fused, prev_pose = None, None
        for k in range(NF):
            truths, _ = G.truths_at(kind, variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid = G.frame(faults, sun, k, truths, rng, pose)
            t0 = time.perf_counter(); v = tc.variances(m); timers["tc"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused, sig, sw = G.arbiter(m, valid, v, th["k_arb"], th["static"]["A"])
            timers["arbiter"] += time.perf_counter() - t0
            switched[k] += sw.sum()
            t0 = time.perf_counter(); static_k = T.render(*pose)[0]; timers["map_render"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            dis = np.max([v[c] / th["tc_ref"][c] for c in CAMS], 0) > th["tau_s"]
            mdis = ~dis & (G.tile_median_abs(fused, static_k) > th["tau_m"])
            timers["checks_dt"] += time.perf_counter() - t0
            with torch.no_grad():
                cnn = S._cnn(net, fused, sig)
                cnn_A = S._cnn(net, m["A"], np.full((Tc, H, W), math.sqrt(th["static"]["A"])))
            out, masks = {}, {}
            out["always-on"], masks["always-on"] = cnn, np.ones((Tc, NY, NX), bool)
            out["always-on-A"], masks["always-on-A"] = cnn_A, np.ones((Tc, NY, NX), bool)
            t0 = time.perf_counter()
            dstat = F.tiles(np.abs(fused - prev_fused), NY, NX).mean(-1) if prev_fused is not None \
                else np.full((Tc, NY, NX), np.inf)
            timers["change_stat"] += time.perf_counter() - t0
            masks["change-triggered"] = dstat > th["tau_d"]
            out["change-triggered"] = np.where(F.untile(masks["change-triggered"].astype(float)) > 0, cnn, fused)
            for mm, n in zip(DT, NS):
                cm, code = gates[mm].step(dis, mdis)
                codes[mm] += np.bincount(code.ravel(), minlength=4)
                if prev_out[mm] is None:
                    reuse = fused
                else:
                    t0 = time.perf_counter()
                    reuse = warp_reuse(prev_out[mm], prev_pose, pose, fused)
                    if mm == DT[0]:
                        timers["warp_reuse"] += time.perf_counter() - t0
                out[mm], masks[mm] = np.where(F.untile(cm.astype(float)) > 0, cnn, reuse), cm
            for mm, n in zip(KF, NS):
                if k % n == 0 or prev_out[mm] is None:
                    out[mm], masks[mm] = cnn, np.ones((Tc, NY, NX), bool)
                else:
                    out[mm], masks[mm] = warp_reuse(prev_out[mm], prev_pose, pose, fused), np.zeros((Tc, NY, NX), bool)
            prev_out = {mm: out[mm] for mm in prev_out}
            prev_fused, prev_pose = fused, pose
            for mm in METHODS:
                a = acc[mm]
                a["cnn"][k] += float(masks[mm].sum())
                if k >= EVAL_FROM:
                    e2 = (out[mm] - depth) ** 2
                    a["sse"] += float(e2.sum()); a["npx"] += e2.size
                    a["sse_trial"][ti] += e2.sum((1, 2))
    rows = {mm: dict(n=trials, sse=acc[mm]["sse"], npx=acc[mm]["npx"], sse_trial=acc[mm]["sse_trial"].tolist(),
                     npx_trial=(NF - EVAL_FROM) * H * W, cnn_per_frame=(acc[mm]["cnn"] / trials).tolist()) for mm in METHODS}
    return dict(rows=rows, dt_codes={mm: codes[mm].tolist() for mm in DT}, switched_per_frame=(switched / trials).tolist(),
                timers_us_per_frame={k_: 1e6 * t / (trials * NF) for k_, t in timers.items()})


def flops_per_frame(cnn_tiles):
    """Estimated FLOPs per frame per method: Phase C's hand counts (gate.flops_estimate) for the checks plus
    cnn_tiles x one CNN tile (interior, 1.41 MFLOP)."""
    fl = G.flops_estimate()
    warp = fl["map_warp_x2"] // 2                                  # one warp of the previous output
    base = fl["triple_collocation"] + fl["arbiter"]
    over = {"always-on": base, "always-on-A": 0, "change-triggered": base + fl["change_stat"]}
    for mm in DT:
        over[mm] = base + fl["map_render"] + fl["map_stat"] + fl["sensor_stat"] + warp
    for mm in KF:
        over[mm] = base + warp
    return {mm: over[mm] + cnn_tiles[mm] * fl["cnn_per_tile_interior"] for mm in METHODS}, over, fl


# --- runner, criteria --------------------------------------------------------------------------------------

def first_pass(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(G2_CRIT)
    torch.set_num_threads(1)
    sd = crit["seed"]
    code, dirty = X.code_state()
    if args.dry:
        crit_hash, cnn_seed = "dry-run", args.cnn_override or sd["cnn"]
    else:
        crit_hash, cnn_seed = report.criteria_commit(G2_CRIT), sd["cnn"]
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    net = F.load_cnn(cnn_seed)
    t0 = time.time()
    th = G.calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    trials = args.trials or crit["trials"]
    for cond in (args.conds.split(",") if args.conds else list(CONDS)):
        t0 = time.time()
        res = run_condition(cond, net, trials, sd["trials"], th)
        print(f"{cond}: {time.time() - t0:.0f} s", flush=True)
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"gate2_first_pass_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, thresholds=th,
                             condition=cond, **res))


def _rmse(D, c, m):
    r = D[c]["rows"][m]
    return math.sqrt(r["sse"] / r["npx"])


def _ratio(D, c, a, b):
    return S.boot_ratio(np.asarray(D[c]["rows"][a]["sse_trial"]), np.asarray(D[c]["rows"][b]["sse_trial"]))


def _cnn(D, c, m):
    return float(np.mean(D[c]["rows"][m]["cnn_per_frame"]))


def evaluate(D):
    res = []
    det, any_ok = [], False
    for mm, n in zip(DT, NS):
        r, lo, hi = _ratio(D, "healthy_static", mm, "always-on")
        u = _cnn(D, "healthy_static", mm) / _cnn(D, "healthy_static", "always-on")
        ok = r <= 1.05 and u <= 0.4
        any_ok |= ok
        det.append(f"N={n}: RMSE {mm}/always-on {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.05; CNN evaluations "
                   f"{_cnn(D, 'healthy_static', mm):.2f} / 48 = {u:.3f} <= 0.4 -> {'meets' if ok else 'misses'}")
    res.append(dict(id="G1-healthy", passed=bool(any_ok), detail=det))
    det, ok = [], True
    for c in CONDS:
        for mm, kf, n in zip(DT, KF, NS):
            r, lo, hi = _ratio(D, c, mm, kf); ok &= r <= 1.0
            det.append(f"{c}, N={n}: {mm}/{kf} {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.0")
    res.append(dict(id="G2-vs-keyframe-reuse", passed=bool(ok), detail=det))
    det, ok = [], True
    for c in FAULTS:
        for mm, n in zip(DT, NS):
            r, lo, hi = _ratio(D, c, mm, "always-on"); ok &= r <= 1.05
            det.append(f"{c}, N={n}: {mm}/always-on {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.05")
    res.append(dict(id="G3-faults", passed=bool(ok), detail=det))
    r, lo, hi = _ratio(D, "healthy_static", "always-on", "always-on-A")
    det, ok = [f"healthy_static: always-on (arbiter)/always-on-A {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.02"], r <= 1.02
    for c in A_FAULT:
        r, lo, hi = _ratio(D, c, "always-on", "always-on-A"); ok &= r <= 0.6
        det.append(f"{c}: always-on (arbiter)/always-on-A {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 0.6")
    res.append(dict(id="G4-arbiter", passed=bool(ok), detail=det))
    return res


def combine(args):
    from harness import report
    crit_hash = report.criteria_commit(G2_CRIT)
    D = {}
    for c in CONDS:
        d = json.load(open(os.path.join(RES, f"gate2_first_pass_{c}.json")))
        assert d["criteria_commit"] == crit_hash, "a condition ran under different criteria"
        D[c] = d
    outcome = evaluate(D)
    conds = list(CONDS)
    L = [f"# Phase C2 first-pass results (criteria {crit_hash[:7]}, code "
         f"{', '.join(sorted({D[c]['code_commit'][:7] for c in conds}))}, {D['healthy_static']['trials']} trials per condition)\n",
         "## Pre-registered criteria\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Depth RMSE, frames 10-39 (m)\n", "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{_rmse(D, c, m):.4f}" for c in conds) + " |")
    L += ["\n## CNN tile evaluations per frame (mean over frames 0-39; always-on = 48)\n",
          "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    cnn = {c: {m: _cnn(D, c, m) for m in METHODS} for c in conds}
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{cnn[c][m]:.2f}" for c in conds) + " |")
    fl_tot = {c: flops_per_frame(cnn[c])[0] for c in conds}
    _, over, fl = flops_per_frame(cnn[conds[0]])
    L += ["\n## Estimated FLOPs per frame (MFLOP; hand-count checks + CNN tiles x 1.41 MFLOP)\n",
          "| method | overhead | " + " | ".join(conds) + " |", "|---|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | {over[m] / 1e6:.3f} | " + " | ".join(f"{fl_tot[c][m] / 1e6:.1f}" for c in conds) + " |")
    L += ["\n## RMSE ratios (paired bootstrap 95% CI over trials)\n", "| ratio | " + " | ".join(conds) + " |",
          "|---|" + "---|" * len(conds)]
    pairs = [(mm, "always-on") for mm in DT] + list(zip(DT, KF)) + [(kf, "always-on") for kf in KF] + \
        [("change-triggered", "always-on"), ("always-on", "always-on-A")]
    for a, b in pairs:
        cells = []
        for c in conds:
            x, lo, hi = _ratio(D, c, a, b); cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {b} | " + " | ".join(cells) + " |")
    L += ["\n## Decision-table cases (share of tile-frames, all frames): reuse / refresh / map disagrees / sensors disagree\n",
          "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for mm in DT:
        cells = []
        for c in conds:
            cc = np.asarray(D[c]["dt_codes"][mm]); s = cc.sum()
            cells.append(" / ".join(f"{x / s:.3f}" for x in cc))
        L.append(f"| {mm} | " + " | ".join(cells) + " |")
    L.append("| arbiter-switched tiles/frame | " + " | ".join(f"{np.mean(D[c]['switched_per_frame']):.2f}" for c in conds) + " |")
    L += ["\n## Robot-side wall-clock (us per frame per trial; numpy, batched; secondary)\n",
          "| timer | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for t in D["healthy_static"]["timers_us_per_frame"]:
        L.append(f"| {t} | " + " | ".join(f"{D[c]['timers_us_per_frame'][t]:.0f}" for c in conds) + " |")
    th = D["healthy_static"]["thresholds"]
    L += ["\n## Calibration (healthy static, seed 31, 200 trials; Phase C's frozen procedure)\n",
          f"k_arb {th['k_arb']:.4g}; tau_s {th['tau_s']:.4g}; tau_m {th['tau_m']:.4g} m; tau_d {th['tau_d']:.4g} m"]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "gate2_first_pass.json"),
                dict(criteria_commit=crit_hash, code_commits=sorted({D[c]["code_commit"] for c in conds}), criteria=outcome,
                     rmse={c: {m: _rmse(D, c, m) for m in METHODS} for c in conds}, cnn_per_frame=cnn,
                     flops_per_frame=fl_tot, flops_items=fl, thresholds=th))
    with open(os.path.join(RES, "gate2_first_pass.md"), "w") as f:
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
