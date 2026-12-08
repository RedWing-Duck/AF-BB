"""Phase C (criteria/agree_gate.yaml): matched-budget top-k, the decision table's M-frame write rule, the map
carrying a rewritten tile across frames, and the arbiter's default of camera A."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import gate as G  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402


def test_topk_var_selects_exactly_k_highest_tiles_per_trial():
    rng = np.random.default_rng(0)
    s = rng.random((4, G.NY, G.NX))
    K = np.array([0, 1, 24, 48])
    m = G.topk_var(s, K)
    assert list(m.sum((1, 2))) == [0, 1, 24, 48]
    assert s[1][m[1]].min() == s[1].max()


def test_decision_table_writes_after_m_consecutive_frames_and_not_on_sensor_fault():
    th = {"tau_s": 1.0, "tau_m": 0.1}
    d = G.Decision((1, G.NY, G.NX))
    s_ok, s_bad = np.zeros((1, G.NY, G.NX)), np.full((1, G.NY, G.NX), 5.0)
    far = np.full((1, G.NY, G.NX), 1.0)
    writes = []
    for _ in range(G.M_CONSEC):
        cnn, wr, code = d.step(s_ok, far, th)
        assert cnn.all()
        writes.append(wr.any())
    assert writes == [False] * (G.M_CONSEC - 1) + [True]
    cnn, wr, code = d.step(s_bad, far, th)                 # sensors disagree: CNN, no write, counter reset
    assert cnn.all() and not wr.any() and (code == 3).all()
    cnn, wr, code = d.step(s_ok, np.zeros((1, G.NY, G.NX)), th)
    assert not cnn.any() and (code == 0).all()             # agree with each other and the map: skip


def test_map_keeps_a_rewritten_tile_on_a_static_pose():
    pos, yaw, pitch = F.path_pose(5)
    pose = (pos[None], np.array([yaw]), np.array([pitch]))
    static = T.render(*pose)[0]
    mp = G.Map("dt")
    P = mp.predict(static, pose)
    assert np.array_equal(P, static)
    tiles = np.zeros((1, G.NY, G.NX), bool); tiles[0, 2, 3] = True
    vals = static - 0.5                                      # something 0.5 m closer written into one tile
    assert mp.update(pose, tiles, vals)[0] == 1
    P2 = mp.predict(static, pose)
    pix = F.untile(tiles.astype(float)) > 0
    inner = pix & (np.abs(P2 - vals) < 0.05)
    assert inner.sum() >= 0.8 * pix.sum()                    # the write is carried (up to warp holes)
    assert np.allclose(P2[~pix], static[~pix], atol=1e-6)
    never = G.Map("never"); never.predict(static, pose); never.update(pose, tiles, vals)
    assert np.array_equal(never.predict(static, pose), static)


def test_arbiter_defaults_to_a_and_switches_only_when_a_is_worse_than_both():
    B = 1
    m = {c: np.full((B, G.H, G.W), v) for c, v in zip(G.CAMS, (1.0, 2.0, 3.0))}
    valid = {c: np.ones((B, G.H, G.W), bool) for c in G.CAMS}
    v = {c: np.full((B, G.NY, G.NX), 1.0) for c in G.CAMS}
    v["A"][0, 0, 0] = 10.0                                   # A worse than both on one tile
    v["A"][0, 1, 1] = 10.0; v["C"][0, 1, 1] = 20.0           # worse than B only: stays A
    f, s, sw = G.arbiter(m, valid, v, 2.0, 0.01)
    assert sw.sum() == 1 and sw[0, 0, 0]
    assert np.allclose(f[0, 8:, 8:], 1.0)
    assert np.all(f[0, :8, :8] > 1.0)
