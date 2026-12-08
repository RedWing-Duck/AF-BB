"""Study A2 unit tests, written before the implementation (agreed_scene/a2.py)."""

import math
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agreed_scene import a2 as A2  # noqa: E402
from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

NOMIS = {c: (0.0, 0.0) for c in GM.CAMS}


def sim(scene, rig, frames=1, noise=False, seed=1, rho=0.0):
    return SN.simulate(scene, rig, frames, rho=rho, n_max=2, noise=noise, rng=np.random.default_rng(seed))


# --- layouts -----------------------------------------------------------------------------------------------------------

def test_triangle_is_equilateral_with_A_at_apex():
    rg = A2.make_rig("triangle", 0.025, NOMIS)
    o = rg.off
    for a, b in (("A", "B"), ("A", "C"), ("B", "C")):
        assert np.linalg.norm(o[a] - o[b]) == pytest.approx(0.025, abs=1e-12)
    assert np.allclose(o["A"], 0.0)
    assert o["B"][2] < 0 and o["C"][2] < 0 and o["B"][1] > 0 > o["C"][1]    # B below-left, C below-right
    assert all(o[a][0] == 0 for a in GM.CAMS)                                   # all in one plane facing forward


def test_line_layout_equals_study_A_rig():
    rg = A2.make_rig("line", 0.025, NOMIS)
    ref = GM.Rig(0.025, NOMIS)
    assert all(np.array_equal(rg.off[c], ref.off[c]) for c in GM.CAMS)


# --- scenes ------------------------------------------------------------------------------------------------------------

def test_horizontal_axis_tilt_board_top_leans_away():
    sc = SC.angled_board_h(1.0)
    rows, truth = sim(sc, GM.Rig(0.025, NOMIS))
    d = truth["dist"]["A"][..., 0]                   # image grid: row 0 = top
    top, bottom = np.nanmean(d[1, 2:6]), np.nanmean(d[6, 2:6])
    assert top > bottom + 0.1
    assert np.nanstd(d[:, 3]) > np.nanstd(d[3, :])   # varies along columns (vertical), not along rows
    assert sc.name == "angledh_100"
    assert [s.name for s in A2.scenes()][-2:] == ["angledh_50", "angledh_100"] and len(A2.scenes()) == 17


# --- data-derived edge flag -------------------------------------------------------------------------------------------

def _flags(scene, frames=5, noise=False):
    rg = GM.Rig(0.025, NOMIS)
    rows, truth = sim(scene, rg, frames=frames, noise=noise)
    return A2.data_edge_flag(PL.parse(rows)), truth


def test_data_edge_flag_quiet_on_flat_and_45deg_boards():
    """A flat wall and a 45 deg board at 1 m (about 10 cm between neighbouring zones) are not edges."""
    for sc in (SC.board(1.0, "white"), SC.angled_board(1.0), SC.angled_board_h(1.0)):
        f, _ = _flags(sc)
        assert not f.any(), sc.name


def test_data_edge_flag_marks_the_step():
    f, truth = _flags(SC.step_target(0.5))
    assert f.any()
    cols = np.nonzero(f.any(0))[0]
    assert set(cols) <= {2, 3, 4, 5}                 # around the step at the centre columns


def test_data_edge_flag_two_targets_rule():
    f, truth = _flags(SC.edge_pattern(0.5, 1.3))    # the edge column reports two targets in every frame
    two = truth["n_distinct"]["A"] >= 2
    assert two.any() and f[two].all()


# --- slope normals and reprojection ------------------------------------------------------------------------------------

def test_normals_on_flat_wall_are_the_axis_and_on_angled_board_45deg():
    rg = GM.Rig(0.025, NOMIS)
    for sc, expect in ((SC.board(1.0, "white"), np.array([1.0, 0.0, 0.0])),
                       (SC.angled_board(1.0), np.array([math.cos(math.radians(45)), -math.sin(math.radians(45)), 0.0])),
                       (SC.angled_board_h(1.0), np.array([math.cos(math.radians(45)), 0.0, -math.sin(math.radians(45))]))):
        rows, truth = sim(sc, rg)
        fr = PL.parse(rows)
        n, used = A2.slope_normals(fr, "radial", A2.data_edge_flag(fr))
        inner = n[2:6, 2:6].reshape(-1, 3)
        assert used[2:6, 2:6].all()
        assert np.allclose(np.abs(inner @ expect), 1.0, atol=0.01), sc.name


def test_normals_fall_back_to_axis_with_fewer_than_4_usable_zones():
    fr_rows, _ = sim(SC.board(1.0, "white"), GM.Rig(0.025, NOMIS))
    fr = PL.parse(fr_rows)
    fr.dist[0, :, :, :, :] = np.nan
    fr.dist[0, :, 3, 3, 0] = 1.0                      # one valid zone only
    fr.dist[0, :, 3, 4, 0] = 1.0
    fr.dist[0, :, 4, 3, 0] = 1.0
    n, used = A2.slope_normals(fr, "radial", np.zeros((8, 8), bool))
    assert not used.any() and np.allclose(n, [1.0, 0.0, 0.0])


def test_slope_with_axis_normals_equals_study_A_reprojection_exactly():
    rg = GM.Rig(0.025, {"A": (0.3, -0.2), "B": (-0.5, 0.4), "C": (0.1, 0.6)})
    rows, _ = sim(SC.desk(), GM.Rig(0.025, rg.misalign, base=SC.desk().base), frames=3, noise=True)
    fr = PL.parse(rows)
    mis = rg.misalign
    perp = PL.Alignment("radial", mis, 0.025)
    slope = A2.SlopeAlignment("radial", mis, 0.025, "line", np.broadcast_to([1.0, 0.0, 0.0], (8, 8, 3)).copy())
    a, b = PL.pair_samples(fr, perp, "all"), PL.pair_samples(fr, slope, "all")
    assert all(np.array_equal(a[k], b[k]) for k in a)


def test_slope_reprojection_removes_the_angled_board_disagreement_noise_free():
    """Noise-free, aligned, boards at 1 m: B's and C's values reprojected with the slope agree with A's far better than
    with the perpendicular assumption (non-edge zones). The vertical-axis tilt with the line layout; the horizontal-axis
    tilt with the triangle (with the line layout B and C are displaced along the tilt axis, so the perpendicular
    reprojection has no geometric error there: checked too)."""
    for sc, layout in ((SC.angled_board(1.0), "line"), (SC.angled_board_h(1.0), "triangle")):
        rg = A2.make_rig(layout, 0.025, NOMIS)
        rows, truth = sim(sc, rg)
        fr = PL.parse(rows)
        flag = A2.data_edge_flag(fr)
        n, _ = A2.slope_normals(fr, "radial", flag)
        perp = A2.LayoutAlignment("radial", NOMIS, 0.025, layout)
        slope = A2.SlopeAlignment("radial", NOMIS, 0.025, layout, n)
        err = {}
        for nm, al in (("perp", perp), ("slope", slope)):
            s = PL.pair_samples(fr, al, "first")
            keep = ~flag[s["zone_row"], s["zone_col"]] & (s["pair"] < 2)       # A-B and A-C
            err[nm] = np.sqrt(np.mean(s["diff"][keep] ** 2))
        assert err["slope"] < 0.5 * err["perp"], (sc.name, layout, err)
    rows, _ = sim(SC.angled_board_h(1.0), A2.make_rig("line", 0.025, NOMIS))
    s = PL.pair_samples(PL.parse(rows), A2.LayoutAlignment("radial", NOMIS, 0.025, "line"), "first")
    assert np.abs(s["diff"]).max() < 1e-6


# --- measures ----------------------------------------------------------------------------------------------------------

def test_msd_sums_and_difference_form():
    x = np.array([1.0, 2.0, 3.0]); y = x + 0.1; z = x - 0.2
    n, dab, dac, dbc = A2.msd_sums(x, y, z)
    assert n == 3 and dab == pytest.approx(3 * 0.01) and dac == pytest.approx(3 * 0.04) and dbc == pytest.approx(3 * 0.09)
