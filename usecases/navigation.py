"""AF-BB navigation study (criteria/navigation.yaml): does keeping the whole picture help a robot navigate?

A robot carrying the cheap ToF triple (REPORT_MIXED.md's S1: A reference, B 5 cm left 2x, C 5 cm right 1.5x; the same
sensor and fault models, usecases/premium.py) builds a 2D occupancy grid from its fused depth and plans to a goal through
a doorway and a narrow corridor, with a moving chair and a slow person-sized obstacle.
Fusion methods: vote-100, vote-200 (2-of-3 median, validity.vote), arbiter (gate.arbiter, the frozen k), vta
(vote-then-arbiter, mixed.vta), A (camera A alone), oracle (true depth in A's view).
Stage 1 (open loop): a fixed straight route at 0.5 m/s; maps compared cell for cell.
Stage 2 (closed loop): each method drives its own robot from start to goal.
Every parameter: criteria/navigation.yaml.

Run:  python3 -m usecases.navigation --run --stage 1|2|reg --jobs i:cond[:policy],...
      python3 -m usecases.navigation --combine
      --dry (with --trials): smoke test; prints timing (and the regression check) only.
"""

import json
import math
import os
import sys
import time
import warnings

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import hybrid as HY  # noqa: E402
from usecases import mixed as MX  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402
from usecases import validity as V  # noqa: E402

H, W = P.H, P.W
DT = 1.0 / P.FPS
CAMS = ("A", "B", "C")

# --- scene ---------------------------------------------------------------------------------------------------------
NAV_BOXES = [  # (min, max, albedo): a partition with a doorway (0.9 m) and a narrow corridor (0.8 m wide, 1.0 m long)
    ([2.0, 0.0, 0.0], [2.1, 2.05, 2.0], 0.6),
    ([2.0, 2.95, 0.0], [2.1, 5.0, 2.0], 0.6),
    ([3.3, 0.0, 0.0], [4.3, 2.1, 1.2], 0.5),
    ([3.3, 2.9, 0.0], [4.3, 5.0, 1.2], 0.5),
]
STATIC = T.BOXES + NAV_BOXES                         # object ids: T.BOXES 0-4, NAV 6-9 (chair 5, person 10)
STATIC_IDS = list(range(len(T.BOXES))) + [6 + i for i in range(len(NAV_BOXES))]
CHAIR_ID, PERSON_ID = P.CHAIR, 10
CHAIR_SIZE, CHAIR_ALB = (0.4, 0.4, 1.0), 0.5          # the earlier studies' moving obstacle
PERSON_SIZE, PERSON_ALB = (0.3, 0.5, 1.7), 0.4
CHAIR_X, CHAIR_Y, CHAIR_V = 2.75, (0.6, 3.3), 0.3    # moves along y at x = 2.75 (between doorway and corridor)
PERSON_X, PERSON_Y, PERSON_V = 4.9, (1.7, 3.1), 0.3  # moves along y at x = 4.9 (between corridor and goal)
START, GOAL, START_YAW = np.array([0.7, 2.5]), np.array([5.4, 2.5]), 0.0
CAM_H = 1.2
PITCH = F.path_pose(0)[2]                            # 22 deg down (the follow-up geometry)

# --- robot, map, planner -------------------------------------------------------------------------------------------
ROBOT_R, V_MAX, TURN_MAX = 0.25, 0.5, math.pi / 2    # m, m/s, rad/s
SAFETY_AHEAD = 0.3
GOAL_TOL = 0.2
CELL, GX, GY = 0.05, 120, 100                        # map: 5 cm cells over the 6 x 5 m room
PCELL, PX, PY = 0.10, 60, 50                         # planning grid: 10 cm cells (2 x 2 map cells)
L_OCC, L_FREE, L_CLAMP, L_TH = 0.85, -0.4, 4.0, 0.2  # log-odds; occupied > 0.2, free < -0.2, else unknown
OCC_HALF_LIFE = 1.0                                  # s: positive (occupied) evidence decays toward unknown (moving obstacles leave no permanent trail)
OCC_DECAY = 0.5 ** (1.0 / (OCC_HALF_LIFE * 30.0))
Z_BAND = (0.05, 1.8)                                 # obstacle height band
MAP_RANGE = 4.0                                      # m, horizontal
PIX_STEP = 2                                         # map every 2nd row and column (24 x 32 rays per frame)
START_FREE_R = 1.0                                   # m: the start area is known free
UNKNOWN_BLOCK_R = 1.5                                # m: conservative policy
LOOKAHEAD_STEPS = 5                                  # planning cells (0.5 m): the path checked ahead
PURSUIT_STEP = 2                                     # the controller steers toward the path's 2nd cell (0.2 m)
PLAN_MARGIN = 0.10                                   # m added to the robot radius when planning
DRIVE_MAX_ERR = math.radians(20)                     # drive only when the heading error is below this; else turn in place
STOP_MIN_FRAMES = 3                                  # a stop event: >= 3 consecutive stopped frames
NEAR_MISS = 0.10
YIELD_MARGIN = 0.05
ORACLE_CAP_S = 60.0
TIME_CAP_X = 3.0
NAV_F0 = 30                                          # faults from frame 30 (1 s) to the end of the episode
INTERMITTENT = (9, 25)                               # on / off segment lengths, frames [9, 24]
STAGE1_FRAMES = int(round((GOAL[0] - START[0]) / V_MAX / DT))

METHODS = ["vote-100", "vote-200", "arbiter", "vta", "A", "oracle"]
COVERAGE = ["arbiter", "vta"]
CONDS = {  # condition -> (fault kind, scope); premium.CONDS' kinds, faults from NAV_F0 to the end
    "healthy": (None, None), "noise_ind": ("noise", "ind"), "specular_ind": ("specular", "ind"),
    "scatter_ind": ("scatter", "ind"), "intermittent_A": ("noise", "ind"), "contamination": ("contam", "ind"),
    "internal": ("internal", "ind"),
    "sun_cm": ("sun", "cm"), "scatter_cm": ("scatter", "cm"), "specular_cm": ("specular", "cm"),
    "interference": ("interf", "multi"), "noise_cm": ("noise", "cm"),
}
SINGLE = ["noise_ind", "specular_ind", "scatter_ind", "intermittent_A", "contamination", "internal"]
CRIT_CONDS = ["healthy"] + SINGLE
CM = ["sun_cm", "scatter_cm", "specular_cm", "interference", "noise_cm"]
POLICIES = ["conservative", "free"]
N_CRIT = os.path.join(ROOT, "criteria", "navigation.yaml")
RES = os.path.join(ROOT, "results")
K_CHEAP = None                                       # loaded from results/premium_calibration.json at run time


def faulted(cond):
    kind, scope = CONDS[cond]
    return set() if kind is None else ({"A"} if scope == "ind" else set(CAMS))


# --- dynamic obstacles -----------------------------------------------------------------------------------------------

def tri(s, lo, hi):
    """Triangle wave position for path length s along [lo, hi]."""
    L = hi - lo
    u = np.mod(s, 2 * L)
    return lo + np.where(u < L, u, 2 * L - u)


def box_of(cx, cy, size):
    return np.stack([np.stack([cx - size[0] / 2, cy - size[1] / 2, np.zeros_like(cx)], -1),
                     np.stack([cx + size[0] / 2, cy + size[1] / 2, np.full_like(cx, size[2])], -1)], -2)   # (B, 2, 3)


class Movers:
    """The chair and the person per trial, each moving back and forth along its track. In closed loop a mover whose next
    position would come within YIELD_MARGIN of the robot turns back instead (it does not walk into the robot)."""

    def __init__(self, phases, yield_to_robot):
        self.s = np.array(phases, float)                     # (Tc, 2) path length along each track (triangle wave)
        self.dirn = np.ones(self.s.shape)
        self.y2r = yield_to_robot

    def pos(self, s=None):
        s = self.s if s is None else s
        return (np.full(len(s), CHAIR_X), tri(s[:, 0], *CHAIR_Y)), (np.full(len(s), PERSON_X), tri(s[:, 1], *PERSON_Y))

    def boxes(self):
        (cx, cy), (px, py) = self.pos()
        return box_of(cx, cy, CHAIR_SIZE), box_of(px, py, PERSON_SIZE)

    def step(self, robot_xy=None):
        new = self.s + self.dirn * np.array([CHAIR_V, PERSON_V]) * DT
        if self.y2r and robot_xy is not None:
            (cx, cy), (px, py) = self.pos(new)
            for j, (x, y, size) in enumerate(((cx, cy, CHAIR_SIZE), (px, py, PERSON_SIZE))):
                d = rect_dist(robot_xy, x - size[0] / 2, y - size[1] / 2, x + size[0] / 2, y + size[1] / 2)
                blocked = d < ROBOT_R + YIELD_MARGIN
                new[:, j] = np.where(blocked, self.s[:, j], new[:, j])
                self.dirn[:, j] = np.where(blocked, -self.dirn[:, j], self.dirn[:, j])
        self.s = new


def rect_dist(xy, x0, y0, x1, y1):
    dx = np.maximum(np.maximum(x0 - xy[:, 0], 0), xy[:, 0] - x1)
    dy = np.maximum(np.maximum(y0 - xy[:, 1], 0), xy[:, 1] - y1)
    return np.hypot(dx, dy)


def clearance(xy, dyn):
    """Robot centre to the nearest true obstacle (static boxes, room walls, the movers) minus the radius."""
    d = np.minimum(np.minimum(xy[:, 0] - T.ROOM[0, 0], T.ROOM[1, 0] - xy[:, 0]), np.minimum(xy[:, 1] - T.ROOM[0, 1], T.ROOM[1, 1] - xy[:, 1]))
    for bmin, bmax, _ in STATIC:
        d = np.minimum(d, rect_dist(xy, bmin[0], bmin[1], bmax[0], bmax[1]))
    for b in dyn:
        d = np.minimum(d, rect_dist(xy, b[:, 0, 0], b[:, 0, 1], b[:, 1, 0], b[:, 1, 1]))
    return d - ROBOT_R


# --- rendering (tof.render with per-trial dynamic boxes) ----------------------------------------------------------------

def render(pos, yaw, pitch, dyn):
    """pos (B, 3), yaw (B,), pitch (B,); dyn [(B, 2, 3) chair, (B, 2, 3) person] -> depth, cos, albedo, obj (B, H, W).
    tof.render's ray casting, static boxes STATIC plus the two per-trial moving boxes."""
    room = T.ROOM.astype(np.float32)
    Rm = T.rot(yaw, pitch)
    d = np.einsum("bij,hwj->bhwi", Rm, T.DIRS_CAM).astype(np.float32)
    o = pos[:, None, None, :].astype(np.float32)
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1 = (room[0] - o) * inv
    t2 = (room[1] - o) * inv
    tfar = np.maximum(t1, t2)
    axis = np.argmin(tfar, -1)
    t = np.min(tfar, -1)
    hit_max = np.take_along_axis(t2 >= t1, axis[..., None], -1)[..., 0]
    alb = np.where(axis == 2, np.where(hit_max, T.ROOM_ALB["ceiling"], T.ROOM_ALB["floor"]), T.ROOM_ALB["wall"])
    obj = np.full(t.shape, -1)
    boxes = [(np.array(b0, np.float32)[None], np.array(b1, np.float32)[None], a, i) for (b0, b1, a), i in zip(STATIC, STATIC_IDS)]
    boxes += [(dyn[0][:, 0].astype(np.float32), dyn[0][:, 1].astype(np.float32), CHAIR_ALB, CHAIR_ID),
              (dyn[1][:, 0].astype(np.float32), dyn[1][:, 1].astype(np.float32), PERSON_ALB, PERSON_ID)]
    for bmin, bmax, a, i in boxes:
        b1 = (bmin[:, None, None, :] - o) * inv
        b2 = (bmax[:, None, None, :] - o) * inv
        tn = np.minimum(b1, b2)
        tf = np.maximum(b1, b2)
        tnear = tn.max(-1)
        hit = (tnear <= tf.min(-1)) & (tnear > 1e-6) & (tnear < t)
        ax = np.argmax(tn, -1)
        t = np.where(hit, tnear, t)
        axis = np.where(hit, ax, axis)
        alb = np.where(hit, a, alb)
        obj = np.where(hit, i, obj)
    dn = np.take_along_axis(d, axis[..., None], -1)[..., 0]
    return t.astype(float), np.clip(np.abs(dn), 0.05, 1.0).astype(float), alb, obj


def truths(xy, yaw, dyn, spec_cams):
    """Each camera's truth from the robot's true pose (A at the centre, B / C 5 cm left / right)."""
    B = len(yaw)
    pos = np.concatenate([xy, np.full((B, 1), CAM_H)], 1)
    pitch = np.full(B, PITCH)
    out = {}
    for c in CAMS:
        q = X.cam_pose(pos, yaw, pitch, c)
        d, cs, al, ob = render(q, yaw, pitch, dyn)
        tv = dict(depth=d, cos=cs, alb=al, obj=ob)
        if c in spec_cams:
            sp = [P.specular(q[i], yaw[i], pitch[i], d[i], STATIC + [(dyn[0][i, 0], dyn[0][i, 1], CHAIR_ALB),
                                                                     (dyn[1][i, 0], dyn[1][i, 1], PERSON_ALB)]) for i in range(B)]
            for j, key in enumerate(("patch", "r_spec", "cos_spec", "alb_spec")):
                tv[key] = np.stack([s_[j] for s_ in sp])
        out[c] = tv
    return out


# --- sensing: the cheap triple (premium.Sim.frame's cheap cameras, with a fault window) -----------------------------

class Draws:
    """One frame's draws for the cheap triple, in a fixed order (pose noise; noise per camera; stripe rows / offsets)."""

    def __init__(self, rng, Tc):
        self.pn = (T.POSE_POS * rng.standard_normal((Tc, 3)), T.POSE_ANG * rng.standard_normal(Tc), T.POSE_ANG * rng.standard_normal(Tc))
        self.z = {c: rng.standard_normal((Tc, H, W)) for c in CAMS}
        self.row_u = {c: rng.random((Tc, H)) for c in CAMS}
        self.row_off = {c: P.INTERF_SIG * rng.standard_normal((Tc, H)) for c in CAMS}


class Cheap:
    """premium.Sim.frame restricted to the cheap cameras A, B, C (the same formulas and calls), with the fault active on
    frames active(k) and an optional per-trial on/off schedule (intermittent)."""

    def __init__(self, cond, Tc, active, on_sched=None, kind_override=None):
        self.kind = CONDS[cond][0] if kind_override is None else kind_override
        self.fc = faulted(cond) if kind_override is None else {"A"}
        self.active, self.on, self.held = active, on_sched, {}

    def frame(self, k, tr, dr):
        kind, fc = self.kind, self.fc
        act = self.active(k)
        on = lambda c, what: act and kind == what and c in fc
        bright = act and kind == "scatter"
        m, std = {}, {}
        for c in CAMS:
            tv = tr[c]
            r, cs, al = P.signal(tv, on(c, "specular"), bright)
            sun_on = on(c, "sun")
            st = None
            if on(c, "interf"):
                rows = dr.row_u[c] < P.INTERF_P_ROW
                st = np.where(rows, dr.row_off[c], 0.0)[:, :, None] * np.ones((1, 1, W))
            noise_abs = None
            if on(c, "noise"):
                noise_abs = P.LEVEL * np.ones((H, W))[None]
                if self.on is not None:
                    noise_abs = noise_abs * self.on[:, k][:, None, None]
            mc, sd, _ = P.sense("cheap", r, cs, al, tv["obj"], dr.z[c], base=X.BASE[c], sun=P.LEVEL if sun_on else 0.0,
                                sun_reg=S.REGION["right_half"] if sun_on else None, noise_abs=noise_abs,
                                scatter_on=on(c, "scatter"), contam_on=on(c, "contam"), stripes=st)
            if kind == "internal" and c in fc:
                if not act and self.active(k + 1):
                    self.held[c] = mc
                if act:
                    mc = self.held[c]
            m[c], std[c] = mc, sd
        return m, std


def intermittent(rng, Tc, n_frames):
    on = np.zeros((Tc, n_frames), bool)
    for t in range(Tc):
        k, state = NAV_F0, True
        while k < n_frames:
            L = int(rng.integers(*INTERMITTENT))
            on[t, k:min(k + L, n_frames)] = state
            k += L; state = not state
    return on


def fuse(method, m, valid, v, depth):
    """-> fused depth, valid mask."""
    ones = np.ones(m["A"].shape, bool)
    if method == "oracle":
        return depth, ones
    if method == "A":
        return m["A"], ones
    if method == "arbiter":
        return G.arbiter(m, valid, v, K_CHEAP, 1e-4)[0], ones
    tol = 0.2 if method == "vote-200" else 0.1
    vv, vu, _ = V.vote([m["A"], m["B"], m["C"]], [valid["A"], valid["B"], valid["C"]], tol)
    if method == "vta":
        return MX.vta(m, valid, v, vv, vu)[0], ones
    return vv, vu


# --- occupancy grid --------------------------------------------------------------------------------------------------

_SUB = (slice(None, None, PIX_STEP), slice(None, None, PIX_STEP))
_DIRS = T.DIRS_CAM[_SUB[0], _SUB[1]].reshape(-1, 3)
_STEPS = np.arange(0, MAP_RANGE + 1e-9, CELL).astype(np.float32)
_FP = [(dx, dy) for dx in range(-6, 7) for dy in range(-6, 7) if math.hypot(dx, dy) * CELL <= ROBOT_R]
ENDPOINT_NUDGE = 0.01                                # m along the ray, so a face hit falls in the obstacle's cell


def cell(xy):
    return np.clip((xy[..., 0] / CELL).astype(int), 0, GX - 1), np.clip((xy[..., 1] / CELL).astype(int), 0, GY - 1)


class Map:
    def __init__(self, Tc):
        self.L = np.zeros((Tc, GX, GY), np.float32)
        cx, cy = np.meshgrid((np.arange(GX) + 0.5) * CELL, (np.arange(GY) + 0.5) * CELL, indexing="ij")
        self.cxy = np.stack([cx, cy], -1)
        disk = np.hypot(cx - START[0], cy - START[1]) <= START_FREE_R
        self.L[:, disk] = -2.0
        self.start_disk = disk

    def insert(self, depth, valid, pose_est, robot_xy_est):
        """Each valid (sub-sampled) pixel, from the camera's horizontal position: floor points (below the band) clear the
        cells up to and including their endpoint; points in the height band clear up to one cell before the endpoint and
        mark the endpoint cell occupied; points above the band clear up to one cell before the endpoint (they may lie on
        a wall). Rays are capped at MAP_RANGE (beyond it no endpoint is marked). The robot's footprint is cleared. One
        log-odds update per cell per frame (occupied wins over free)."""
        pe, ye, pie = pose_est
        Tc = len(ye)
        self.L = np.where(self.L > 0, self.L * np.float32(OCC_DECAY), self.L)
        r = depth[:, _SUB[0], _SUB[1]].reshape(Tc, -1).astype(np.float32)
        ok = valid[:, _SUB[0], _SUB[1]].reshape(Tc, -1)
        d3 = np.einsum("bij,nj->bni", T.rot(ye, pie), _DIRS).astype(np.float32)
        p = pe[:, None, :].astype(np.float32) + (r[..., None] + ENDPOINT_NUDGE) * d3
        h = np.hypot(p[..., 0] - pe[:, None, 0], p[..., 1] - pe[:, None, 1])
        z = p[..., 2]
        band = (z > Z_BAND[0]) & (z < Z_BAND[1])
        obstacle = ok & band & (h <= MAP_RANGE)
        floor = z <= Z_BAND[0]
        free_len = np.where(floor, h, np.maximum(h - CELL, 0.0))
        free_len = np.where(ok, np.minimum(free_len, MAP_RANGE), -1.0)
        ux = (p[..., 0] - pe[:, None, 0]) / np.maximum(h, 1e-6)
        uy = (p[..., 1] - pe[:, None, 1]) / np.maximum(h, 1e-6)
        inside = _STEPS[None, None, :] <= free_len[..., None]
        gx = np.clip(((pe[:, None, None, 0] + ux[..., None] * _STEPS) / CELL).astype(np.int32), 0, GX - 1)
        gy = np.clip(((pe[:, None, None, 1] + uy[..., None] * _STEPS) / CELL).astype(np.int32), 0, GY - 1)
        base = (np.arange(Tc, dtype=np.int64) * GX * GY)[:, None, None]
        free = np.zeros(Tc * GX * GY, bool)
        free[(base + gx.astype(np.int64) * GY + gy)[inside]] = True
        rx, ry = cell(robot_xy_est)
        fp = np.zeros(Tc * GX * GY, bool)
        for dx, dy in _FP:
            fp[np.arange(Tc) * GX * GY + np.clip(rx + dx, 0, GX - 1) * GY + np.clip(ry + dy, 0, GY - 1)] = True
        free |= fp
        ox = np.clip((p[..., 0] / CELL).astype(np.int32), 0, GX - 1)
        oy = np.clip((p[..., 1] / CELL).astype(np.int32), 0, GY - 1)
        occ = np.zeros(Tc * GX * GY, bool)
        occ[(base[..., 0] + ox.astype(np.int64) * GY + oy)[obstacle]] = True
        occ &= ~fp
        upd = np.where(occ, np.float32(L_OCC), np.where(free, np.float32(L_FREE), np.float32(0.0))).reshape(self.L.shape)
        self.L = np.clip(self.L + upd, -L_CLAMP, L_CLAMP)

    def labels(self):
        """0 unknown, 1 free, 2 occupied."""
        return np.where(self.L > L_TH, 2, np.where(self.L < -L_TH, 1, 0)).astype(np.int8)


def truth_grid(dyn=None, cell_=CELL, nx=GX, ny=GY, trial=None):
    """True occupancy at cell centres: static boxes and the room boundary ring (and the movers if given)."""
    cx, cy = np.meshgrid((np.arange(nx) + 0.5) * cell_, (np.arange(ny) + 0.5) * cell_, indexing="ij")
    occ = np.zeros((nx, ny), bool)
    occ[0, :] = occ[-1, :] = occ[:, 0] = occ[:, -1] = True
    for bmin, bmax, _ in STATIC:
        occ |= (cx >= bmin[0]) & (cx <= bmax[0]) & (cy >= bmin[1]) & (cy <= bmax[1])
    if dyn is not None:
        occ = np.broadcast_to(occ, (len(dyn[0]),) + occ.shape).copy()
        for b in dyn:
            occ |= ((cx[None] >= b[:, 0, 0, None, None]) & (cx[None] <= b[:, 1, 0, None, None])
                    & (cy[None] >= b[:, 0, 1, None, None]) & (cy[None] <= b[:, 1, 1, None, None]))
    return occ


# --- planner -----------------------------------------------------------------------------------------------------------

_NB = [(-1, -1, math.sqrt(2)), (-1, 0, 1.0), (-1, 1, math.sqrt(2)), (0, -1, 1.0), (0, 1, 1.0), (1, -1, math.sqrt(2)),
       (1, 0, 1.0), (1, 1, math.sqrt(2))]
_GOAL_P = (int(GOAL[0] / PCELL), int(GOAL[1] / PCELL))


def inflate(occ5):
    """Planning cells (10 cm) whose four 5 cm map cells all lie closer than the robot radius to an occupied map cell
    (centre to centre, exact Euclidean distance) -- i.e. blocked if the robot centred in any of them would touch."""
    Tc = occ5.shape[0]
    clr = np.stack([ndimage.distance_transform_edt(~occ5[i]) * CELL if occ5[i].any() else np.full(occ5.shape[1:], np.inf)
                    for i in range(Tc)])
    return (clr.reshape(Tc, PX, 2, PY, 2).max((2, 4)) < ROBOT_R + PLAN_MARGIN)


def planning_grid(labels, robot_xy, policy):
    """Planning cells (10 cm) blocked: no 5 cm map cell in them clears the robot radius from every occupied map cell;
    conservative policy: also a planning cell whose four map cells are all unknown within UNKNOWN_BLOCK_R of the robot.
    The robot's own cell is free."""
    Tc = labels.shape[0]
    lab = labels.reshape(Tc, PX, 2, PY, 2)
    blocked = inflate(labels == 2)
    if policy == "conservative":
        unk = (lab == 0).all((2, 4))
        cx, cy = np.meshgrid((np.arange(PX) + 0.5) * PCELL, (np.arange(PY) + 0.5) * PCELL, indexing="ij")
        near = np.hypot(cx[None] - robot_xy[:, None, None, 0], cy[None] - robot_xy[:, None, None, 1]) <= UNKNOWN_BLOCK_R
        blocked |= unk & near
    rx, ry = pcell(robot_xy)
    blocked[np.arange(Tc), rx, ry] = False
    return blocked


def pcell(xy):
    return np.clip((xy[:, 0] / PCELL).astype(int), 0, PX - 1), np.clip((xy[:, 1] / PCELL).astype(int), 0, PY - 1)


def distance_field(blocked, max_iter=600):
    """Shortest path length (cells) from the goal over free cells, 8-connected (Dijkstra / A*'s optimal cost), by
    synchronous relaxation until no change."""
    Tc = blocked.shape[0]
    D = np.full((Tc, PX, PY), np.inf, np.float32)
    D[:, _GOAL_P[0], _GOAL_P[1]] = np.where(blocked[:, _GOAL_P[0], _GOAL_P[1]], np.inf, 0.0)
    free = ~blocked
    for _ in range(max_iter):
        Dn = D.copy()
        for dx, dy, c in _NB:
            sh = np.full_like(D, np.inf)
            sh[:, max(dx, 0):PX + min(dx, 0), max(dy, 0):PY + min(dy, 0)] = D[:, max(-dx, 0):PX - max(dx, 0), max(-dy, 0):PY - max(dy, 0)] + c
            np.minimum(Dn, sh, out=Dn)
        Dn = np.where(free, Dn, np.inf)
        if np.array_equal(Dn, D):
            break
        D = Dn
    return D


def descend(D, rx, ry, steps):
    """Greedy descent of the distance field from the robot's cell: the path's next cells."""
    Tc = len(rx)
    path = np.zeros((Tc, steps, 2), int)
    x, y = rx.copy(), ry.copy()
    for s in range(steps):
        best, bx, by = D[np.arange(Tc), x, y], x.copy(), y.copy()
        for dx, dy, c in _NB:
            nx_, ny_ = np.clip(x + dx, 0, PX - 1), np.clip(y + dy, 0, PY - 1)
            val = D[np.arange(Tc), nx_, ny_]
            better = val < best
            best = np.where(better, val, best); bx = np.where(better, nx_, bx); by = np.where(better, ny_, by)
        x, y = bx, by
        path[:, s, 0], path[:, s, 1] = x, y
    return path


def true_path_clear(xy, yaw, dyn, i):
    """For trial i: a path exists on the true grid (static + movers, inflated) and the true safety zone is clear."""
    occ = truth_grid([d[i:i + 1] for d in dyn])
    blocked = inflate(occ)
    rx, ry = pcell(xy[i:i + 1])
    blocked[0, rx[0], ry[0]] = False
    D = distance_field(blocked)
    if not np.isfinite(D[0, rx[0], ry[0]]):
        return False
    # true safety zone: any true obstacle footprint inside the robot frame rectangle
    c, s_ = math.cos(yaw[i]), math.sin(yaw[i])
    pts = []
    for bmin, bmax, _ in STATIC:
        pts.append((bmin[0], bmin[1], bmax[0], bmax[1]))
    for b in dyn:
        pts.append((b[i, 0, 0], b[i, 0, 1], b[i, 1, 0], b[i, 1, 1]))
    gx, gy = np.meshgrid(np.linspace(-ROBOT_R, ROBOT_R + SAFETY_AHEAD, 9), np.linspace(-ROBOT_R, ROBOT_R, 7), indexing="ij")
    wx = xy[i, 0] + c * gx - s_ * gy
    wy = xy[i, 1] + s_ * gx + c * gy
    inside = (wx <= T.ROOM[0, 0]) | (wx >= T.ROOM[1, 0]) | (wy <= T.ROOM[0, 1]) | (wy >= T.ROOM[1, 1])
    for x0, y0, x1, y1 in pts:
        inside |= (wx >= x0) & (wx <= x1) & (wy >= y0) & (wy <= y1)
    return not inside.any()


def safety_stop(depth, valid, pose_est, xy_est, yaw_est):
    """Any valid fused point in the height band inside the footprint plus SAFETY_AHEAD ahead (robot frame)."""
    pe, ye, pie = pose_est
    d3 = np.einsum("bij,hwj->bhwi", T.rot(ye, pie), T.DIRS_CAM)
    p = pe[:, None, None, :] + depth[..., None] * d3
    dx, dy = p[..., 0] - xy_est[:, None, None, 0], p[..., 1] - xy_est[:, None, None, 1]
    c, s_ = np.cos(yaw_est)[:, None, None], np.sin(yaw_est)[:, None, None]
    xr, yr = c * dx + s_ * dy, -s_ * dx + c * dy
    hit = valid & (p[..., 2] > Z_BAND[0]) & (p[..., 2] < Z_BAND[1]) & (xr >= -ROBOT_R) & (xr <= ROBOT_R + SAFETY_AHEAD) & (np.abs(yr) <= ROBOT_R)
    return hit.any((1, 2))


# --- one chunk of trials ------------------------------------------------------------------------------------------------

def phases(seed, n=10):
    rng = np.random.default_rng(seed + 11)
    return [(rng.uniform(0, 2 * (CHAIR_Y[1] - CHAIR_Y[0])), rng.uniform(0, 2 * (PERSON_Y[1] - PERSON_Y[0]))) for _ in range(n)]


def sense(sim, k, tr, dr, pose_est, need_bc):
    m_raw, std = sim.frame(k, tr, dr)
    if not need_bc:
        return {"A": m_raw["A"]}, {"A": np.ones(m_raw["A"].shape, bool)}
    return P.cheap_view({"m": m_raw, "std": std}, pose_est)


def stage1_chunk(cond, methods, Tc, seed, c0, keep_maps=False):
    """Open loop: every method's map from the same fixed route and the same sensor data."""
    kind = CONDS[cond][0]
    spec = (("A",) if CONDS[cond][1] == "ind" else CAMS) if kind == "specular" else ()
    ph = phases(seed)
    ti = np.arange(c0, c0 + Tc)
    mv = Movers([ph[i % len(ph)] for i in ti], yield_to_robot=False)
    rng = np.random.default_rng([seed, c0, 22])
    on = intermittent(np.random.default_rng([seed, c0, 3]), Tc, STAGE1_FRAMES + 1) if cond == "intermittent_A" else None
    sim = Cheap(cond, Tc, lambda k: k >= NAV_F0, on)
    tc = X.TripleCollocation()
    maps = {mth: Map(Tc) for mth in methods}
    swept = np.zeros((Tc, GX, GY), bool)
    for k in range(STAGE1_FRAMES):
        x = START[0] + V_MAX * DT * k
        xy = np.tile([x, START[1]], (Tc, 1))
        yaw = np.full(Tc, START_YAW)
        dyn = mv.boxes()
        uv = np.unique(ti % len(ph))                      # all trials share the pose: render once per scene variant
        tru = truths(xy[:len(uv)], yaw[:len(uv)], [d_[uv] for d_ in dyn], spec)
        sel = np.searchsorted(uv, ti % len(ph))
        tr = {c: {key: val[sel] for key, val in tru[c].items()} for c in CAMS}
        dr = Draws(rng, Tc)
        pos = np.concatenate([xy, np.full((Tc, 1), CAM_H)], 1)
        pose_est = (pos + dr.pn[0], yaw + dr.pn[1], PITCH + dr.pn[2])
        m, valid = sense(sim, k, tr, dr, pose_est, True)
        v = tc.variances(m)
        for mth in methods:
            fz, fv = fuse(mth, m, valid, v, tr["A"]["depth"])
            maps[mth].insert(fz, fv, pose_est, pose_est[0][:, :2])
        swept |= truth_grid(dyn) & ~truth_grid()
        mv.step()
    truth = truth_grid()
    swept = R_dilate(swept)
    lab = {mth: maps[mth].labels() for mth in methods}
    vis = (lab["oracle"] > 0) & ~maps["oracle"].start_disk[None] & ~swept
    out = {}
    for mth in methods:
        L_ = lab[mth]
        known = (L_ > 0) & vis
        occ_t, free_t = truth[None] & vis, ~truth[None] & vis
        out[mth] = dict(visible=vis.sum((1, 2)), known=known.sum((1, 2)),
                        wrong=(known & (((L_ == 2) & ~truth[None]) | ((L_ == 1) & truth[None]))).sum((1, 2)),
                        false_free=((L_ == 1) & occ_t).sum((1, 2)), occ_cells=occ_t.sum((1, 2)),
                        false_occ=((L_ == 2) & free_t).sum((1, 2)), free_cells=free_t.sum((1, 2)))
    ex = {mth: lab[mth][0].tolist() for mth in methods} if keep_maps else None
    return out, ex, (vis[0].tolist() if keep_maps else None)


def R_dilate(b):
    out = b.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            out |= np.roll(np.roll(b, dx, 1), dy, 2)
    return out


def stage2_chunk(cond, method, policy, Tc, seed, c0, caps):
    """Closed loop: the method's fused depth -> map -> planner -> motion, per trial, until the goal, a collision or the
    time cap (frames, per trial)."""
    kind = CONDS[cond][0]
    spec = (("A",) if CONDS[cond][1] == "ind" else CAMS) if kind == "specular" else ()
    ph = phases(seed)
    ti = np.arange(c0, c0 + Tc)
    mv = Movers([ph[i % len(ph)] for i in ti], yield_to_robot=True)
    rng = np.random.default_rng([seed, c0, 21])
    n_max = int(caps.max())
    on = intermittent(np.random.default_rng([seed, c0, 3]), Tc, n_max + 2) if cond == "intermittent_A" else None
    sim = Cheap(cond, Tc, lambda k: k >= NAV_F0, on)
    tc = X.TripleCollocation()
    mp = Map(Tc)
    xy = np.tile(START, (Tc, 1)).astype(float)
    yaw = np.full(Tc, START_YAW)
    alive = np.ones(Tc, bool)
    rec = dict(reached=np.zeros(Tc, bool), time=np.zeros(Tc), length=np.zeros(Tc), collision=np.zeros(Tc, bool),
               min_clear=np.full(Tc, np.inf), stops=np.zeros(Tc, int), stops_safety=np.zeros(Tc, int),
               stops_plan=np.zeros(Tc, int), phantom=np.zeros(Tc, int), frames=np.zeros(Tc, int), stopped_frames=np.zeros(Tc, int))
    run = np.zeros(Tc, int)
    cause0 = np.zeros(Tc, int)
    ph_pending = np.zeros(Tc, bool)
    need_bc = method not in ("A", "oracle")
    for k in range(n_max):
        dyn = mv.boxes()
        tr = truths(xy, yaw, dyn, spec)
        dr = Draws(rng, Tc)
        pos = np.concatenate([xy, np.full((Tc, 1), CAM_H)], 1)
        pose_est = (pos + dr.pn[0], yaw + dr.pn[1], PITCH + dr.pn[2])
        if method == "oracle":
            fz, fv = tr["A"]["depth"], np.ones((Tc, H, W), bool)
        else:
            m, valid = sense(sim, k, tr, dr, pose_est, need_bc)
            v = tc.variances(m) if need_bc else None
            fz, fv = fuse(method, m, valid, v, tr["A"]["depth"])
        xy_est, yaw_est = pose_est[0][:, :2], pose_est[1]
        mp.insert(fz, fv, pose_est, xy_est)
        blocked = planning_grid(mp.labels(), xy_est, policy)
        D = distance_field(blocked)
        rx, ry = pcell(xy_est)
        has_path = np.isfinite(D[np.arange(Tc), rx, ry])
        path = descend(D, rx, ry, LOOKAHEAD_STEPS)
        path_blocked = blocked[np.arange(Tc)[:, None], path[..., 0], path[..., 1]].any(1)
        plan_stop = ~has_path | path_blocked
        safe_stop = safety_stop(fz, fv, pose_est, xy_est, yaw_est)
        stopped = alive & (plan_stop | safe_stop)
        # motion toward the lookahead cell
        tgt = (path[:, PURSUIT_STEP - 1, :] + 0.5) * PCELL
        want = np.arctan2(tgt[:, 1] - xy_est[:, 1], tgt[:, 0] - xy_est[:, 0])
        err = np.angle(np.exp(1j * (want - yaw)))
        turn = np.clip(err, -TURN_MAX * DT, TURN_MAX * DT)
        speed = np.where(np.abs(err) < DRIVE_MAX_ERR, V_MAX * np.cos(err), 0.0)
        move = alive & ~stopped
        rotate = alive & ~plan_stop                     # a safety stop still allows turning in place toward the path
        yaw = np.where(rotate, yaw + turn, yaw)
        step = np.where(move, speed * DT, 0.0)
        xy = xy + np.stack([np.cos(yaw), np.sin(yaw)], 1) * step[:, None]
        rec["length"] += step
        rec["frames"] += alive
        rec["stopped_frames"] += stopped
        # stop events (>= STOP_MIN_FRAMES consecutive stopped frames), cause and phantom check at the first frame
        cause = np.where(safe_stop, 1, 2)
        run_new = np.where(stopped, run + 1, 0)
        cause0 = np.where(stopped & (run == 0), cause, cause0)
        event = stopped & (run_new == STOP_MIN_FRAMES)
        # phantom: the true world at the run's first frame (robot pose before this frame's motion, which is zero when stopped)
        for i in np.nonzero(stopped & (run == 0))[0]:
            ph_pending[i] = true_path_clear(xy, yaw, dyn, i)
        for i in np.nonzero(event)[0]:
            rec["stops"][i] += 1
            rec["stops_safety" if cause0[i] == 1 else "stops_plan"][i] += 1
            rec["phantom"][i] += int(ph_pending[i])
        run = run_new
        mv.step(xy)
        dyn2 = mv.boxes()
        cl = clearance(xy, dyn2)
        rec["min_clear"] = np.where(alive, np.minimum(rec["min_clear"], cl), rec["min_clear"])
        hit = alive & (cl < 0)
        rec["collision"] |= hit
        at_goal = alive & (np.hypot(xy[:, 0] - GOAL[0], xy[:, 1] - GOAL[1]) < GOAL_TOL)
        rec["reached"] |= at_goal & ~hit
        done = hit | at_goal | (k + 1 >= caps)
        rec["time"] = np.where(alive & done, (k + 1) * DT, rec["time"])
        alive &= ~done
        if not alive.any():
            break
    rec["time"] = np.where(rec["time"] == 0, caps * DT, rec["time"])
    return {key: (val.tolist() if isinstance(val, np.ndarray) else val) for key, val in rec.items()}

