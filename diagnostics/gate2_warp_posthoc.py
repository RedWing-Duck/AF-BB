"""POST-HOC diagnostic for FIRST_PASS_GATE2.md (not pre-registered; run after the Phase C2 first pass).
How good is the reuse warp by itself? Noise-free truth of camera A (the map scene), warped with
tof_twosensor.warp_values from frame k-j to frame k (chained one frame at a time), compared with the truth
at frame k, frames 10-39. Poses: TRUE poses, or ESTIMATED poses (true + 1 cm / 0.3 deg noise per frame, as in
the runs). Holes take the true depth (so hole filling adds no error here). 50 trials, seed 20262901."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from usecases import tof as T, tof_followup as F, tof_twosensor as S

B, rng = 50, np.random.default_rng(20262901)
truth, true_pose, est_pose = [], [], []
for k in range(T.N_FRAMES):
    pos, yaw, pitch = F.path_pose(k)
    d = T.render(pos[None], np.array([yaw]), np.array([pitch]))[0]
    truth.append(np.repeat(d, B, 0))
    true_pose.append((np.repeat(pos[None], B, 0), np.full(B, yaw), np.full(B, pitch)))
    est_pose.append((pos[None] + T.POSE_POS * rng.standard_normal((B, 3)), yaw + T.POSE_ANG * rng.standard_normal(B),
                     pitch + T.POSE_ANG * rng.standard_normal(B)))
edges = [T.edge_mask(t) for t in truth]
print("chain length j | poses | RMSE all (m) | RMSE off depth edges | share of pixels off by > 0.1 m")
for poses, name in ((true_pose, "true"), (est_pose, "estimated")):
    for j in (1, 2, 4, 8, 15):
        se = sen = n = nn = big = 0.0
        for k in range(10, T.N_FRAMES):
            img = truth[k - j]
            for s in range(k - j, k):
                img = S.warp_values(img, img, poses[s], poses[s + 1], truth[s + 1])
            e2 = (img - truth[k]) ** 2
            se += e2.sum(); n += e2.size; big += (np.sqrt(e2) > 0.1).sum()
            ne = ~edges[k]; sen += e2[ne].sum(); nn += ne.sum()
        print(f"{j:>2} | {name:9s} | {np.sqrt(se / n):.4f} | {np.sqrt(sen / nn):.4f} | {big / n:.4f}")
