"""Unit tests for Study S and Study F (usecases/multisensor.py, sonar_witness.py, four_tof.py), run before any pilot."""

import json
import math
import os
import sys
import warnings

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import multisensor as M  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
POSE = (np.array([3.0, 2.5, 1.2]), 0.0, math.radians(22.0))     # room centre, facing +x (the far wall at 3 m), 22 deg down


# --- 1. the sonar returns the nearest surface in its cone -------------------------------------------------------------

@pytest.mark.parametrize("th", M.THETAS)
def test_sonar_nearest_is_floor_at_cone_edge(th):
    """Empty room: the nearest surface in the cone is the floor along the cone's lowest ray, 1.2 / sin(22 + th/2)."""
    pos, yaw, pitch = POSE
    d, *_ = M.render_dirs(pos[None], np.array([yaw]), np.array([pitch]), M.CONE_DIRS[th], [])
    assert d.min() == pytest.approx(1.2 / math.sin(math.radians(22 + th / 2)), rel=1e-9)


def test_sonar_nearest_box_inside_cone_only():
    """A box inside the 30 deg cone but outside the 15 deg cone: the 30 deg sonar returns it, the 15 deg one does not."""
    pos, yaw, pitch = POSE
    ang = math.radians(11.0)                                   # 11 deg to the left of the axis: inside 15 deg half-angle
    D = 1.0
    c = pos[:2] + D * np.array([math.cos(ang), math.sin(ang)])
    axis_z = 1.2 - D * math.tan(math.radians(22))
    box = [([c[0], c[1] - 0.02, axis_z - 0.02], [c[0] + 0.05, c[1] + 0.02, axis_z + 0.02], 0.5)]
    near = {}
    for th in M.THETAS:
        d, *_ = M.render_dirs(pos[None], np.array([yaw]), np.array([pitch]), M.CONE_DIRS[th], box)
        near[th] = d.min()
    assert near[30] < 1.1 and near[15] > 1.9


def test_sonar_read_faults_and_temperature():
    st = dict(near=np.array([2.0, 3.0]), steep=np.array([3.5, 4.0]))
    z0 = np.zeros(2)
    fault = lambda s: M.fault_spec(scene=s)
    assert np.allclose(M.sonar_read(st, M.NO_FAULT, True, z0, z0, z0, True), [2.0, 3.0])
    unc = M.sonar_read(st, M.NO_FAULT, True, z0, z0, z0, False)
    assert np.allclose(unc / st["near"], 1 / (1 + M.SONAR["temp_coef"] * M.SONAR["temp_offset"]))   # 1.7% long at -10 C
    assert np.allclose(M.sonar_read(st, fault("soft"), True, z0, z0, z0, True), M.SONAR["r_max"])
    assert np.allclose(M.sonar_read(st, fault("steep"), True, z0, z0, z0, True), [3.5, 4.0])
    xt = M.sonar_read(st, fault("xtalk"), True, z0, np.array([0.0, 0.9]), np.array([0.5, 0.5]), True)
    assert xt[0] < 2.0 and xt[1] == pytest.approx(3.0)
    assert np.allclose(M.sonar_read(st, fault("soft"), False, z0, z0, z0, True), [2.0, 3.0])   # fault inactive


# --- 2. zone8 averaging is correct on a flat wall ---------------------------------------------------------------------------

def test_zone8_mean_on_flat_wall():
    """Camera level, facing the wall at x = 6 from 1.5 m, a box wall filling the view: each zone's value (no noise) is the
    mean over its 8 x 8 sub-rays of D / cos(angle to the wall normal); the reflectance is albedo x mean cos."""
    pos = np.array([4.5, 2.5, 1.5])
    tr = {"A": {}}
    d, cs, al, ob = M.render_dirs(pos[None], np.array([0.0]), np.array([0.0]), M.DIRS_ZSUB, [])
    expect = 1.5 / M.DIRS_ZSUB[..., 0]
    assert np.allclose(d[0], expect)
    tr["A"] = dict(depth=d, tof_depth=d, cos=cs, alb=al, obj=ob, absorb=np.zeros(d.shape, bool), zdepth=M.zmean(d))
    zc = M.ZoneCams(M.NO_FAULT, ("A",), 10 ** 9, 10 ** 9)
    m, ok, _ = zc.frame(0, tr, {"A": np.zeros((1, 8, 8))}, {"A": (np.zeros((1, 8, 8)), np.zeros((1, 8), bool), np.zeros((1, 8)))})
    manual = expect.reshape(8, 8, 8, 8).mean((1, 3))
    assert np.allclose(m["A"][0], manual) and ok.all() if isinstance(ok, np.ndarray) else ok["A"].all()
    assert manual[3, 3] == pytest.approx(np.mean(expect[24:32, 24:32]))
    assert np.allclose(M.zmean(d[0]), manual)


def test_zone8_noise_and_range_model():
    """Datasheet model: 1 sigma = 5% / 2.7 of range in the dark (both targets), grey 11% / 2.7 and white 8% / 2.7 at 5 klx;
    maximum range 3.5 m white / 1.3 m grey (dark, inner zones)."""
    assert M.sigma_zone(np.array(2.0), np.array(0.88), False) == pytest.approx(0.05 * 2 / 2.7)
    assert M.sigma_zone(np.array(2.0), np.array(0.13), True) == pytest.approx(0.11 * 2 / 2.7)
    assert M.sigma_zone(np.array(2.0), np.array(0.88), True) == pytest.approx(0.08 * 2 / 2.7)
    assert M.max_range(np.array(0.88), False, False) == pytest.approx(3.5)
    assert M.max_range(np.array(0.13), False, False) == pytest.approx(1.3)
    assert M.max_range(np.array(0.13), True, True) == pytest.approx(0.65)


# --- 3. arbiter-4 and arbiter-3 -------------------------------------------------------------------------------------------

def _frames(n=6, seed=3):
    rng = np.random.default_rng(seed)
    truth = 2.0 + rng.random((4, T.H_IMG, T.W_IMG))
    out = []
    for k in range(n):
        noise = {"A": 0.3 if k >= 3 else 0.01, "B": 0.02, "C": 0.015}
        out.append({c: truth + s * rng.standard_normal(truth.shape) for c, s in noise.items()})
    return out


def test_generalised_rule_reduces_to_frozen_arbiter_with_three_sensors():
    """The generalised code (pairwise frozen estimator, least-squares variances, arbiter_n) with N = 3 sensors equals
    the frozen arbiter (blackbox.TripleCollocation + gate.arbiter): same switches, same output (to rounding)."""
    tc, pe = X.TripleCollocation(), M.PairEWMA(("A", "B", "C"))
    valid = {c: np.ones((4, T.H_IMG, T.W_IMG), bool) for c in "ABC"}
    for m in _frames():
        v3 = tc.variances(m)
        vn = M.ls_variances(pe.step(m), ["A", "B", "C"])
        for c in "ABC":
            assert np.allclose(v3[c], vn[c], rtol=1e-9, atol=1e-15)
        o3, _, s3 = G.arbiter(m, valid, v3, 0.8602, 1.0)
        on, sn = M.arbiter_n(m, valid, vn, 0.8602, ["A", "B", "C"])
        assert np.array_equal(s3, sn)
        assert np.allclose(o3, on, rtol=0, atol=1e-12)


def test_exact_copy_of_A_derived_values():
    """CLAUDE.md, 'Arbiter-4 with an exact copy of A': with D = A, v_A = v_D = (d_AB + d_AC - d_BC) / 6 (a third of triple
    collocation's), v_B = (2 d_AB - d_AC + d_BC) / 3, v_C = (2 d_AC - d_AB + d_BC) / 3, exactly from the d's."""
    pe = M.PairEWMA(("A", "B", "C", "D"))
    for m in _frames():
        m = dict(m, D=m["A"].copy())
        d = pe.step(m)
        dab, dac, dbc = d[("A", "B")], d[("A", "C")], d[("B", "C")]
        assert np.array_equal(d[("A", "D")], np.zeros_like(dab))
        v4 = M.ls_variances(d, list("ABCD"))
        for c, expect in (("A", (dab + dac - dbc) / 6), ("D", (dab + dac - dbc) / 6), ("B", (2 * dab - dac + dbc) / 3),
                          ("C", (2 * dac - dab + dbc) / 3)):
            ok = expect > 1e-5                                  # away from the 1e-6 floor
            assert np.allclose(v4[c][ok], expect[ok], rtol=1e-9)


def test_exact_copy_of_A_in_expectation_and_switching():
    """Known independent variances a, b, c for A, B, C and D = A: v4 = (a/3, b + a/3, c + a/3, a/3) (plain means over
    many samples). The rule needs v_A > k v_D = k v_A: never with k >= 1 (the calibrated k4); with k = 0.86 only when
    a > 3 k b / (1 - k) (and likewise c): a finding, perfectly correlated sensors look more trustworthy."""
    rng = np.random.default_rng(11)
    N = 400_000
    a, b, c = 0.04, 0.001, 0.002
    e = {"A": math.sqrt(a) * rng.standard_normal(N), "B": math.sqrt(b) * rng.standard_normal(N),
         "C": math.sqrt(c) * rng.standard_normal(N)}
    e["D"] = e["A"]
    d = {(x, y): np.array(np.mean((e[x] - e[y]) ** 2)) for x, y in M.pairs(list("ABCD"))}
    v4 = M.ls_variances(d, list("ABCD"))
    for cam, expect in (("A", a / 3), ("D", a / 3), ("B", b + a / 3), ("C", c + a / 3)):
        assert float(v4[cam]) == pytest.approx(expect, rel=0.02)
    rule = lambda k: all(float(v4["A"]) > k * float(v4[x]) for x in "BCD")
    assert not rule(1.0) and not rule(1.81)                     # k >= 1: never switches
    k = 0.86
    assert rule(k) == (a > 3 * k * b / (1 - k) and a > 3 * k * c / (1 - k))
    v3 = M.ls_variances({p: v for p, v in d.items() if "D" not in p}, list("ABC"))
    assert float(v3["A"]) == pytest.approx(a, rel=0.02)          # triple collocation sees the full a


@pytest.mark.parametrize("k", [0.8602, 1.8])
def test_independent_fourth_sensor_no_worse_than_arbiter3(k):
    """A 4th sensor with A's noise level and independent noise: arbiter-4's error is no larger than arbiter-3's
    (same k for both; A faulted from frame 3): overall and on every fault frame."""
    rng = np.random.default_rng(5)
    truth = 2.0 + rng.random((6, T.H_IMG, T.W_IMG))
    tc, pe = X.TripleCollocation(), M.PairEWMA(("A", "B", "C", "D"))
    valid = {c: np.ones(truth.shape, bool) for c in "ABCD"}
    se3 = se4 = 0.0
    for fr in range(12):
        sd = {"A": 0.3 if fr >= 3 else 0.01, "B": 0.02, "C": 0.015, "D": 0.01}
        m = {c: truth + s_ * rng.standard_normal(truth.shape) for c, s_ in sd.items()}
        o3, _, _ = G.arbiter(m, valid, tc.variances(m), k, 1.0)
        o4, _ = M.arbiter_n(m, valid, M.ls_variances(pe.step(m), list("ABCD")), k, list("ABCD"))
        e3, e4 = float(((o3 - truth) ** 2).sum()), float(((o4 - truth) ** 2).sum())
        if fr >= 3:
            assert e4 <= e3                                    # every fault frame
        else:
            assert e4 <= e3 * 1.01                             # healthy frames: both mostly output A (a rare false
                                                               # switch of either can move the error either way)
        se3 += e3; se4 += e4
    assert se4 <= se3


def test_ls_variances_four_independent():
    """d_XY = v_X + v_Y exactly -> the least-squares variances recover v."""
    v = {"A": 0.5, "B": 0.1, "C": 0.2, "D": 0.05}
    d = {(a, b): np.array(v[a] + v[b]) for a, b in M.pairs(list("ABCD"))}
    est = M.ls_variances(d, list("ABCD"))
    assert all(est[c] == pytest.approx(v[c]) for c in v)


def _qc_scene(corr_pair, scale=None, seed=3):
    """One 48 x 64 frame per trial (Tc = 20): a spatially varying signal, independent errors (sd 0.05), plus a shared
    error (sd 0.08) on corr_pair; optional scale factors."""
    rng = np.random.default_rng(seed)
    Tc = 20
    yy, xx = np.mgrid[0:T.H_IMG, 0:T.W_IMG]
    theta = 2.0 + 0.3 * np.sin(xx / 5.0)[None] + 0.2 * rng.standard_normal((Tc, T.H_IMG, T.W_IMG))
    shared = 0.08 * rng.standard_normal(theta.shape)
    m = {}
    for c in "ABCD":
        x = theta + 0.05 * rng.standard_normal(theta.shape) + (shared if c in corr_pair else 0.0)
        m[c] = x * (scale or {}).get(c, 1.0)
    valid = {c: np.ones(theta.shape, bool) for c in "ABCD"}
    return m, valid


@pytest.mark.parametrize("pair", [("A", "B"), ("C", "D")])
def test_qc_fixed_scale_separates_phi_AB_and_phi_CD(pair):
    """Scales fixed at 1: the correlated pair's phi is recovered (0.08^2 = 0.0064) and its complementary pair's is about
    0, i.e. phi_AB and phi_CD are estimated separately (pairwise differences could not tell them apart)."""
    from usecases import four_tof as FT
    m, valid = _qc_scene(pair)
    C, n = FT.qc_moments(m, valid, "legacy")
    phi, score = FT.qc_fixed(C)
    other = ("C", "D") if pair == ("A", "B") else ("A", "B")
    assert np.nanmean(phi[pair]) == pytest.approx(0.0064, rel=0.1)
    assert abs(np.nanmean(phi[other])) < 0.0005
    for p in FT.PAIRS4:                  # the other two partitions: the correlated pair is one of their 4 cross pairs,
        if p not in (pair, other):       # so their signal estimate is high by phi / 4 and their phi reads -phi / 4
            assert np.nanmean(phi[p]) == pytest.approx(-0.0064 / 4, rel=0.25)
    sc = np.stack([np.nan_to_num(score[p], nan=-np.inf) for p in FT.PAIRS4])
    assert np.mean(np.argmax(sc, 0) == FT.PAIRS4.index(pair)) > 0.8        # per 64-px region (87% here)
    assert np.argmax(sc.mean((1, 2))) == FT.PAIRS4.index(pair)              # pooled over regions


def test_qc_scales_and_free_scale_comparison():
    """Identical sensors with independent errors (the healthy case): the pooled scale estimates are 1. With B scaled by
    1.1: scales() recovers 1.1; the fixed-scale estimator then shows spurious covariances on B's pairs, which the
    free-scale version (comparison only) removes."""
    from usecases import four_tof as FT
    pooled = lambda C, n: np.nansum(C * n[..., None, None], (0, 1)) / n.sum()
    m, valid = _qc_scene(())
    Cp = pooled(*FT.qc_moments(m, valid, "legacy"))
    assert all(float(FT.scales(Cp)[c]) == pytest.approx(1.0, abs=0.02) for c in "BCD")
    m2, _ = _qc_scene((), scale={"B": 1.1})
    Cp2 = pooled(*FT.qc_moments(m2, valid, "legacy"))
    assert float(FT.scales(Cp2)["B"]) == pytest.approx(1.1, abs=0.02)
    phi_fixed, _ = FT.qc_fixed(Cp2)
    phi_free, _ = FT.qc_free(Cp2)
    assert abs(float(phi_fixed[("A", "B")])) > 0.002                  # scale mismatch read as a covariance
    assert max(abs(float(phi_free[p])) for p in FT.PAIRS4) < 0.0005


# --- CTC: the reference's verification table ------------------------------------------------------------------------------

@pytest.mark.parametrize("s1,s2,s3,rho", [(0.5, 0.25, 0.1, 0.6), (0.5, 0.5, 0.5, 0.9), (0.1, 0.25, 0.5, 0.3)])
def test_ctc_reference_cases(s1, s2, s3, rho):
    rng = np.random.default_rng(7)
    N = 2_000_000
    th = rng.standard_normal(N)
    z1, z2, z3 = rng.standard_normal((3, N))
    d1 = s1 * z1
    d2 = s2 * (rho * z1 + math.sqrt(1 - rho ** 2) * z2)
    d3 = s3 * z3
    v1, v2, v3, phi, ok = M.ctc(th + d1, th + d2, th + d3)
    assert ok
    assert v1 == pytest.approx(s1 ** 2, abs=3e-3) and v2 == pytest.approx(s2 ** 2, abs=3e-3)
    assert v3 == pytest.approx(s3 ** 2, abs=3e-3) and phi == pytest.approx(rho * s1 * s2, abs=3e-3)


def test_ctc_identical_pair_unresolved():
    rng = np.random.default_rng(1)
    th, e = rng.standard_normal((2, 1000))
    *_, ok = M.ctc(th + e, th + e, th + 0.1 * rng.standard_normal(1000))
    assert not ok


# --- 4. with no faults, common random numbers give every method the same truth and readings -----------------------------

def _th_s():
    pc = json.load(open(P.CAL_FILE))["thresholds"]
    t = dict(tau_w={"15": 0.3, "30": 0.3}, tau_ctc={"15": 0.01, "30": 0.01})
    z = dict(k=None, k_zone={n: 1.0 for n, _, _ in M.ZONE_ARB}, **t)
    return {"legacy": dict(k=pc["k_arb"], static_A=pc["static_A"], **t), "desk-dark": dict(z), "desk-5klx": dict(z),
            "room-zone8": dict(z)}


@pytest.mark.parametrize("mode", ["legacy", "desk-dark"])
def test_crn_same_tof_stream_without_tof_faults(mode):
    """healthy and a sonar-only fault share the ToF truth and readings: every ToF-only method's per-trial rows are equal,
    and every method is scored against the same truth in the same loop."""
    from usecases import sonar_witness as SW
    th = _th_s()
    a = SW.run_condition(mode, "healthy", 3, 99999001, th, chunk=3)
    b = SW.run_condition(mode, "sonar_xtalk", 3, 99999001, th, chunk=3)
    for key in ("arbiter-3|image", "vote-3|image", "arbiter-3|cone15", "oracle-30|cone30"):
        if key.startswith("oracle"):
            continue                                            # the oracle uses the sonar reading
        assert a["rows"][key] == b["rows"][key]


def test_legacy_arbiter3_reproduces_premium_rows():
    """Study S legacy uses premium.py's cheap triple and draws: arbiter-3 equals the premium study's cheap-arbiter-raw per
    trial (first 50 trials of seed 20263501, noise_ind)."""
    from usecases import sonar_witness as SW
    res = SW.run_condition("legacy", "noise_ind", 50, 20263501, _th_s())
    prem = json.load(open(os.path.join(ROOT, "results", "premium_seed0_noise_ind.json")))["rows"]["cheap-arbiter-raw"]
    mine = res["rows"]["arbiter-3|image"]
    assert mine["sse"] == prem["sse"][:50] and mine["n_sil"] == prem["n_sil"][:50] and mine["n_use"] == prem["n_use"][:50]


@pytest.mark.parametrize("mode", ["legacy", "desk-dark"])
def test_four_tof_deterministic_and_shared_truth(mode):
    """Study F: the same seed gives identical rows (common random numbers per chunk), and every method is scored in the
    same loop against one truth: on the intersection of covered cells the oracle's RMSE is the lowest (both modes)."""
    from usecases import four_tof as FT
    zk = {n: 1.0 for n, _, _ in M.ZONE_ARB}
    lay = {"k3": 0.9, "k4": 0.9, "k4-all": 0.9, "k_zone_3": zk, "k_zone_4": zk, "k_zone_4-all": zk, "tau_qc": 0.5}
    th = {st: {l_: dict(lay) for l_ in FT.LAYOUTS} for st in FT.SETTINGS}
    a = FT.run_condition(mode, "box", "healthy", 2, 99999101, th, chunk=2)
    b = FT.run_condition(mode, "box", "healthy", 2, 99999101, th, chunk=2)
    assert a["rows"] == b["rows"]
    # RMSE on the intersection of the cells every method covers (coverage reported separately)
    rmse = {m_: np.sqrt(np.sum(r["sse_common"]) / np.sum(r["n_common"])) for m_, r in a["rows"].items()}
    assert len({np.sum(r["n_common"]) for r in a["rows"].values()}) == 1
    assert rmse["oracle"] <= min(rmse["arbiter-3"], rmse["arbiter-4"], rmse["vote-4"])


# --- Study E ---------------------------------------------------------------------------------------------------------------

def test_equal_count_ping_schedule():
    """S0 pings on every 15 Hz tick; SL and SR alternate (each at half rate); legacy ticks on even frames only."""
    from usecases import equal_count as E
    assert [E.pings("legacy", k) for k in range(5)] == [{"S0", "SL"}, set(), {"S0", "SR"}, set(), {"S0", "SL"}]
    z = [E.pings("zone8", k) for k in range(30)]
    assert all("S0" in p for p in z)
    assert sum("SL" in p for p in z) == 15 and sum("SR" in p for p in z) == 15
    assert all(("SL" in p) != ("SR" in p) for p in z)


def test_equal_count_tie_break():
    """Inside the cone, disagreeing cells take the ToF that agrees with the sonar; otherwise they keep the lean-safe
    min(A, B); cells outside the cone and agreeing cells are unchanged."""
    from usecases import equal_count as E
    A_ = np.full((3, 2, 2), 2.0); B_ = np.full((3, 2, 2), 3.0)
    dis = np.ones((3, 2, 2), bool); dis[:, 1, 1] = False
    val = np.minimum(A_, B_)
    Kj = np.array([[True, True], [False, True]])
    okA = np.array([False, True, False]); okB = np.array([True, False, False])
    out = E.tie_break(val, dis, Kj, A_, B_, okA, okB)
    assert out[0, 0, 0] == 3.0 and out[1, 0, 0] == 2.0 and out[2, 0, 0] == 2.0     # B, A, lean-safe
    assert (out[:, 1, 0] == 2.0).all() and (out[:, 1, 1] == 2.0).all()               # outside cone / agreeing


def _th_e():
    t = dict(k3=1.9, k4=1.8, tau_w0=0.1, tau_pair=0.1, tau_w={"SL": 0.1, "SR": 0.1}, tau_ctc={"SL": 0.01, "SR": 0.01},
             tau_ss=0.5)
    return {st: dict(t) for st in ("legacy", "desk-dark", "desk-5klx", "room-zone8")}


def test_equal_count_crn_and_4tof_equals_study_f():
    """Every design sees the same readings: 4tof's rows are identical with and without a sonar fault, and 4tof's
    arbiter-4 equals Study F's arbiter-4 (box, same seed: the same ToF draws) per trial."""
    from usecases import equal_count as E
    from usecases import four_tof as FT
    a = E.run_condition("legacy", "healthy", 3, 99999201, _th_e(), chunk=3)
    b = E.run_condition("legacy", "sonar_xtalk", 3, 99999201, _th_e(), chunk=3)
    assert a["rows"]["4tof|image"] == b["rows"]["4tof|image"]
    lay = {"k3": 1.9, "k4": 1.8, "k4-all": 1.8, "tau_qc": 0.5}
    f = FT.run_condition("legacy", "box", "healthy", 3, 99999201, {"legacy": {"box": lay}}, chunk=3)
    assert a["rows"]["4tof|image"]["sse"] == f["rows"]["arbiter-4"]["sse"]


# --- the desk scene and the arbiter-4 rules ---------------------------------------------------------------------------------

def test_desk_cylinder_and_table_ranges():
    """desk.cast: a level ray at the mug's height hits the mug's side at its centre distance minus the radius; the
    sensor's ray pitched 20 deg down hits the tabletop at H_SENS / sin(20 deg)."""
    from usecases import desk as DK
    v = dict(edge=0.8, box=(0.6, 0.5), mug=(0.4, 0.6), wall=1.3)      # mug at x 0.4; phase 0.6 from -0.3: y = 0.3
    room, boxes, cyl = DK.layout(v, 0.0)
    assert cyl[0][1] == pytest.approx(0.3)
    o = np.array([[0.0, 0.3, DK.TABLE_Z + 0.05]])
    t, c, a, ob = DK.cast(o, np.array([[1.0, 0.0, 0.0]]), room, boxes, cyl)
    assert t[0] == pytest.approx(0.4 - DK.MUG_R) and ob[0] == DK.MUG_ID and c[0] == pytest.approx(1.0)
    o2 = np.array([[0.0, -0.5, DK.TABLE_Z + DK.H_SENS]])
    d2 = np.array([[math.cos(math.radians(20)), 0.0, -math.sin(math.radians(20))]])
    t2, _, _, ob2 = DK.cast(o2, d2, room, boxes, cyl)
    assert t2[0] == pytest.approx(DK.H_SENS / math.sin(math.radians(20))) and ob2[0] == DK.TABLE_ID


def test_desk_truths_and_sonar():
    """The desk scene through multisensor: zone truth shapes; the 30 deg sonar's nearest surface with an empty table in
    front is the tabletop along the cone's lowest ray, H_SENS / sin(5 + 15 deg), at the start pose."""
    from usecases import desk as DK
    v = [dict(edge=0.8, box=(0.7, 0.9), mug=(0.7, 0.3), wall=1.4)]
    rv = np.zeros(2, int)
    tr = M.truths("zone8", 0.0, v, rv, {"A": M.OFF_TRIO["A"]}, M.NO_FAULT, static=True, scene="desk")
    assert tr["A"]["zdepth"].shape == (2, 8, 8) and tr["A"]["depth"].shape == (2, 64, 64)
    st = M.sonar_truth(0.0, v, rv, M.NO_FAULT, scene="desk")
    assert st[30]["near"][0] == pytest.approx(DK.H_SENS / math.sin(math.radians(20)), rel=1e-6)


def test_switch_rule_two_of_three():
    """Primary arbiter-4 rule: A worse than at least 2 of the 3 others (by k); the literal arm: than all 3. The
    calibration statistic is the matching order statistic of v_A / v_X."""
    v = {"A": np.array([10.0, 10.0, 10.0]), "B": np.array([1.0, 1.0, 20.0]), "C": np.array([1.0, 20.0, 20.0]),
         "D": np.array([1.0, 1.0, 1.0])}
    assert M.switch_rule(v, 2.0, list("ABCD"), 2).tolist() == [True, True, False]
    assert M.switch_rule(v, 2.0, list("ABCD")).tolist() == [True, False, False]
    assert M.ratio_stat(v, list("ABCD"), 2).tolist() == [10.0, 10.0, 0.5]
    assert M.ratio_stat(v, list("ABCD")).tolist() == pytest.approx([10.0, 0.5, 0.5])


def test_desk_raised_sonar_clears_the_table():
    """The primary desk sonar (2 cm above A, tilted 17 deg up from A's 5 deg-down axis): the 30 deg cone's lowest ray
    points 3 deg below horizontal and meets the tabletop 0.10 / tan(3 deg) = 1.91 m ahead, beyond the 1.5 m working
    range; the coaxial sensitivity geometry meets it at 0.08 / sin(20 deg) = 0.234 m. An untilted mask equals the
    coaxial one."""
    from usecases import desk as DK
    dz, pu = M.sonar_geom("desk-dark")
    assert (dz, pu) == (0.02, 17.0) and M.sonar_geom("desk-dark-lowsonar") == (0.0, 0.0)
    pos, yaw, pitch = DK.pose(0.0)
    dw = DK.world_dirs(yaw, pitch, np.einsum("ij,hwj->hwi", M._ry_up(pu), M.CONE_DIRS[30]))
    low = -math.degrees(math.asin(dw[..., 2].min()))
    assert low == pytest.approx(3.0, abs=1e-6)
    h = DK.H_SENS + dz
    assert h / math.tan(math.radians(low)) > 1.5
    room = np.array([[-2.0, -2.0, 0.0], [3.0, 2.0, 2.5]])
    table = [([-1.0, -1.0, DK.TABLE_Z - DK.TABLE_THK], [2.5, 1.0, DK.TABLE_Z], 0.5, DK.TABLE_ID)]
    o = pos + np.array([0.0, 0.0, dz])
    t, *_ = DK.cast(np.broadcast_to(o, dw.shape), dw, room, table, [])
    assert t.min() > 1.5
    assert np.array_equal(M.cone_mask_axis("zone8", 0.0, 30, 0.0), M.cone_mask("zone8", 30))


def test_witness3d_classification():
    """witness-3d: one zone8 sensor at 0.83 m, level, every zone at 1.0 m. Sonar reading 1.0 m on the optical axis:
    zones inside the 30 deg cone match; with the robot's top at 1.0 m some matched points lie at or below it
    (agreement, no flag); with the top at 0.5 m all lie above (overhang, no flag); a reading of 0.4 m matches nothing
    (flag)."""
    Tc = 2
    pose = (np.tile([0.0, 0.0, 0.83], (Tc, 1)), np.zeros(Tc), np.zeros(Tc))
    m_raw = {"A": np.full((Tc, 8, 8), 1.0)}
    ok = {"A": np.ones((Tc, 8, 8), bool)}
    offs = {"A": np.zeros(3)}
    ax = M.sonar_axis_camera(0.0, 0.0)
    s = np.full(Tc, 1.0)
    f, st, best = M.witness3d("zone8", m_raw, ok, offs, pose, s, 0.0, ax, 30, 0.05, 1.0)
    assert (st == 0).all() and not f.any() and np.allclose(best, 0.0)
    f, st, _ = M.witness3d("zone8", m_raw, ok, offs, pose, s, 0.0, ax, 30, 0.05, 0.5)
    assert (st == 1).all() and not f.any()
    f, st, _ = M.witness3d("zone8", m_raw, ok, offs, pose, np.full(Tc, 0.4), 0.0, ax, 30, 0.05, 1.0)
    assert (st == 2).all() and f.all()
    ok0 = {"A": np.zeros((Tc, 8, 8), bool)}                          # no valid zone: no point, flag
    f, st, best = M.witness3d("zone8", m_raw, ok0, offs, pose, s, 0.0, ax, 30, 0.05, 1.0)
    assert f.all() and np.isinf(best).all()


def test_desk_overhang_geometry():
    """The overhang monitor (lower edge 25 cm above the table, 0.65 m ahead): sensor A's top zone row sees it, and the
    raised sonar's 30 deg reading on an otherwise clear table is the monitor (about 0.65-0.70 m), not the table."""
    from usecases import desk as DK
    v = [dict(edge=0.8, box=(0.75, 0.9), mug=(0.75, 0.3), wall=1.5)]
    rv = np.zeros(1, int)
    tr = M.truths("zone8", 0.0, v, rv, {"A": M.OFF_TRIO["A"]}, M.fault_spec(scene="overhang"), static=True, scene="desk")
    assert (tr["A"]["obj"] == DK.MONITOR_ID).any()
    st = M.sonar_truth(0.0, v, rv, M.fault_spec(scene="overhang"), scene="desk", geom=M.sonar_geom("desk-dark"))
    assert 0.6 < st[30]["near"][0] < 0.75
    st0 = M.sonar_truth(0.0, v, rv, M.NO_FAULT, scene="desk", geom=M.sonar_geom("desk-dark"))
    assert st0[30]["near"][0] > st[30]["near"][0]
