"""Mixed sensor types (criteria/mixed.yaml): S1 reproduces usecases.validity's cheap arms per trial (stereo-only conditions
against healthy); the stereo model's noise, texture and light rules behave as specified; vta always outputs."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import hybrid as HY  # noqa: E402
from usecases import mixed as MX  # noqa: E402
from usecases import validity as V  # noqa: E402

THV = dict(k_cheap=0.8602, k_3P=42.0, cheap=dict(ref=dict(A=1e-3, B=4e-3, C=2e-3), k_c=3.0),
           premium=dict(ref=dict(A=1e-4, B=1e-4, C=1e-4), k_c=3.0))
THM = dict({f"k_{s}": 1.0 for s in MX.SETS}, k_S1=0.8602)


def test_stereo_model():
    assert np.isclose(MX.C_ST * 4.0, 0.0102) and 0.05 < MX.ST_SIGMA_D < 0.07
    assert np.isclose(MX.C_ST_HI * MX.ST_F_PX * MX.ST_BASE, 0.15) and np.isclose(MX.C_ST_HI / MX.C_ST, 0.15 / MX.ST_SIGMA_D)
    z = np.zeros((1, MX.H, MX.W)); depth = np.full((1, MX.H, MX.W), 2.0)
    obj = np.full((1, MX.H, MX.W), -1); obj[0, :, :10] = 0
    tv = dict(depth=depth, obj=obj, patch=np.zeros_like(depth, bool), r_spec=depth)

    class D:
        pass
    ds = D(); ds.z = {"B": z + 1.0}; ds.u1 = {"B": np.full_like(depth, 0.1)}; ds.u2 = {"B": np.full_like(depth, 0.9)}
    m, sig, ok = MX.sense_stereo(tv, "healthy", 20, ds, "B")
    assert np.isclose(sig[0, 0, 20], 0.0102) and np.isclose(sig[0, 0, 0], 0.102) and ok.all()
    m, sig, ok = MX.sense_stereo(tv, "lowlight_st", 20, ds, "B")
    assert np.isclose(sig[0, 0, 20], 4 * 0.0102) and not ok.any()


def test_s1_reproduces_validity_and_vta_outputs_everything():
    for cond in ("interference", "lowlight_st"):
        ref = V.run_condition(MX.sim_cond(cond), 2, 7, THV, chunk=2)
        res = MX.run_condition(cond, 2, 7, THM, chunk=2)
        for a, b in MX.REGRESS_V.items():
            for key in HY.PREM_KEYS:
                assert np.array_equal(np.asarray(res["rows"][a][key], float), np.asarray(ref["rows"][b][key], float)), (cond, a, key)
        for s in MX.SETS:
            assert all(u == MX.H * MX.W * (MX.F1 - MX.F0) for u in res["rows"][f"{s}-vta"]["n_use"])
            assert all(x <= y for x, y in zip(res["rows"][f"{s}-vote"]["n_use"], res["rows"][f"{s}-vta"]["n_use"]))
