"""AF-BB arbiter confirmation (criteria/arbiter_confirm.yaml).

Frozen arbiter from Phase C / C2 (usecases/gate.py, unchanged): camera A by default; per tile, triple-collocation
(TC) fusion of the valid cameras when TC's v_A > k_arb v_B and v_A > k_arb v_C, re-evaluated every frame. Raw depth
output (no reuse, no map). Compute: change-triggered CNN scheduling, the same rule for every method (Phase C's:
CNN on tiles whose tile mean |fused_k - fused_k-1| of the method's own fused image > tau_d; raw fused depth
elsewhere; frame 0 all tiles). Comparators from Phase B2 (usecases/blackbox2.py, unchanged): A alone, equal
weighting, static calibration, TC fusion always on, the error oracle (reference). Moving chair in every condition.

Run:  python3 -m usecases.arbiter --run --seed-index I --conds c1,c2,...
      python3 -m usecases.arbiter --combine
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
from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = G.H, G.W, G.NY, G.NX, G.CAMS
LEVEL = G.LEVEL
EVAL_FROM = G.EVAL_FROM                           # RMSE over frames 10-39, as Phase C / C2
_ONES = np.ones((H, W))
CONDS = {   # every condition has the moving chair; faults in frames 10-29
    "healthy": ({}, None),
    "silent_A": ({"A": LEVEL * _ONES}, None),
    "sun_A": ({}, (LEVEL, "right_half")),
    "silent_B": ({"B": LEVEL * _ONES}, None),
    "silent_C": ({"C": LEVEL * _ONES}, None),
    "two_faults": ({"A": LEVEL * S.LEFT_THIRD, "B": LEVEL * S.GRAD_RIGHT}, None),
}
A_FAULTED = ["silent_A", "sun_A", "two_faults"]
METHODS = ["arbiter", "A-only", "equal", "static", "tc-always", "oracle"]
K_CRIT = os.path.join(ROOT, "criteria", "arbiter_confirm.yaml")
RES = os.path.join(ROOT, "results")


def a_fault_pixels(cond, k):
    """(H, W) bool: pixels where camera A's fault adds noise in frame k (A is never reprojected)."""
    faults, sun = CONDS[cond]
    if not (T.ONSET <= k < T.ONSET + T.DURATION):
        return np.zeros((H, W), bool)
    px = faults["A"] > 0 if "A" in faults else np.zeros((H, W), bool)
    if sun:
        px = px | S.REGION[sun[1]]
    return px


def run_condition(cond, net, trials, seed, th, chunk=50):
    faults, sun = CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    static = th["static"]
    acc = {m: dict(sse=0.0, npx=0, sse_trial=np.zeros(trials), cnn=np.zeros(NF)) for m in METHODS}
    sw_all = sw_tiles = 0                         # switched tile-frames / all tile-frames (frames 0-39)
    fa_n = fa_sw = 0                              # A-faulted tile-frames / of those switched
    sw_frame = np.zeros(NF)
    ones = {c: 1.0 for c in CAMS}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        tc, orc = X.TripleCollocation(), Y.ErrorOracle()
        prev = {m: None for m in METHODS}
        for k in range(NF):
            truths, _ = G.truths_at("moving", variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid = G.frame(faults, sun, k, truths, rng, pose)
            v = tc.variances(m)
            fused, sig = {}, {}
            fused["arbiter"], sig["arbiter"], sw = G.arbiter(m, valid, v, th["k_arb"], static["A"])
            fused["A-only"], sig["A-only"] = m["A"], np.full((Tc, H, W), math.sqrt(static["A"]))
            fused["equal"] = Y.fuse_valid(m, ones, valid)[0]
            sig["equal"] = np.full((Tc, H, W), math.sqrt(sum(static[c] for c in CAMS)) / 3)
            fused["static"], sig["static"] = Y.fuse_valid(m, {c: 1 / static[c] for c in CAMS}, valid)
            fused["tc-always"], sig["tc-always"] = Y.fuse_valid(m, {c: F.untile(1 / v[c]) for c in CAMS}, valid)
            fused["oracle"], sig["oracle"] = orc.step(m, valid, depth)
            sw_all += int(sw.sum()); sw_tiles += sw.size; sw_frame[k] += sw.sum()
            fa = F.tiles(a_fault_pixels(cond, k)[None], NY, NX).any(-1)[0]      # (NY, NX)
            fa_n += int(fa.sum()) * Tc; fa_sw += int((sw & fa[None]).sum())
            for mm in METHODS:
                f = fused[mm]
                dstat = F.tiles(np.abs(f - prev[mm]), NY, NX).mean(-1) if prev[mm] is not None \
                    else np.full((Tc, NY, NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[mm] = f
                cnn = S._cnn(net, f, sig[mm])
                out = np.where(F.untile(mask.astype(float)) > 0, cnn, f)
                a = acc[mm]
                a["cnn"][k] += float(mask.sum())
                if k >= EVAL_FROM:
                    e2 = (out - depth) ** 2
                    a["sse"] += float(e2.sum()); a["npx"] += e2.size
                    a["sse_trial"][ti] += e2.sum((1, 2))
    rows = {mm: dict(n=trials, sse=acc[mm]["sse"], npx=acc[mm]["npx"], sse_trial=acc[mm]["sse_trial"].tolist(),
                     npx_trial=(NF - EVAL_FROM) * H * W, cnn_per_frame=(acc[mm]["cnn"] / trials).tolist()) for mm in METHODS}
    return dict(rows=rows, switched=sw_all, tile_frames=sw_tiles, a_fault_tile_frames=fa_n, a_fault_switched=fa_sw,
                switched_per_frame=(sw_frame / trials).tolist())


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(K_CRIT)
    torch.set_num_threads(1)
    sd = crit["seeds"][args.seed_index]
    code, dirty = X.code_state()
    if args.dry:
        crit_hash, cnn_seed = "dry-run", args.cnn_override or sd["cnn"]
    else:
        crit_hash, cnn_seed = report.criteria_commit(K_CRIT), sd["cnn"]
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    net = F.load_cnn(cnn_seed)
    t0 = time.time()
    th = G.calibrate()
    print(f"[seed {args.seed_index}] calibration {time.time() - t0:.0f} s", flush=True)
    trials = args.trials or crit["trials_per_seed"]
    for cond in (args.conds.split(",") if args.conds else list(CONDS)):
        t0 = time.time()
        res = run_condition(cond, net, trials, sd["trials"], th)
        print(f"[seed {args.seed_index}] {cond}: {time.time() - t0:.0f} s", flush=True)
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"arbiter_seed{args.seed_index}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, thresholds=th,
                             condition=cond, **res))


# --- pooling and criteria ------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        files = [json.load(open(os.path.join(RES, f"arbiter_seed{i}_{c}.json"))) for i in idx]
        for d in files:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        D[c] = dict(sse_trial={m: np.concatenate([np.asarray(d["rows"][m]["sse_trial"]) for d in files]) for m in METHODS},
                    npx_trial=files[0]["rows"]["arbiter"]["npx_trial"],
                    cnn={m: float(np.mean([np.mean(d["rows"][m]["cnn_per_frame"]) for d in files])) for m in METHODS},
                    switched=sum(d["switched"] for d in files), tile_frames=sum(d["tile_frames"] for d in files),
                    fa_n=sum(d["a_fault_tile_frames"] for d in files), fa_sw=sum(d["a_fault_switched"] for d in files),
                    code=sorted({d["code_commit"] for d in files}), th=files[0]["thresholds"])
        D[c]["n"] = len(D[c]["sse_trial"]["arbiter"])
    return D


def rmse(D, c, m):
    return math.sqrt(D[c]["sse_trial"][m].sum() / (D[c]["n"] * D[c]["npx_trial"]))


def ratio(D, c, a, b):
    return S.boot_ratio(D[c]["sse_trial"][a], D[c]["sse_trial"][b])


def evaluate(D):
    from harness.metrics import wilson
    res = []

    def crit(cid, pairs):
        det, ok = [], True
        for c, a, b, thr in pairs:
            x, lo, hi = ratio(D, c, a, b); ok &= x <= thr
            det.append(f"{c}: {a}/{b} {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= {thr}")
        res.append(dict(id=cid, passed=bool(ok), detail=det))
    crit("K1-healthy", [("healthy", "arbiter", "A-only", 1.02)])
    crit("K2-A-faulted", [(c, "arbiter", "A-only", 0.6) for c in ("silent_A", "sun_A")])
    crit("K3-fault-elsewhere", [(c, "arbiter", "A-only", 1.02) for c in ("silent_B", "silent_C")])
    crit("K4-A-and-B", [("two_faults", "arbiter", "A-only", 0.8), ("two_faults", "arbiter", "tc-always", 1.0)])
    k, n = D["healthy"]["switched"], D["healthy"]["tile_frames"]
    p, lo, hi = wilson(k, n)
    res.append(dict(id="K5-false-switches", passed=bool(p <= 0.01),
                    detail=[f"healthy: {k} / {n} tile-frames switched = {p:.5f} (95% CI {lo:.5f}-{hi:.5f}) <= 0.01"]))
    k = sum(D[c]["fa_sw"] for c in A_FAULTED); n = sum(D[c]["fa_n"] for c in A_FAULTED)
    p, lo, hi = wilson(k, n)
    det = [f"pooled over {', '.join(A_FAULTED)}: {k} / {n} = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.9"]
    for c in A_FAULTED:
        det.append(f"(reported) {c}: {D[c]['fa_sw']} / {D[c]['fa_n']} = {D[c]['fa_sw'] / max(D[c]['fa_n'], 1):.4f}")
    res.append(dict(id="K6-switch-when-A-faulted", passed=bool(p >= 0.9), detail=det))
    return res


def tables(D, label):
    conds = list(CONDS)
    L = [f"\n### Depth RMSE, frames 10-39 (m) - {label}\n", "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{rmse(D, c, m):.4f}" for c in conds) + " |")
    L += [f"\n### RMSE ratios (paired bootstrap 95% CI) - {label}\n", "| ratio | " + " | ".join(conds) + " |",
          "|---|" + "---|" * len(conds)]
    for b in ("A-only", "equal", "static", "tc-always", "oracle"):
        cells = []
        for c in conds:
            x, lo, hi = ratio(D, c, "arbiter", b); cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| arbiter / {b} | " + " | ".join(cells) + " |")
    L += [f"\n### CNN tile evaluations per frame (change-triggered; mean over frames 0-39) - {label}\n",
          "| method | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{D[c]['cnn'][m]:.2f}" for c in conds) + " |")
    L += [f"\n### Arbiter switching - {label}\n", "| | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds),
          "| switched / all tile-frames | " + " | ".join(f"{D[c]['switched'] / D[c]['tile_frames']:.4f}" for c in conds) + " |",
          "| switched / A-faulted tile-frames | " + " | ".join(
              f"{D[c]['fa_sw'] / D[c]['fa_n']:.4f}" if D[c]["fa_n"] else "-" for c in conds) + " |"]
    return L


def combine(args):
    from harness import report
    crit = report.load_criteria(K_CRIT)
    crit_hash = report.criteria_commit(K_CRIT)
    idx = list(range(len(crit["seeds"])))
    pooled = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    outcome = evaluate(pooled)
    ps_out = [evaluate(P) for P in per_seed]
    codes = sorted({x for c in CONDS for x in pooled[c]["code"]})
    L = [f"# Arbiter confirmation results (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, "
         f"{pooled['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         "## Pre-registered criteria (pooled)\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Per seed\n", "| seed (CNN / trials) | " + " | ".join(o["id"] for o in outcome) + " |",
          "|---|" + "---|" * len(outcome)]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"| {sd['cnn']} / {sd['trials']} | " + " | ".join("PASS" if o["passed"] else "FAIL" for o in ps) + " |")
    L += ["\n## Per-seed criterion details\n"]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"- **{sd['cnn']} / {sd['trials']}:** " + "; ".join(
            f"{o['id']} {'PASS' if o['passed'] else 'FAIL'} ({' | '.join(o['detail'])})" for o in ps))
    L += tables(pooled, "pooled")
    for sd, P in zip(crit["seeds"], per_seed):
        L += tables(P, f"seed {sd['cnn']} / {sd['trials']}")
    th = pooled["healthy"]["th"]
    L += ["\n## Calibration (healthy static, seed 31, 200 trials; Phase C's frozen procedure)\n",
          f"k_arb {th['k_arb']:.4g}; tau_d {th['tau_d']:.4g} m; static variances " +
          ", ".join(f"{c} {th['static'][c]:.3g}" for c in CAMS)]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "arbiter.json"),
                dict(criteria_commit=crit_hash, code_commits=codes, seeds=crit["seeds"], criteria=outcome,
                     per_seed_criteria=ps_out, rmse={c: {m: rmse(pooled, c, m) for m in METHODS} for c in CONDS},
                     rmse_per_seed=[{c: {m: rmse(P, c, m) for m in METHODS} for c in CONDS} for P in per_seed],
                     cnn_per_frame={c: pooled[c]["cnn"] for c in CONDS}, thresholds=th))
    with open(os.path.join(RES, "arbiter.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--seed-index", type=int, default=0)
    ap.add_argument("--conds", default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
