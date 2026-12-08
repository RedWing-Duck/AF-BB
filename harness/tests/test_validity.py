"""Validity output vs voting (criteria/validity.yaml): the shared arms reproduce usecases.hybrid_b per trial; validity only
removes pixels from the arbiter's output; looser tolerances never lose coverage; the flag rule needs 3 consecutive frames."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import hybrid as HY  # noqa: E402
from usecases import hybrid_b as HB  # noqa: E402
from usecases import validity as V  # noqa: E402

TH = dict(k_cheap=0.8602, k_3P=42.0, cheap=dict(ref=dict(A=1e-3, B=4e-3, C=2e-3), k_c=3.0),
          premium=dict(ref=dict(A=1e-4, B=1e-4, C=1e-4), k_c=3.0))


def test_flag_rule_needs_three_frames():
    fl = V.Flags(1, dict(A=1.0, B=1.0, C=1.0), 2.0)
    hi = {c: np.full((1, 6, 8), 5.0 if c == "A" else 1.0) for c in "ABC"}
    lo = {c: np.ones((1, 6, 8)) for c in "ABC"}
    states = [fl.step(k, hi)[0, 0] for k in range(5, 8)] + [fl.step(k, lo)[0, 0] for k in range(8, 11)]
    assert states == [False, False, True, True, True, False]


def test_shared_arms_reproduce_hybrid_b_and_validity_only_removes():
    for cond in ("contamination", "interference"):
        ref = HB.run_condition(cond, 2, 7, dict(k_3P=42.0, tau_cons=0.2, k_cheap=0.8602), chunk=2)
        res = V.run_condition(cond, 2, 7, TH, chunk=2)
        for a, b in V.REGRESS_HB.items():
            for key in HY.PREM_KEYS:
                assert np.array_equal(np.asarray(res["rows"][a][key], float), np.asarray(ref["rows"][b][key], float)), (cond, a, key)
        for tri in V.TRIPLES:
            u = [res["rows"][V.VOTE(tri, t)]["n_use"] for t in V.TOLS]
            assert all(all(x <= y for x, y in zip(u[i], u[i + 1])) for i in range(len(u) - 1))
            w = [res["rows"][V.AV(tri, t)]["n_use"] for t in V.TOLS]
            assert all(all(x <= y for x, y in zip(w[i], w[i + 1])) for i in range(len(w) - 1))
        assert len(res["flags"]["cheap"]["first_ref_flag"]) == 2
        for tri in V.TRIPLES:
            for t in V.TOLS:
                assert all(x <= y for x, y in zip(res["rows"][V.AV(tri, t)]["n_use"], res["rows"][V.ARB[tri]]["n_use"]))
