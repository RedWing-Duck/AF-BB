"""AF-BB desk-scale scene for the zone8 (VL53L5CX-like) mode of Studies S, F and E (the user's option (c)).

The sensor head sits 8 cm above a tabletop (table surface at 0.75 m), pitched 5 deg down, on a small platform that moves
forward at 1 cm/s (6 cm per 6 s episode) while turning +-8 deg (period 6 s). Per scene variant: the table edge 0.3-0.8 m ahead of the start
(beyond it the floor, 0.75 m lower), a box (10 x 10 x 12 cm) and a mug-sized cylinder (radius 4 cm, height 10 cm) on the
table (placed so that their near surfaces stay at least 10 cm from the sensor during the episode), the mug sliding
sideways at 5 cm/s (the moving obstacle; its label is retroreflective: the scattered-light
fault's bright object), and a wall 1.0-1.5 m ahead. Robot-relative optical faults at desk scale: a glass pane 0.45 m
ahead, a black absorber panel 0.35 m ahead, a wet (glossy) spill on the table 0.12-0.5 m ahead; the world-fixed glossy
patch for specular_ind on the table. Ambient light: dark or 5 klx (the datasheet's two tables; the lighting is a
condition-level setting). Every number here is an assumption stated in the criteria files.
"""

import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402

TABLE_Z, TABLE_THK = 0.75, 0.03
H_SENS = 0.08
PITCH = math.radians(5.0)                           # down (tof.rot: positive pitch looks down, as tof_followup.path_pose)
SPEED = 0.01                                        # m/s forward (6 cm per episode; obstacles stay >= 10 cm away)
YAW_AMP, YAW_PERIOD = math.radians(8.0), 6.0
ALB = dict(table=0.5, box=0.6, mug=0.8, wall=0.6, floor=0.35, ceiling=0.8)
BOX_SIZE = (0.10, 0.10, 0.12)
MUG_R, MUG_H, MUG_V, MUG_Y = 0.04, 0.10, 0.05, 0.3
TABLE_ID, BOX_ID, MUG_ID = 0, 1, P.CHAIR           # the mug carries the moving chair's id (scattered light)
GLASS = dict(dist=0.45, half_w=0.4, z=(TABLE_Z, TABLE_Z + 0.35))
ABSORBER = dict(dist=0.35, half_w=0.075, z=(TABLE_Z, TABLE_Z + 0.13))
WET = dict(fwd=(0.12, 0.5), half_w=0.2)
SPEC_PATCH = ((0.2, 0.45), (-0.2, 0.2))             # world-fixed glossy patch on the table (x, y)
ROOM_ALB = {"floor": ALB["floor"], "ceiling": ALB["ceiling"], "wall": ALB["wall"]}
# Sonar mount in the desk scene. Primary ('raised'): 2 cm above sensor A (10 cm above the tabletop), axis tilted 12 deg
# up from horizontal (17 deg above A's axis, which points 5 deg down): the 30 deg cone's lower edge points 3 deg below
# horizontal and first meets the tabletop 0.10 / tan(3 deg) = 1.91 m ahead, beyond the 1.5 m working range (the lower
# edge is 7.4 cm above the table at 0.5 m, 2.1 cm at 1.5 m). Sensitivity ('coaxial'): coaxial with A (8 cm, 5 deg down;
# the 30 deg cone's lower edge meets the table 0.234 m ahead).
SONAR_RAISED = dict(dz=0.02, pitch_up_rel_deg=17.0)
# Overhang (witness-3d study): a monitor panel 0.6 m wide, its lower edge 25 cm above the table, 0.65 m ahead
# (robot-relative; present for the whole episode in the overhang conditions). Opaque to ToF and sonar. At 0.65 m sensor
# A's top zone row (22.5 deg half field, 5 deg down) reaches 0.83 + 0.65 tan(17.5 deg) = 1.03 m, so A's top zones see
# the panel's lower 3 cm; the raised sonar's cone (upper edge 27 deg up from 0.85 m) covers it. In overhang_glass a
# glass pane stands behind it, 0.9 m ahead (from the floor to 0.35 m above the table, 1.0 m wide): the sonar's first
# echo is the monitor, the pane behind it the object the sonar cannot report (first-echo blind spot).
MONITOR = dict(dist=0.65, half_w=0.3, z=(TABLE_Z + 0.25, TABLE_Z + 0.55))
GLASS_BEHIND = dict(dist=0.9, half_w=0.5, z=(0.0, TABLE_Z + 0.35))
ROBOT_TOP = TABLE_Z + 0.15                          # the robot's height: 15 cm above the tabletop (world z)
MONITOR_ID = 92


def pose(s):
    """Sensor A's true pose at time s (seconds from the episode start)."""
    return np.array([SPEED * s, 0.0, TABLE_Z + H_SENS]), YAW_AMP * math.sin(2 * math.pi * s / YAW_PERIOD), PITCH


def variants(rng, n=10):
    out = []
    for _ in range(n):
        E = rng.uniform(0.3, 0.8)
        out.append(dict(edge=E, box=(rng.uniform(0.21, E - 0.06), rng.uniform(-0.25, 0.25)),
                        mug=(rng.uniform(0.20, E - 0.04), rng.uniform(0.0, 4 * MUG_Y)),
                        wall=rng.uniform(max(1.0, E + 0.2), 1.5)))
    return out


def _tri(u, lo, hi):
    L = hi - lo
    u = np.mod(u, 2 * L)
    return lo + (u if u < L else 2 * L - u)


def layout(v, s, static=False):
    """-> room box, room albedo, boxes [(min, max, albedo, id)], cylinders [(cx, cy, r, z0, z1, albedo, id)]."""
    room = np.array([[-2.0, -2.0, 0.0], [v["wall"], 2.0, 2.5]])
    boxes = [([-1.0, -1.0, TABLE_Z - TABLE_THK], [v["edge"], 1.0, TABLE_Z], ALB["table"], TABLE_ID)]
    d, lat = v["box"]
    boxes.append(([d - BOX_SIZE[0] / 2, lat - BOX_SIZE[1] / 2, TABLE_Z], [d + BOX_SIZE[0] / 2, lat + BOX_SIZE[1] / 2,
                                                                          TABLE_Z + BOX_SIZE[2]], ALB["box"], BOX_ID))
    cyl = []
    if not static:
        dm, ph = v["mug"]
        cyl.append((dm, _tri(ph + MUG_V * s, -MUG_Y, MUG_Y), MUG_R, TABLE_Z, TABLE_Z + MUG_H, ALB["mug"], MUG_ID))
    return room, boxes, cyl


def cast(o, d, room, boxes, cyls):
    """Rays o + t d (o, d: (..., 3), d unit) inside the room box -> range, cos of incidence, albedo, object id (-1 room)."""
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1, t2 = (room[0] - o) * inv, (room[1] - o) * inv
    tfar = np.maximum(t1, t2)
    axis = np.argmin(tfar, -1)
    t = np.min(tfar, -1)
    hit_max = np.take_along_axis(t2 >= t1, axis[..., None], -1)[..., 0]
    alb = np.where(axis == 2, np.where(hit_max, ROOM_ALB["ceiling"], ROOM_ALB["floor"]), ROOM_ALB["wall"])
    cs = np.abs(np.take_along_axis(d, axis[..., None], -1)[..., 0])
    obj = np.full(t.shape, -1)
    for bmin, bmax, a, i in boxes:
        b1, b2 = (np.array(bmin) - o) * inv, (np.array(bmax) - o) * inv
        tn, tf = np.minimum(b1, b2), np.maximum(b1, b2)
        tnear = tn.max(-1)
        hit = (tnear <= tf.min(-1)) & (tnear > 1e-6) & (tnear < t)
        ax = np.argmax(tn, -1)
        t = np.where(hit, tnear, t); alb = np.where(hit, a, alb); obj = np.where(hit, i, obj)
        cs = np.where(hit, np.abs(np.take_along_axis(d, ax[..., None], -1)[..., 0]), cs)
    for cx, cy, r, z0, z1, a, i in cyls:
        ox, oy = o[..., 0] - cx, o[..., 1] - cy
        A_ = d[..., 0] ** 2 + d[..., 1] ** 2
        B_ = 2 * (d[..., 0] * ox + d[..., 1] * oy)
        C_ = ox ** 2 + oy ** 2 - r * r
        disc = B_ * B_ - 4 * A_ * C_
        ts = np.where((disc >= 0) & (A_ > 1e-12), (-B_ - np.sqrt(np.maximum(disc, 0))) / (2 * np.maximum(A_, 1e-12)), np.inf)
        ts0 = np.where(np.isfinite(ts), ts, 0.0)
        zs = o[..., 2] + ts0 * d[..., 2]
        side = np.isfinite(ts) & (ts > 1e-6) & (zs >= z0) & (zs <= z1)
        ts = np.where(side, ts, np.inf)
        ts0 = np.where(side, ts, 0.0)
        nx, ny = (ox + ts0 * d[..., 0]) / r, (oy + ts0 * d[..., 1]) / r
        c_side = np.abs(np.where(side, d[..., 0] * nx + d[..., 1] * ny, 1.0))
        tc = np.where(d[..., 2] < -1e-9, (z1 - o[..., 2]) / np.where(d[..., 2] < -1e-9, d[..., 2], -1.0), np.inf)
        tc0 = np.where(np.isfinite(tc), tc, 0.0)
        px, py = ox + tc0 * d[..., 0], oy + tc0 * d[..., 1]
        cap = np.isfinite(tc) & (tc > 1e-6) & (px ** 2 + py ** 2 <= r * r)
        tc = np.where(cap, tc, np.inf)
        tt = np.minimum(ts, tc)
        hit = tt < t
        cc = np.where(ts <= tc, c_side, np.abs(d[..., 2]))
        t = np.where(hit, tt, t); alb = np.where(hit, a, alb); obj = np.where(hit, i, obj)
        cs = np.where(hit, cc, cs)
    return t, np.clip(cs, 0.05, 1.0), alb, obj


def world_dirs(yaw, pitch, dirs):
    return np.einsum("ij,hwj->hwi", T.rot(np.array([yaw]), np.array([pitch]))[0], dirs)


def glossy(o, dw, rng_, obj, anchor, yaw, patch_kind):
    """Table points of these rays inside the glossy patch: 'world' (SPEC_PATCH) or 'wet' (robot-relative WET)."""
    p = o[None, None, :] + rng_[..., None] * dw
    on_table = (obj == TABLE_ID) & (np.abs(p[..., 2] - TABLE_Z) < 1e-6)
    if patch_kind == "world":
        (x0, x1), (y0, y1) = SPEC_PATCH
        return on_table & (p[..., 0] >= x0) & (p[..., 0] <= x1) & (p[..., 1] >= y0) & (p[..., 1] <= y1)
    fwd = np.array([math.cos(yaw), math.sin(yaw), 0.0]); lat = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    rel = p - anchor
    f, l_ = rel @ fwd, rel @ lat
    return on_table & (f >= WET["fwd"][0]) & (f <= WET["fwd"][1]) & (np.abs(l_) <= WET["half_w"])


def specular_on(o, dw, rng_, patch, scene):
    """Specular return where patch: range = sensor -> table -> reflected surface (premium.specular's model)."""
    r2 = np.zeros(rng_.shape); c2 = np.ones(rng_.shape); a2 = np.zeros(rng_.shape)
    if patch.any():
        p = o[None, None, :] + rng_[..., None] * dw
        d2 = dw[patch] * np.array([1.0, 1.0, -1.0])
        o2 = p[patch] + 1e-4 * d2
        t, c, a, _ = cast(o2, d2, *scene)
        r2[patch], c2[patch], a2[patch] = rng_[patch] + t, c, a
    return r2, c2, a2
