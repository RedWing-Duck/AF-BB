"""Phase B (criteria/agree_blackbox.yaml): triple collocation recovers each camera's own noise from depth
alone; camera C sits on the other side of A from B; faults stay silent (nothing but depth reaches fusion)."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import blackbox as X  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402


def test_triple_collocation_recovers_three_noise_levels():
    rng = np.random.default_rng(3)
    B = 10
    sd = {"A": 0.02, "B": 0.04, "C": 0.03}
    tc = X.TripleCollocation()
    est = []
    for k in range(15):
        d = 2.0 + rng.random((B, X.H, X.W))              # arbitrary scene: the truth cancels in every difference
        m = {c: d + sd[c] * rng.standard_normal((B, X.H, X.W)) for c in X.CAMS}
        v = tc.variances(m)
        if k >= 5:
            est.append([np.median(v[c]) for c in X.CAMS])
    est = np.mean(est, 0)
    for j, c in enumerate(X.CAMS):
        assert abs(est[j] / sd[c] ** 2 - 1) < 0.15


def test_triple_collocation_weights_favour_the_quiet_camera_and_sum_to_one():
    rng = np.random.default_rng(4)
    B = 4
    tc = X.TripleCollocation()
    for _ in range(10):
        d = np.full((B, X.H, X.W), 2.0)
        m = {"A": d + 0.02 * rng.standard_normal(d.shape), "B": d + 0.04 * rng.standard_normal(d.shape),
             "C": d + 0.04 * rng.standard_normal(d.shape)}      # best possible fused std 0.0163 vs A 0.02
        fused, sig, v = tc.step(m)
    assert np.all(v["A"] < v["B"]) and np.all(v["A"] < v["C"])
    assert np.abs(fused - 2.0).mean() < np.abs(m["A"] - 2.0).mean()
    assert np.all(np.isfinite(sig))


def test_camera_c_is_on_the_other_side_of_a_from_b():
    pos, yaw, pitch = F.path_pose(12)
    pa = X.cam_pose(pos, yaw, pitch, "A")
    pb = X.cam_pose(pos, yaw, pitch, "B")
    pc = X.cam_pose(pos, yaw, pitch, "C")
    assert np.allclose(pa, pos)
    assert np.isclose(np.linalg.norm(pb - pa), 0.05) and np.isclose(np.linalg.norm(pc - pa), 0.05)
    assert np.allclose(pb - pa, -(pc - pa))


def test_frame_faults_are_silent_and_marked_in_the_right_camera():
    rng = np.random.default_rng(5)
    B = 2
    pos, yaw, pitch = F.path_pose(15)
    truths = {}
    for c in X.CAMS:
        p = X.cam_pose(pos, yaw, pitch, c)
        truths[c] = tuple(np.broadcast_to(x, (B,) + x.shape[1:]) for x in
                          T.render(p[None], np.array([yaw]), np.array([pitch]))[:3])
    pose = (np.repeat(pos[None], B, 0), np.full(B, yaw), np.full(B, pitch))
    m0, s0, f0, _ = X.frame("healthy", 15, truths, np.random.default_rng(5), None, pose)
    m1, s1, f1, v1 = X.frame("silent_C", 15, truths, np.random.default_rng(5), None, pose)
    assert not any(f0[c].any() for c in X.CAMS)
    # every valid reprojected C pixel is faulted (RA1 invalidates many noisy C pixels: A only there)
    assert np.array_equal(f1["C"], v1["C"]) and not f1["A"].any() and not f1["B"].any()
    ok = np.isfinite(s1["C"]) & np.isfinite(s0["C"])
    assert np.all(s1["C"][ok] >= s0["C"][ok]) and np.allclose(s1["A"], s0["A"])
    assert set(m1) == set(X.CAMS)                        # depth only: one image per camera, nothing else
    m2, s2, f2, _ = X.frame("sun_A", 15, truths, np.random.default_rng(5), None, pose)
    assert f2["A"][:, :, X.W // 2:].all() and not f2["A"][:, :, : X.W // 2].any()
    del rng
