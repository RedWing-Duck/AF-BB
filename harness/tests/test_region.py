"""Region-size sensitivity (criteria/arbiter_region.yaml): the region estimator is the frozen TC estimator (exact on
8x8 tiles), the 8x8 arm is the frozen arbiter, sliding windows ignore out-of-image samples, masked regions hold."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import region as R  # noqa: E402

TH = {"static": {"A": 0.00066, "B": 0.00364, "C": 0.00341}, "tc_ref": {"A": 2e-4, "B": 1.8e-3, "C": 1.2e-3},
      "tau_e": 0.3, "k_ref": 3.0}


def _frames(n=8, B=3, seed=0):
    rng = np.random.default_rng(seed)
    for k in range(n):
        d = 2 + rng.random((B, R.H, R.W))
        sd = {"A": 0.02, "B": 0.04 + 0.2 * (k >= 4), "C": 0.03}
        m = {c: d + sd[c] * rng.standard_normal(d.shape) for c in R.CAMS}
        valid = {c: np.ones(d.shape, bool) for c in R.CAMS}
        valid["B"][:, :, :3] = False
        yield k, m, valid


def test_tile8_estimator_is_exactly_the_frozen_agreement_update():
    tc = X.TripleCollocation()
    est = {p: R.RegionEWMA("tile", 8) for p in R.PAIRS}
    for _, m, _ in _frames():
        v = tc.variances(m)
        for p in R.PAIRS:
            est[p].update((m[p[0]] - m[p[1]]) ** 2)
        e = {p: est[p].ewma for p in R.PAIRS}
        vA = np.maximum((e[("A", "B")] + e[("A", "C")] - e[("B", "C")]) / 2, 1e-6)
        assert np.array_equal(vA, v["A"])


def test_tile8_arm_is_exactly_the_frozen_arbiter():
    tc, arm = X.TripleCollocation(), R.Arm("tile8", 0.868, TH, 3)
    for k, m, valid in _frames():
        f0, s0, sw0 = G.arbiter(m, valid, tc.variances(m), 0.868, TH["static"]["A"])
        f1, s1, sw1, _ = arm.step(m, valid, k)
        assert np.array_equal(f0, f1) and np.array_equal(s0, s1) and np.array_equal(G.F.untile(sw0.astype(float)) > 0, sw1)


def test_window_samples_ignore_out_of_image_pixels():
    x = np.arange(R.H * R.W, dtype=float).reshape(1, R.H, R.W)
    s = R.samples(x, "win", 3)
    assert s.shape == (1, R.H, R.W, 9)
    assert np.isnan(s[0, 0, 0]).sum() == 5 and s[0, 0, 0, 4] == x[0, 0, 0]
    est = R.RegionEWMA("win", 3)
    est.update(x ** 2)
    assert np.isclose(est.ewma[0, 10, 10], np.mean(x[0, 9:12, 9:12] ** 2))


def test_masked_region_with_too_few_samples_holds():
    est = R.RegionEWMA("tile", 8)
    r2 = np.ones((1, R.H, R.W))
    est.update(r2, np.ones_like(r2, bool))
    mask = np.ones_like(r2, bool); mask[0, :8, :8] = False; mask[0, 8:16, :5] = False    # tile (0,0) empty, (1,0) 24/64 left
    hold = est.update(4 * r2, mask)
    assert hold[0, 0, 0] and hold[0, 1, 0] and not hold[0, 2, 0]
    assert est.ewma[0, 0, 0] == 1.0 and est.ewma[0, 2, 0] > 1.0


def test_refusal_statistic_is_one_for_equal_normalised_cameras_and_large_for_one_bad_camera():
    ref = TH["tc_ref"]
    v = {c: np.array([ref[c]]) for c in R.CAMS}
    assert np.allclose(R.refusal_stat(v, ref), 1.0)
    v["B"] = np.array([10 * ref["B"]])
    assert R.refusal_stat(v, ref)[0] > 9


def test_parse_and_flops():
    assert R.parse("win3+edge+startup") == ("win", 3, True, True)
    assert R.parse("tile16") == ("tile", 16, False, False)
    assert R.flops_per_frame("win9") > R.flops_per_frame("win3") > R.flops_per_frame("tile8")
