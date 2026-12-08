"""Fault-management cycle (criteria/fdi_cycle.yaml): the frame generator equals gate.frame, the state machine
isolates, excludes, flags a degraded pair and readmits after P frames; B's higher healthy noise is not a fault."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import fdi as D  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402

REF = {"A": 2e-4, "B": 1.8e-3, "C": 1.2e-3}
TH = {"k_arb": 0.868, "k_bc": 3.0, "tau_pair": {"ab": 3.0, "ac": 3.0, "bc": 3.0}, "tc_ref": REF,
      "static": {"A": 6.6e-4, "B": 3.6e-3, "C": 3.4e-3}}
SH = (2, D.NY, D.NX)


def _truths(k, B=2):
    pos, yaw, pitch = F.path_pose(k)
    out = {}
    for c in D.CAMS:
        p = D.X.cam_pose(pos, yaw, pitch, c)
        out[c] = tuple(np.broadcast_to(x, (B,) + x.shape[1:]) for x in T.render(p[None], np.array([yaw]), np.array([pitch]))[:3])
    return out, (np.repeat(pos[None], B, 0), np.full(B, yaw), np.full(B, pitch))


def test_frame_equals_gate_frame_in_shared_conditions():
    for cond in D.SHARED:
        for k in (5, 15):
            tr, pose = _truths(k)
            m0, v0 = G.frame(D.CONDS[cond][0], D.CONDS[cond][1], k, tr, np.random.default_rng(1), pose)
            m1, v1, _ = D.frame(cond, k, tr, np.random.default_rng(1), pose, None)
            for c in D.CAMS:
                assert np.array_equal(m0[c], m1[c]) and np.array_equal(v0[c], v1[c])


def test_recovery_fault_ends_at_frame_20_and_intermittent_follows_its_schedule():
    tr, pose = _truths(20)
    _, _, f = D.frame("recovery", 20, tr, np.random.default_rng(1), pose, None)
    assert not f["A"].any()
    tr, pose = _truths(12)
    sched = np.zeros((2, T.N_FRAMES), bool); sched[0, 12] = True
    _, _, f = D.frame("intermittent_A", 12, tr, np.random.default_rng(1), pose, sched)
    assert f["A"][0].all() and not f["A"][1].any()


def _state(vs):
    """Run the state machine on per-frame variance dicts (same for every region). -> list of excluded, flags."""
    fdi = D.FDI(SH, TH)
    m = {c: np.full((2, D.H, D.W), 1.0 + i) for i, c in enumerate(D.CAMS)}
    valid = {c: np.ones((2, D.H, D.W), bool) for c in D.CAMS}
    ex, fl, outs = [], [], []
    for v, d in vs:
        f, s, e, g = fdi.step(m, valid, {c: np.full(SH, v[c]) for c in D.CAMS}, {kk: np.full(SH, x) for kk, x in d.items()})
        ex.append(int(e[0, 0, 0])); fl.append(bool(g[0, 0, 0])); outs.append(float(f[0, 0, 0]))
    return ex, fl, outs


HEALTHY = (dict(REF), {"ab": REF["A"] + REF["B"], "ac": REF["A"] + REF["C"], "bc": REF["B"] + REF["C"]})


def test_healthy_b_is_not_isolated_by_its_higher_noise():
    ex, fl, outs = _state([HEALTHY] * 5)
    assert ex == [-1] * 5 and not any(fl) and outs == [1.0] * 5            # nominal: camera A alone


def test_a_fault_is_excluded_then_readmitted_after_p_frames():
    bad = ({"A": 0.05, "B": REF["B"], "C": REF["C"]}, {"ab": 0.05, "ac": 0.05, "bc": REF["B"] + REF["C"]})
    ex, fl, outs = _state([bad] * 3 + [HEALTHY] * (D.P_READMIT + 1))
    assert ex[:3] == [0, 0, 0]
    assert ex[3:3 + D.P_READMIT - 1] == [0] * (D.P_READMIT - 1) and ex[3 + D.P_READMIT - 1] == -1
    assert not any(fl) and 2.0 < outs[0] < 3.0                              # fused B (2.0) and C (3.0)


def test_degraded_flag_when_the_remaining_pair_disagrees():
    bad = ({"A": 0.05, "B": 0.03, "C": REF["C"]}, {"ab": 0.08, "ac": 0.05, "bc": 0.03})
    ex, fl, outs = _state([bad] * 2)
    assert ex == [0, 0] and fl == [True, True] and outs == [3.0, 3.0]      # C, the lower-variance remaining camera
