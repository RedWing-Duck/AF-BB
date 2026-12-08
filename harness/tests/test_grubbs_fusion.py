"""Grubbs fusion (criteria/agree_confirm.yaml): each camera's own noise from var(dX) - cov(dA, dB) on a
moving camera, with no confidence input; the shared scene change cancels."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402


def _run(sd_a, sd_b, frames=20, B=10, seed=2):
    rng = np.random.default_rng(seed)
    gf = S.GrubbsFusion()
    ratios, ws = [], []
    for k in range(frames):
        pos, yaw, pitch = F.path_pose(k)
        d = np.broadcast_to(T.render(pos[None], np.array([yaw]), np.array([pitch]))[0], (B, S.H, S.W))
        mA = d + sd_a * rng.standard_normal((B, S.H, S.W))
        mB = d + sd_b * rng.standard_normal((B, S.H, S.W))
        pose = (pos[None].repeat(B, 0), np.full(B, yaw), np.full(B, pitch))
        _, sf, wA = gf.step(mA, mB, pose)
        assert np.all(np.isfinite(sf)) and wA.min() >= 0 and wA.max() <= 1
        if k >= 5:
            vA = gf.g.plain["aa"] - gf.g.plain["ab"]
            vB = gf.g.plain["bb"] - gf.g.plain["ab"]
            ratios.append(vB / vA)
            ws.append(wA)
    return np.median(ratios), float(np.mean(ws))


def test_grubbs_recovers_the_noise_ratio_on_a_moving_camera():
    r, w = _run(0.02, 0.04)
    assert 3.0 < r < 5.3                               # true variance ratio 4
    assert 0.7 < w < 0.9                               # true weight on A 0.8


def test_grubbs_weighs_equal_cameras_equally_on_average():
    r, w = _run(0.03, 0.03)
    assert 0.75 < r < 1.33
    assert abs(w - 0.5) < 0.03


def test_grubbs_does_not_change_the_other_methods_rng_stream():
    """GrubbsFusion draws no random numbers: two identical calls give identical, finite output."""
    a = _run(0.02, 0.04, frames=8, B=2)
    b = _run(0.02, 0.04, frames=8, B=2)
    assert np.all(np.isfinite(a)) and a == b
