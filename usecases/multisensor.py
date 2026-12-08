"""AF-BB multi-sensor pre-tests: shared scene, sensor and fusion code for criteria/sonar_witness.yaml (Study S: 3 ToF +
1 ultrasonic sonar) and criteria/four_tof.yaml (Study F: 4 identical ToF). Every parameter is stated in those files.

Two resolution modes:
  legacy  the existing cheap ToF model (premium.py's 'cheap' sensor, 64 x 48 pixels, 70 deg horizontal field of view) on
          premium.py's 30 Hz clock (60 frames, faults in frames 15-44); the frozen arbiter (gate.arbiter, 8 x 8-pixel
          regions, the winsorized-EWMA triple collocation).
  zone8   an 8 x 8-zone multizone ToF modelled on the VL53L5CX (sensors/vl53l5cx_params.yaml): 45 x 45 deg, 15 Hz, one
          distance per zone = the mean of the returned range over the zone's footprint (8 x 8 sub-rays) plus noise from
          the datasheet accuracy (1 sigma = spec / 2.7), invalid beyond the datasheet maximum range for its reflectance
          and ambient light; 90 frames (6 s), faults in frames 30-89.
Nothing in the earlier studies' modules is changed; their functions are called.
"""

import math
import os
import sys

import numpy as np
import yaml
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import desk as DK  # noqa: E402
from usecases import blackbox2 as Y  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX = G.H, G.W, G.NY, G.NX
SAFE = P.SAFE_ACC                                    # 50 mm: the silent-error threshold
LEVEL = P.LEVEL
VL = yaml.safe_load(open(os.path.join(ROOT, "sensors", "vl53l5cx_params.yaml")))

# --- clocks ------------------------------------------------------------------------------------------------------------
CLOCK = {  # mode -> frames per second, frames, fault window [f0, f1), path time at frame 0 (10 Hz path units)
    "legacy": dict(fps=30.0, n=P.N_FR, f0=P.F0, f1=P.F1, t0=P.T_START),
    "zone8": dict(fps=15.0, n=90, f0=30, f1=90, t0=P.T_START),
}


def path_t(mode, k):
    """Frame k -> path time in the earlier studies' 10 Hz units (the platform moves at the same speed in both modes)."""
    return CLOCK[mode]["t0"] + k * 10.0 / CLOCK[mode]["fps"]


# settings: resolution mode x scene x ambient light. legacy = the room scene (primary for the legacy criteria);
# desk-dark / desk-5klx = the desk scene (zone8 primary, the user's option (c)); room-zone8 = the room scene in zone8 with
# the datasheet range limit (reported-only sensitivity, the user's option (b)).
SETTINGS = {
    "legacy": dict(mode="legacy", scene="room", light="dark", sonar="coaxial"),
    "desk-dark": dict(mode="zone8", scene="desk", light="dark", sonar="raised"),
    "desk-5klx": dict(mode="zone8", scene="desk", light="5klx", sonar="raised"),
    "desk-dark-lowsonar": dict(mode="zone8", scene="desk", light="dark", sonar="coaxial"),
    "room-zone8": dict(mode="zone8", scene="room", light="dark", sonar="coaxial"),
}
# desk-5klx is a stress condition (bright window light), not typical indoor lighting. desk-dark-lowsonar (the sonar
# coaxial with A, low mount) and room-zone8 are reported-only sensitivities.


def sonar_geom(setting):
    """-> (height offset above A, pitch offset in deg, positive = up relative to A's axis) of every sonar in a setting."""
    if SETTINGS[setting]["sonar"] == "raised":
        return DK.SONAR_RAISED["dz"], DK.SONAR_RAISED["pitch_up_rel_deg"]
    return 0.0, 0.0


def frame_time(scene, mode, k):
    """room: path time (10 Hz units); desk: seconds from the episode start."""
    return path_t(mode, k) if scene == "room" else k / CLOCK[mode]["fps"]


def scene_pose(scene, t):
    return F.path_pose(t) if scene == "room" else DK.pose(t)


def scene_variants(scene, seed):
    """Moving-obstacle / layout variants per seed (the earlier studies' rule: generator seed + 11, 10 variants)."""
    rng = np.random.default_rng(seed + 11)
    return O.moving_variants(rng, 10) if scene == "room" else DK.variants(rng, 10)


# --- geometry: offsets (camera frame: x forward, y left, z up) -------------------------------------------------------
SPACING = 0.05                                       # m, centre to centre (Study F: both layouts)
OFF_TRIO = {"A": np.zeros(3), "B": np.array([0.0, SPACING, 0.0]), "C": np.array([0.0, -SPACING, 0.0])}   # = blackbox.OFFSET
LAYOUTS = {
    "trio": OFF_TRIO,
    "box": {"A": np.zeros(3), "B": np.array([0.0, SPACING, 0.0]), "C": np.array([0.0, 0.0, -SPACING]),
            "D": np.array([0.0, SPACING, -SPACING])},
    "row": {"A": np.zeros(3), "B": np.array([0.0, SPACING, 0.0]), "C": np.array([0.0, -SPACING, 0.0]),
            "D": np.array([0.0, 2 * SPACING, 0.0])},
}


def cam_pose(pos, yaw, pitch, off):
    Rm = T.rot(np.atleast_1d(yaw), np.atleast_1d(pitch))
    return pos + np.einsum("bij,j->bi", Rm, off).reshape(np.shape(pos))


# --- zone8 geometry ----------------------------------------------------------------------------------------------------
ZN, ZSUB = 8, 8
ZG = ZN * ZSUB
ZFOV = math.radians(VL["geometry"]["fov_horizontal_deg"])
ZF_SUB = (ZG / 2) / math.tan(ZFOV / 2)
ZF = (ZN / 2) / math.tan(ZFOV / 2)


def _dirs(n, f):
    u = (np.arange(n) - n / 2 + 0.5) / f
    U, V = np.meshgrid(u, u)
    d = np.stack([np.ones_like(U), -U, -V], -1)      # tof._dirs_cam's convention
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


DIRS_ZSUB = _dirs(ZG, ZF_SUB)                        # (64, 64, 3) sub-rays
DIRS_ZC = _dirs(ZN, ZF)                              # (8, 8, 3) zone centres
CORNER_Z = np.zeros((ZN, ZN), bool)
CORNER_Z[[0, 0, -1, -1], [0, -1, 0, -1]] = True     # the datasheet's "corner" max-range figures: the 4 corner zones


def zmean(x):
    """(..., 64, 64) -> (..., 8, 8) mean over each zone's 8 x 8 sub-rays."""
    return x.reshape(x.shape[:-2] + (ZN, ZSUB, ZN, ZSUB)).mean((-3, -1))


# --- ray casting with arbitrary directions (tof.render's logic) --------------------------------------------------------

def render_dirs(pos, yaw, pitch, dirs, boxes):
    """pos (B, 3), yaw, pitch (B,), dirs (h, w, 3) in the camera frame -> range, cos, albedo, obj (B, h, w)."""
    room = T.ROOM
    d = np.einsum("bij,hwj->bhwi", T.rot(yaw, pitch), dirs)
    o = pos[:, None, None, :]
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1, t2 = (room[0] - o) * inv, (room[1] - o) * inv
    tfar = np.maximum(t1, t2)
    axis = np.argmin(tfar, -1)
    t = np.min(tfar, -1)
    hit_max = np.take_along_axis(t2 >= t1, axis[..., None], -1)[..., 0]
    alb = np.where(axis == 2, np.where(hit_max, T.ROOM_ALB["ceiling"], T.ROOM_ALB["floor"]), T.ROOM_ALB["wall"])
    obj = np.full(t.shape, -1)
    for i, (bmin, bmax, a) in enumerate(boxes):
        b1, b2 = (np.array(bmin) - o) * inv, (np.array(bmax) - o) * inv
        tn, tf = np.minimum(b1, b2), np.maximum(b1, b2)
        tnear = tn.max(-1)
        hit = (tnear <= tf.min(-1)) & (tnear > 1e-6) & (tnear < t)
        ax = np.argmax(tn, -1)
        t = np.where(hit, tnear, t); axis = np.where(hit, ax, axis)
        alb = np.where(hit, a, alb); obj = np.where(hit, i, obj)
    dn = np.take_along_axis(d, axis[..., None], -1)[..., 0]
    return t, np.clip(np.abs(dn), 0.05, 1.0), alb, obj


# --- robot-relative fault geometry (placed from camera A's TRUE pose, like the moving chair) ---------------------------
GLASS = dict(dist=1.2, half_w=1.5, z=(0.0, 2.0))               # vertical pane across the heading, 1.2 m ahead
ABSORBER = dict(dist=1.3, half_w=0.4, z=(0.28, 1.08))          # black panel 0.8 x 0.8 m, 1.3 m ahead, on the optical axis
WET = dict(fwd=(1.4, 3.2), half_w=0.8)                         # wet floor patch in the robot frame (m ahead, lateral)
ABSORB_READ = 4.0                                              # m: a legacy pixel with no return reads the cheap camera's out-of-range value
GLASS_ID, ABSORB_ID = 90, 91


def _frame_axes(yaw):
    return np.array([math.cos(yaw), math.sin(yaw), 0.0]), np.array([-math.sin(yaw), math.cos(yaw), 0.0])


def plane_hit(o, dw, anchor, yaw, spec):
    """Rays o (B, 3) + t dw (B, h, w, 3) against a vertical rectangle spec (dist ahead of anchor, half width, z range),
    perpendicular to the heading. -> t (inf where no hit), cos of incidence."""
    fwd, lat = _frame_axes(yaw)
    den = dw @ fwd
    num = spec["dist"] - (o - anchor) @ fwd
    t = np.where(den > 1e-6, num[:, None, None] / np.where(den > 1e-6, den, 1.0), np.inf)
    p = o[:, None, None, :] + np.where(np.isfinite(t), t, 0.0)[..., None] * dw
    ok = np.isfinite(t) & (t > 1e-6) & (np.abs((p - anchor) @ lat) <= spec["half_w"]) & (p[..., 2] >= spec["z"][0]) & (p[..., 2] <= spec["z"][1])
    return np.where(ok, t, np.inf), np.clip(np.abs(den), 0.05, 1.0)


def wet_patch(o, dw, rng_, anchor, yaw):
    """Floor points of these rays inside the robot-relative wet patch."""
    fwd, lat = _frame_axes(yaw)
    p = o[:, None, None, :] + rng_[..., None] * dw
    rel = p - anchor
    f, l_ = rel @ fwd, rel @ lat
    return (np.abs(p[..., 2]) < 1e-6) & (f >= WET["fwd"][0]) & (f <= WET["fwd"][1]) & (np.abs(l_) <= WET["half_w"])


def specular_on(o, dw, rng_, patch, boxes):
    """Specular return where patch: range = camera -> floor -> reflected surface, its cos and albedo (premium.specular)."""
    r2 = np.zeros(rng_.shape); c2 = np.ones(rng_.shape); a2 = np.zeros(rng_.shape)
    if patch.any():
        p = o[:, None, None, :] + rng_[..., None] * dw
        d2 = dw[patch] * np.array([1.0, 1.0, -1.0])
        o2 = p[patch] + 1e-4 * d2
        t, c, a = P.cast(o2, d2, boxes)
        r2[patch], c2[patch], a2[patch] = rng_[patch] + t, c, a
    return r2, c2, a2


# --- conditions ------------------------------------------------------------------------------------------------------------
# kind: premium kinds (noise, specular [world patch, premium.SPEC_PATCH], scatter, sun [right half], contam, internal,
#       interf) and the new ones: wet (robot-relative specular patch), glass, absorber, sun_all (sunlight on the whole
#       view), and the sonar faults soft, steep, xtalk (the ToF cameras healthy).
# cams: the ToF cameras hit; noise faults on several cameras draw independently (each camera's own noise field).

def fault_spec(per_cam=None, scene=None):
    """per_cam: {camera: kind} for camera faults; scene: glass | absorber (optical, every ToF camera through the
    physics) or soft | steep | xtalk (the sonar's own faults)."""
    return dict(per_cam=dict(per_cam or {}), scene=scene)


NO_FAULT = fault_spec()


def kinds_of(fault):
    return set(fault["per_cam"].values()) | ({fault["scene"]} if fault["scene"] else set())


# --- truth per camera (per scene variant, then indexed per trial) ------------------------------------------------------

ROBOT_TOP_ROOM = 1.4                                 # world z of the room robot's top (camera at 1.2 m)


def truths(mode, t, variants, row_var, offs, fault, static=False, scene="room", active=True):
    """-> {cam: dict} per trial. Keys: depth (true range to the nearest real surface, glass and absorber included),
    tof_depth / cos / alb / obj (what the ToF light returns from: through glass; absorber pixels flagged 'absorb'),
    and the specular fields (patch, r_spec, cos_spec, alb_spec) when the fault is specular or wet. zone8: sub-ray arrays
    (64 x 64) plus zone-level truth 'zdepth' (mean over the zone footprint of the true range)."""
    if scene == "desk":
        return truths_desk(mode, t, variants, row_var, offs, fault, static, active)
    pos, yaw, pitch = F.path_pose(t)
    kind = fault["scene"] if active else None          # glass / absorber exist only in the fault window
    dirs = T.DIRS_CAM if mode == "legacy" else DIRS_ZSUB
    out = {}
    for c, off in offs.items():
        q = cam_pose(pos, yaw, pitch, off)
        rows = []
        ck = fault["per_cam"].get(c)
        for v in variants:
            boxes = T.BOXES if static else G.boxes_at("moving", v, t)
            d, cs, al, ob = (x[0] for x in render_dirs(q[None], np.array([yaw]), np.array([pitch]), dirs, boxes))
            dw = np.einsum("ij,hwj->hwi", T.rot(np.array([yaw]), np.array([pitch]))[0], dirs)[None]
            rec = dict(depth=d, tof_depth=d, cos=cs, alb=al, obj=ob, absorb=np.zeros(d.shape, bool))
            if kind == "glass":
                tg, cg = (x[0] for x in plane_hit(q[None], dw, pos, yaw, GLASS))
                rec["depth"] = np.minimum(d, tg)                      # truth: the pane; ToF: through it
            if kind == "absorber":
                ta, ca = (x[0] for x in plane_hit(q[None], dw, pos, yaw, ABSORBER))
                hit = ta < d
                rec.update(depth=np.where(hit, ta, d), tof_depth=np.where(hit, ta, d), absorb=hit,
                           obj=np.where(hit, ABSORB_ID, ob))
            if ck in ("specular", "wet"):
                if ck == "specular":
                    x0, x1 = P.SPEC_PATCH[0]; y0, y1 = P.SPEC_PATCH[1]
                    p_ = q[None, None, :] + d[..., None] * dw[0]
                    patch = (np.abs(p_[..., 2]) < 1e-6) & (p_[..., 0] >= x0) & (p_[..., 0] <= x1) & (p_[..., 1] >= y0) & (p_[..., 1] <= y1)
                else:
                    patch = wet_patch(q[None], dw, d[None], pos, yaw)[0]
                r2, c2, a2 = (x[0] for x in specular_on(q[None], dw, d[None], patch[None], boxes))
                rec.update(patch=patch, r_spec=r2, cos_spec=c2, alb_spec=a2)
            rows.append(rec)
        out[c] = {k: np.stack([r[k] for r in rows])[row_var] for k in rows[0]}
        if mode == "zone8":
            out[c]["zdepth"] = zmean(out[c]["depth"])
    return out


def truths_desk(mode, t, variants, row_var, offs, fault, static=False, active=True):
    """truths() for the desk scene (usecases/desk.py): the same keys. The overhang monitor is scene content (present all
    episode in the overhang conditions); glass, absorber and overhang_glass's pane exist only in the fault window."""
    pos, yaw, pitch = DK.pose(t)
    kind = fault["scene"]
    ovh = kind in ("overhang", "overhang_glass")
    kind = kind if active else (None if not ovh else "overhang")
    dirs = T.DIRS_CAM if mode == "legacy" else DIRS_ZSUB
    dw = DK.world_dirs(yaw, pitch, dirs)
    out = {}
    for c, off in offs.items():
        q = cam_pose(pos, yaw, pitch, off)
        ck = fault["per_cam"].get(c)
        rows = []
        for v in variants:
            sc = DK.layout(v, t, static)
            d, cs, al, ob = DK.cast(np.broadcast_to(q, dw.shape), dw, *sc)
            if ovh:                                        # the monitor: opaque to ToF and sonar
                tm, cm_ = (x[0] for x in plane_hit(q[None], dw[None], pos, yaw, DK.MONITOR))
                hit = tm < d
                d, cs, al, ob = np.where(hit, tm, d), np.where(hit, cm_, cs), np.where(hit, 0.3, al), np.where(hit, DK.MONITOR_ID, ob)
            rec = dict(depth=d, tof_depth=d, cos=cs, alb=al, obj=ob, absorb=np.zeros(d.shape, bool))
            if kind == "glass":
                rec["depth"] = np.minimum(d, plane_hit(q[None], dw[None], pos, yaw, DK.GLASS)[0][0])
            if kind == "overhang_glass":
                rec["depth"] = np.minimum(d, plane_hit(q[None], dw[None], pos, yaw, DK.GLASS_BEHIND)[0][0])
            if kind == "absorber":
                ta = plane_hit(q[None], dw[None], pos, yaw, DK.ABSORBER)[0][0]
                hit = ta < d
                rec.update(depth=np.where(hit, ta, d), tof_depth=np.where(hit, ta, d), absorb=hit,
                           obj=np.where(hit, ABSORB_ID, ob))
            if ck in ("specular", "wet"):
                patch = DK.glossy(q, dw, d, ob, pos, yaw, "world" if ck == "specular" else "wet")
                r2, c2, a2 = DK.specular_on(q, dw, d, patch, sc)
                rec.update(patch=patch, r_spec=r2, cos_spec=c2, alb_spec=a2)
            rows.append(rec)
        out[c] = {k: np.stack([r[k] for r in rows])[row_var] for k in rows[0]}
        if mode == "zone8":
            out[c]["zdepth"] = zmean(out[c]["depth"])
    return out


# --- legacy sensing (premium.Sim.frame's cheap cameras, generalised to any set of cameras and the new faults) ---------

class LegacyCams:
    """Cheap ToF cameras (premium 'cheap' model). base: {cam: noise factor}. The internal fault holds frame f0 - 1."""

    def __init__(self, fault, base, f0, f1):
        self.fault, self.base, self.f0, self.f1, self.held = fault, base, f0, f1, {}

    def frame(self, k, tr, z, stripes):
        """-> measured {cam}, std {cam}, camera A's fault-affected pixels (premium.Sim.affected's definitions; glass,
        absorber, wet: pixels where the returned range is more than 50 mm from the truth)."""
        pc, scene = self.fault["per_cam"], self.fault["scene"]
        act = self.f0 <= k < self.f1
        on = lambda c, what: act and pc.get(c) == what
        bright = act and "scatter" in pc.values()
        m, std = {}, {}
        aff = np.zeros(tr["A"]["depth"].shape, bool)
        for c in self.base:
            tv = dict(tr[c]); tv["depth"] = tr[c]["tof_depth"]
            r, cs, al = P.signal(tv, on(c, "specular") or on(c, "wet"), bright)
            sun_on = on(c, "sun") or on(c, "sun_all")
            reg = S.REGION["all"] if on(c, "sun_all") else S.REGION["right_half"]
            st = stripes[c][0] if on(c, "interf") else None
            mc, sd, info = P.sense("cheap", r, cs, al, tv["obj"], z[c], base=self.base[c], sun=LEVEL if sun_on else 0.0,
                                   sun_reg=reg if sun_on else None,
                                   noise_abs=(LEVEL * np.ones((H, W))[None] if on(c, "noise") else None),
                                   scatter_on=on(c, "scatter"), contam_on=on(c, "contam"), stripes=st)
            if scene == "absorber" and act:
                mc = np.where(tr[c]["absorb"], ABSORB_READ, mc)
            if pc.get(c) == "internal":
                if k == self.f0 - 1:
                    self.held[c] = mc
                if act:
                    mc = self.held[c]
            if c == "A" and act:
                kA = pc.get("A")
                truth = tr["A"]["depth"]
                if kA == "noise" or kA == "sun_all":
                    aff = np.ones(aff.shape, bool)
                elif kA == "sun":
                    aff = np.broadcast_to(S.REGION["right_half"][None], aff.shape).copy()
                elif kA in ("specular", "wet"):
                    aff = tr["A"]["patch"] & (np.abs(tr["A"]["r_spec"] - truth) > SAFE)
                elif kA in ("scatter", "contam"):
                    aff = np.abs(info["r_mix"] - truth) > SAFE
                elif kA == "internal":
                    aff = np.abs(mc - truth) > SAFE
                elif kA == "interf":
                    aff = (stripes["A"][1] & (np.abs(stripes["A"][2]) > SAFE))[:, :, None] & np.ones((1, 1, W), bool)
                if scene == "glass":
                    aff |= np.abs(tr["A"]["tof_depth"] - truth) > SAFE
                if scene == "absorber":
                    aff |= tr["A"]["absorb"]
            m[c], std[c] = mc, sd
        return m, std, aff


def legacy_view(m, std, pose_est, offs):
    """Every camera but A reprojected into A's view (tof_twosensor.reproject, RA1 leak filter; premium.cheap_view's fill
    rule: an invalid pixel holds A's value). -> m, valid."""
    pe, ye, pie = pose_est
    out, valid = {"A": m["A"]}, {"A": np.ones(m["A"].shape, bool)}
    for c, off in offs.items():
        if c == "A":
            continue
        pose_c = (np.stack([cam_pose(pe[i], ye[i], pie[i], off) for i in range(len(ye))]), ye, pie)
        r, _, ok = S.reproject(m[c], std[c], pose_c, pose_est)
        out[c] = np.where(ok, r, m["A"]); valid[c] = ok
    return out, valid


# --- zone8 sensing (VL53L5CX model) ------------------------------------------------------------------------------------
_MR = VL["max_range_mm_8x8"]
_ACC = VL["accuracy_spec"]
RHO_W, RHO_G = 0.88, 0.13                           # datasheet targets: white 88%, grey 17% (13% at 940 nm)
SIG_SHORT = VL["accuracy_spec"]["short_20_200mm_8x8_gray"]["dark_mm"] / 1000.0 / 2.7
R_MIN, R_MAX = VL["range"]["min_mm"] / 1000.0, VL["range"]["max_mm"] / 1000.0


def _loglog(rho, v_g, v_w):
    """Power law through the grey (13%) and white (88%) datasheet points, evaluated at reflectance rho (extrapolated)."""
    b = math.log(v_w / v_g) / math.log(RHO_W / RHO_G)
    return v_g * (np.maximum(rho, 1e-3) / RHO_G) ** b


def max_range(rho, ambient, corner):
    key = "ambient5klx_typ" if ambient else "dark_typ"
    inner = _loglog(rho, _MR["gray_17pct"]["inner"][key], _MR["white_88pct"]["inner"][key]) / 1000.0
    corn = _loglog(rho, _MR["gray_17pct"]["corner"][key], _MR["white_88pct"]["corner"][key]) / 1000.0
    return np.where(corner, corn, inner)


def sigma_zone(r, rho, ambient):
    """1 sigma = datasheet accuracy / 2.7: 15 mm below 200 mm; above, a percentage of range (dark 5% for both targets;
    5 klx ambient 8% white, 11% grey, power law in reflectance between them)."""
    key = "ambient5klx_pct" if ambient else "dark_pct"
    pct = _loglog(rho, _ACC["long_201_4000mm_8x8"]["gray_17pct"][key], _ACC["long_201_4000mm_8x8"]["white_88pct"][key]) / 100.0
    return np.where(r <= 0.2, SIG_SHORT, pct * r / 2.7)


class ZoneCams:
    """VL53L5CX-like zone sensors. Per zone: range = mean over the returning sub-rays of the range the light returns from
    (faults applied per sub-ray: specular / wet return, glass (through), absorber (no return), scattered light and window
    contamination (premium.mix per sub-ray)); reflectance = mean over returning sub-rays of albedo x cos; noise
    sigma_zone x z, x sqrt(1 + LEVEL^2) under the noise fault (the legacy fault's ratio); sunlight: the datasheet's 5 klx
    figures (noise and maximum range); invalid when the range exceeds the maximum range for its reflectance, or when fewer
    than 10% of its sub-rays return; interference: whole zone rows offset (premium's stripe model on the zone rows)."""

    def __init__(self, fault, cams, f0, f1, light="dark"):
        self.fault, self.cams, self.f0, self.f1, self.held = fault, cams, f0, f1, {}
        self.light = light                                # scene ambient light: dark, or 5klx on every zone

    def frame(self, k, tr, z, stripes):
        """-> zone values {cam}, valid {cam}, camera A's fault-affected zones (the fault moves the zone's noise-free
        value by more than 50 mm, or the zone is invalid only because of the fault; noise / sunlight: every zone the
        fault reaches; interference: rows offset by more than 50 mm)."""
        pc, scene = self.fault["per_cam"], self.fault["scene"]
        act = self.f0 <= k < self.f1
        on = lambda c, what: act and pc.get(c) == what
        bright = act and "scatter" in pc.values()
        m, valid = {}, {}
        aff = np.zeros(tr["A"]["zdepth"].shape, bool)
        for c in self.cams:
            tv = dict(tr[c]); tv["depth"] = tr[c]["tof_depth"]
            r, cs, al = P.signal(tv, on(c, "specular") or on(c, "wet"), bright)
            A = T.amplitude(r, cs, al)
            rm, _ = P.mix(r, A, tv["obj"], on(c, "scatter"), on(c, "contam"))
            ret = ~(tr[c]["absorb"] & act & (scene == "absorber"))
            n_ret = zmean(ret.astype(float))
            rz = zmean(np.where(ret, rm, 0.0)) / np.maximum(n_ret, 1e-9)
            rho = zmean(np.where(ret, al * cs, 0.0)) / np.maximum(n_ret, 1e-9)
            amb = on(c, "sun") or on(c, "sun_all")
            amb_z = np.full((ZN, ZN), self.light == "5klx")
            if amb:
                amb_z = amb_z | (np.ones((ZN, ZN), bool) if on(c, "sun_all") else np.tile(np.arange(ZN) >= ZN // 2, (ZN, 1)))
            sig = np.where(amb_z, sigma_zone(rz, rho, True), sigma_zone(rz, rho, False))
            if on(c, "noise"):
                sig = sig * math.sqrt(1 + LEVEL ** 2)
            mc = rz + sig * z[c]
            if on(c, "interf"):
                mc = mc + stripes[c][0]
            mr = np.where(amb_z, max_range(rho, True, CORNER_Z), max_range(rho, False, CORNER_Z))
            ok = (rz <= mr) & (n_ret >= 0.1) & (mc >= R_MIN)
            mc = np.clip(mc, R_MIN, R_MAX)
            if pc.get(c) == "internal":
                if k == self.f0 - 1:
                    self.held[c] = (mc, ok)
                if act:
                    mc, ok = self.held[c]
            if c == "A" and act and (pc.get("A") or scene in ("glass", "absorber")):
                kA = pc.get("A")
                truth = tr["A"]["zdepth"]
                if kA in ("noise", "sun_all", "sun"):
                    aff = np.broadcast_to(amb_z if kA != "noise" else np.ones((ZN, ZN), bool), aff.shape).copy()
                elif kA == "interf":
                    aff = (stripes["A"][1] & (np.abs(stripes["A"][2]) > SAFE))[:, :, None] & np.ones((1, 1, ZN), bool)
                elif kA == "internal":
                    aff = (np.abs(mc - truth) > SAFE) | ~ok
                else:                                            # specular, wet, scatter, contam; glass, absorber
                    ok_h = rz <= mr
                    aff = (np.abs(rz - truth) > SAFE) | (~ok_h & (truth <= mr))
            m[c], valid[c] = mc, ok
        return m, valid, aff


def zone_reproject(val, ok, pose_c, pose_a):
    """Zone values of another sensor into A's zone grid: each valid zone's centre ray at its range, projected with A's
    pose to the nearest zone, nearest point wins; A-grid zones hit by no point are invalid. -> value, valid."""
    pos0, yaw0, pit0 = pose_c
    pos1, yaw1, pit1 = pose_a
    B = val.shape[0]
    d0 = np.einsum("bij,hwj->bhwi", T.rot(yaw0, pit0), DIRS_ZC)
    p = pos0[:, None, None, :] + val[..., None] * d0
    q = np.einsum("bji,bhwj->bhwi", T.rot(yaw1, pit1), p - pos1[:, None, None, :])
    x = q[..., 0]
    xs = np.where(x > 0.05, x, 1.0)
    u = np.rint(-q[..., 1] / xs * ZF + ZN / 2 - 0.5).astype(int)
    v = np.rint(-q[..., 2] / xs * ZF + ZN / 2 - 0.5).astype(int)
    keep = ok & (x > 0.05) & (u >= 0) & (u < ZN) & (v >= 0) & (v < ZN)
    r = np.linalg.norm(q, axis=-1)
    idx = ((np.arange(B)[:, None, None] * ZN + v) * ZN + u)[keep]
    order = np.argsort(-r[keep])
    out = np.full(B * ZN * ZN, np.nan)
    out[idx[order]] = r[keep][order]
    out = out.reshape(B, ZN, ZN)
    return out, np.isfinite(out)


def zone_view(m, ok, pose_est, offs):
    """-> values in A's zone grid (invalid: A's value, or 0 where A is invalid too), valid masks (A's own validity for A)."""
    pe, ye, pie = pose_est
    out, valid = {"A": m["A"]}, {"A": ok["A"]}
    for c, off in offs.items():
        if c == "A":
            continue
        pose_c = (np.stack([cam_pose(pe[i], ye[i], pie[i], off) for i in range(len(ye))]), ye, pie)
        r, vk = zone_reproject(m[c], ok[c], pose_c, pose_est)
        out[c] = np.where(vk, r, m["A"]); valid[c] = vk
    return out, valid


# --- sonar ----------------------------------------------------------------------------------------------------------------
SONAR = dict(sigma=0.01, r_min=0.02, r_max=4.0, fps=15.0, temp_coef=0.0017, temp_offset=-10.0, steep_gap=0.5,
             xtalk_p=0.3, grid_deg=0.5)
THETAS = (15, 30)                                   # total cone angle, deg


def _cone_dirs(theta_deg):
    s = np.arange(-theta_deg / 2, theta_deg / 2 + 1e-9, SONAR["grid_deg"])
    a, b = np.meshgrid(np.radians(s), np.radians(s))
    keep = np.hypot(a, b) <= math.radians(theta_deg / 2) + 1e-12
    d = np.stack([np.ones_like(a), -np.tan(a), -np.tan(b)], -1)[keep]
    return (d / np.linalg.norm(d, axis=-1, keepdims=True))[None]             # (1, n, 3): render_dirs' (h, w, 3)


CONE_DIRS = {th: _cone_dirs(th) for th in THETAS}


def sonar_truth(t, variants, row_var, fault, scene="room", geom=(0.0, 0.0), active=True):
    """Per trial and cone angle: the true nearest surface in the cone (from camera A's position, along A's optical axis;
    glass and absorber panels are acoustically hard; the wet patch is floor / table) and the steep-surface reading
    (nearest surface at least steep_gap beyond it; r_max if none)."""
    return sonar_truth_axes(t, variants, row_var, fault, {th: (0.0, th) for th in THETAS}, scene, geom, active)


def sonar_read(st, fault, act, zs, u_x, u_r, corrected):
    """One sonar reading per trial. st: sonar_truth for one cone angle; zs, u_x, u_r: the frame's draws."""
    kind = fault["scene"] if act else None
    r = st["near"].copy()
    if kind == "soft":
        r = np.full(r.shape, np.inf)                               # no echo
    elif kind == "steep":
        r = st["steep"].copy()
    scale = 1.0 if corrected else 1.0 / (1.0 + SONAR["temp_coef"] * SONAR["temp_offset"])
    meas = r * scale + SONAR["sigma"] * zs
    if kind == "xtalk":
        meas = np.where(u_x < SONAR["xtalk_p"], SONAR["r_min"] + u_r * (st["near"] - SONAR["r_min"]), meas)
    return np.where(np.isfinite(meas), np.clip(meas, SONAR["r_min"], SONAR["r_max"]), SONAR["r_max"])


def _rz(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])


def _ry_up(deg):
    """Rotation in the camera frame (x forward, z up) that tilts the forward axis up by deg."""
    a = math.radians(deg)
    return np.array([[math.cos(a), 0.0, -math.sin(a)], [0.0, 1.0, 0.0], [math.sin(a), 0.0, math.cos(a)]])


def sonar_truth_axes(t, variants, row_var, fault, axes, scene="room", geom=(0.0, 0.0), active=True):
    """sonar_truth for sonars at A's position (raised by geom[0] m) with their axes turned by yaw_off deg (left positive)
    and tilted up by geom[1] deg from A's optical axis. axes: {name: (yaw_off_deg, theta_deg)}.
    -> {name: dict(near, steep)} per trial."""
    pos, yaw, pitch = scene_pose(scene, t)
    pos = pos + np.array([0.0, 0.0, geom[0]])
    kind = fault["scene"]
    ovh = kind in ("overhang", "overhang_glass")
    if not active and kind in ("glass", "absorber", "overhang_glass"):
        kind = "overhang" if ovh else None
    out = {nm: dict(near=[], steep=[]) for nm in axes}
    Rc = T.rot(np.array([yaw]), np.array([pitch]))[0]
    gl, ab = (GLASS, ABSORBER) if scene == "room" else (DK.GLASS, DK.ABSORBER)
    for v in variants:
        if scene == "room":
            boxes = G.boxes_at("moving", v, t)
        else:
            sc = DK.layout(v, t)
        for nm, (yo, th) in axes.items():
            dirs = np.einsum("ij,hwj->hwi", _rz(yo) @ _ry_up(geom[1]), CONE_DIRS[th])
            dw = np.einsum("ij,hwj->hwi", Rc, dirs)[None]
            if scene == "room":
                d, *_ = render_dirs(pos[None], np.array([yaw]), np.array([pitch]), dirs, boxes)
            else:
                d = DK.cast(np.broadcast_to(pos, dw.shape), dw, *sc)[0]
            if kind == "glass":
                d = np.minimum(d, plane_hit(pos[None], dw, pos, yaw, gl)[0])
            if kind == "absorber":
                d = np.minimum(d, plane_hit(pos[None], dw, pos, yaw, ab)[0])
            if ovh:
                anchor = pos - np.array([0.0, 0.0, geom[0]])               # robot-relative objects: from A's pose
                d = np.minimum(d, plane_hit(pos[None], dw, anchor, yaw, DK.MONITOR)[0])
            if kind == "overhang_glass":
                d = np.minimum(d, plane_hit(pos[None], dw, pos - np.array([0.0, 0.0, geom[0]]), yaw, DK.GLASS_BEHIND)[0])
            d = d.ravel()
            near = float(d.min())
            far = d[d > near + SONAR["steep_gap"]]
            out[nm]["near"].append(near); out[nm]["steep"].append(float(far.min()) if far.size else SONAR["r_max"])
    return {nm: {k: np.array(x)[row_var] for k, x in dd.items()} for nm, dd in out.items()}


def cone_mask_axis(mode, yaw_off, theta, pitch_up=0.0):
    """Output cells whose centre ray lies within theta / 2 of a sonar axis turned yaw_off deg (left) and tilted pitch_up
    deg (up) from A's optical axis (directions only; the sonar's 2 cm height offset is ignored for the mask)."""
    d = T.DIRS_CAM if mode == "legacy" else DIRS_ZC
    ax = (_rz(yaw_off) @ _ry_up(pitch_up))[:, 0]
    return np.degrees(np.arccos(np.clip(d @ ax, -1, 1))) <= theta / 2


def cone_mask(mode, theta):
    """Output cells (legacy pixels / zone8 zones) whose centre ray lies within theta / 2 of A's optical axis."""
    d = T.DIRS_CAM if mode == "legacy" else DIRS_ZC
    return np.degrees(np.arccos(np.clip(d[..., 0], -1, 1))) <= theta / 2


def nearest_in_cone(mode, val, ok, mask):
    """ToF's nearest reading in the cone: legacy, the minimum over valid cone pixels of the 3 x 3 median-filtered image
    (cells without output enter the filter as +inf; the filter removes single-pixel noise, keeps objects of 2 px and
    more); zone8, the minimum over valid cone zones. -> (Tc,) (inf where nothing valid)."""
    if mode == "zone8":
        return np.where(ok & mask[None], val, np.inf).min((1, 2))
    filled = np.where(ok, val, np.inf)
    med = ndimage.median_filter(filled, size=(1, 3, 3), mode="nearest")
    return np.where(ok & mask[None], med, np.inf).min((1, 2))


# --- estimators and arbiters ---------------------------------------------------------------------------------------------

def ls_variances(d, cams):
    """Least-squares error variances from all pairwise mean squared differences d[(X, Y)] (independent errors:
    d_XY = v_X + v_Y): v_X = (S_X - D / (N - 1)) / (N - 2), S_X the sum of X's pairs, D the sum of all pairs.
    For N = 3 this is triple collocation. Floored at 1e-6 (blackbox.TripleCollocation)."""
    N = len(cams)
    Dsum = sum(d.values())
    out = {}
    for c in cams:
        Sx = sum(v for (a, b), v in d.items() if c in (a, b))
        out[c] = np.maximum((Sx - Dsum / (N - 1)) / (N - 2), 1e-6)
    return out


def pairs(cams):
    return [(cams[i], cams[j]) for i in range(len(cams)) for j in range(i + 1, len(cams))]


class PairEWMA:
    """Legacy: the frozen estimator (tof_twosensor.Agreement._update: per 8 x 8-pixel region, winsorized EWMA) for every
    pair of cameras."""

    def __init__(self, cams):
        self.cams, self.ag = list(cams), S.Agreement()

    def step(self, m):
        return {(a, b): self.ag._update(a + b, m[a] - m[b]) for a, b in pairs(self.cams)}


def switch_rule(v, k, cams, need=None):
    """A region switches when v_A > k * v_X for at least `need` of the other cameras (default: all of them, the frozen
    rule's generalisation 'worse than all'; Study F's primary arbiter-4: need = 2 of 3)."""
    others = [c for c in cams if c != "A"]
    need = len(others) if need is None else need
    return sum((v["A"] > k * v[c]).astype(int) for c in others) >= need


def ratio_stat(v, cams, need=None):
    """The calibration statistic matching switch_rule: the need-th largest of v_A / v_X over the other cameras (need =
    all: the minimum, the frozen rule's)."""
    others = [c for c in cams if c != "A"]
    need = len(others) if need is None else need
    r = np.sort(np.stack([v["A"] / v[c] for c in others]), 0)[::-1]
    return r[need - 1]


def arbiter_n(m, valid, v, k, cams, need=None):
    """Generalised frozen rule (switch_rule); switched pixels output the inverse-variance fusion of the cameras valid
    there (blackbox2.fuse_valid over N cameras); else A. -> output, switched regions."""
    sw = switch_rule(v, k, cams, need)
    up = F.untile if v["A"].shape[-2:] == (NY, NX) else (lambda x: x)
    prec = {c: np.where(valid[c], up(1 / v[c]), 0.0) for c in cams}
    ps = sum(prec.values())
    fused = sum(prec[c] * m[c] for c in cams) / np.where(ps > 0, ps, 1.0)
    swp = up(sw.astype(float)) > 0
    return np.where(swp & (ps > 0), fused, m["A"]), sw


# zone8 decision sizes: (name, region size in zones, window in frames)
ZONE_ARB = [("whole", 8, 1), ("quadrant", 4, 1), ("block2", 2, 1), ("zone-W5", 1, 5), ("zone-W15", 1, 15), ("zone-W30", 1, 30)]
ZONE_PRIMARY = "quadrant"


class ZoneWindow:
    """zone8: per decision region (size x size zones) and pair, the mean over the last W frames of the mean over the
    region's zones valid in both of (X - Y)^2. A region with no valid pair sample has no estimate (nan: no switch)."""

    def __init__(self, cams, size, W):
        self.cams, self.size, self.W = list(cams), size, W
        self.buf = {p: [] for p in pairs(self.cams)}

    def step(self, m, valid):
        s, n = self.size, ZN // self.size
        d = {}
        for a, b in pairs(self.cams):
            both = valid[a] & valid[b]
            e2 = np.where(both, (m[a] - m[b]) ** 2, 0.0)
            ssum = e2.reshape(-1, n, s, n, s).sum((2, 4)); cnt = both.reshape(-1, n, s, n, s).sum((2, 4))
            self.buf[(a, b)].append((ssum, cnt))
            if len(self.buf[(a, b)]) > self.W:
                self.buf[(a, b)].pop(0)
            S_ = sum(x[0] for x in self.buf[(a, b)]); C_ = sum(x[1] for x in self.buf[(a, b)])
            d[(a, b)] = np.where(C_ > 0, S_ / np.maximum(C_, 1), np.nan)
        return d


def zone_arbiter(m, valid, d, k, cams, size, need=None):
    """zone8 arbiter: the generalised rule per region; regions with no estimate do not switch. Output invalid where no
    camera with a positive weight is valid (unswitched: where A is invalid). -> output, output valid, switched regions."""
    v = ls_variances({p: np.nan_to_num(x, nan=0.0) for p, x in d.items()}, cams)
    have = np.all([np.isfinite(x) for x in d.values()], 0)
    sw = have & switch_rule(v, k, cams, need)
    rep = lambda x: np.repeat(np.repeat(x, size, -2), size, -1)
    prec = {c: np.where(valid[c], rep(1 / v[c]), 0.0) for c in cams}
    ps = sum(prec.values())
    fused = sum(prec[c] * m[c] for c in cams) / np.where(ps > 0, ps, 1.0)
    swz = rep(sw)
    out = np.where(swz, fused, m["A"])
    ok = np.where(swz, ps > 0, valid["A"])
    return out, ok, sw


def vote_n(vals, valid, tol, need):
    """Median of the valid cameras, used where at least `need` valid cameras lie within tol of that median
    (vote-3: need 2, the 2-of-3 median of validity.vote; vote-4: need 3). -> value, usable."""
    V = np.stack([np.where(v, x, np.nan) for x, v in zip(vals, valid)])
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(V, 0)
    close = sum((v & (np.abs(x - med) <= tol)).astype(int) for x, v in zip(vals, valid))
    use = close >= need
    return np.where(use, med, 0.0), use


def fix_inf(x):
    """Thresholds read back from JSON: harness.report.save writes non-finite floats as strings ('inf')."""
    if isinstance(x, dict):
        return {k: fix_inf(v) for k, v in x.items()}
    if isinstance(x, str) and x in ("inf", "-inf", "nan"):
        return float(x)
    return x


# --- calibration: the frozen rule ----------------------------------------------------------------------------------------

def k_from_ratios(ratios, q=0.99):
    """k = the q quantile over frames of the per-frame maximum over regions of min_X(v_A / v_X) (zone8: over the frames
    with at least one decidable region; inf, i.e. never switch, if there is none)."""
    r = np.concatenate(ratios) if len(ratios) else np.array([])
    return float(np.quantile(r, q)) if r.size else float("inf")


def min_ratio(v, cams):
    return np.min([v["A"] / v[c] for c in cams if c != "A"], 0)


# --- correlated triple collocation (docs/ctc_reference.md: Gonzalez-Gambau et al. 2020, Eq. 6-8, with the s23' correction) --

def ctc(x1, x2, x3):
    """x1, x2: the error-correlated pair; x3: independent; arrays (..., n) (population covariances over the last axis).
    -> var_d1, var_d2, var_d3, phi12, resolvable (False where D <= 1e-12 max(s1, s2): the pair's errors are
    indistinguishable; the estimates there are nan)."""
    m1, m2, m3 = (x - x.mean(-1, keepdims=True) for x in (x1, x2, x3))
    s1, s2, s3 = (m1 * m1).mean(-1), (m2 * m2).mean(-1), (m3 * m3).mean(-1)
    s12, s13, s23 = (m1 * m2).mean(-1), (m1 * m3).mean(-1), (m2 * m3).mean(-1)
    D = s1 + s2 - 2 * s12
    ok = D > 1e-12 * np.maximum(s1, s2)
    Ds = np.where(ok, D, 1.0)
    u, v = (s2 - s12) / Ds, (s1 - s12) / Ds
    s1p = D
    s2p = u * u * s1 + v * v * s2 + 2 * u * v * s12
    s23p = u * s13 + v * s23
    nan = lambda x: np.where(ok, x, np.nan)
    return (nan(v * v * s1p + s2p - s23p), nan(u * u * s1p + s2p - s23p), nan(s3 - s23p), nan(-u * v * s1p + s2p - s23p), ok)


# --- witness-3d (the second witness arm) -----------------------------------------------------------------------------------

def cell_dirs(mode):
    """Unit directions of the output cells in the camera frame: legacy pixels / zone8 zone centres, flattened."""
    return (T.DIRS_CAM if mode == "legacy" else DIRS_ZC).reshape(-1, 3)


def witness3d(mode, m_raw, ok_raw, offs, pose_est, s_read, sonar_dz, sonar_axis, theta, tau, robot_top):
    """Each ToF cell's 3D point (its direction, the sensor's offset, the measured range), in camera A's frame. A point is
    inside the sonar cone when the angle between (point - sonar position) and the sonar axis is <= theta / 2; it matches
    when its distance from the sonar agrees with the reading within tau as a fraction of the reading. Per trial:
      match, all matched points above robot_top (world z)  -> overhang, no flag
      match, some matched point at or below robot_top      -> agreement, no flag
      no inside point matches                              -> flag (possible optical common-mode fault)
    -> flag (Tc,), status (Tc,) 0 agreement / 1 overhang / 2 no match, best relative mismatch (Tc,) (inf: no point)."""
    pe, ye, pie = pose_est
    Rc = T.rot(ye, pie)                                        # (Tc, 3, 3), camera -> world
    dirs = cell_dirs(mode)
    s_pos = np.array([0.0, 0.0, sonar_dz])
    ax = sonar_axis / np.linalg.norm(sonar_axis)
    cos_half = math.cos(math.radians(theta / 2))
    best = np.full(len(ye), np.inf)
    any_m = np.zeros(len(ye), bool)
    low_m = np.zeros(len(ye), bool)
    for c, off in offs.items():
        r = m_raw[c].reshape(len(ye), -1)
        ok = np.broadcast_to(ok_raw[c], m_raw[c].shape).reshape(len(ye), -1)
        P = off[None, None, :] + r[..., None] * dirs[None]      # (Tc, N, 3) in A's camera frame
        v = P - s_pos
        dist = np.linalg.norm(v, axis=-1)
        inside = ok & ((v @ ax) >= cos_half * dist)
        rel = np.abs(dist - s_read[:, None]) / s_read[:, None]
        best = np.minimum(best, np.where(inside, rel, np.inf).min(-1))
        match = inside & (rel <= tau)
        zw = pe[:, None, 2] + np.einsum("bj,bnj->bn", Rc[:, 2, :], P)
        any_m |= match.any(-1)
        low_m |= (match & (zw <= robot_top)).any(-1)
    status = np.where(~any_m, 2, np.where(low_m, 0, 1))
    return status == 2, status, best


def sonar_axis_camera(yaw_off=0.0, pitch_up=0.0):
    """A sonar's axis in camera A's frame."""
    return (_rz(yaw_off) @ _ry_up(pitch_up))[:, 0]
