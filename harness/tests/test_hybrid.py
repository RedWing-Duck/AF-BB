"""Premium + arbiter hybrid (criteria/premium_arbiter.yaml): the premium arms reproduce usecases.premium per trial; the
fill arm only adds pixels to the respect arm; the f variants differ only under interference."""

import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import hybrid as HY  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402

TH = dict(k_P2C=0.86, k_2P1C=0.86)


def test_premium_arms_reproduce_premium_study_and_fill_adds_pixels():
    torch.manual_seed(0)
    for cond in ("contamination", "interference"):
        ref = P.run_condition(cond, T.Denoiser(), 2, 7, dict(k_arb=0.87, tau_d=0.03, static_A=1e-4), chunk=2)
        res = HY.run_condition(cond, 2, 7, TH, chunk=2)
        for a in HY.PREM:
            for key in HY.PREM_KEYS:
                assert np.array_equal(np.asarray(res["rows"][a][key], float), np.asarray(ref["rows"][a][key], float)), (cond, a, key)
        for f in HY.FTAG.values():
            re, fi = res["rows"][f"hybrid-P2C-respect-{f}"], res["rows"][f"hybrid-P2C-fill-{f}"]
            assert all(x >= y for x, y in zip(fi["n_use"], re["n_use"]))
        if cond == "contamination":
            assert all(x == P.F1 - P.F0 for x in res["rows"]["hybrid-P2C-fill-f0"]["n_op"])       # falls back, never stops
            assert all(x < P.F1 - P.F0 for x in res["rows"]["hybrid-P2C-respect-f0"]["n_op"])
            for b in HY.BASES:
                assert res["rows"][f"{b}-f0"] == res["rows"][f"{b}-f100"]
