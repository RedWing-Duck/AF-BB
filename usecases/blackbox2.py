"""AF-BB Phase B2: corrected black-box design (criteria/agree_blackbox2.yaml).

Everything as Phase B (usecases/blackbox.py, reused unchanged: cameras A, B, C, depth-only fusion, silent
faults, calibration, triple collocation's estimator, change-triggered scheduling with the CNN on 24 of 48
tiles and fused raw depth on skipped tiles) except:
  - fill rule: a camera with no valid reprojection at a pixel is dropped at that pixel; the remaining valid
    cameras are fused (A is always valid, so at least one camera remains);
  - oracle: per-pixel inverse-variance weights from each camera's ACTUAL squared error against ground truth
    (so it includes reprojection error), EWMA over frames at the relay estimator's per-frame rate, including
    the current frame; a reference, not a strict bound;
  - new baselines: camera A alone; B alone and C alone (for best single camera in hindsight, chosen per
    trial after the fact from the three single-camera runs).

Run:  python3 -m usecases.blackbox2 --run --seed-index I --conds c1,c2,...     (any split over processes)
      python3 -m usecases.blackbox2 --combine                                  (criteria, results/blackbox2.{json,md})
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
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = X.H, X.W, X.NY, X.NX, X.CAMS
CONDS, SINGLE = X.CONDS, X.SINGLE
METHODS = ["equal", "static", "agree-2", "grubbs-2", "tc-3", "oracle", "A-only", "B-only", "C-only"]
A_N = 1 - (1 - F.ALPHA) ** (T.TILE * T.TILE)      # the relay estimator's per-frame EWMA rate
B2_CRIT = os.path.join(ROOT, "criteria", "agree_blackbox2.yaml")
RES = os.path.join(ROOT, "results")


def fuse_valid(m, prec, valid):
    """Inverse-variance fusion over the cameras valid at each pixel. prec {cam: precision, broadcastable
    to (B, H, W)}; a camera that is not valid at a pixel is dropped there. -> fused, fused std."""
    p = {c: np.where(valid[c], prec[c], 0.0) for c in CAMS}
    ps = sum(p.values())
    return sum(p[c] * m[c] for c in CAMS) / ps, np.sqrt(1 / ps)


class ErrorOracle:
    """Per-pixel EWMA of each camera's actual squared error vs the truth in A's view, updated with the
    current frame where the camera is valid (rate A_N), floored at 1e-6; weights = 1 / that."""

    def __init__(self):
        self.e = None

    def step(self, m, valid, truth):
        e2 = {c: (m[c] - truth) ** 2 for c in CAMS}
        if self.e is None:
            self.e = e2
        else:
            self.e = {c: np.where(valid[c], (1 - A_N) * self.e[c] + A_N * e2[c], self.e[c]) for c in CAMS}
        return fuse_valid(m, {c: 1 / np.maximum(self.e[c], 1e-6) for c in CAMS}, valid)


def run_condition(cond, net, trials, seed, static, tc_ref, chunk=50):
    kind = "slow"
    variants = S.chair_variants(kind, seed)
    NF = T.N_FRAMES
    acc = {m: dict(sse=0.0, npx=0, sse_trial=np.zeros(trials), chair_miss=np.zeros(trials, bool), cpu=0.0)
           for m in METHODS}
    ident = dict(n=0, ok=0, named={c: 0 for c in CAMS})
    ones = {c: 1.0 for c in CAMS}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        on_sched = X.intermittent_schedule(np.random.default_rng([seed, c0, 3]), Tc)
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        ag, gr, tc, orc = S.Agreement(), S.GrubbsFusion(), X.TripleCollocation(), ErrorOracle()
        prev = {m: None for m in METHODS}
        for k in range(NF):
            pos, yaw, pitch = F.path_pose(k)
            rend = S.truth(kind, variants, k)
            depth, _, _, obj = (np.stack([r[j] for r in rend])[row_var] for j in range(4))
            truths = {"A": tuple(np.stack([r[j] for r in rend])[row_var] for j in range(3))}
            for c in ("B", "C"):
                tb = X.truth_cam(kind, variants, k, c)
                truths[c] = tuple(np.stack([r[j] for r in tb])[row_var] for j in range(3))
            pose_now = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                        pitch + T.POSE_ANG * rng.standard_normal(Tc))
            active = T.ONSET <= k < T.ONSET + T.DURATION
            # m: B, C hold A's value where invalid (Phase B's frame(), unchanged); the estimators see that as in
            # Phase B, the fusion step below drops the invalid camera at that pixel
            m, sd, fpix, valid = X.frame(cond, k, truths, rng, on_sched, pose_now)
            fused, sig = {}, {}
            t0 = time.perf_counter()
            fused["equal"] = fuse_valid(m, ones, valid)[0]
            sig["equal"] = np.full((Tc, H, W), math.sqrt(sum(static[c] for c in CAMS)) / 3)     # as Phase B
            acc["equal"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["static"], sig["static"] = fuse_valid(m, {c: 1 / static[c] for c in CAMS}, valid)
            acc["static"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["agree-2"], sig["agree-2"], _ = ag.step(m["A"], m["B"], pose_now)   # = A where B is invalid
            acc["agree-2"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            fused["grubbs-2"], sig["grubbs-2"], _ = gr.step(m["A"], m["B"], pose_now)
            acc["grubbs-2"]["cpu"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            v = tc.variances(m)
            fused["tc-3"], sig["tc-3"] = fuse_valid(m, {c: F.untile(1 / v[c]) for c in CAMS}, valid)
            acc["tc-3"]["cpu"] += time.perf_counter() - t0
            fused["oracle"], sig["oracle"] = orc.step(m, valid, depth)
            fused["A-only"], sig["A-only"] = m["A"], np.full((Tc, H, W), math.sqrt(static["A"]))
            for c in ("B", "C"):
                fused[f"{c}-only"] = np.where(valid[c], m[c], m["A"])
                sig[f"{c}-only"] = np.where(valid[c], math.sqrt(static[c]), math.sqrt(static["A"]))
            if active and cond in SINGLE:                # C3: which camera does triple collocation name?
                fc = SINGLE[cond]
                truth_t = F.tiles(fpix[fc], NY, NX).any(-1)
                rel = np.stack([v[c] / tc_ref[c] for c in CAMS])
                named = rel.argmax(0)
                ident["n"] += int(truth_t.sum()); ident["ok"] += int((truth_t & (named == CAMS.index(fc))).sum())
                for j, c in enumerate(CAMS):
                    ident["named"][c] += int((truth_t & (named == j)).sum())
            chair_px = obj == S.CHAIR
            n_chair = chair_px.sum((1, 2))
            for meth in METHODS:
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
    rows = [dict(method=m, n=trials, sse=acc[m]["sse"], npx=acc[m]["npx"], sse_trial=acc[m]["sse_trial"].tolist(),
                 npx_trial=T.DURATION * H * W, chair_miss_k=int(acc[m]["chair_miss"].sum()),
                 cpu_us=1e6 * acc[m]["cpu"] / (trials * NF)) for m in METHODS]
    return rows, ident


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(B2_CRIT)
    torch.set_num_threads(1)
    sd = crit["seeds"][args.seed_index]
    code, dirty = X.code_state()
    if args.dry:
        crit_hash, cnn_seed = "dry-run", args.cnn_override or sd["cnn"]
    else:
        crit_hash, cnn_seed = report.criteria_commit(B2_CRIT), sd["cnn"]
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    net = F.load_cnn(cnn_seed)
    t0 = time.time()
    static, tc_ref = X.calibrate()
    print(f"[seed {args.seed_index}] calibration {time.time() - t0:.0f} s", flush=True)
    trials = args.trials or crit["trials_per_seed"]
    for cond in (args.conds.split(",") if args.conds else list(CONDS)):
        t0 = time.time()
        rows, ident = run_condition(cond, net, trials, sd["trials"], static, tc_ref)
        print(f"[seed {args.seed_index}] {cond}: {time.time() - t0:.0f} s", flush=True)      # no metrics printed
        if not args.dry:
            os.makedirs(RES, exist_ok=True)
            report.save(os.path.join(RES, f"blackbox2_seed{args.seed_index}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, static=static,
                             tc_ref=tc_ref, condition=cond, rows=rows, ident=ident))


# --- pooling and criteria ---------------------------------------------------------------------------------

def load(seed_indices, crit_hash):
    """-> {cond: {"sse_trial": {method: array over trials of the given seeds}, "npx_trial", "ident", "chair"}}."""
    D = {}
    for c in CONDS:
        files = [json.load(open(os.path.join(RES, f"blackbox2_seed{i}_{c}.json"))) for i in seed_indices]
        for d in files:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        rows = [{r["method"]: r for r in d["rows"]} for d in files]
        st = {m: np.concatenate([np.asarray(r[m]["sse_trial"]) for r in rows]) for m in METHODS}
        st["best-hindsight"] = np.minimum(np.minimum(st["A-only"], st["B-only"]), st["C-only"])
        ident = dict(n=sum(d["ident"]["n"] for d in files), ok=sum(d["ident"]["ok"] for d in files),
                     named={x: sum(d["ident"]["named"][x] for d in files) for x in CAMS})
        D[c] = dict(sse_trial=st, npx_trial=rows[0]["tc-3"]["npx_trial"], ident=ident,
                    chair={m: sum(r[m]["chair_miss_k"] for r in rows) for m in METHODS},
                    n=len(st["tc-3"]), cpu={m: float(np.mean([r[m]["cpu_us"] for r in rows])) for m in METHODS},
                    code=sorted({d["code_commit"] for d in files}), static=[d["static"] for d in files],
                    tc_ref=[d["tc_ref"] for d in files])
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
    faulted = [c for c in CONDS if c != "healthy"]
    crit("C1-faults", [p for c in faulted for p in ((c, "tc-3", "equal", 0.8), (c, "tc-3", "static", 0.9))])
    crit("C2-healthy", [("healthy", "tc-3", "static", 1.05)])
    n = sum(D[c]["ident"]["n"] for c in SINGLE); k = sum(D[c]["ident"]["ok"] for c in SINGLE)
    p, lo, hi = wilson(k, n)
    det = [f"pooled over {', '.join(SINGLE)}: {k} / {n} = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.9"]
    for c in SINGLE:
        i = D[c]["ident"]
        det.append(f"(reported) {c}: {i['ok']} / {i['n']} = {i['ok'] / max(i['n'], 1):.3f}; named A/B/C "
                   f"{i['named']['A']}/{i['named']['B']}/{i['named']['C']}")
    res.append(dict(id="C3-isolation", passed=bool(p >= 0.9), detail=det))
    crit("C4-two-faults", [("two_faults", "tc-3", "agree-2", 1.0)])
    crit("C5-vs-A-alone", [(c, "tc-3", "A-only", 1.0) for c in CONDS])
    return res


def tables(D, seeds_label):
    L = [f"\n### Per-pixel RMSE, frames 10-29 (m) - {seeds_label}\n",
         "| method | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for m in METHODS + ["best-hindsight"]:
        L.append(f"| {m} | " + " | ".join(f"{rmse(D, c, m):.4f}" for c in CONDS) + " |")
    L += [f"\n### RMSE ratios (paired bootstrap 95% CI over trials) - {seeds_label}\n",
          "| ratio | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a, b in (("tc-3", "equal"), ("tc-3", "static"), ("tc-3", "agree-2"), ("tc-3", "grubbs-2"), ("tc-3", "A-only"),
                 ("tc-3", "oracle"), ("tc-3", "best-hindsight"), ("agree-2", "grubbs-2"), ("agree-2", "A-only"),
                 ("static", "A-only"), ("equal", "A-only"), ("oracle", "A-only")):
        cells = []
        for c in CONDS:
            x, lo, hi = ratio(D, c, a, b)
            cells.append(f"{x:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {b} | " + " | ".join(cells) + " |")
    return L


def combine(args):
    from harness import report
    crit = report.load_criteria(B2_CRIT)
    crit_hash = report.criteria_commit(B2_CRIT)
    idx = list(range(len(crit["seeds"])))
    pooled = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    outcome = evaluate(pooled)
    ps_out = [evaluate(P) for P in per_seed]
    codes = sorted({x for c in CONDS for x in pooled[c]["code"]})
    L = [f"# Phase B2 results (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, "
         f"{pooled['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         "## Pre-registered criteria (pooled)\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Per seed\n", "| seed (CNN / trials) | " + " | ".join(o["id"] for o in outcome) + " |",
          "|---|" + "---|" * len(outcome)]
    for sd, ps in zip(crit["seeds"], ps_out):
        L.append(f"| {sd['cnn']} / {sd['trials']} | " + " | ".join("PASS" if o["passed"] else "FAIL" for o in ps) + " |")
    L += tables(pooled, "pooled")
    for sd, P in zip(crit["seeds"], per_seed):
        L += tables(P, f"seed {sd['cnn']} / {sd['trials']}")
    L += ["\n## Chair misses (trials, pooled)\n", "| method | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for m in METHODS:
        L.append(f"| {m} | " + " | ".join(f"{pooled[c]['chair'][m]} / {pooled[c]['n']}" for c in CONDS) + " |")
    L += ["\n## CPU per frame (us, fusion only, mean over seeds; single-camera and oracle not timed)\n",
          "| method | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for m in ("equal", "static", "agree-2", "grubbs-2", "tc-3"):
        L.append(f"| {m} | " + " | ".join(f"{pooled[c]['cpu'][m]:.0f}" for c in CONDS) + " |")
    L += ["\n## Calibration (healthy, seed 31, 200 trials; identical in every process)\n",
          "static variances (m^2): " + ", ".join(f"{c} {pooled['healthy']['static'][0][c]:.3g}" for c in CAMS),
          "\ntriple-collocation healthy levels (m^2): " + ", ".join(f"{c} {pooled['healthy']['tc_ref'][0][c]:.3g}" for c in CAMS)]
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "blackbox2.json"),
                dict(criteria_commit=crit_hash, code_commits=codes, seeds=crit["seeds"], criteria=outcome,
                     per_seed_criteria=ps_out,
                     rmse={c: {m: rmse(pooled, c, m) for m in METHODS + ["best-hindsight"]} for c in CONDS},
                     rmse_per_seed=[{c: {m: rmse(P, c, m) for m in METHODS + ["best-hindsight"]} for c in CONDS}
                                    for P in per_seed],
                     ident={c: pooled[c]["ident"] for c in CONDS}))
    with open(os.path.join(RES, "blackbox2.md"), "w") as f:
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
