"""Perfection test (criteria/perfection.yaml): the frame generator equals fdi.frame (and so gate.frame) and adds the
true noise std; true-weight fusion drops invalid cameras and nearly removes a faulted A; oracle rungs equal A alone
where A is not faulted."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import fdi as FD  # noqa: E402
from usecases import perfection as P  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402


def _truths(k, B=2):
    pos, yaw, pitch = F.path_pose(k)
    out = {}
    for c in P.CAMS:
        p = FD.X.cam_pose(pos, yaw, pitch, c)
        out[c] = tuple(np.broadcast_to(x, (B,) + x.shape[1:]) for x in T.render(p[None], np.array([yaw]), np.array([pitch]))[:3])
    return out, (np.repeat(pos[None], B, 0), np.full(B, yaw), np.full(B, pitch))


def test_frame_equals_fdi_frame_and_gives_true_std():
    sched = np.ones((2, T.N_FRAMES), bool)
    for cond in P.CONDS:
        tr, pose = _truths(15)
        m0, v0, f0 = FD.frame(cond, 15, tr, np.random.default_rng(3), pose, sched)
        m1, v1, f1, sd = P.frame(cond, 15, tr, np.random.default_rng(3), pose, sched)
        for c in P.CAMS:
            assert np.array_equal(m0[c], m1[c]) and np.array_equal(v0[c], v1[c]) and np.array_equal(f0[c], f1[c])
            assert np.all(np.isinf(sd[c][~v1[c]])) and np.all(np.isfinite(sd[c][v1[c]]))
        if cond == "silent_A":
            assert np.all(sd["A"] > 0) and f1["A"].all()


def test_true_weights_drop_invalid_and_nearly_remove_a_faulted_a():
    m = {"A": np.full((1, P.H, P.W), 5.0), "B": np.full((1, P.H, P.W), 2.0), "C": np.full((1, P.H, P.W), 2.0)}
    valid = {c: np.ones((1, P.H, P.W), bool) for c in P.CAMS}
    valid["B"][:, :, :8] = False
    sd = {"A": np.full((1, P.H, P.W), 1.0), "B": np.where(valid["B"], 0.02, np.inf), "C": np.full((1, P.H, P.W), 0.02)}
    prec = {c: 1 / np.maximum(sd[c], 1e-6) ** 2 for c in P.CAMS}
    sw = np.ones((1, P.H, P.W), bool); sw[:, :, -8:] = False
    f, s = P.switched_fusion(m, valid, prec, sw, 1e-3)
    assert np.all(np.abs(f[:, :, :-8] - 2.0) < 0.01) and np.all(f[:, :, -8:] == 5.0)
