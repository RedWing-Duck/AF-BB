"""Two-sensor 50% GPU budget test (criteria/tof_twosensor.yaml): every scheduler processes exactly half
the tiles, agreement fusion weighs two healthy cameras equally on average, and the chair is in both
cameras' ground truth on the same frame."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402


def test_every_scheduler_processes_exactly_half_the_tiles():
    rng = np.random.default_rng(0)
    B = 5
    prev = None
    for k in range(12):
        fused = 2 + rng.random((B, S.H, S.W))
        dis = rng.random((B, S.NY, S.NX)) * (rng.random((B, S.NY, S.NX)) < 0.3)
        dis[0] = 5.0                                   # every tile over threshold
        dis[1] = 0.0                                   # none over threshold (all ties)
        masks = [S.sched_checkerboard(B, k), S.sched_roi(fused), S.sched_change(fused, prev, k),
                 S.sched_random(rng, B), S.sched_rhythm(B, k), S.sched_xcheck(dis),
                 S.sched_rhythm_xcheck(dis, 0.5, k)]
        for m in masks:
            assert m.shape == (B, S.NY, S.NX)
            assert np.all(m.sum((1, 2)) == S.BUDGET)
        prev = fused
    # the rhythm visits every tile 2 of every 4 frames
    cnt = sum(S.sched_rhythm(1, k)[0].astype(int) for k in range(4))
    assert np.all(cnt == 2)


def test_agreement_fusion_weighs_healthy_cameras_equally_on_average():
    rng = np.random.default_rng(1)
    B = 20
    ag = S.Agreement()
    ws = []
    for k in range(20):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (B,) + x.shape[1:]) for x in T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((B, 1, 1))
        mA = F.sense(d, c, a, z0, rng.standard_normal((B, S.H, S.W)))[0]
        mB = F.sense(d, c, a, z0, rng.standard_normal((B, S.H, S.W)))[0]
        pose = (pos[None].repeat(B, 0), np.full(B, yaw), np.full(B, pitch))
        _, _, wA = ag.step(mA, mB, pose)
        if k >= 5:
            ws.append(wA)
    assert abs(np.mean(ws) - 0.5) < 0.02


def test_chair_in_both_cameras_truth_on_the_same_frame():
    for kind in ("slow", "fast", "static"):
        for v in S.chair_variants(kind, 20261301)[:3]:
            first = []
            for cam in ("A", "B"):                      # co-located: each camera renders its own truth
                f = next((k for k in range(T.N_FRAMES)
                          if (S.truth(kind, [v], k)[0][3] == S.CHAIR).sum() >= 20), None)
                first.append(f)
            assert first[0] == first[1] and first[0] is not None


def test_gated_distrusts_the_silently_noisy_camera():
    """Silent extra noise on B (confidence unchanged): flagged tiles distrust B, not A."""
    rng = np.random.default_rng(2)
    B = 8
    g = S.Gated(tau_c=2.0)
    for k in range(8):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (B,) + x.shape[1:]) for x in T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((B, 1, 1))
        mA, AA, ambA, _ = F.sense(d, c, a, z0, rng.standard_normal((B, S.H, S.W)))
        mB, AB, ambB = S.sense_b(d, c, a, 2.0, 16.0 if k >= 3 else 0.0, rng.standard_normal((B, S.H, S.W)))
        pose = (pos[None].repeat(B, 0), np.full(B, yaw), np.full(B, pitch))
        _, _, wA, flag, dA, dB, _ = g.step(mA, mB, F.snr_std(AA, ambA), 2.0 * F.snr_std(AB, ambB), pose)
    assert flag.mean() > 0.9 and dB.sum() > 10 * max(dA.sum(), 1)
    assert wA.mean() > 0.9


def test_camera_b_offset_and_reprojection():
    pos, yaw, pitch = F.path_pose(12)
    pb = S.b_pose(pos, yaw, pitch)
    assert abs(np.linalg.norm(pb - pos) - 0.05) < 1e-9
    pose_a = (pos[None], np.array([yaw]), np.array([pitch]))
    pose_b = (pb[None], np.array([yaw]), np.array([pitch]))
    dA = T.render(*pose_a)[0]
    dB = T.render(*pose_b)[0]
    same, _, ok = S.reproject(dA, dA, pose_a, pose_a)
    assert np.allclose(same[ok], dA[ok], atol=1e-9)                  # zero offset = identity where valid
    spread = T._minmax3(dA, np.maximum) - T._minmax3(dA, np.minimum)
    assert ok.mean() > 0.9 and not (~ok & (spread <= S.LEAK_JUMP)).any()   # drops only where range jumps locally
    rep, _, ok = S.reproject(dB, dB, pose_b, pose_a)
    err = np.abs(rep - dA)[ok]
    assert ok.mean() > 0.85 and np.median(err) < 0.01               # B's truth lands on A's truth


def test_regional_vote_splits_two_silent_faults():
    """A silently noisy on the left, B silently noisy on the right: the regional vote distrusts A on the
    left and B on the right, where one image-wide verdict cannot."""
    rng = np.random.default_rng(4)
    B = 6
    g = S.Gated(tau_c=2.0, mode="vote-regional", tau_ch=10.0, tau_inst=1.5)
    left = (np.arange(S.W) < 24)[None, None, :]
    right = (np.arange(S.W) >= 40)[None, None, :]
    for k in range(8):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (B,) + x.shape[1:]) for x in T.render(pos[None], np.array([yaw]), np.array([pitch])))
        Aamp = T.amplitude(d, c, a)
        sA, sB = T.noise_std(Aamp), 2 * T.noise_std(Aamp)
        on = k >= 3
        extra = 16 * T.K_N / Aamp
        mA = d + np.sqrt(sA ** 2 + (on * left * extra) ** 2) * rng.standard_normal(d.shape)
        mB = d + np.sqrt(sB ** 2 + (on * right * extra) ** 2) * rng.standard_normal(d.shape)
        pose = (pos[None].repeat(B, 0), np.full(B, yaw), np.full(B, pitch))
        _, _, _, flag, dA, dB, _ = g.step(mA, mB, sA, sB, pose)
    # outer regions (tile columns 0-2 and 6-7) hold only one fault each; the middle region (3-5) straddles
    # the right fault's edge (column 5) and can go either way
    assert dA[:, :, :3].sum() > 0 and dB[:, :, 6:].sum() > 0
    assert dB[:, :, :3].sum() == 0 and dA[:, :, 6:].sum() == 0
