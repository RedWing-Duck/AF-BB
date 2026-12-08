"""Study A static scenes (mirroring the planned real desk test). Every scene: a ray caster cast(o, d) -> range, cos of
incidence, albedo, object id (range inf where a ray hits nothing), and the rig's world pose (base).

  board(d, color)        flat matte board, perpendicular to the rig's axis at d (m), 2 x 2 m (fills the 45 deg view at
                         every tested distance up to 2 m: half width needed 2 tan 22.5 = 0.83 m)
  angled_board(d)        a white board turned 45 deg about the vertical axis, centred on the axis at d
  step_target(d)         two white half-boards: left half at d, right half 0.30 m farther
  desk()                 a static desk scene (usecases/desk.py geometry: tabletop, table edge, box, mug, wall within
                         1.5 m), the sensors 8 cm above the table, pitched 5 deg down
  quadrant_pattern(), edge_pattern(near, far)   test patterns
"""

import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import params as PR  # noqa: E402

ALBEDO = {"white": PR.RHO_WHITE, "gray": PR.RHO_GRAY}
STEP_DEPTH = 0.30                       # m (below the 0.6 m merge distance: a step zone reports one blended target)
BOARD_HALF = 1.0


class Rect:
    """A planar rectangle: centre c, unit normal n, in-plane unit axes u, v, half sizes hu, hv."""

    def __init__(self, c, n, u, hu, hv, albedo, oid):
        self.c, self.n, self.u = np.asarray(c, float), np.asarray(n, float), np.asarray(u, float)
        self.v = np.cross(self.n, self.u)
        self.hu, self.hv, self.albedo, self.oid = hu, hv, albedo, oid

    def hit(self, o, d):
        den = d @ self.n
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((self.c - o) @ self.n) / den
        p = o + np.where(np.isfinite(t), t, 0.0)[..., None] * d
        rel = p - self.c
        ok = np.isfinite(t) & (t > 1e-6) & (np.abs(rel @ self.u) <= self.hu) & (np.abs(rel @ self.v) <= self.hv)
        return np.where(ok, t, np.inf), np.clip(np.abs(den), 0.05, 1.0)


class Scene:
    def __init__(self, name, rects=(), desk_layout=None, base=(np.zeros(3), np.eye(3))):
        self.name, self.rects, self.desk_layout, self.base = name, list(rects), desk_layout, base

    def cast(self, o, d):
        shape = d.shape[:-1]
        o = np.broadcast_to(o, d.shape)
        t = np.full(shape, np.inf); cs = np.ones(shape); alb = np.zeros(shape); obj = np.full(shape, -2)
        if self.desk_layout is not None:
            from usecases import desk as DK
            t, cs, alb, obj = DK.cast(o, d, *self.desk_layout)
        for r in self.rects:
            th, ch = r.hit(o, d)
            m = th < t
            t, cs, alb, obj = np.where(m, th, t), np.where(m, ch, cs), np.where(m, r.albedo, alb), np.where(m, r.oid, obj)
        return t, cs, alb, obj


def _perp(d, albedo, oid, y0=0.0, hu=BOARD_HALF, hv=BOARD_HALF):
    return Rect([d, y0, 0.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], hu, hv, albedo, oid)


def board(d, color):
    return Scene(f"board_{color}_{int(round(d * 100))}", [_perp(d, ALBEDO[color], 1)])


def angled_board(d):
    a = math.radians(45.0)
    return Scene(f"angled_{int(round(d * 100))}", [Rect([d, 0.0, 0.0], [-math.cos(a), math.sin(a), 0.0],
                                                        [math.sin(a), math.cos(a), 0.0], BOARD_HALF, BOARD_HALF,
                                                        ALBEDO["white"], 1)])


def angled_board_h(d):
    """Study A2: a white board tilted 45 deg about the horizontal axis, top leaning away, centred on the axis at d."""
    a = math.radians(45.0)
    return Scene(f"angledh_{int(round(d * 100))}", [Rect([d, 0.0, 0.0], [-math.cos(a), 0.0, math.sin(a)],
                                                         [0.0, 1.0, 0.0], BOARD_HALF, BOARD_HALF, ALBEDO["white"], 1)])


def step_target(d):
    return Scene(f"step_{int(round(d * 100))}", [_perp(d, ALBEDO["white"], 1, y0=BOARD_HALF / 2, hu=BOARD_HALF / 2),
                                                 _perp(d + STEP_DEPTH, ALBEDO["white"], 2, y0=-BOARD_HALF / 2,
                                                       hu=BOARD_HALF / 2)])


def quadrant_pattern(near=0.5, far=1.5):
    """A near board covering only the top-right quarter of the view (y < 0 is right, z > 0 up) before a wall."""
    return Scene("quadrant", [Rect([near, -0.5, 0.5], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], 0.5, 0.5, ALBEDO["white"], 1),
                              _perp(far, ALBEDO["white"], 2, hu=2.0, hv=2.0)])


def edge_pattern(near, far):
    """A near board covering the left half of the view before a wall, its edge in the middle of A's zone column 4
    (y = -near tan(half a zone)), so that column's zones straddle the edge."""
    y0 = -near * 0.5 / GM.F_ZONE
    return Scene("edge", [Rect([near, y0 + 0.5, 0.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], 0.5, 1.0, ALBEDO["white"], 1),
                          _perp(far, ALBEDO["white"], 2, hu=2.0, hv=2.0)])


DESK_LAYOUT = dict(edge=0.6, box=(0.45, -0.10), mug=(0.30, 0.45), wall=1.3)  # box 0.45 m ahead, 10 cm right; mug 0.30 m ahead, 15 cm left


def desk():
    """Static desk: usecases/desk.py's geometry with one fixed layout (the mug at rest: lateral phase 0.45 m on its
    -0.3..0.3 track, i.e. y = 0.15 m), sensors 8 cm above the table, pitched 5 deg down."""
    from usecases import desk as DK
    layout = DK.layout(DESK_LAYOUT, 0.0)
    pos = np.array([0.0, 0.0, DK.TABLE_Z + DK.H_SENS])
    return Scene("desk", desk_layout=layout, base=(pos, GM.ry_up(-math.degrees(DK.PITCH))))


def study_scenes():
    """The pre-registered scene list (drafts/agreed_scene.yaml): boards (white, gray) at 30, 50, 100, 150, 200 cm; the
    angled board and the step target at 50 and 100 cm; the desk."""
    out = [board(d, c) for c in ("white", "gray") for d in (0.3, 0.5, 1.0, 1.5, 2.0)]
    out += [angled_board(d) for d in (0.5, 1.0)] + [step_target(d) for d in (0.5, 1.0)] + [desk()]
    return out


CALIBRATION_SCENE = "board_white_100"    # flat-wall data for the misalignment and radial / plane estimates
FLAT = [f"board_{c}_{d}" for c in ("white", "gray") for d in (30, 50, 100, 150, 200)]
DEPTH_VARIED = ["angled_50", "angled_100", "step_50", "step_100"]
