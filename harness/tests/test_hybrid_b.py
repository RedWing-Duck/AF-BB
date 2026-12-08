"""Hybrid follow-up (criteria/premium_arbiter_b.yaml): premium arms reproduce usecases.hybrid, cheap-arbiter reproduces the
premium study's cheap-arbiter-raw, premium-triple-ref equals premium-single outside interference, the vote needs agreement."""

import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import hybrid as HY  # noqa: E402
from usecases import hybrid_b as HB  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402

TH = dict(k_3P=5.0, tau_cons=0.05, k_cheap=0.87)


def test_vote_rule():
    a, b, c = (np.array([[[1.0, 1.0, 1.0]]]), np.array([[[1.03, 2.0, 1.2]]]), np.array([[[5.0, 3.0, 1.21]]]))
    t = np.ones_like(a, bool)
    v, use, n = HB.vote([a, b, c], [t, t, t])
    assert use.tolist() == [[[True, False, True]]] and np.isclose(v[0, 0, 0], 1.03) and np.isclose(v[0, 0, 2], 1.2)
    v, use, n = HB.vote([a, b, c], [t, t, ~t])
    assert use.tolist() == [[[True, False, False]]] and np.isclose(v[0, 0, 0], 1.015)


def test_reproduces_earlier_arms():
    torch.manual_seed(0)
    for cond in ("contamination", "interference"):
        ref_p = P.run_condition(cond, T.Denoiser(), 2, 7, dict(k_arb=0.87, tau_d=0.03, static_A=1e-4), chunk=2)
        ref_h = HY.run_condition(cond, 2, 7, dict(k_P2C=5.0, k_2P1C=5.0), chunk=2)
        res = HB.run_condition(cond, 2, 7, TH, chunk=2)
        for key in HY.PREM_KEYS:
            for a in HB.PREM:
                assert np.array_equal(np.asarray(res["rows"][a][key], float), np.asarray(ref_h["rows"][a][key], float)), (cond, a, key)
            assert np.array_equal(np.asarray(res["rows"]["cheap-arbiter"][key], float), np.asarray(ref_p["rows"]["cheap-arbiter-raw"][key], float))
            if cond != "interference":
                assert res["rows"]["premium-triple-ref-f0"][key] == res["rows"]["premium-single"][key], key
        if cond == "contamination":
            assert all(x == P.F1 - P.F0 for x in res["rows"]["premium-triple-arbiter-f0"]["n_op"])
            assert all(x == P.F1 - P.F0 for x in res["rows"]["dual-arbiter-f0"]["n_op"])
        for a in ("premium-triple-arbiter-f0", "premium-triple-vote-f0", "dual-arbiter-f0"):
            assert all(u > 0 for u in res["rows"][a]["n_use"]), a
        if cond == "interference":                      # P1 valid pixels are used by the triple arbiter
            assert all(u >= 0.5 * s for u, s in zip(res["rows"]["premium-triple-arbiter-f0"]["n_use"], res["rows"]["premium-single"]["n_use"]))
