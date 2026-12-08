"""AF-BB Phase A: confirm agreement fusion (criteria/agree_confirm.yaml).

Reuses usecases/tof_twosensor.py's realism model (camera B 5 cm to A's left, reprojection with the RA1 leak
filter, per-trial +/-20% confidence miscalibration) and its run_condition with change-triggered scheduling,
CNN on 24 of 48 tiles and fused raw depth on skipped tiles. Methods: ct-conf, ct-agree (frozen),
ct-grubbs-fusion, full-gpu.

Run:  python3 -m usecases.agree --confirm --seed-index I          (I = 0, 1, 2; one process each)
      python3 -m usecases.agree --confirm-combine                 (pool, criteria, results/agree_confirm.{json,md})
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

from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

A_METHODS = ["ct-conf", "ct-agree", "ct-grubbs-fusion", "full-gpu"]
A_CONDS = ["healthy", "sun_moderate_A", "silent_uniform_B", "silent_structured_B", "silent_intermittent_B",
           "two_silent"]
A_CRIT = os.path.join(ROOT, "criteria", "agree_confirm.yaml")
RES = os.path.join(ROOT, "results")


def code_state():
    from harness import report
    dirty = report.git("status", "--porcelain", "usecases", "harness", cwd=ROOT)
    return report.git("rev-parse", "HEAD", cwd=ROOT), bool(dirty)


def confirm_seed(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(A_CRIT)
    torch.set_num_threads(1)
    sd = crit["seeds"][args.seed_index]
    if args.dry:
        crit_hash = "dry-run"
        cnn_seed = args.cnn_override or sd["cnn"]
    else:
        crit_hash = report.criteria_commit(A_CRIT)
        cnn_seed = sd["cnn"]
        if not os.path.exists(os.path.join(F.T.MODELS, F.CNN_FILE.format(cnn_seed))):
            raise RuntimeError(f"CNN {cnn_seed} must be trained and committed before the run")
    code, dirty = code_state()
    if dirty and not args.dry:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    net = F.load_cnn(cnn_seed)
    trials = args.trials or crit["trials_per_seed"]
    rows = {}
    for c in A_CONDS:
        t0 = time.time()
        rows[c] = S.run_condition(dict(sunlight=0.0, chair="slow", b_noise=2.0, realism=c), net, None, trials,
                                  sd["trials"], A_METHODS)
        print(f"[seed {args.seed_index}] {c}: {time.time() - t0:.0f} s", flush=True)   # no metrics printed
    if not args.dry:
        os.makedirs(RES, exist_ok=True)
        report.save(os.path.join(RES, f"agree_confirm_seed{args.seed_index}.json"),
                    dict(criteria_commit=crit_hash, code_commit=code, seed=sd, trials=trials, rows=rows))


def summary(seed_rows):
    """seed_rows: list over seeds of {condition: [rows]} -> {condition: {method: pooled stats}}."""
    from harness.metrics import wilson
    out = {}
    for c in seed_rows[0]:
        out[c] = {}
        for m in A_METHODS:
            rs = [next(r for r in sr[c] if r["method"] == m) for sr in seed_rows]
            n = sum(r["n"] for r in rs)
            sse_t = np.concatenate([np.asarray(r["sse_trial"]) for r in rs])
            miss = sum(r["chair_miss_k"] for r in rs)
            p, lo, hi = wilson(miss, n)
            out[c][m] = dict(n=n, rmse=math.sqrt(sse_t.sum() / (n * rs[0]["npx_trial"])), sse_trial=sse_t,
                             chair_miss_k=miss, chair_miss=p, chair_miss_lo=lo, chair_miss_hi=hi,
                             cpu_us=float(np.mean([r["cpu_us"] for r in rs])),
                             w_alarm_onsets=sum(r["onsets"] for r in rs), frames=sum(r["frames"] for r in rs))
    return out


def ratio(S_, c, a, b):
    return S.boot_ratio(S_[c][a]["sse_trial"], S_[c][b]["sse_trial"])


def evaluate(S_):
    AG, CF, GR = "ct-agree", "ct-conf", "ct-grubbs-fusion"
    res = []

    def crit(cid, pairs):
        det, ok = [], True
        for c, a, b, thr in pairs:
            r, lo, hi = ratio(S_, c, a, b)
            ok &= r <= thr
            det.append(f"{c}: {a}/{b} {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= {thr}")
        res.append(dict(id=cid, passed=bool(ok), detail=det))
    crit("A1-silent-single", [(c, AG, CF, 0.85) for c in ("silent_uniform_B", "silent_structured_B", "silent_intermittent_B")])
    crit("A2-two-silent", [("two_silent", AG, CF, 0.85)])
    crit("A3-healthy", [("healthy", AG, CF, 1.05)])
    crit("A4-sun", [("sun_moderate_A", AG, CF, 1.25)])
    crit("A5-vs-grubbs", [(c, AG, GR, 1.05) for c in A_CONDS])
    return res


def strip(S_):
    return {c: {m: {k: v for k, v in d.items() if k != "sse_trial"} for m, d in ms.items()} for c, ms in S_.items()}


def results_md(pooled, outcome, per_seed, per_seed_S, seeds, crit_hash, codes):
    L = [f"# Phase A results (criteria {crit_hash[:7]}, code {', '.join(sorted({c[:7] for c in codes}))}, "
         f"{pooled['healthy']['ct-conf']['n']} trials per cell pooled over {len(seeds)} seeds)\n",
         "## Pre-registered criteria (pooled)\n", "| id | result | detail |", "|---|---|---|"]
    for o in outcome:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Per seed\n", "| seed (CNN / trials) | " + " | ".join(o["id"] for o in outcome) + " |",
          "|---|" + "---|" * len(outcome)]
    for sd, ps in zip(seeds, per_seed):
        L.append(f"| {sd['cnn']} / {sd['trials']} | " + " | ".join("PASS" if o["passed"] else "FAIL" for o in ps) + " |")
    L += ["\n## Per-pixel RMSE, frames 10-29 (m), pooled\n", "| method | " + " | ".join(A_CONDS) + " |",
          "|---|" + "---|" * len(A_CONDS)]
    for m in A_METHODS:
        L.append(f"| {m} | " + " | ".join(f"{pooled[c][m]['rmse']:.4f}" for c in A_CONDS) + " |")
    L += ["\n## RMSE ratios, pooled (paired bootstrap 95% CI over trials)\n", "| ratio | " + " | ".join(A_CONDS) + " |",
          "|---|" + "---|" * len(A_CONDS)]
    for a, b in (("ct-agree", "ct-conf"), ("ct-grubbs-fusion", "ct-conf"), ("ct-agree", "ct-grubbs-fusion"),
                 ("full-gpu", "ct-conf"), ("ct-agree", "full-gpu")):
        cells = []
        for c in A_CONDS:
            r, lo, hi = ratio(pooled, c, a, b)
            cells.append(f"{r:.3f} ({lo:.3f}-{hi:.3f})")
        L.append(f"| {a} / {b} | " + " | ".join(cells) + " |")
    L += ["\n## RMSE ratios per seed (point estimates)\n", "| seed | ratio | " + " | ".join(A_CONDS) + " |",
          "|---|---|" + "---|" * len(A_CONDS)]
    for sd, P in zip(seeds, per_seed_S):
        for a, b in (("ct-agree", "ct-conf"), ("ct-agree", "ct-grubbs-fusion")):
            L.append(f"| {sd['cnn']} | {a} / {b} | " + " | ".join(f"{ratio(P, c, a, b)[0]:.3f}" for c in A_CONDS) + " |")
    L += ["\n## Chair misses (trials, pooled; Wilson 95% CI)\n", "| method | " + " | ".join(A_CONDS) + " |",
          "|---|" + "---|" * len(A_CONDS)]
    for m in A_METHODS:
        L.append(f"| {m} | " + " | ".join(
            f"{pooled[c][m]['chair_miss_k']} / {pooled[c][m]['n']} ({pooled[c][m]['chair_miss_lo']:.3f}-"
            f"{pooled[c][m]['chair_miss_hi']:.3f})" for c in A_CONDS) + " |")
    L += ["\n## CPU per frame (us, fusion + scheduling bookkeeping, mean over seeds)\n",
          "| method | " + " | ".join(A_CONDS) + " |", "|---|" + "---|" * len(A_CONDS)]
    for m in A_METHODS:
        L.append(f"| {m} | " + " | ".join(f"{pooled[c][m]['cpu_us']:.0f}" for c in A_CONDS) + " |")
    return "\n".join(L) + "\n"


def confirm_combine(args):
    from harness import report
    crit = report.load_criteria(A_CRIT)
    crit_hash = report.criteria_commit(A_CRIT)
    n_seeds = len(crit["seeds"])
    seeds = [json.load(open(os.path.join(RES, f"agree_confirm_seed{i}.json"))) for i in range(n_seeds)]
    for sdat in seeds:
        assert sdat["criteria_commit"] == crit_hash, "a seed run used different criteria"
    pooled = summary([sdat["rows"] for sdat in seeds])
    outcome = evaluate(pooled)
    per_seed_S = [summary([sdat["rows"]]) for sdat in seeds]
    per_seed = [evaluate(x) for x in per_seed_S]
    codes = [sdat["code_commit"] for sdat in seeds]
    report.save(os.path.join(RES, "agree_confirm.json"),
                dict(criteria_commit=crit_hash, code_commits=codes, seeds=[sdat["seed"] for sdat in seeds],
                     pooled=strip(pooled), per_seed_summary=[strip(x) for x in per_seed_S],
                     criteria=outcome, per_seed_criteria=per_seed))
    md = results_md(pooled, outcome, per_seed, per_seed_S, [sdat["seed"] for sdat in seeds], crit_hash, codes)
    with open(os.path.join(RES, "agree_confirm.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--confirm-combine", action="store_true")
    ap.add_argument("--seed-index", type=int, default=0)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.confirm:
        return confirm_seed(args)
    if args.confirm_combine:
        return confirm_combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
