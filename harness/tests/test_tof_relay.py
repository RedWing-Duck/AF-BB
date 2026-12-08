"""The ToF follow-up's fixed-gain Eq. 2 relay must keep firing as sunlight rises: predicted
variance strictly increasing in noise, and the tile weight falling toward 0 up to extreme
sunlight (criteria/tof_followup.yaml)."""

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402

# healthy-calibration values (seed 31, amendments A1, A4); the test only needs realistic magnitudes
LAM, R2 = 25.9, 0.00959
SIG = LAM * R2
PI_H = 1.0 / (6.66e-4 * F.DT)
M = dict(lam=LAM, Sigma=SIG, R2=R2, G=F.opt_gain(PI_H, LAM, SIG))


def test_eq2_variance_rises_strictly_with_noise():
    ewma = R2 + np.logspace(-6, 3, 400)              # tile noise variance from 1e-6 to 1e3 m^2
    V = F.eq2_vfun(M)(ewma)
    assert np.all(np.isfinite(V))
    assert np.all(np.diff(V) > 0)
    assert V[-1] > 1e3 * R2


def test_solve_gain_inverts_eq2_and_opt_gain_is_minimum():
    G = 2 * F.opt_gain(PI_H, LAM, SIG)          # above the optimum: the larger root
    V = F.eq2(G, PI_H, LAM, SIG)
    assert abs(F.solve_gain(V, PI_H, LAM, SIG) - G) / G < 1e-9
    g0 = F.opt_gain(PI_H, LAM, SIG)
    assert F.eq2(g0, PI_H, LAM, SIG) <= min(F.eq2(g0 * 0.9, PI_H, LAM, SIG), F.eq2(g0 * 1.1, PI_H, LAM, SIG))
    assert F.solve_gain(0.5 * F.eq2(g0, PI_H, LAM, SIG), PI_H, LAM, SIG) is None


def test_relay_weight_falls_monotonically_up_to_extreme_sunlight():
    """Sensor model end to end on a flat 3 m wall: sunlight s = 0 ... 1024 on the sunlit half;
    the relay's mean sunlit-tile weight never rises with s and is ~0 at the extreme."""
    rng = np.random.default_rng(0)
    sev = np.array([0, 4, 8, 16, 32, 64, 256, 1024], float)
    B = len(sev)
    depth = np.full((B, F.H, F.W), 3.0)
    cos_inc, alb = np.full_like(depth, 0.8), np.full_like(depth, 0.6)
    rel = F.Relay(B, T.NT_Y, T.NT_X, R2, F.eq2_vfun(M), 2 * R2)
    for _ in range(10):
        meas, A, amb, _ = F.sense(depth, cos_inc, alb, sev[:, None, None], rng.standard_normal(depth.shape))
        w = rel.step(meas - depth)
    w_sun = w[:, F.SUN_T].mean(1)
    w_dark = w[:, ~F.SUN_T].mean(1)
    assert w_sun[0] == 1.0 and np.all(w_dark == 1.0)
    assert np.all(np.diff(w_sun) <= 1e-12)
    assert w_sun[sev == 256][0] < 0.05 and w_sun[-1] < 0.05


def test_relay_fires_on_a_jump_straight_to_extreme_sunlight():
    """Winsorizing must not hold the estimate down when the noise jumps by orders of magnitude."""
    rng = np.random.default_rng(1)
    rel = F.Relay(1, T.NT_Y, T.NT_X, R2, F.eq2_vfun(M), R2 + 6.66e-4)
    for k in range(3):
        rel.step(0.02 * rng.standard_normal((1, F.H, F.W)))
    w = rel.step(3.0 * rng.standard_normal((1, F.H, F.W)))
    assert w.max() < 0.05
