"""Study A (agreed scene) unit tests, written before the implementation (the user's list, section 5)."""

import math
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import params as PR  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import schema as SH  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402


def rig(spacing=0.025, misalign=None):
    """Three parallel sensors; misalign: {cam: (yaw_deg, pitch_deg)} (default none)."""
    return GM.Rig(spacing, misalign or {c: (0.0, 0.0) for c in GM.CAMS})


def sim(scene, rg, frames=20, rho=0.0, light="dark", n_max=2, kind="radial", noise=True, seed=1):
    return SN.simulate(scene, rg, frames, rho=rho, light=light, n_max=n_max, dist_kind=kind, noise=noise,
                       rng=np.random.default_rng(seed))


# --- schema ------------------------------------------------------------------------------------------------------------

def test_schema_round_trip(tmp_path):
    """Simulated data in the input schema survive a CSV round trip unchanged; invalid targets are empty fields."""
    rows, truth = sim(SC.board(2.0, "gray"), rig(), frames=3, light="5klx")    # beyond range: mostly invalid
    rows2, _ = sim(SC.board(1.0, "white"), rig(), frames=3)
    allrows = np.concatenate([rows, rows2])
    p = tmp_path / "rec.csv"
    SH.write_csv(allrows, p)
    back = SH.read_csv(p)
    assert back.dtype == allrows.dtype and len(back) == len(allrows)
    for name in allrows.dtype.names:
        a, b = allrows[name], back[name]
        if a.dtype.kind == "f":
            assert np.array_equal(np.isnan(a), np.isnan(b)) and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)])
        else:
            assert np.array_equal(a, b)
    txt = p.read_text().splitlines()
    assert txt[0].split(",") == list(SH.COLUMNS)


def test_invalid_zones_excluded_and_counted_never_zero():
    """A gray board at 2 m in 5 klx light is beyond the datasheet range: its zones report no target (status 'no
    target', empty distance), never a distance of zero; the parser excludes and counts them."""
    rows, _ = sim(SC.board(2.0, "gray"), rig(), frames=5, light="5klx")
    assert (rows["n_targets"] == 0).mean() > 0.9
    d = rows["distance_mm_0"]
    assert not (d == 0).any() and np.isnan(d[rows["n_targets"] == 0]).all()
    assert (rows["status_0"][rows["n_targets"] == 0] == SH.STATUS_NONE).all()
    fr = PL.parse(rows)
    assert fr.n_invalid == int((rows["n_targets"] == 0).sum())
    assert np.isnan(fr.dist[..., 0]).sum() >= fr.n_invalid


# --- lens flip and zone order --------------------------------------------------------------------------------------------

def test_lens_flip_and_zone_order():
    """Datasheet 7.1.2 / 7.1.3 (params geometry.zone_order, image_flipped): zone IDs are row-major on the SPAD array and
    zone 0 (bottom-left of the array) sees the top-right of the scene. A near board covering only the top-right quarter
    of the view (as seen from the sensor) is seen by device zone 0, not by zone 63."""
    assert GM.device_to_image(0) == (0, 7)            # image row 0 = top, col 7 = right (as the sensor looks)
    assert GM.device_to_image(63) == (7, 0)
    assert GM.device_to_image(1) == (0, 6)            # row-major: zone 1 is next along the array row
    assert GM.device_to_image(8) == (1, 7)
    assert all(GM.image_to_device(*GM.device_to_image(z)) == z for z in range(64))
    rows, _ = sim(SC.quadrant_pattern(), rig(), frames=2, noise=False)
    a = rows[(rows["sensor"] == 0) & (rows["frame_counter"] == 0)]
    d = dict(zip(a["zone"], a["distance_mm_0"]))
    assert d[0] < 700 and d[63] > 1200


# --- reprojection ------------------------------------------------------------------------------------------------------------

def test_reprojection_flat_wall_and_parallax():
    """Noise-free, aligned rig: after reprojection into A's frame, B and C agree with A on a flat wall at 1 m to within a
    few mm in every compared zone; the largest differences at close range (0.3 m) exceed those at 1 m; on the step
    target, differences above 20 mm fall only in zones where A's, B's or C's footprint straddles the depth edge
    (pipeline.edge_mask; the step's edge lies on a zone boundary of A, so A's own flags are empty there)."""
    rg = rig()
    out = {}
    for d in (1.0, 0.3):
        rows, truth = sim(SC.board(d, "white"), rg, frames=1, noise=False)
        fr = PL.parse(rows)
        pr = PL.pair_samples(fr, PL.Alignment.nominal(rg, "radial"), mode="first")
        out[d] = np.abs(pr["diff"])
    assert np.nanmax(out[1.0]) < 0.005
    assert np.nanmax(out[0.3]) > np.nanmax(out[1.0])
    rows, truth = sim(SC.step_target(0.5), rg, frames=1, noise=False)
    fr = PL.parse(rows)
    al = PL.Alignment.nominal(rg, "radial")
    pr = PL.pair_samples(fr, al, mode="first")
    edge = PL.edge_mask(al, truth)[pr["zone_row"], pr["zone_col"]]
    big = np.abs(pr["diff"]) > 0.02
    assert big.any() and edge[big].all()


# --- misalignment and distance kind ----------------------------------------------------------------------------------

def test_misalignment_estimation_recovers_yaw_pitch():
    """Known per-sensor misalignment (deg), flat white wall at 1 m: noise-free, the estimates recover each sensor's yaw
    and pitch within 0.01 deg; with datasheet noise and 60 frames, within 0.35 deg (about 4 standard deviations: the
    estimate's spread over seeds is 0.06-0.09 deg at 60 frames; 0.35 deg moves a reprojected point at the view's edge
    by under 3 mm at 1 m)."""
    mis = {"A": (0.3, -0.5), "B": (-0.8, 0.2), "C": (0.6, 0.9)}
    for noise, tol in ((False, 0.01), (True, 0.35)):
        rows, _ = sim(SC.board(1.0, "white"), rig(misalign=mis), frames=60, seed=4, noise=noise)
        est = PL.estimate_misalignment(PL.parse(rows), "radial")
        for c, (y, p) in mis.items():
            assert est[c][0] == pytest.approx(y, abs=tol) and est[c][1] == pytest.approx(p, abs=tol)


@pytest.mark.parametrize("kind", ["radial", "plane"])
def test_radial_vs_plane_detection(kind):
    rows, _ = sim(SC.board(1.0, "white"), rig(misalign={"A": (0.4, -0.3), "B": (0, 0), "C": (0, 0)}), frames=30,
                  kind=kind, seed=5)
    assert PL.detect_distance_kind(PL.parse(rows)) == kind


# --- multitarget zone model -------------------------------------------------------------------------------------------

def test_multitarget_edge_zone_two_targets_not_blended():
    """A board at 0.5 m covering the left half of the view in front of a wall at 1.3 m: a zone straddling the edge
    returns two targets near 0.5 m and 1.3 m (radial: divided by the zone ray's forward component; nearest first),
    not a blended middle distance; with N = 1 only the nearest."""
    sc = SC.edge_pattern(0.5, 1.3)
    for n_max, expect in ((2, 2), (1, 1)):
        rows, truth = sim(sc, rig(), frames=1, n_max=n_max, noise=False)
        a = rows[rows["sensor"] == 0]
        edge_zones = [z for z in range(64) if truth["edge_img"][GM.device_to_image(z)]]
        assert edge_zones
        r = a[np.isin(a["zone"], edge_zones)]
        fwd = np.array([GM.DIRS_ZONE[GM.device_to_image(z)][0] for z in r["zone"]])
        assert (r["n_targets"] == expect).all()
        assert np.all(np.abs(r["distance_mm_0"] - 500 / fwd) < 40)
        if expect == 2:
            assert np.all(np.abs(r["distance_mm_1"] - 1300 / fwd) < 60)
        blend = (r["distance_mm_0"] > 600 / fwd) & (r["distance_mm_0"] < 1200 / fwd)
        assert not blend.any()


# --- triple collocation ------------------------------------------------------------------------------------------------

def _triples(n, sig, rho, theta):
    rng = np.random.default_rng(9)
    zs = rng.standard_normal(n)
    return [theta + s * (math.sqrt(1 - rho) * rng.standard_normal(n) + math.sqrt(rho) * zs) for s in sig]


def test_tc_difference_form_recovers_known_variances_rho0():
    sig = (0.01, 0.02, 0.015)
    x, y, z = _triples(200_000, sig, 0.0, 1.0)
    v = PL.tc_difference(x, y, z)
    for vi, s in zip(v, sig):
        assert vi == pytest.approx(s * s, rel=0.03)


def test_tc_covariance_form_fails_on_flat_target_at_one_distance():
    """Covariance-form TC on a flat target at one distance (constant truth) is unstable with heavy tails at small
    samples and converges at large samples: its correction term C_XY C_XZ / C_YZ is a ratio of pure sampling noise, so
    in 3000 units of 30 samples the 99th percentile of |v / v_true - 1| is several times that with a varied truth and
    the worst unit is off by more than 50x; at rho = 0 the term vanishes as samples grow and the estimate tends to C_XX,
    the true variance. With a varied truth and large samples it recovers the variances."""
    sig = np.array((0.01, 0.02, 0.015))
    rng = np.random.default_rng(11)
    p99, worst = {}, {}
    for varied in (False, True):
        th = 1.0 + (0.3 * rng.standard_normal((3000, 30)) if varied else 0.0)
        x, y, z = (th + s * rng.standard_normal((3000, 30)) for s in sig)
        rel = np.abs(np.array(PL.tc_covariance(x, y, z)) / sig[:, None] ** 2 - 1)
        p99[varied], worst[varied] = np.nanpercentile(rel, 99), np.nanmax(rel)
    assert p99[False] > 3 * p99[True] and worst[False] > 50
    theta = 1.0 + 0.3 * np.random.default_rng(3).standard_normal(20_000)
    xv, yv, zv = _triples(20_000, sig, 0.0, theta)
    v_var = PL.tc_covariance(xv, yv, zv)
    for vi, s in zip(v_var, sig):
        assert vi == pytest.approx(s * s, rel=0.1)


def test_tc_bias_at_high_correlation_is_documented():
    """rho = 0.9: difference-form TC sees only the independent part of each error, sigma^2 (1 - rho): the estimates are
    about 10% of the true variances (they look better than they are). A documented limitation, recorded here."""
    sig = (0.01, 0.01, 0.01)
    x, y, z = _triples(200_000, sig, 0.9, 1.0)
    v = PL.tc_difference(x, y, z)
    ratio = [vi / (s * s) for vi, s in zip(v, sig)]
    assert all(r == pytest.approx(0.1, abs=0.01) for r in ratio)


# --- parameters -------------------------------------------------------------------------------------------------------------

def test_parameters_cite_the_datasheet_file():
    """Every sensor parameter is read from sensors/vl53l5cx_params.yaml and cites its field."""
    assert PR.FOV_DEG == 45 and PR.ZONES == (8, 8) and PR.FPS == 15
    for name in ("FOV_DEG", "ZONES", "FPS", "R_MIN_M", "R_MAX_M", "SIGMA_SHORT_M"):
        assert name in PR.CITED and PR.CITED[name].count(".") >= 1
    assert PR.sigma(np.array(2.0), np.array(0.88), "dark") == pytest.approx(0.05 * 2 / 2.7)
    assert PR.max_range(np.array(0.13), "dark", False) == pytest.approx(1.3)
