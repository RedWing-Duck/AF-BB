"""AF-BB perfection test (criteria/perfection.yaml): how far is the frozen arbiter from perfect?

A ladder of arms; each rung removes one source of error:
  arbiter             the frozen final design (gate.arbiter; REPORT_ARBITER.md, REPORT_SWEEP.md)
  oracle-region       as the arbiter, but a region is switched exactly when any of camera A's pixels in it is truly
                      faulted (ground truth); switched regions use TC fusion with the TC estimates
  oracle-pixel        as oracle-region, but the switch is decided per pixel from ground truth
  oracle-pixel-truew  as oracle-pixel, but switched pixels fuse the valid cameras with their TRUE noise variances
  error-oracle        blackbox2.ErrorOracle: per-pixel weights from each camera's actual error vs ground truth
                      (includes misalignment); every pixel, no switching; an unrealizable floor
Context: A-only; TC fusion always on. Setup as the arbiter confirmation (8x8 regions, change-triggered CNN scheduling
on 8x8 tiles, moving chair in every condition); conditions as the sweep (fdi.CONDS subset).

Run:  python3 -m usecases.perfection --calibrate
      python3 -m usecases.perfection --run --jobs i:cond,...
      python3 -m usecases.perfection --combine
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
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX, CAMS = G.H, G.W, G.NY, G.NX, G.CAMS
LADDER = ["arbiter", "oracle-region", "oracle-pixel", "oracle-pixel-truew", "error-oracle"]
CONTEXT = ["A-only", "tc-always"]
ARMS = LADDER + CONTEXT
SWITCHING = ["arbiter", "oracle-region", "oracle-pixel"]
CONDS = ["healthy", "silent_A", "sun_A", "silent_B", "silent_C", "two_faults", "intermittent_A", "recovery"]
FAULTED = CONDS[1:]
EVAL_FROM, ONSET_FRAMES = 10, 3
GAPS = [("G1-fault-finding", "arbiter", "oracle-region"), ("G2-region", "oracle-region", "oracle-pixel"),
        ("G3-weighting", "oracle-pixel", "oracle-pixel-truew"), ("G4-floor", "oracle-pixel-truew", "error-oracle")]
P_CRIT = os.path.join(ROOT, "criteria", "perfection.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "perfection_calibration.json")


def frame(cond, k, truths, rng, pose_a_est, on_sched):
    """fdi.frame (the same noise model and random draws), also returning each camera's TRUE noise std in A's view
    (B, C: reprojected with the same call; inf where invalid)."""
    faults, sun, (f0, f1), inter = FD.CONDS[cond]
    Tc = truths["A"][0].shape[0]
    active = f0 <= k < f1
    z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS}
    pe, ye, pie = pose_a_est
    m, valid, fpix, sd = {}, {}, {}, {}
    for c in CAMS:
        smap = (faults[c] if (c in faults and active) else np.zeros((H, W)))[None]
        if c in inter and active:
            smap = smap * on_sched[:, k][:, None, None]
        s_now, reg = (sun[0], S.REGION[sun[1]]) if (sun and c == "A" and active) else (0.0, S.REGION["none"])
        mc, stdc = X.sense_cam(*truths[c], X.BASE[c], s_now, reg, smap, z[c])
        fp = np.broadcast_to((smap > 0) | (reg & (s_now > 0))[None], (Tc, H, W))
        if c == "A":
            m[c], valid[c], fpix[c], sd[c] = mc, np.ones((Tc, H, W), bool), fp.copy(), stdc
            continue
        pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], c) for i in range(Tc)]), ye, pie)
        r, e, ok, f2 = S.reproject(mc, stdc, pose_c, pose_a_est, fp.astype(float))
        m[c] = np.where(ok, r, m["A"]); valid[c] = ok
        fpix[c] = np.where(ok, f2, 0.0) > 0.5; sd[c] = np.where(ok, e, np.inf)
    return m, valid, fpix, sd


def switched_fusion(m, valid, prec, swp, static_a):
    """TC-style fusion (drop-invalid) with precisions `prec` on switched pixels, camera A elsewhere."""
    f, s = Y.fuse_valid(m, prec, valid)
    return np.where(swp, f, m["A"]), np.where(swp, s, math.sqrt(static_a))


def run_condition(cond, net, trials, seed, th, chunk=50):
    faults, sun, (f0, f1), inter = FD.CONDS[cond]
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    NF = T.N_FRAMES
    acc = {a: dict(sse_trial=np.zeros(trials), sse_edge=np.zeros(trials), sse_int=np.zeros(trials),
                   sse_onset=np.zeros(trials), cnn=np.zeros(NF), fa_sw=0, sw_rf=0) for a in ARMS}
    npx = dict(edge=np.zeros(trials), int=np.zeros(trials))
    fa_n, rf_n = 0, 0
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        on_sched = S.intermittent_schedule(np.random.default_rng([seed, c0, 3]), Tc) if inter else None
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        tc, orc = X.TripleCollocation(), Y.ErrorOracle()
        prev = {a: None for a in ARMS}
        for k in range(NF):
            truths, _ = G.truths_at("moving", variants, row_var, k)
            depth = truths["A"][0]
            pos, yaw, pitch = F.path_pose(k)
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                    pitch + T.POSE_ANG * rng.standard_normal(Tc))
            m, valid, fpix, sd = frame(cond, k, truths, rng, pose, on_sched)
            v = tc.variances(m)
            tcp = {c: F.untile(1 / v[c]) for c in CAMS}
            fused, sig, swpix = {}, {}, {}
            fused["arbiter"], sig["arbiter"], sw = G.arbiter(m, valid, v, th["k_arb"], th["static"]["A"])
            swpix["arbiter"] = F.untile(sw.astype(float)) > 0
            fa_pix = fpix["A"]
            swpix["oracle-region"] = F.untile(F.tiles(fa_pix, NY, NX).any(-1).astype(float)) > 0
            swpix["oracle-pixel"] = fa_pix
            fused["oracle-region"], sig["oracle-region"] = switched_fusion(m, valid, tcp, swpix["oracle-region"], th["static"]["A"])
            fused["oracle-pixel"], sig["oracle-pixel"] = switched_fusion(m, valid, tcp, fa_pix, th["static"]["A"])
            truep = {c: 1 / np.maximum(sd[c], 1e-6) ** 2 for c in CAMS}
            fused["oracle-pixel-truew"], sig["oracle-pixel-truew"] = switched_fusion(m, valid, truep, fa_pix, th["static"]["A"])
            fused["error-oracle"], sig["error-oracle"] = orc.step(m, valid, depth)
            fused["A-only"], sig["A-only"] = m["A"], np.full((Tc, H, W), math.sqrt(th["static"]["A"]))
            fused["tc-always"], sig["tc-always"] = Y.fuse_valid(m, tcp, valid)
            near = R.dilate(T.edge_mask(depth))
            if k >= EVAL_FROM:
                npx["edge"][ti] += near.sum((1, 2)); npx["int"][ti] += (~near).sum((1, 2))
            fa_n += int(fa_pix.sum()); rf_n += Tc * NY * NX
            for a in ARMS:
                f = fused[a]
                dstat = F.tiles(np.abs(f - prev[a]), NY, NX).mean(-1) if prev[a] is not None else np.full((Tc, NY, NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[a] = f
                out = np.where(F.untile(mask.astype(float)) > 0, S._cnn(net, f, sig[a]), f)
                r = acc[a]
                r["cnn"][k] += float(mask.sum())
                if a in SWITCHING:
                    r["fa_sw"] += int((swpix[a] & fa_pix).sum())
                if a == "arbiter":
                    r["sw_rf"] += int(sw.sum())
                e2 = (out - depth) ** 2
                if k >= EVAL_FROM:
                    r["sse_trial"][ti] += e2.sum((1, 2))
                    r["sse_edge"][ti] += (e2 * near).sum((1, 2)); r["sse_int"][ti] += (e2 * ~near).sum((1, 2))
                if f0 <= k < f0 + ONSET_FRAMES:
                    r["sse_onset"][ti] += e2.sum((1, 2))
    rows = {a: dict(sse_trial=acc[a]["sse_trial"].tolist(), sse_edge=acc[a]["sse_edge"].tolist(), sse_int=acc[a]["sse_int"].tolist(),
                    sse_onset=acc[a]["sse_onset"].tolist(), cnn_per_frame=(acc[a]["cnn"] / trials).tolist(),
                    a_fault_pixels_switched=acc[a]["fa_sw"] if a in SWITCHING else None) for a in ARMS}
    return dict(rows=rows, a_fault_pixels=fa_n, region_frames=rf_n, arbiter_switched_region_frames=acc["arbiter"]["sw_rf"],
                npx_trial=(NF - EVAL_FROM) * H * W, npx_onset=ONSET_FRAMES * H * W,
                npx_edge=npx["edge"].tolist(), npx_int=npx["int"].tolist())


# --- runner -----------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(P_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = G.calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(P_CRIT)
    torch.set_num_threads(1)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else G.calibrate()
        cal_code = None
    else:
        crit_hash = report.criteria_commit(P_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        for sd in crit["seeds"]:
            if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(sd["cnn"]))):
                raise RuntimeError(f"CNN {sd['cnn']} must be trained and committed before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th, cal_code = cal["thresholds"], cal["code_commit"]
    nets = {}
    for j in args.jobs.split(","):
        si, cond = int(j.split(":")[0]), j.split(":")[1]
        sd = crit["seeds"][si] if not args.cnn_override else dict(cnn=args.cnn_override, trials=crit["seeds"][si]["trials"])
        if si not in nets:
            nets[si] = F.load_cnn(sd["cnn"])
        t0 = time.time()
        res = run_condition(cond, nets[si], trials, sd["trials"], th)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s", flush=True)          # no metrics printed
        if not args.dry:
            report.save(os.path.join(RES, f"perfection_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, **res))


# --- pooling, readings ----------------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"perfection_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        cat = lambda a, key: np.concatenate([np.asarray(d["rows"][a][key]) for d in fs])
        D[c] = dict(arms={a: {key: cat(a, key) for key in ("sse_trial", "sse_edge", "sse_int", "sse_onset")} for a in ARMS},
                    n=sum(d["trials"] for d in fs), npx_trial=fs[0]["npx_trial"], npx_onset=fs[0]["npx_onset"],
                    npx_edge=np.concatenate([np.asarray(d["npx_edge"]) for d in fs]),
                    npx_int=np.concatenate([np.asarray(d["npx_int"]) for d in fs]),
                    fa=sum(d["a_fault_pixels"] for d in fs),
                    fa_sw={a: sum(d["rows"][a]["a_fault_pixels_switched"] for d in fs) for a in SWITCHING},
                    rf=sum(d["region_frames"] for d in fs), sw_rf=sum(d["arbiter_switched_region_frames"] for d in fs),
                    cnn={a: float(np.mean([np.mean(d["rows"][a]["cnn_per_frame"]) for d in fs])) for a in ARMS},
                    code=sorted({d["code_commit"] for d in fs}))
    return D


def rmse(D, conds, a, key="sse_trial"):
    tot = sum(D[c]["arms"][a][key].sum() for c in conds)
    den = sum({"sse_trial": D[c]["n"] * D[c]["npx_trial"], "sse_onset": D[c]["n"] * D[c]["npx_onset"],
               "sse_edge": D[c]["npx_edge"].sum(), "sse_int": D[c]["npx_int"].sum()}[key] for c in conds)
    return math.sqrt(tot / den)


def ratio(D, conds, a, b, key="sse_trial"):
    return S.boot_ratio(np.concatenate([D[c]["arms"][a][key] for c in conds]), np.concatenate([D[c]["arms"][b][key] for c in conds]))


def replication(D):
    out = []
    x, lo, hi = ratio(D, ["healthy"], "arbiter", "A-only")
    out.append(dict(id="healthy <= 1.02x A-only", passed=bool(x <= 1.02), detail=f"{x:.3f} ({lo:.3f}-{hi:.3f})"))
    for c in ("silent_A", "sun_A"):
        x, lo, hi = ratio(D, [c], "arbiter", "A-only")
        out.append(dict(id=f"{c} <= 0.6x A-only", passed=bool(x <= 0.6), detail=f"{x:.3f} ({lo:.3f}-{hi:.3f})"))
    q = D["healthy"]["sw_rf"] / D["healthy"]["rf"]
    out.append(dict(id="healthy false switches <= 1% of region-frames", passed=bool(q <= 0.01), detail=f"{q:.5f}"))
    return out


def fmt(t):
    return f"{t[0]:.3f} ({t[1]:.3f}-{t[2]:.3f})"


def combine(args):
    from harness import report
    crit = report.load_criteria(P_CRIT)
    crit_hash = report.criteria_commit(P_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    rep = replication(D)
    L = [f"# Perfection test (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code {cal['code_commit'][:7]}, "
         f"{D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         "## Replication check (arbiter on the fresh seeds, pooled)\n", "| check | result | value (95% CI) |", "|---|---|---|"]
    for o in rep:
        L.append(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {o['detail']} |")
    L.append(f"\nReplication overall: **{'PASS' if all(o['passed'] for o in rep) else 'FAIL'}**. Per seed: " + "; ".join(
        f"{crit['seeds'][i]['cnn']} " + ", ".join(f"{o['id']} {'PASS' if o['passed'] else 'FAIL'} {o['detail']}" for o in replication(P))
        for i, P in enumerate(per_seed)))
    for lab, key in (("RMSE, frames 10-39 (m)", "sse_trial"), ("RMSE within 2 px of a true depth edge (m)", "sse_edge"),
                     ("RMSE of interior pixels (m)", "sse_int"), ("onset leak: RMSE over the first 3 fault frames (m)", "sse_onset")):
        L += [f"\n## Ladder: {lab}, pooled\n", "| arm | " + " | ".join(CONDS) + " | pooled faulted |", "|---|" + "---|" * (len(CONDS) + 1)]
        for a in ARMS:
            L.append(f"| {a} | " + " | ".join(f"{rmse(D, [c], a, key):.4f}" for c in CONDS) + f" | {rmse(D, FAULTED, a, key):.4f} |")
    for key, lab in (("sse_trial", "all pixels"), ("sse_edge", "edge pixels"), ("sse_int", "interior pixels")):
        L += [f"\n## Gaps ({lab}; paired bootstrap 95% CI)\n", "| gap | " + " | ".join(CONDS) + " | pooled faulted |", "|---|" + "---|" * (len(CONDS) + 1)]
        for gid, a, b in GAPS:
            L.append(f"| {gid} ({a} / {b}) | " + " | ".join(fmt(ratio(D, [c], a, b, key)) for c in CONDS) + f" | {fmt(ratio(D, FAULTED, a, b, key))} |")
    L += ["\n## Gaps per seed (pooled faulted, all pixels)\n", "| seed | " + " | ".join(g[0] for g in GAPS) + " |", "|---|" + "---|" * len(GAPS)]
    for i, P in enumerate(per_seed):
        L.append(f"| {crit['seeds'][i]['cnn']} | " + " | ".join(f"{ratio(P, FAULTED, a, b)[0]:.3f}" for _, a, b in GAPS) + " |")
    g1 = [ratio(D, [c], "arbiter", "oracle-region")[0] for c in FAULTED]
    L.append(f"\nG1 reading: fault-finding essentially solved (G1 <= 1.05 in every faulted condition): "
             f"**{'yes' if max(g1) <= 1.05 else 'no'}** (max {max(g1):.3f}, in {FAULTED[int(np.argmax(g1))]})")
    L += ["\n## Context: ratios to A-only and to always-on TC (pooled)\n", "| arm | " + " | ".join(f"{c} / A-only" for c in CONDS) + " |",
          "|---|" + "---|" * len(CONDS)]
    for a in ARMS:
        L.append(f"| {a} | " + " | ".join(f"{ratio(D, [c], a, 'A-only')[0]:.3f}" for c in CONDS) + " |")
    L += ["\n## Switched fraction of A's truly faulted pixels (pooled over frames)\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a in SWITCHING:
        L.append(f"| {a} | " + " | ".join(f"{D[c]['fa_sw'][a] / D[c]['fa']:.4f}" if D[c]["fa"] else "-" for c in CONDS) + " |")
    L += ["\n## CNN tiles per frame (change-triggered, mean over frames 0-39)\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a in ARMS:
        L.append(f"| {a} | " + " | ".join(f"{D[c]['cnn'][a]:.2f}" for c in CONDS) + " |")
    th = cal["thresholds"]
    L.append(f"\nCalibration (gate.calibrate, healthy, seed 31, 200 trials): k_arb {th['k_arb']:.4g}; tau_d {th['tau_d']:.4g} m")
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "perfection.json"), dict(
        criteria_commit=crit_hash, code_commits=codes, replication=rep,
        rmse={c: {a: rmse(D, [c], a) for a in ARMS} for c in CONDS},
        gaps={gid: {c: list(ratio(D, [c], a, b)) for c in CONDS} | {"pooled_faulted": list(ratio(D, FAULTED, a, b))} for gid, a, b in GAPS}))
    with open(os.path.join(RES, "perfection.md"), "w") as f:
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
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.cnn_override and not args.dry:
        raise SystemExit("--cnn-override is for dry runs only")
    if args.calibrate:
        return do_calibrate(args)
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
