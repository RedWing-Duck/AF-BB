"""POST-HOC diagnostic for FIRST_PASS_BLACKBOX.md (not pre-registered; run after the first pass).
Raw fusion only (no CNN), 50 trials, trial seed 20262301, frames 10-29: splits each method's squared
error by pixel class to test two explanations:
 (1) invalid B/C pixels take A's value (pre-registered rule), so a faulty A gets B's/C's weight there;
 (2) the oracle's true-noise weights ignore reprojection misregistration.
Pixel classes: 'a valid B/C pixel misregistered' (B or C has a valid reprojection whose noise-free
reprojected truth is > 0.1 m from A's truth), 'B or C invalid, no misregistration', 'clean' (the rest)."""
import json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from usecases import blackbox as X, tof as T, tof_followup as F, tof_twosensor as S

res = json.load(open(os.path.join(X.RES, "blackbox_first_pass_healthy.json")))
static, trials, seed = res["static"], 50, 20262301
out = {}
for cond in sys.argv[1].split(","):
    rng = np.random.default_rng([seed, 0])
    on = X.intermittent_schedule(np.random.default_rng([seed, 0, 3]), trials)
    variants = S.chair_variants("slow", seed); rv = np.arange(trials) % len(variants)
    tc = X.TripleCollocation()
    se = {}; cnt = {}
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        rend = S.truth("slow", variants, k)
        truths = {"A": tuple(np.stack([r[j] for r in rend])[rv] for j in range(3))}
        for c in ("B", "C"):
            tb = X.truth_cam("slow", variants, k, c); truths[c] = tuple(np.stack([r[j] for r in tb])[rv] for j in range(3))
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        m, sd, fp, valid = X.frame(cond, k, truths, rng, on, pose)
        fused = {"equal": (m["A"] + m["B"] + m["C"]) / 3, "static": X.fuse_fixed(m, static)[0],
                 "tc-3": tc.step(m)[0], "oracle": X.fuse_fixed(m, {c: sd[c] ** 2 for c in X.CAMS})[0], "A-only": m["A"]}
        if not (T.ONSET <= k < T.ONSET + T.DURATION):
            continue
        d = truths["A"][0]
        mis = np.zeros_like(valid["B"])
        for c in ("B", "C"):
            pc = (np.stack([X.cam_pose(pose[0][i], pose[1][i], pose[2][i], c) for i in range(trials)]), pose[1], pose[2])
            r, _, ok = S.reproject(np.ascontiguousarray(truths[c][0]), np.ones_like(d), pc, pose)
            mis |= valid[c] & ok & (np.abs(np.nan_to_num(r, nan=0) - d) > 0.1)
        inval = ~valid["B"] | ~valid["C"]
        cls = {"clean": ~inval & ~mis, "a valid B/C pixel misregistered": mis,
               "B or C invalid, no misregistration": inval & ~mis}
        for meth, f in fused.items():
            e2 = (f - d) ** 2
            for cn, cm in cls.items():
                se[(meth, cn)] = se.get((meth, cn), 0.0) + float(e2[cm].sum()); cnt[cn] = cnt.get(cn, 0) + int(cm.sum()) if meth == "equal" else cnt.get(cn, 0)
            se[(meth, "all")] = se.get((meth, "all"), 0.0) + float(e2.sum())
    npx = sum(cnt.values())
    print(f"\n== {cond} (raw fusion, no CNN; {trials} trials; pixel share: " +
          ", ".join(f"{cn} {cnt[cn] / npx:.3f}" for cn in cnt) + ")")
    print("method | RMSE all | share of squared error: " + " / ".join(cnt))
    for meth in fused:
        tot = se[(meth, "all")]
        print(f"{meth:7s} | {np.sqrt(tot / npx):.4f} | " + " / ".join(f"{se[(meth, cn)] / tot:.3f}" for cn in cnt))
    out[cond] = {"pixel_share": {cn: cnt[cn] / npx for cn in cnt},
                 "rmse": {meth: float(np.sqrt(se[(meth, 'all')] / npx)) for meth in fused},
                 "sq_err_share": {meth: {cn: se[(meth, cn)] / se[(meth, 'all')] for cn in cnt} for meth in fused}}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"blackbox_posthoc_{sys.argv[1].replace(',', '_')}.json"), "w"), indent=1)
