"""Phase C2 (criteria/agree_gate2.yaml): the reuse gate refreshes every tile at least every N frames, runs the
CNN whenever sensors or the map disagree, and the reuse warp carries the previous output on a static pose."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import gate2 as G2  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402


def test_agreeing_tile_is_refreshed_exactly_every_n_frames():
    for n in G2.NS:
        g = G2.ReuseGate((1, G2.NY, G2.NX), n)
        no = np.zeros((1, G2.NY, G2.NX), bool)
        evals = [bool(g.step(no, no)[0][0, 0, 0]) for _ in range(3 * n + 1)]
        assert [i for i, e in enumerate(evals) if e] == [0, n, 2 * n, 3 * n]


def test_disagreement_forces_the_cnn_and_restarts_the_refresh_clock():
    n = 4
    g = G2.ReuseGate((1, G2.NY, G2.NX), n)
    no, yes = np.zeros((1, G2.NY, G2.NX), bool), np.ones((1, G2.NY, G2.NX), bool)
    g.step(no, no)
    g.step(no, no)
    cnn, code = g.step(yes, no)                               # sensors disagree -> CNN, code 3
    assert cnn.all() and (code == 3).all()
    cnn, code = g.step(no, yes)                               # map disagrees -> CNN, code 2
    assert cnn.all() and (code == 2).all()
    evals = [bool(g.step(no, no)[0][0, 0, 0]) for _ in range(n)]
    assert evals == [False] * (n - 1) + [True]                # refresh n frames after the last evaluation


def test_reuse_warp_carries_the_previous_output_on_a_static_pose():
    pos, yaw, pitch = F.path_pose(5)
    pose = (pos[None], np.array([yaw]), np.array([pitch]))
    d = T.render(*pose)[0]
    out = G2.warp_reuse(d, pose, pose, np.zeros_like(d))
    assert np.mean(np.abs(out - d) < 1e-6) > 0.9
