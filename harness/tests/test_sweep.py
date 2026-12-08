"""Arbiter sweep (criteria/arbiter_sweep.yaml): frozen settings reproduce the frozen estimator and arbiter exactly;
the switch-back rule and hold work as specified; the drop-invalid fill ignores invalid pixels; the selection rule."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import sweep as W  # noqa: E402


def _frames(n=8, B=3, seed=0):
    rng = np.random.default_rng(seed)
    for k in range(n):
        d = 2 + rng.random((B, W.H, W.W))
        sd = {"A": 0.02 + 0.3 * (k >= 4), "B": 0.04, "C": 0.03}
        m = {c: d + sd[c] * rng.standard_normal(d.shape) for c in W.CAMS}
        valid = {c: np.ones(d.shape, bool) for c in W.CAMS}
        valid["B"][:, :, :9] = False
        m["B"] = np.where(valid["B"], m["B"], m["A"])
        yield m, valid


def test_frozen_estimator_and_arbiter_are_exactly_the_frozen_design():
    tc, est = X.TripleCollocation(), W.TC8(W.FROZEN)
    arb = W.Arbiter((3, W.NY, W.NX), W.FROZEN, 0.868, 6.6e-4)
    for m, valid in _frames():
        v0, v1 = tc.variances(m), est.variances(m, valid)
        for c in W.CAMS:
            assert np.array_equal(v0[c], v1[c])
        f0, s0, sw0 = G.arbiter(m, valid, v0, 0.868, 6.6e-4)
        f1, s1, sw1 = arb.step(m, valid, v1)
        assert np.array_equal(f0, f1) and np.array_equal(s0, s1) and np.array_equal(sw0, sw1)


def _v(a):
    return {"A": np.full((1, W.NY, W.NX), a), "B": np.full((1, W.NY, W.NX), 1.0), "C": np.full((1, W.NY, W.NX), 1.0)}


def _run(params, series, k=2.0):
    arb = W.Arbiter((1, W.NY, W.NX), dict(W.FROZEN, **params), k, 1e-3)
    m = {c: np.ones((1, W.H, W.W)) for c in W.CAMS}
    valid = {c: np.ones((1, W.H, W.W), bool) for c in W.CAMS}
    return [bool(arb.step(m, valid, _v(a))[2][0, 0, 0]) for a in series]


def test_switch_back_rules():
    series = [3.0, 1.8, 1.8, 0.9, 0.9, 0.9, 0.9]                     # ratio: on, then 0.9k, then 0.45k
    assert _run({}, series) == [True, False, False, False, False, False, False]
    assert _run({"clear": 0.75}, series) == [True, True, True, False, False, False, False]
    assert _run({"clear": 0.5, "hold": 0}, series) == [True, True, True, False, False, False, False]
    assert _run({"clear": 0.75, "hold": 4}, series) == [True, True, True, True, False, False, False]


def test_drop_invalid_ignores_filled_pixels_and_other_rates_differ():
    m = {c: np.full((1, W.H, W.W), 2.0) for c in W.CAMS}
    m["B"][:, :, :4] = 50.0                                          # garbage where B is invalid (half a tile)
    valid = {c: np.ones((1, W.H, W.W), bool) for c in W.CAMS}
    valid["B"][:, :, :4] = False
    v = W.TC8(dict(W.FROZEN, fill="drop")).variances(m, valid)
    assert np.all(v["B"] <= 1e-6 + 1e-12)
    assert W.TC8(dict(W.FROZEN, half=2.0)).a < W.TC8(W.FROZEN).a < W.TC8(dict(W.FROZEN, half=0.5)).a


def test_selection_rule():
    rng = np.random.default_rng(0)
    base = {c: rng.random(300) + 1 for c in W.CONDS}
    arms = ["frozen"] + [f"{k}-{i}" for k, vals in W.KNOBS.items() for i in range(len(vals))]
    scale = {a: 1.0 for a in arms}
    scale["K2-1"] = 0.90 ** 2           # 10% better RMSE, eligible -> winner
    scale["K4-0"] = 0.99 ** 2           # 1% better -> within 2%: frozen kept
    scale["K5-0"] = 0.80 ** 2           # much better but healthy 1.10x worse -> ineligible
    D = {c: dict(sse={a: base[c] * (scale[a] if c != "healthy" else (1.21 if a == "K5-0" else 1.0)) for a in arms},
                 sw={a: 0 for a in arms}, rf={a: 1000 for a in arms}, npx=1) for c in W.CONDS}
    sel = W.select(D)
    assert sel["K2"]["winner"] == "K2-1" and sel["K4"]["winner"] == "frozen" and sel["K5"]["winner"] == "frozen"
    assert "K5-0" not in sel["K5"]["eligible"] and sel["K1"]["winner"] == "frozen"
