"""Premium-sensor comparison (criteria/premium.yaml): the cheap camera model equals blackbox.sense_cam; the premium noise
model passes through the documented points; safety-map and fault mechanics behave as specified."""

import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import blackbox as X  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W = P.H, P.W


def _tr(k=20, B=3, spec=P.CHEAP):
    variants = P.O.moving_variants(np.random.default_rng(5), 10)
    return P.truths_at(P.path_t(k), variants, np.arange(B) % 10, spec)


def test_cheap_sense_equals_blackbox_sense_cam():
    tr = _tr()["A"]
    z = np.random.default_rng(1).standard_normal(tr["depth"].shape)
    for sun, reg, sil in ((0.0, S.REGION["none"], np.zeros((H, W))[None]), (16.0, S.REGION["right_half"], np.zeros((H, W))[None]),
                          (0.0, S.REGION["none"], 16.0 * np.ones((H, W))[None])):
        m0, s0 = X.sense_cam(tr["depth"], tr["cos"], tr["alb"], 2.0, sun, reg, sil, z)
        m1, s1, _ = P.sense("cheap", tr["depth"], tr["cos"], tr["alb"], tr["obj"], z, base=2.0, sun=sun, sun_reg=reg, noise_abs=sil)
        assert np.array_equal(m0, m1) and np.array_equal(s0, s1)


def test_premium_sigma_passes_through_documented_points():
    assert np.isclose(P.premium_sigma(np.array(2.0), np.array(0.9)), 0.002)
    assert np.isclose(P.premium_sigma(np.array(2.0), np.array(0.04)), 0.012)
    assert np.isclose(P.premium_sigma(np.array(8.0), np.array(0.9)), 0.005)
    assert np.isclose(P.premium_sys_bound(np.array(2.0)), 0.02) and np.isclose(P.premium_sys_bound(np.array(8.0)), 0.04)
    assert P.P_RESPONSE_FR == 2


def test_isolated_flags_spikes_not_steps():
    z = np.full((1, 6, 6), 2.0)
    z[0, 2, 2] = 2.5                                   # spike: differs from all 4 neighbours
    z[0, :, 4:] = 3.0                                  # step edge: differs from 1 neighbour
    iso = P.isolated(z)
    assert iso[0, 2, 2] and iso.sum() == 1


def test_specular_scatter_contamination_mechanics():
    tr = _tr()["A"]
    p = tr["patch"]
    assert p.any() and np.all(tr["r_spec"][p] > tr["depth"][p])
    r, cs, al = P.signal(tr, False, True)
    A = T.amplitude(r, cs, al)
    rm, At = P.mix(r, A, tr["obj"], True, False)
    chair = tr["obj"] == P.CHAIR
    assert chair.any()
    halo = ~chair & (np.abs(rm - tr["depth"]) > 0.05)
    assert halo.any() and np.all(rm[halo] < tr["depth"][halo])     # pulled toward the nearer obstacle
    rc, _ = P.mix(tr["depth"], T.amplitude(tr["depth"], tr["cos"], tr["alb"]), tr["obj"], False, True)
    assert np.all(rc < tr["depth"])                                  # window return pulls every pixel short


def test_sim_frames_camera_level_and_internal_hold():
    variants = P.O.moving_variants(np.random.default_rng(5), 10)
    rng = np.random.default_rng(2)
    B = 2
    bias = {"P1": np.zeros(B), "P2": np.zeros(B)}
    for cond in ("healthy", "contamination", "internal", "interference", "sun_ind"):
        sim = P.Sim(cond, B, bias)
        held = None
        for k in range(P.F0 - 1, P.F0 + 3):
            tr = P.truths_at(P.path_t(k), variants, np.arange(B) % 10, ())
            pos, yaw, pitch = P.F.path_pose(P.path_t(k))
            dr = P.Draws(rng, B, pos, yaw, pitch)
            fr = sim.frame(k, tr, dr)
            if cond != "interference":
                assert np.array_equal(fr["m"]["P1"], fr["m"]["P1d"])
                for f in P.DUAL_F:
                    assert np.array_equal(fr["inv"]["P2"][f], fr["inv"]["P2"][0.0])
            assert fr["camlevel"]["P1"] == (cond in ("contamination", "internal") and k >= P.F0 + P.P_RESPONSE_FR)
            if cond == "internal":
                if k == P.F0 - 1:
                    held = fr["m"]["A"].copy()
                else:
                    assert np.array_equal(fr["m"]["A"], held)
            if cond == "sun_ind" and k >= P.F0:
                assert fr["inv"]["P1"][0.0][:, S.REGION["right_half"]].all() and not fr["inv"]["P2"][0.0][:, S.REGION["right_half"]].all()
            if cond == "interference" and k >= P.F0:
                assert not fr["aff"]["P1"].any()
                assert fr["inv"]["P1d"][1.0].sum() >= fr["inv"]["P1d"][0.5].sum() >= fr["inv"]["P1d"][0.0].sum()


def test_run_condition_small():
    net = T.Denoiser()
    torch.manual_seed(0)
    th = dict(k_arb=0.87, tau_d=0.03, static_A=1e-4)
    res = P.run_condition("interference", net, 2, 7, th, chunk=2)
    for a in P.ARMS:
        r = res["rows"][a]
        assert len(r["n_use"]) == 2 and all(0 <= s <= u for s, u in zip(r["n_sil"], r["n_use"]))
    assert all(u == P.H * P.W * (P.F1 - P.F0) for u in res["rows"]["cheap-arbiter"]["n_use"])
