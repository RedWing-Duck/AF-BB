"""AF-BB arbiter parameter sweep, then confirmation (criteria/arbiter_sweep.yaml).

Part 1: one knob at a time on the development seeds (the arbiter confirmation's CNNs and trial seeds); every other knob
at its frozen value (REPORT_ARBITER.md). Part 2 (only if some knob changes): the combined tuned arbiter against the
frozen one on fresh seeds.

Knobs (frozen value first):
  K1 target   false-alarm target of the k calibration: 1% per frame | 1% per region-frame
  K2 half     EWMA half-life, as a multiple of the frozen one (per-frame rate a_n = 1 - 0.98^64): 1 | 0.5 | 2 | 4
  K3 clear    switch-back: clear when the switch statistic falls to clear x k, after a minimum hold of `hold` frames:
              (1.0, 0) | (0.75, 0/2/4) | (0.5, 0/2/4)
  K4 clip     winsorizing clip level (x the region's EWMA): 9 | 4.5 | 18
  K5 fill     variance-estimate inputs: invalid B/C pixels take A's value | invalid pixels dropped from the statistics
k is recalibrated with the frozen procedure for every arm whose statistic or target changes (K1, K2, K4, K5); K3 keeps
the frozen switch-on k. Everything else as the arbiter confirmation (usecases/arbiter.py, gate.py, fdi.py frames).

Run:  python3 -m usecases.sweep --calibrate --part 1 | 2
      python3 -m usecases.sweep --run --part 1 | 2 --jobs i:cond,...
      python3 -m usecases.sweep --combine --part 1 | 2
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
from usecases import fdi as FD  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = G.H, G.W, G.NY, G.NX, G.CAMS
A_N0 = 1 - (1 - F.ALPHA) ** (T.TILE * T.TILE)
FROZEN = dict(target="frame", half=1.0, clear=1.0, hold=0, clip=float(F.CLIP), fill="A")
KNOBS = {
    "K1": [("target", "region")],
    "K2": [("half", 0.5), ("half", 2.0), ("half", 4.0)],
    "K3": [(("clear", "hold"), (c, h)) for c in (0.75, 0.5) for h in (0, 2, 4)],
    "K4": [("clip", 4.5), ("clip", 18.0)],
    "K5": [("fill", "drop")],
}
CONDS = ["healthy", "silent_A", "sun_A", "silent_B", "silent_C", "two_faults", "intermittent_A", "recovery"]
FAULTED = CONDS[1:]
SHARED_ARB = ["healthy", "silent_A", "sun_A", "silent_B", "silent_C", "two_faults"]    # arbiter confirmation files
SHARED_FDI = ["intermittent_A", "recovery"]                                            # the FDI study's arbiter arm
EVAL_FROM = 10
PAIRS = (("A", "B"), ("A", "C"), ("B", "C"))
S_CRIT = os.path.join(ROOT, "criteria", "arbiter_sweep.yaml")
RES = os.path.join(ROOT, "results")


def arm_params(name):
    p = dict(FROZEN)
    if name == "frozen":
        return p
    knob, idx = name.split("-")[0], int(name.split("-")[1])
    key, val = KNOBS[knob][idx]
    if isinstance(key, tuple):
        p.update(dict(zip(key, val)))
    else:
        p[key] = val
    return p


def arm_label(name):
    if name == "frozen":
        return "frozen"
    p, knob = arm_params(name), name.split("-")[0]
    return {"K1": f"target {p['target']}", "K2": f"half-life x{p['half']:g}", "K3": f"clear {p['clear']:g}k, hold {p['hold']}",
            "K4": f"clip x{p['clip'] / F.CLIP:g}", "K5": f"fill {p['fill']}"}[knob]


PART1_ARMS = ["frozen"] + [f"{k}-{i}" for k, vals in KNOBS.items() for i in range(len(vals))]


# --- estimator and arbiter --------------------------------------------------------------------------------------

class TC8:
    """The frozen TC estimator on 8x8 tiles (Agreement._update / tof_followup.Relay arithmetic) with the rate a, the
    clip level and the fill rule as parameters. Frozen parameters take exactly the frozen code path (unit-tested)."""

    def __init__(self, p):
        self.a = A_N0 if p["half"] == 1.0 else 1 - (1 - A_N0) ** (1 / p["half"])
        self.clip, self.fill = p["clip"], p["fill"]
        self.e = {}

    def _one(self, key, r, ok):
        r2 = F.tiles(r ** 2, NY, NX)
        if ok is None:
            if key not in self.e:
                self.e[key] = r2.mean(-1)
                return self.e[key]
            n = r2.shape[-1]
            cap = self.clip * self.e[key][..., None]
            burst = (r2 > cap).sum(-1) > F.BURST * n / (T.TILE * T.TILE)
            r2c = np.where(burst[..., None], r2, np.minimum(r2, cap))
            self.e[key] = (1 - self.a) * self.e[key] + self.a * r2c.mean(-1)
            return self.e[key]
        okt = F.tiles(ok.astype(float), NY, NX) > 0.5
        n = okt.sum(-1)
        r2z = np.where(okt, r2, 0.0)
        mean_ok = r2z.sum(-1) / np.maximum(n, 1)
        if key not in self.e:
            self.e[key] = np.where(n > 0, mean_ok, r2.mean(-1))
            return self.e[key]
        cap = self.clip * self.e[key][..., None]
        burst = (okt & (r2z > cap)).sum(-1) > F.BURST * n / (T.TILE * T.TILE)
        r2c = np.where(burst[..., None], r2z, np.minimum(r2z, cap)) * okt
        new = (1 - self.a) * self.e[key] + self.a * r2c.sum(-1) / np.maximum(n, 1)
        self.e[key] = np.where(n > 0, new, self.e[key])            # no valid sample in the region: hold
        return self.e[key]

    def variances(self, m, valid):
        ok = {("A", "B"): None, ("A", "C"): None, ("B", "C"): None}
        if self.fill == "drop":
            ok = {("A", "B"): valid["B"], ("A", "C"): valid["C"], ("B", "C"): valid["B"] & valid["C"]}
        d = {p: self._one("".join(p).lower(), m[p[0]] - m[p[1]], ok[p]) for p in PAIRS}
        v = {"A": (d[("A", "B")] + d[("A", "C")] - d[("B", "C")]) / 2, "B": (d[("A", "B")] + d[("B", "C")] - d[("A", "C")]) / 2,
             "C": (d[("A", "C")] + d[("B", "C")] - d[("A", "B")]) / 2}
        return {c: np.maximum(x, 1e-6) for c, x in v.items()}


class Arbiter:
    """The frozen arbiter's switch test (v_A > k v_B and v_A > k v_C) with a switch-back rule: a switched region stays
    switched while v_A > clear k v_B and v_A > clear k v_C, or for at least `hold` frames after switching on."""

    def __init__(self, shape, p, k, static_a):
        self.p, self.k, self.static_a = p, k, static_a
        self.sw = np.zeros(shape, bool)
        self.age = np.zeros(shape, int)

    def step(self, m, valid, v):
        k, c, h = self.k, self.p["clear"], self.p["hold"]
        on = (v["A"] > k * v["B"]) & (v["A"] > k * v["C"])
        if c == 1.0 and h == 0:
            sw = on
        else:
            stay = (v["A"] > c * k * v["B"]) & (v["A"] > c * k * v["C"])
            sw = on | (self.sw & (stay | (self.age < h)))
        self.age = np.where(sw, np.where(self.sw, self.age + 1, 1), 0)
        self.sw = sw
        tcf, tcs = Y.fuse_valid(m, {cc: F.untile(1 / v[cc]) for cc in CAMS}, valid)
        swp = F.untile(sw.astype(float)) > 0
        return np.where(swp, tcf, m["A"]), np.where(swp, tcs, math.sqrt(self.static_a)), sw


# --- calibration ---------------------------------------------------------------------------------------------------

def calibrate(designs, seed=31, trials=200):
    """gate.calibrate (k_arb, tau_d, static, tc_ref) unchanged, then one pass over the same healthy data (static scene,
    seed 31, 200 trials, frames k >= 5) per design: the switch statistic min(v_A / v_B, v_A / v_C) per region-frame;
    k = 99th percentile of the per-frame max over regions (target 'frame', the frozen procedure) or of all region-frames
    (target 'region'). designs: {name: params}."""
    th = G.calibrate(seed, trials)
    rng = np.random.default_rng(seed)
    ests = {n: TC8(p) for n, p in designs.items()}
    stats = {n: [] for n in designs}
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
        for n, est in ests.items():
            v = est.variances(m, valid)
            r = np.minimum(v["A"] / v["B"], v["A"] / v["C"])
            if k >= 5:
                stats[n].append(r.max((1, 2)) if designs[n]["target"] == "frame" else r.ravel())
    th["k"] = {n: float(np.quantile(np.concatenate(stats[n]), 0.99)) for n in designs}
    return th


# --- one condition --------------------------------------------------------------------------------------------------

def run_condition(cond, net, trials, seed, th, designs, chunk=50):
    faults, sun, (f0, f1), inter = FD.CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {a: dict(sse_trial=np.zeros(trials), cnn=np.zeros(NF), sw=0, rf=0, fa_sw=0, fa_n=0) for a in designs}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        on_sched = S.intermittent_schedule(np.random.default_rng([seed, c0, 3]), Tc) if inter else None
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        ests = {a: TC8(p) for a, p in designs.items()}
        arbs = {a: Arbiter((Tc, NY, NX), p, th["k"][a], th["static"]["A"]) for a, p in designs.items()}
        prev = {a: None for a in designs}
        for k in range(NF):
            truths, _ = G.truths_at("moving", variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid, fpix = FD.frame(cond, k, truths, rng, pose, on_sched)
            fa = F.tiles(fpix["A"], NY, NX).any(-1)
            for a in designs:
                f, sg, sw = arbs[a].step(m, valid, ests[a].variances(m, valid))
                dstat = F.tiles(np.abs(f - prev[a]), NY, NX).mean(-1) if prev[a] is not None \
                    else np.full((Tc, NY, NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[a] = f
                out = np.where(F.untile(mask.astype(float)) > 0, S._cnn(net, f, sg), f)
                r = acc[a]
                r["cnn"][k] += float(mask.sum()); r["sw"] += int(sw.sum()); r["rf"] += sw.size
                r["fa_sw"] += int((sw & fa).sum()); r["fa_n"] += int(fa.sum())
                if k >= EVAL_FROM:
                    r["sse_trial"][ti] += ((out - depth) ** 2).sum((1, 2))
    return {a: dict(sse_trial=acc[a]["sse_trial"].tolist(), cnn_per_frame=(acc[a]["cnn"] / trials).tolist(),
                    switched=acc[a]["sw"], region_frames=acc[a]["rf"], a_fault_switched=acc[a]["fa_sw"],
                    a_fault_region_frames=acc[a]["fa_n"]) for a in designs}


# --- designs per part ---------------------------------------------------------------------------------------------

def designs_for(part):
    if part == 1:
        return {a: arm_params(a) for a in PART1_ARMS}
    sel = json.load(open(os.path.join(RES, "sweep_part1.json")))["selection"]
    tuned = dict(FROZEN)
    for knob, s in sel.items():
        if s["winner"] != "frozen":
            tuned.update({k_: v_ for k_, v_ in arm_params(s["winner"]).items() if arm_params(s["winner"])[k_] != FROZEN[k_]})
    return {"frozen": dict(FROZEN), "tuned": tuned}


def paths(part):
    return os.path.join(RES, f"sweep_part{part}_calibration.json"), (lambda si, c: os.path.join(RES, f"sweep_part{part}_seed{si}_{c}.json"))


def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(S_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    designs = designs_for(args.part)
    th = calibrate(designs)
    th["designs"] = designs
    print(f"calibration part {args.part}: {time.time() - t0:.0f} s; frozen k equals k_arb: {th['k']['frozen'] == th['k_arb']}", flush=True)
    report.save(paths(args.part)[0], dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(S_CRIT)
    torch.set_num_threads(1)
    code, dirty = X.code_state()
    seeds = crit["dev_seeds"] if args.part == 1 else crit["fresh_seeds"]
    trials = args.trials or crit["trials_per_seed"]
    cal_path, out_path = paths(args.part)
    if args.dry:
        crit_hash = "dry-run"
    else:
        crit_hash = report.criteria_commit(S_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    if args.dry and not os.path.exists(cal_path):          # dry regression check before the real calibration
        designs = {a: arm_params(a) for a in (args.arms or "frozen").split(",")}
        th = calibrate(designs)
        cal = dict(code_commit=None)
    else:
        cal = json.load(open(cal_path))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert args.dry or (cal["criteria_commit"] == crit_hash and same_code), "calibration from other criteria/code"
        th = cal["thresholds"]
        designs = th["designs"]
        if args.arms:
            designs = {a: designs[a] for a in args.arms.split(",")}
    if not args.dry:
        for sd in seeds:
            if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(sd["cnn"]))):
                raise RuntimeError(f"CNN {sd['cnn']} must be trained and committed before the run")
    nets = {}
    for j in args.jobs.split(","):
        si, cond = int(j.split(":")[0]), j.split(":")[1]
        sd = seeds[si]
        if si not in nets:
            nets[si] = F.load_cnn(sd["cnn"])
        t0 = time.time()
        rows = run_condition(cond, nets[si], trials, sd["trials"], th, designs)
        print(f"[part {args.part} seed {si}] {cond}: {time.time() - t0:.0f} s", flush=True)
        reg = None
        if args.part == 1 and "frozen" in rows and trials in (50, 300):
            ref_file = os.path.join(RES, f"arbiter_seed{si}_{cond}.json" if cond in SHARED_ARB else f"fdi_seed{si}_{cond}.json")
            ref = json.load(open(ref_file))["rows"]["arbiter"]["sse_trial"][:trials]
            reg = bool(np.array_equal(np.asarray(rows["frozen"]["sse_trial"]), np.asarray(ref)))
            if args.dry:
                print(f"  regression check: frozen per-trial SSE identical to {os.path.basename(ref_file)}: {reg}", flush=True)
        if not args.dry:
            report.save(out_path(si, cond), dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal["code_commit"],
                                                 seed=sd, trials=trials, condition=cond, rows=rows, regression_frozen_identical=reg))


# --- pooling, selection, criteria ----------------------------------------------------------------------------------

def load(part, idx, crit_hash, designs):
    out = {}
    for c in CONDS:
        fs = [json.load(open(paths(part)[1](i, c))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        out[c] = dict(sse={a: np.concatenate([np.asarray(d["rows"][a]["sse_trial"]) for d in fs]) for a in designs},
                      sw={a: sum(d["rows"][a]["switched"] for d in fs) for a in designs},
                      rf={a: sum(d["rows"][a]["region_frames"] for d in fs) for a in designs},
                      fa={a: (sum(d["rows"][a]["a_fault_switched"] for d in fs), sum(d["rows"][a]["a_fault_region_frames"] for d in fs)) for a in designs},
                      cnn={a: float(np.mean([np.mean(d["rows"][a]["cnn_per_frame"]) for d in fs])) for a in designs},
                      reg=[d.get("regression_frozen_identical") for d in fs], code=sorted({d["code_commit"] for d in fs}),
                      npx=(T.N_FRAMES - EVAL_FROM) * H * W)
    return out


def rmse(D, conds, a):
    tot = sum(D[c]["sse"][a].sum() for c in conds)
    n = sum(len(D[c]["sse"][a]) for c in conds) * D[conds[0]]["npx"]
    return math.sqrt(tot / n)


def ratio(D, conds, a, b):
    return S.boot_ratio(np.concatenate([D[c]["sse"][a] for c in conds]), np.concatenate([D[c]["sse"][b] for c in conds]))


def fs(D, a):
    return D["healthy"]["sw"][a] / D["healthy"]["rf"][a]


def select(D):
    """The fixed selection rule, per knob."""
    frozen_f = rmse(D, FAULTED, "frozen")
    out = {}
    for knob, vals in KNOBS.items():
        cand = ["frozen"] + [f"{knob}-{i}" for i in range(len(vals))]
        elig = [a for a in cand if ratio(D, ["healthy"], a, "frozen")[0] <= 1.02 and fs(D, a) <= 0.01]
        best = min(elig, key=lambda a: rmse(D, FAULTED, a))
        within = rmse(D, FAULTED, best) > 0.98 * frozen_f
        out[knob] = dict(eligible=elig, best=best, best_ratio=rmse(D, FAULTED, best) / frozen_f,
                         winner="frozen" if (best == "frozen" or within) else best)
    return out


def combine(args):
    from harness import report
    crit = report.load_criteria(S_CRIT)
    crit_hash = report.criteria_commit(S_CRIT)
    cal = json.load(open(paths(args.part)[0]))
    designs = cal["thresholds"]["designs"]
    seeds = crit["dev_seeds"] if args.part == 1 else crit["fresh_seeds"]
    idx = list(range(len(seeds)))
    D = load(args.part, idx, crit_hash, designs)
    per_seed = [load(args.part, [i], crit_hash, designs) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    th = cal["thresholds"]
    L = [f"# Arbiter sweep part {args.part} (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code "
         f"{cal['code_commit'][:7]}, {len(D['healthy']['sse']['frozen'])} trials per condition pooled over {len(idx)} seeds)\n"]
    if args.part == 1:
        reg = [x for c in CONDS for x in D[c]["reg"]]
        L.append(f"Regression check (frozen arm identical to the arbiter confirmation / the FDI study's arbiter arm): "
                 f"{sum(bool(x) for x in reg)} / {len(reg)} files; frozen k equals k_arb: {th['k']['frozen'] == th['k_arb']}\n")
        sel = select(D)
        frozen_f = rmse(D, FAULTED, "frozen")
        for knob, vals in KNOBS.items():
            cand = ["frozen"] + [f"{knob}-{i}" for i in range(len(vals))]
            L += [f"\n## {knob}\n", "| value | k | healthy RMSE / frozen (95% CI) | healthy false switches (region-frames) | pooled faulted RMSE (m) | "
                  "/ frozen (95% CI) | " + " | ".join(FAULTED) + " | eligible |", "|---|---|---|---|---|---|" + "---|" * len(FAULTED) + "---|"]
            for a in cand:
                h, hl, hh = ratio(D, ["healthy"], a, "frozen"); x, xl, xh = ratio(D, FAULTED, a, "frozen")
                L.append(f"| {arm_label(a)} | {th['k'][a]:.4g} | {h:.3f} ({hl:.3f}-{hh:.3f}) | {fs(D, a):.5f} | {rmse(D, FAULTED, a):.4f} | "
                         f"{x:.3f} ({xl:.3f}-{xh:.3f}) | " + " | ".join(f"{ratio(D, [c], a, 'frozen')[0]:.3f}" for c in FAULTED) +
                         f" | {'yes' if a in sel[knob]['eligible'] else 'no'} |")
            s = sel[knob]
            L.append(f"\nSelection: best eligible value {arm_label(s['best'])} (pooled faulted RMSE {s['best_ratio']:.3f} x frozen); "
                     f"winner: **{arm_label(s['winner'])}**" + (" (within 2% of frozen: frozen kept)" if s["best"] != "frozen" and s["winner"] == "frozen" else ""))
            ps = [select(P)[knob] for P in per_seed]
            L.append("\nPer seed (best eligible value, ratio): " + "; ".join(f"{seeds[i]['cnn']} {arm_label(p['best'])} {p['best_ratio']:.3f}" for i, p in enumerate(ps)))
        L += ["\n## RMSE by condition, every arm (m)\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
        for a in designs:
            L.append(f"| {a} ({arm_label(a)}) | " + " | ".join(f"{rmse(D, [c], a):.4f}" for c in CONDS) + " |")
        changed = [k_ for k_, s in sel.items() if s["winner"] != "frozen"]
        L.append(f"\n## Outcome\n\nKnobs changed: {changed or 'none'}")
        report.save(os.path.join(RES, "sweep_part1.json"), dict(criteria_commit=crit_hash, code_commits=codes, selection=sel,
                                                                changed=changed, thresholds=th,
                                                                rmse={c: {a: rmse(D, [c], a) for a in designs} for c in CONDS},
                                                                false_switches={a: fs(D, a) for a in designs}))
    else:
        res = []

        def crit_row(cid, ok, det):
            res.append(dict(id=cid, passed=bool(ok), detail=det))
        for P, lab in [(D, "pooled")] + [(per_seed[i], f"seed {seeds[i]['cnn']}") for i in idx]:
            x, lo, hi = ratio(P, FAULTED, "tuned", "frozen")
            h, hl, hh = ratio(P, ["healthy"], "tuned", "frozen")
            worst = max(FAULTED, key=lambda c: ratio(P, [c], "tuned", "frozen")[0])
            w = ratio(P, [worst], "tuned", "frozen")
            if lab == "pooled":
                crit_row("T1-faulted", x <= 0.95, [f"pooled faulted RMSE tuned/frozen {x:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 0.95"])
                crit_row("T2-healthy", h <= 1.02, [f"healthy tuned/frozen {h:.3f} (95% CI {hl:.3f}-{hh:.3f}) <= 1.02"])
                crit_row("T3-false-switches", fs(P, "tuned") <= 0.01, [f"healthy switched region-frames {fs(P, 'tuned'):.5f} <= 0.01"])
                crit_row("T4-no-condition-worse", w[0] <= 1.05, [f"worst condition {worst}: {w[0]:.3f} (95% CI {w[1]:.3f}-{w[2]:.3f}) <= 1.05"] +
                         [f"{c}: {ratio(P, [c], 'tuned', 'frozen')[0]:.3f}" for c in FAULTED])
            else:
                res.append(dict(id=f"per-seed {lab}", passed=None, detail=[
                    f"T1 {x:.3f}, T2 {h:.3f}, T3 {fs(P, 'tuned'):.5f}, T4 worst {worst} {w[0]:.3f}"]))
        L += ["## Criteria (fresh seeds)\n", "| id | result | detail |", "|---|---|---|"]
        for o in res:
            L.append(f"| {o['id']} | {'-' if o['passed'] is None else ('PASS' if o['passed'] else 'FAIL')} | {'<br>'.join(o['detail'])} |")
        allp = all(o["passed"] for o in res if o["passed"] is not None)
        L += ["\n## RMSE by condition (m)\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
        for a in designs:
            L.append(f"| {a} | " + " | ".join(f"{rmse(D, [c], a):.4f}" for c in CONDS) + " |")
        L.append(f"\nDesigns: frozen {designs['frozen']}; tuned {designs['tuned']}; k frozen {th['k']['frozen']:.4g}, tuned {th['k']['tuned']:.4g}")
        L.append(f"\nFinal design: **{'tuned' if allp else 'frozen'}**")
        report.save(os.path.join(RES, "sweep_part2.json"), dict(criteria_commit=crit_hash, code_commits=codes, criteria=res,
                                                                final="tuned" if allp else "frozen", designs=designs, thresholds=th))
    md = "\n".join(L) + "\n"
    with open(os.path.join(RES, f"sweep_part{args.part}.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--part", type=int, default=1)
    ap.add_argument("--jobs", default="0:healthy")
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
