"""Oscillating-gain supervisors (criteria/tof_oscillation.yaml): gain bounds and cycle mean, A = 0
equals the mean-gain control, and the future source's forward warp on a static scene."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402


def test_gain_in_unit_interval_and_cycle_mean_is_w_mid():
    for p in (2, 3, 4, 8, 16):
        for a in (0.0, 0.25, 0.5):
            w = O.osc_weight(np.arange(5 * p), p, a)
            assert w.min() >= 0.0 and w.max() <= 1.0
            for c in range(5):
                assert abs(w[c * p:(c + 1) * p].mean() - O.W_MID) < 1e-12
    assert np.allclose(O.osc_weight(np.arange(4), 2, 0.5), [1, 0, 1, 0])    # T = 2 alternates


def test_three_source_weights_sum_to_one_and_average_to_a_third():
    for p in O.SRC_PERIODS:
        w = np.array([O.src_weights(k, p) for k in range(p)])
        assert np.allclose(w.sum(1), 1.0) and w.min() >= -1e-12
        assert np.allclose(w.mean(0), 1 / 3)


def test_zero_amplitude_equals_mean_gain():
    rng = np.random.default_rng(0)
    cnn, pred = rng.random((2, 3, O.H, O.W))
    for k in range(10):
        w = O.osc_weight(k, 4, 0.0)
        assert np.array_equal(w * cnn + (1 - w) * pred, O.W_MID * cnn + (1 - O.W_MID) * pred)


def test_median3_is_elementwise_median():
    rng = np.random.default_rng(1)
    a, b, c = rng.random((3, 50))
    assert np.array_equal(O.median3(a, b, c), np.median(np.stack([a, b, c]), 0))


def test_forward_warp_matches_render_on_static_scene():
    p0, p1 = F.path_pose(12), F.path_pose(13)
    pose = lambda p: (p[0][None], np.array([p[1]]), np.array([p[2]]))
    d0 = T.render(*pose(p0))[0]
    d1 = T.render(*pose(p1))[0]
    warped = O.warp_forward(d0, pose(p0), pose(p1), np.full_like(d1, np.nan))
    ok = np.isfinite(warped)
    assert ok.mean() > 0.8                                  # most pixels receive a point
    err = np.abs(warped - d1)[ok]
    # nearest-pixel splatting: on grazing floor pixels half a pixel of shift is ~1-3 cm of range
    assert np.median(err) < 0.02 and (err < 0.05).mean() > 0.9
    same = O.warp_forward(d0, pose(p0), pose(p0), np.full_like(d0, np.nan))
    assert np.allclose(same, d0, atol=1e-6)                  # identity motion = identity warp
