"""AF-BB premium-sensor comparison (criteria/premium.yaml): can three inexpensive depth cameras running the frozen
arbiter match or beat a documented safety-rated ToF camera on fault tolerance, using only their raw agreement?

Arms (all on one 30 Hz frame clock, 64 x 48 pixels, in camera A's view; the platform moves at the earlier studies'
speed):
  premium-single      one premium camera P1 (at A's pose) with its safety map; flagged pixels are withheld; a
                      camera-level error (contamination, internal fault) stops the system
  premium-dual-f*     P1 and P2 (5 cm left, B's pose; P2 reprojected into P1's view as B is); a pixel is output (the
                      mean of the two) only if both mark it valid and they agree within 50 mm; a camera-level error on
                      either camera stops the system. f = the fraction of interference stripes the safety map catches
                      (0, 0.5, 1); the three variants differ only in the interference condition
  cheap-arbiter       cameras A, B, C (the current noise model, no confidence output) with the frozen arbiter
                      (gate.arbiter) and change-triggered CNN scheduling (REPORT_ARBITER.md)
  cheap-arbiter-raw   the arbiter's fused depth before the CNN (context: the premium outputs raw depth)
  cheap-A-only        camera A alone with the CNN (context)
Premium model parameters, their sources and every modelling assumption: criteria/premium.yaml.

Run:  python3 -m usecases.premium --characterise        (noise in mm, fault magnitudes; model properties only)
      python3 -m usecases.premium --calibrate           (the frozen arbiter calibration on the 30 Hz clock)
      python3 -m usecases.premium --run --jobs i:cond,...
      python3 -m usecases.premium --combine
      --dry (with --trials, --cnn-override): smoke test; prints timing only, saves nothing.
"""

import json
import math
import os
import sys
import time
import warnings

import numpy as np
import torch
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402

H, W, NY, NX = G.H, G.W, G.NY, G.NX
CHEAP = ("A", "B", "C")
CHAIR = S.CHAIR

# --- clock ---------------------------------------------------------------------------------------------------------
FPS = 30.0
MS_PER_FRAME = 1000.0 / FPS
N_FR = 60                                   # 2 s at 30 Hz
F0, F1 = 15, 45                             # fault frames [15, 45): 1 s; all metrics over these frames
T_START = 10.0                              # path time (earlier studies' 10 Hz frame units) at frame 0


def path_t(k):
    """Frame k at 30 Hz -> path time in the earlier studies' 10 Hz frame units (same platform speed)."""
    return T_START + k / 3.0


# --- premium model (criteria/premium.yaml, parameters) -----------------------------------------------------------
P_SIG_2M_BRIGHT = 0.002                     # m, 1 sigma, bright surface at 2 m
P_SIG_2M_DARK = 0.012                       # m, 1 sigma, 4% remission at 2 m
P_SIG_8M = 0.005                            # m, 1 sigma, at 8 m (bright)
RHO_BRIGHT, RHO_DARK = 0.9, 0.04            # remission of "bright" (assumption) and "dark"
P_EXP_R = math.log(P_SIG_8M / P_SIG_2M_BRIGHT) / math.log(8.0 / 2.0)
P_EXP_RHO = math.log(P_SIG_2M_DARK / P_SIG_2M_BRIGHT) / math.log(RHO_BRIGHT / RHO_DARK)
P_SYS_2M, P_SYS_8M = 0.020, 0.040           # m, systematic error bound
P_RESPONSE_MS = 64.0
P_RESPONSE_FR = int(math.ceil(P_RESPONSE_MS / MS_PER_FRAME))     # 2 frames
P_MIN_RANGE = 0.2                           # m
P_ISO_THR = 0.05                            # m, "disagrees with a neighbour"
P_ISO_MIN = 3                               # of 4 neighbours
P_UNDER_SIG = 0.05 / 3                      # m: under-exposed when the modelled 1 sigma exceeds safety accuracy / 3
P_OVER_SIGNAL = 1.0 / P_MIN_RANGE ** 2      # remission / range^2 above a 100% target at the minimum range
DUAL_AGREE = 0.05                           # m
DUAL_F = (0.0, 0.5, 1.0)
SAFE_ACC = 0.05                             # m: silent error threshold

# --- faults ----------------------------------------------------------------------------------------------------------
LEVEL = G.LEVEL                             # 16: silent noise and sunlight level, as in the earlier studies
SPEC_PATCH = ((1.7, 2.9), (1.9, 3.1))       # wet floor patch, world x and y (m)
R_SPEC = 0.5                                # specular reflectance of the wet patch
R_BRIGHT = 30.0                             # retroreflective marking on the moving obstacle: x diffuse return
SCAT_GAMMA, SCAT_R0, SCAT_RMAX = 0.02, 2.0, 7   # scattered fraction of a bright pixel's return, e-fold (px), radius
CONTAM_TAU, CONTAM_WIN = 0.5, 0.05          # window transmission (amplitude) and window return (amplitude units)
INTERF_P_ROW, INTERF_SIG = 0.1, 0.2         # stripe probability per row per frame, stripe offset std (m)

# condition -> (fault kind, scope); scope "ind": camera A and P1 only; "cm": every camera of every arm;
# "multi": every camera of the multi-camera arms (A, B, C; the dual's P1 and P2), not premium-single's P1
CONDS = {
    "healthy": (None, None),
    "noise_ind": ("noise", "ind"),
    "noise_ind_rel": ("noise_rel", "ind"),
    "noise_cm": ("noise", "cm"),
    "specular_ind": ("specular", "ind"),
    "specular_cm": ("specular", "cm"),
    "scatter_ind": ("scatter", "ind"),
    "scatter_cm": ("scatter", "cm"),
    "sun_ind": ("sun", "ind"),
    "sun_cm": ("sun", "cm"),
    "contamination": ("contam", "ind"),
    "internal": ("internal", "ind"),
    "interference": ("interf", "multi"),
}
FAULTED = [c for c in CONDS if c != "healthy"]
P1_CONDS = ["noise_ind", "specular_ind", "scatter_ind"]
P2_CONDS = ["contamination", "internal"]
P4_CONDS = ["noise_cm", "specular_cm", "scatter_cm", "sun_cm"]
CAMLEVEL = ("contam", "internal")

DUALS = [f"premium-dual-f{int(round(100 * f))}" for f in DUAL_F]
PREMIUM = ["premium-single"] + DUALS
CHEAP_ARMS = ["cheap-arbiter", "cheap-arbiter-raw", "cheap-A-only"]
ARMS = PREMIUM + CHEAP_ARMS
CNN_ARMS = ("cheap-arbiter", "cheap-A-only")
P_CRIT = os.path.join(ROOT, "criteria", "premium.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "premium_calibration.json")
CHAR_FILE = os.path.join(RES, "premium_characterisation.json")


def faulted_cams(cond):
    kind, scope = CONDS[cond]
    if kind is None:
        return set()
    if scope == "ind":
        return {"A", "P1", "P1d"}
    if scope == "cm":
        return {"A", "B", "C", "P1", "P1d", "P2"}
    return {"A", "B", "C", "P1d", "P2"}


# --- premium noise and safety map ------------------------------------------------------------------------------------

def premium_sigma(r, rho):
    """1 sigma of the premium camera at range r (m) and remission rho: a power law through the three documented points
    (2 mm bright at 2 m, 12 mm at 4% at 2 m, 5 mm at 8 m), capped like the cheap model."""
    rr = np.maximum(r, 0.1)
    return np.minimum(P_SIG_2M_BRIGHT * (rr / 2.0) ** P_EXP_R * (RHO_BRIGHT / np.maximum(rho, 1e-6)) ** P_EXP_RHO, T.SIGMA_CAP)


def premium_sys_bound(r):
    """Systematic error bound: 20 mm up to 2 m, linear to 40 mm at 8 m (and beyond)."""
    return P_SYS_2M + (P_SYS_8M - P_SYS_2M) * np.clip((r - 2.0) / 6.0, 0.0, 1.0)


def isolated(z):
    """Pixels that differ by more than P_ISO_THR from at least P_ISO_MIN of their 4 neighbours (outside the image:
    agreeing)."""
    n = np.zeros(z.shape, int)
    d = np.abs(np.diff(z, axis=-1)) > P_ISO_THR
    n[..., :, 1:] += d; n[..., :, :-1] += d
    d = np.abs(np.diff(z, axis=-2)) > P_ISO_THR
    n[..., 1:, :] += d; n[..., :-1, :] += d
    return n >= P_ISO_MIN


# --- scene: truths, specular returns, scattered light --------------------------------------------------------------

def cast(o, d, boxes):
    """Ray cast from origins o (N, 3) inside the room along unit directions d (N, 3), as tof.render. -> range, cos, albedo."""
    room = T.ROOM
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1 = (room[0] - o) * inv
    t2 = (room[1] - o) * inv
    tfar = np.maximum(t1, t2)
    axis = np.argmin(tfar, -1)
    t = np.min(tfar, -1)
    hit_max = np.take_along_axis(t2 >= t1, axis[..., None], -1)[..., 0]
    alb = np.where(axis == 2, np.where(hit_max, T.ROOM_ALB["ceiling"], T.ROOM_ALB["floor"]), T.ROOM_ALB["wall"])
    for bmin, bmax, a in boxes:
        b1 = (np.array(bmin) - o) * inv
        b2 = (np.array(bmax) - o) * inv
        tn = np.minimum(b1, b2)
        tf = np.maximum(b1, b2)
        tnear = tn.max(-1)
        hit = (tnear <= tf.min(-1)) & (tnear > 1e-6) & (tnear < t)
        ax = np.argmax(tn, -1)
        t = np.where(hit, tnear, t)
        axis = np.where(hit, ax, axis)
        alb = np.where(hit, a, alb)
    dn = np.take_along_axis(d, axis[..., None], -1)[..., 0]
    return t, np.clip(np.abs(dn), 0.05, 1.0), alb


def specular(pos, yaw, pitch, depth, boxes):
    """For one camera pose and its render (H, W): pixels whose ray hits the wet floor patch, and the specular return
    there (range = camera -> floor -> reflected surface, the reflected surface's cos and albedo)."""
    dirs = np.einsum("ij,hwj->hwi", T.rot(np.array([yaw]), np.array([pitch]))[0], T.DIRS_CAM)
    p = pos[None, None, :] + depth[..., None] * dirs
    (x0, x1), (y0, y1) = SPEC_PATCH
    patch = (np.abs(p[..., 2]) < 1e-6) & (p[..., 0] >= x0) & (p[..., 0] <= x1) & (p[..., 1] >= y0) & (p[..., 1] <= y1)
    r2 = np.zeros((H, W)); c2 = np.ones((H, W)); a2 = np.zeros((H, W))
    if patch.any():
        d2 = dirs[patch] * np.array([1.0, 1.0, -1.0])
        o2 = p[patch] + 1e-4 * d2
        t, c, a = cast(o2, d2, boxes)
        r2[patch], c2[patch], a2[patch] = depth[patch] + t, c, a
    return patch, r2, c2, a2


def truths_at(t, variants, row_var, spec_cams):
    """-> {cam: dict(depth, cos, alb, obj[, patch, r_spec, cos_spec, alb_spec])} per trial for A, B, C at path time t
    (P1 shares A's view, P2 B's)."""
    pos, yaw, pitch = F.path_pose(t)
    out = {}
    for c in CHEAP:
        p = X.cam_pose(pos, yaw, pitch, c)
        rows = []
        for v in variants:
            boxes = G.boxes_at("moving", v, t)
            d, cs, al, ob = (x[0] for x in T.render(p[None], np.array([yaw]), np.array([pitch]), boxes=boxes))
            sp = specular(p, yaw, pitch, d, boxes) if c in spec_cams else None
            rows.append((d, cs, al, ob) + (sp if sp else ()))
        keys = ["depth", "cos", "alb", "obj"] + (["patch", "r_spec", "cos_spec", "alb_spec"] if c in spec_cams else [])
        out[c] = {k: np.stack([r[j] for r in rows])[row_var] for j, k in enumerate(keys)}
    return out


def scatter_kernel():
    yy, xx = np.mgrid[-SCAT_RMAX:SCAT_RMAX + 1, -SCAT_RMAX:SCAT_RMAX + 1]
    rr = np.hypot(yy, xx)
    g = np.where((rr > 0) & (rr <= SCAT_RMAX), np.exp(-rr / SCAT_R0), 0.0)
    return (SCAT_GAMMA * g / g.sum())[None]


KERNEL = scatter_kernel()


# --- one camera ------------------------------------------------------------------------------------------------------

def signal(tr, spec_on, bright_on):
    """Range, cos, albedo of the return a camera receives (the specular return on the patch if spec_on; the moving
    obstacle's albedo x R_BRIGHT if bright_on)."""
    r, cs, al = tr["depth"], tr["cos"], tr["alb"]
    if spec_on:
        p = tr["patch"]
        r = np.where(p, tr["r_spec"], r); cs = np.where(p, tr["cos_spec"], cs); al = np.where(p, R_SPEC * tr["alb_spec"], al)
    if bright_on:
        al = np.where(tr["obj"] == CHAIR, al * R_BRIGHT, al)
    return r, cs, al


def mix(r, A, obj, scatter_on, contam_on):
    """Scattered light from the bright obstacle and/or a contaminated window. -> received range, total amplitude."""
    if not (scatter_on or contam_on):
        return r, A
    sig = A * (CONTAM_TAU if contam_on else 1.0)
    stray = np.zeros_like(A); stray_r = np.zeros_like(A)
    if scatter_on:
        ab = np.where(obj == CHAIR, sig, 0.0)
        stray = ndimage.convolve(ab, KERNEL, mode="constant")
        stray_r = ndimage.convolve(ab * r, KERNEL, mode="constant")
    if contam_on:
        stray = stray + CONTAM_WIN                      # window return at range 0
    tot = sig + stray
    return (sig * r + stray_r) / tot, tot


def sense(kind, r, cs, al, obj, z, *, base=1.0, sun=0.0, sun_reg=None, noise_abs=None, noise_rel=0.0,
          scatter_on=False, contam_on=False, bias=None, stripes=None):
    """One camera's measured depth. kind 'cheap' (X.sense_cam's model; equal to it when nothing below is on) or
    'premium'. -> measured, std, dict(r_mix, A_tot, sigma_p)."""
    A = T.amplitude(r, cs, al)
    rm, At = mix(r, A, obj, scatter_on, contam_on)
    sun_reg = S.REGION["none"] if sun_reg is None else sun_reg
    amb = np.where(sun_reg, sun ** 2, 0.0)
    silent = np.zeros((H, W))[None] if noise_abs is None else noise_abs
    t_sun = (T.K_N * np.sqrt(amb) / np.maximum(At, 1e-6)) ** 2
    t_sil = (silent * T.K_N / np.maximum(At, 1e-6)) ** 2
    if kind == "cheap":                                  # blackbox.sense_cam's expression, term for term
        std = np.sqrt((base * T.noise_std(At)) ** 2 + t_sun + t_sil)
        sp = None
    else:
        sp = premium_sigma(rm, At * np.maximum(rm, 0.1) ** 2 / T.A0)
        std = np.sqrt(sp ** 2 + t_sun + t_sil + (noise_rel * sp) ** 2)
    mu = rm
    if bias is not None:
        mu = mu + bias[:, None, None] * premium_sys_bound(rm)
    if stripes is not None:
        mu = mu + stripes
    return np.clip(mu + std * z, 0.05, F.DEPTH_MAX), std, dict(r_mix=rm, A_tot=At, sigma_p=sp)


def safety_map(meas, info, sun_on, sun_reg, caught_rows=None):
    """Premium per-pixel invalid flags (visible faults): ambient above 10 klx (the sunlit region), under-exposure,
    over-exposure, isolated pixels, range below 200 mm; interference stripes the diagnostics catch."""
    inv = (info["sigma_p"] > P_UNDER_SIG) | (info["A_tot"] / T.A0 > P_OVER_SIGNAL) | (meas < P_MIN_RANGE) | isolated(meas)
    if sun_on:
        inv = inv | sun_reg[None]
    if caught_rows is not None:
        inv = inv | caught_rows[:, :, None]
    return inv


# --- one frame -------------------------------------------------------------------------------------------------------

class Draws:
    """Every random draw of one frame, in a fixed order whatever the condition (common random numbers)."""

    def __init__(self, rng, Tc, pos, yaw, pitch):
        self.pose = (pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3)), yaw + T.POSE_ANG * rng.standard_normal(Tc),
                     pitch + T.POSE_ANG * rng.standard_normal(Tc))
        self.z = {c: rng.standard_normal((Tc, H, W)) for c in ("A", "B", "C", "P1", "P2")}
        self.row_u = {c: rng.random((Tc, H)) for c in ("A", "B", "C", "P1d", "P2")}
        self.row_off = {c: INTERF_SIG * rng.standard_normal((Tc, H)) for c in ("A", "B", "C", "P1d", "P2")}
        self.catch_u = {c: rng.random((Tc, H)) for c in ("P1d", "P2")}


def stripes_of(dr, c):
    rows = dr.row_u[c] < INTERF_P_ROW
    return np.where(rows, dr.row_off[c], 0.0)[:, :, None] * np.ones((1, 1, W)), rows


class Sim:
    """All cameras of all arms for one chunk of trials: measurements, validity, fault-affected pixels in the output
    view, camera-level flags. The internal fault holds each faulted camera's frame F0 - 1."""

    def __init__(self, cond, Tc, bias):
        self.cond, self.kind, self.fc = cond, CONDS[cond][0], faulted_cams(cond)
        self.Tc, self.bias = Tc, bias                  # bias: {"P1", "P2"} per-trial systematic factors in [-1, 1]
        self.held = {}

    def frame(self, k, tr, dr):
        kind, fc = self.kind, self.fc
        active = F0 <= k < F1
        on = lambda c, what: active and kind == what and c in fc
        out = dict(m={}, ok={}, std={}, inv={}, aff={}, camlevel={})
        truth_of = {"A": "A", "B": "B", "C": "C", "P1": "A", "P1d": "A", "P2": "B"}
        bright = active and kind == "scatter"
        sig_cache = {}
        for c in ("A", "B", "C", "P1", "P1d", "P2"):
            tv = tr[truth_of[c]]
            key = (truth_of[c], on(c, "specular"))
            if key not in sig_cache:
                sig_cache[key] = signal(tv, on(c, "specular"), bright)
            r, cs, al = sig_cache[key]
            cheap = c in CHEAP
            zc = dr.z["P1" if c == "P1d" else c]
            sun_on = on(c, "sun")
            st, rows = (stripes_of(dr, c) if on(c, "interf") else (None, None))
            kw = dict(sun=LEVEL if sun_on else 0.0, sun_reg=S.REGION["right_half"] if sun_on else None,
                      noise_abs=(LEVEL * np.ones((H, W))[None] if (on(c, "noise") or (cheap and on(c, "noise_rel"))) else None),
                      noise_rel=(LEVEL if (not cheap and on(c, "noise_rel")) else 0.0),
                      scatter_on=on(c, "scatter"), contam_on=on(c, "contam"), stripes=st)
            if cheap:
                mc, sd, info = sense("cheap", r, cs, al, tv["obj"], zc, base=X.BASE[c], **kw)
            else:
                mc, sd, info = sense("premium", r, cs, al, tv["obj"], zc, bias=self.bias["P2" if c == "P2" else "P1"], **kw)
            if not cheap:
                caught = None
                if rows is not None:
                    caught = {f: rows & (dr.catch_u[c] < f) for f in DUAL_F}
                inv = {f: safety_map(mc, info, sun_on, S.REGION["right_half"], None if caught is None else caught[f]) for f in DUAL_F}
            else:
                inv = None
            # internal fault: hold frame F0 - 1
            if kind == "internal" and c in fc:
                if k == F0 - 1:
                    self.held[c] = (mc, inv)
                if active:
                    mc, inv = self.held[c]
            # fault-affected pixels in the output view (A for the cheap arms, P1 / P1d for the premium arms)
            if c in ("A", "P1", "P1d"):
                out["aff"][c] = self.affected(c, k, tv, info, mc, rows, dr, active)
            out["m"][c], out["std"][c], out["inv"][c] = mc, sd, inv
            out["camlevel"][c] = (not cheap) and kind in CAMLEVEL and c in fc and F0 + P_RESPONSE_FR <= k < F1
        return out

    def affected(self, c, k, tv, info, mc, rows, dr, active):
        kind, Tc = self.kind, self.Tc
        none = np.zeros((Tc, H, W), bool)
        if not active or c not in self.fc or kind is None:
            return none
        if kind in ("noise", "noise_rel"):
            return ~none
        if kind == "sun":
            return np.broadcast_to(S.REGION["right_half"][None], (Tc, H, W)).copy()
        if kind == "specular":
            return tv["patch"] & (np.abs(tv["r_spec"] - tv["depth"]) > SAFE_ACC)
        if kind in ("scatter", "contam"):
            return np.abs(info["r_mix"] - tv["depth"]) > SAFE_ACC
        if kind == "internal":
            return np.abs(mc - tv["depth"]) > SAFE_ACC
        if kind == "interf":
            return (rows & (np.abs(dr.row_off[c]) > SAFE_ACC))[:, :, None] & np.ones((1, 1, W), bool)
        raise ValueError(kind)


def cheap_view(fr, pose_est):
    """B and C reprojected into A's view (gate.frame's reprojection and fill rule). -> m, valid."""
    pe, ye, pie = pose_est
    m, valid = {"A": fr["m"]["A"]}, {"A": np.ones(fr["m"]["A"].shape, bool)}
    for c in ("B", "C"):
        pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], c) for i in range(len(ye))]), ye, pie)
        r, _, ok = S.reproject(fr["m"][c], fr["std"][c], pose_c, pose_est)
        m[c] = np.where(ok, r, m["A"]); valid[c] = ok
    return m, valid


def dual_view(fr, pose_est):
    """P2 reprojected into P1's view (as B into A's), with its safety flags. -> {f: (value, usable)}."""
    pe, ye, pie = pose_est
    pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], "B") for i in range(len(ye))]), ye, pie)
    m1 = fr["m"]["P1d"]
    out = {}
    for f in DUAL_F:
        r, _, ok, inv2 = S.reproject(fr["m"]["P2"], fr["std"]["P2"], pose_c, pose_est, fr["inv"]["P2"][f].astype(float))
        r = np.where(ok, r, 0.0)
        use = ok & ~(np.where(ok, inv2, 1.0) > 0.5) & ~fr["inv"]["P1d"][f] & (np.abs(m1 - r) <= DUAL_AGREE)
        out[f] = ((m1 + r) / 2, use)
    return out


# --- one condition ---------------------------------------------------------------------------------------------------

def _acc(trials):
    z = lambda: np.zeros(trials)
    return dict(n_use=z(), n_sil=z(), sse=z(), n_edge=z(), sse_edge=z(), n_int=z(), sse_int=z(), n_op=z(), n_opx=z(),
                n_aff=z(), n_aff_h=z(), det=np.full(trials, -1), cnn=0.0, n_unaff=z(), n_unaff_h=z())


def run_condition(cond, net, trials, seed, th, chunk=50):
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    kind = CONDS[cond][0]
    spec_cams = (("A",) if CONDS[cond][1] == "ind" else CHEAP) if kind == "specular" else ()
    acc = {a: _acc(trials) for a in ARMS}
    sw_rf = 0
    rf = 0
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        bias = {"P1": rng.uniform(-1, 1, Tc), "P2": rng.uniform(-1, 1, Tc)}
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        sim, tc = Sim(cond, Tc, bias), X.TripleCollocation()
        prev = {a: None for a in CNN_ARMS}
        for k in range(N_FR):
            t = path_t(k)
            tr = truths_at(t, variants, row_var, spec_cams)
            depth = tr["A"]["depth"]
            pos, yaw, pitch = F.path_pose(t)
            dr = Draws(rng, Tc, pos, yaw, pitch)
            fr = sim.frame(k, tr, dr)
            m, valid = cheap_view(fr, dr.pose)
            v = tc.variances(m)
            fused, sig, sw = G.arbiter(m, valid, v, th["k_arb"], th["static_A"])
            swp = F.untile(sw.astype(float)) > 0
            outs = {"cheap-arbiter-raw": fused}
            for a, f_in, s_in in (("cheap-arbiter", fused, sig), ("cheap-A-only", m["A"], np.full((Tc, H, W), math.sqrt(th["static_A"])))):
                dstat = F.tiles(np.abs(f_in - prev[a]), NY, NX).mean(-1) if prev[a] is not None else np.full((Tc, NY, NX), np.inf)
                mask = dstat > th["tau_d"]
                prev[a] = f_in
                outs[a] = np.where(F.untile(mask.astype(float)) > 0, S._cnn(net, f_in, s_in), f_in)
                if F0 <= k < F1:
                    acc[a]["cnn"] += float(mask.sum())
            if not (F0 <= k < F1):
                continue
            rf += Tc * NY * NX; sw_rf += int(sw.sum())
            dual = dual_view(fr, dr.pose)
            allpx = np.ones((Tc, H, W), bool)
            stop1 = np.full(Tc, bool(fr["camlevel"]["P1"]))
            stopd = np.full(Tc, bool(fr["camlevel"]["P1d"] or fr["camlevel"]["P2"]))
            arm = {"premium-single": (fr["m"]["P1"], ~fr["inv"]["P1"][0.0], stop1, fr["aff"]["P1"])}
            for f, name in zip(DUAL_F, DUALS):
                arm[name] = (dual[f][0], dual[f][1], stopd, fr["aff"]["P1d"])
            for a in CHEAP_ARMS:
                arm[a] = (outs[a], allpx, np.zeros(Tc, bool), fr["aff"]["A"])
            near = R.dilate(T.edge_mask(depth))
            for a, (val, use, stop, aff) in arm.items():
                r_ = acc[a]
                use = use & ~stop[:, None, None]
                e2 = (val - depth) ** 2
                e2u = np.where(use, e2, 0.0)
                r_["n_use"][ti] += use.sum((1, 2))
                r_["n_sil"][ti] += (use & (e2 > SAFE_ACC ** 2)).sum((1, 2))
                r_["sse"][ti] += e2u.sum((1, 2))
                r_["n_edge"][ti] += (use & near).sum((1, 2)); r_["sse_edge"][ti] += (e2u * near).sum((1, 2))
                r_["n_int"][ti] += (use & ~near).sum((1, 2)); r_["sse_int"][ti] += (e2u * ~near).sum((1, 2))
                r_["n_op"][ti] += ~stop
                r_["n_opx"][ti] += np.where(stop, 0, H * W)
                handled = swp if a in ("cheap-arbiter", "cheap-arbiter-raw") else (~use if a in PREMIUM else np.zeros_like(use))
                r_["n_unaff"][ti] += (~aff).sum((1, 2)); r_["n_unaff_h"][ti] += (handled & ~aff).sum((1, 2))
                na = aff.sum((1, 2)); nh = (aff & handled).sum((1, 2))
                r_["n_aff"][ti] += na; r_["n_aff_h"][ti] += nh
                newly = (r_["det"][ti] < 0) & (na > 0) & (nh >= 0.5 * na)
                r_["det"][ti] = np.where(newly, k - F0, r_["det"][ti])
    rows = {a: {key: (val.tolist() if isinstance(val, np.ndarray) else val / (trials * (F1 - F0))) for key, val in acc[a].items()}
            for a in ARMS}
    return dict(rows=rows, window_frames=F1 - F0, px_per_frame=H * W, region_frames=rf, arbiter_switched_region_frames=sw_rf)


# --- calibration: the frozen procedure (gate.calibrate) on the 30 Hz clock -----------------------------------------

def calibrate(seed=31, trials=200, n_frames=120):
    """gate.calibrate's k_arb and tau_d, and the static variance of A (blackbox.calibrate), on the healthy static scene
    (the map, no chair), seed 31, 200 trials, frames k >= 5 (k >= 6 for tau_d), with the path advanced at the 30 Hz
    clock over the same path segment (120 frames = the original 40 at 10 Hz). Two passes over the same data."""
    out = {}
    for p in (1, 2):
        rng = np.random.default_rng(seed)
        tc = X.TripleCollocation()
        rat, ch, se, n = [], [], 0.0, 0
        prev = None
        for k in range(n_frames):
            pos, yaw, pitch = F.path_pose(k / 3.0)
            truths = {}
            for c in CHEAP:
                q = X.cam_pose(pos, yaw, pitch, c)
                truths[c] = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                                  T.render(q[None], np.array([yaw]), np.array([pitch]))[:3])
            pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                    pitch + T.POSE_ANG * rng.standard_normal(trials))
            m, valid = G.frame({}, None, k, truths, rng, pose)
            v = tc.variances(m)
            if p == 1:
                if k >= 5:
                    rat.append(np.minimum(v["A"] / v["B"], v["A"] / v["C"]).max((1, 2)))
                    se += float(((m["A"] - truths["A"][0]) ** 2).sum()); n += m["A"].size
                continue
            fused = G.arbiter(m, valid, v, out["k_arb"], out["static_A"])[0]
            if prev is not None and k >= 6:
                ch.append(F.tiles(np.abs(fused - prev), NY, NX).mean(-1).ravel())
            prev = fused
        if p == 1:
            out["k_arb"] = float(np.quantile(np.concatenate(rat), 0.99))
            out["static_A"] = se / n
    out["tau_d"] = float(np.median(np.concatenate(ch)))
    return out


# --- model characterisation (model properties only; no arm is run) --------------------------------------------------

def characterise(seed=41, trials=20):
    """Noise in mm of the cheap cameras and the premium model (reference points and the healthy scene), and the size
    of each fault (A's view, true depth, no noise): the share of pixels whose fault bias exceeds 50 mm."""
    ref = {}
    for lab, r, rho in (("bright (90%) at 2 m", 2.0, 0.9), ("dark (4%) at 2 m", 2.0, 0.04), ("bright (90%) at 8 m", 8.0, 0.9),
                        ("wall (60%) at 3 m", 3.0, 0.6), ("dark (4%) at 4 m", 4.0, 0.04)):
        A = T.amplitude(np.array(r), np.array(1.0), np.array(rho))
        ref[lab] = {**{c: float(1000 * X.BASE[c] * T.noise_std(A)) for c in CHEAP},
                    "premium": float(1000 * premium_sigma(np.array(r), np.array(rho)))}
    variants = O.moving_variants(np.random.default_rng(seed + 11), 10)
    row_var = np.arange(trials) % len(variants)
    sd = {c: [] for c in CHEAP + ("premium",)}
    fault = {k: [] for k in ("specular", "scatter", "contam")}
    patch_share = []
    for k in range(N_FR):
        tr = truths_at(path_t(k), variants, row_var, CHEAP)
        for c in CHEAP:
            A = T.amplitude(tr[c]["depth"], tr[c]["cos"], tr[c]["alb"])
            sd[c].append(1000 * X.BASE[c] * T.noise_std(A).ravel())
        a = tr["A"]
        sd["premium"].append(1000 * premium_sigma(a["depth"], a["alb"] * a["cos"]).ravel())
        if F0 <= k < F1:
            patch_share.append(a["patch"].mean())
            fault["specular"].append((a["patch"] & (np.abs(a["r_spec"] - a["depth"]) > SAFE_ACC)).mean())
            for what, sc, ct in (("scatter", True, False), ("contam", False, True)):
                r, cs, al = signal(a, False, what == "scatter")
                rm, _ = mix(r, T.amplitude(r, cs, al), a["obj"], sc, ct)
                fault[what].append((np.abs(rm - a["depth"]) > SAFE_ACC).mean())
    pct = lambda x: {q: float(np.percentile(np.concatenate(x), q)) for q in (10, 50, 90)}
    return dict(reference_points_mm=ref, healthy_scene_sigma_mm_percentiles={c: pct(v) for c, v in sd.items()},
                fault_share_of_A_pixels_bias_over_50mm={k: float(np.mean(v)) for k, v in fault.items()},
                specular_patch_share_of_A_pixels=float(np.mean(patch_share)),
                interference_share_of_rows=INTERF_P_ROW, interference_offset_over_50mm=float(2 * (1 - 0.5 * (1 + math.erf(SAFE_ACC / INTERF_SIG / math.sqrt(2))))),
                premium_exponents=dict(range=P_EXP_R, remission=P_EXP_RHO), response_frames=P_RESPONSE_FR,
                settings=dict(seed=seed, trials=trials, frames=f"{F0}-{F1 - 1} for faults, 0-{N_FR - 1} for noise"))


# --- compute --------------------------------------------------------------------------------------------------------

def flops_per_frame():
    """Hand counts per frame (64 x 48, 48 regions); one multiply-add = 2 FLOPs. TC and arbiter as gate.flops_estimate;
    reprojection per camera: back-project and rotate (~24), project (~16), 3 x 3 leak filter (~9), per pixel."""
    fl = G.flops_estimate()
    HW = H * W
    reproj = HW * 49
    return dict(arbiter_check=fl["triple_collocation"] + fl["arbiter"], reprojection_per_camera=reproj,
                cheap_check_with_reprojection=fl["triple_collocation"] + fl["arbiter"] + 2 * reproj,
                dual_check=reproj + HW * 4, cnn_per_tile_interior=fl["cnn_per_tile_interior"],
                premium_internal_diagnostics="not documented")


# --- runner -----------------------------------------------------------------------------------------------------------

def do_characterise(args):
    from harness import report
    code, dirty = X.code_state()
    res = characterise()
    res["code_commit"] = code if not dirty else "uncommitted"
    report.save(CHAR_FILE, res)
    print(json.dumps(res, indent=1))


def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(P_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(P_CRIT)
    torch.set_num_threads(1)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else calibrate()
        cal_code = None
    else:
        crit_hash = report.criteria_commit(P_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        for sd in crit["seeds"]:
            if not os.path.exists(os.path.join(T.MODELS, F.CNN_FILE.format(sd["cnn"]))):
                raise RuntimeError(f"CNN {sd['cnn']} must be trained and committed before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th, cal_code = cal["thresholds"], cal["code_commit"]
    nets = {}
    for j in args.jobs.split(","):
        si, cond = int(j.split(":")[0]), j.split(":")[1]
        sd = crit["seeds"][si] if not args.cnn_override else dict(cnn=args.cnn_override, trials=crit["seeds"][si]["trials"])
        if si not in nets:
            nets[si] = F.load_cnn(sd["cnn"])
        t0 = time.time()
        res = run_condition(cond, nets[si], trials, sd["trials"], th)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s", flush=True)          # no metrics printed
        if not args.dry:
            report.save(os.path.join(RES, f"premium_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, **res))


# --- pooling and criteria ---------------------------------------------------------------------------------------------

KEYS = ("n_use", "n_sil", "sse", "n_edge", "sse_edge", "n_int", "sse_int", "n_op", "n_opx", "n_aff", "n_aff_h", "det",
        "n_unaff", "n_unaff_h")


def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"premium_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        D[c] = dict(arms={a: {key: np.concatenate([np.asarray(d["rows"][a][key], float) for d in fs]) for key in KEYS}
                          for a in ARMS},
                    cnn={a: float(np.mean([d["rows"][a]["cnn"] for d in fs])) for a in CNN_ARMS},
                    n=sum(d["trials"] for d in fs), frames=fs[0]["window_frames"], px=fs[0]["px_per_frame"],
                    rf=sum(d["region_frames"] for d in fs), sw_rf=sum(d["arbiter_switched_region_frames"] for d in fs),
                    code=sorted({d["code_commit"] for d in fs}))
    return D


def _rate(x, num, den):
    s = x[den].sum()
    return float(x[num].sum() / s) if s > 0 else float("nan")


def boot(xa, xb, num, den, sqrt=False, n_boot=1000, seed=1):
    """Paired bootstrap over trials of (sum num_a / sum den_a) / (sum num_b / sum den_b) (sqrt for RMSE ratios)."""
    f = (lambda r: np.sqrt(r)) if sqrt else (lambda r: r)
    point = f(_rate(xa, num, den) / _rate(xb, num, den)) if _rate(xb, num, den) > 0 else float("inf")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(xa[num]), (n_boot, len(xa[num])))
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = xa[num][idx].sum(1) / xa[den][idx].sum(1)
        rb = xb[num][idx].sum(1) / xb[den][idx].sum(1)
        r = f(ra / rb)
    r = r[np.isfinite(r)]
    return float(point), (float(np.quantile(r, 0.025)) if len(r) else float("nan")), (float(np.quantile(r, 0.975)) if len(r) else float("nan"))


def boot_rate(x, num, den, n_boot=1000, seed=1):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x[num]), (n_boot, len(x[num])))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = x[num][idx].sum(1) / x[den][idx].sum(1)
    r = r[np.isfinite(r)]
    return _rate(x, num, den), (float(np.quantile(r, 0.025)) if len(r) else float("nan")), (float(np.quantile(r, 0.975)) if len(r) else float("nan"))


def metrics(D, c, a):
    x = D[c]["arms"][a]
    n, fr = D[c]["n"], D[c]["frames"]
    det = x["det"]
    has_aff = x["n_aff"] > 0
    detd = det[(det >= 0) & has_aff]
    rm = lambda num, den: math.sqrt(_rate(x, num, den)) if x[den].sum() > 0 else float("nan")
    return dict(silent=boot_rate(x, "n_sil", "n_use"), coverage=_rate(x, "n_use", "n_opx"), availability=float(x["n_op"].sum() / (n * fr)),
                rmse=rm("sse", "n_use"), rmse_edge=rm("sse_edge", "n_edge"), rmse_int=rm("sse_int", "n_int"),
                handled=_rate(x, "n_aff_h", "n_aff") if x["n_aff"].sum() > 0 else float("nan"),
                det_trials=int(has_aff.sum()), det_found=int(len(detd)),
                det_median=float(np.median(detd)) if len(detd) else float("nan"))


def evaluate(D):
    out = []
    det = []
    ok = True
    for c in P1_CONDS:
        r = boot(D[c]["arms"]["cheap-arbiter"], D[c]["arms"]["premium-single"], "n_sil", "n_use")
        ok &= r[0] <= 1.0
        det.append(f"{c}: {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f})")
    out.append(dict(id="P1-independent-silent", text="cheap-arbiter silent error rate / premium-single's <= 1 in each", passed=bool(ok), detail=det))
    det, ok = [], True
    for c in P2_CONDS:
        a = metrics(D, c, "cheap-arbiter")["availability"]; b = metrics(D, c, "premium-single")["availability"]
        ok &= a >= b
        det.append(f"{c}: {a:.3f} vs {b:.3f}")
    out.append(dict(id="P2-availability", text="cheap-arbiter availability >= premium-single's in each", passed=bool(ok), detail=det))
    r = boot(D["healthy"]["arms"]["cheap-arbiter"], D["healthy"]["arms"]["premium-single"], "sse", "n_use", sqrt=True)
    out.append(dict(id="P3-healthy-accuracy", text="cheap-arbiter RMSE / premium-single RMSE (usable pixels), reported",
                    passed=None, detail=[f"{r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f})"]))
    det = []
    held = True
    for c in P4_CONDS:
        for a in ["premium-single", DUALS[0], "cheap-arbiter"]:
            h = metrics(D, c, a)["handled"]
            caught = h >= 0.5
            held &= not caught
            det.append(f"{c} {a}: handled {h:.3f} ({'caught' if caught else 'not caught'})")
    out.append(dict(id="P4-common-mode", text="expectation: no arm catches (handles >= 50% of affected pixels), reported",
                    passed=None, expectation_held=bool(held), detail=det))
    return out


def fmt(t, d=3):
    return f"{t[0]:.{d}f} ({t[1]:.{d}f}-{t[2]:.{d}f})"


def combine(args):
    from harness import report
    crit = report.load_criteria(P_CRIT)
    crit_hash = report.criteria_commit(P_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    ev = evaluate(D)
    L = [f"# Premium-sensor comparison (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code "
         f"{cal['code_commit'][:7]}, {D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         "## Criteria\n", "| criterion | result | detail |", "|---|---|---|"]
    for o in ev:
        if o["passed"] is not None:
            res = "PASS" if o["passed"] else "FAIL"
        elif "expectation_held" in o:
            res = "reported; expectation " + ("held" if o["expectation_held"] else "did not hold")
        else:
            res = "reported"
        L.append(f"| {o['id']}: {o['text']} | {res} | {'; '.join(o['detail'])} |")
    L += ["\n## Criteria per seed\n", "| seed | " + " | ".join(o["id"] for o in ev) + " |", "|---|" + "---|" * len(ev)]
    for i, P in enumerate(per_seed):
        e = evaluate(P)
        cells = []
        for o in e:
            if o["passed"] is not None:
                cells.append(("PASS" if o["passed"] else "FAIL") + ": " + "; ".join(o["detail"]))
            elif "expectation_held" in o:
                cells.append("expectation " + ("held" if o["expectation_held"] else "did not hold"))
            else:
                cells.append("; ".join(o["detail"]))
        L.append(f"| {crit['seeds'][i]['cnn']} | " + " | ".join(cells) + " |")
    for c in CONDS:
        L += [f"\n## {c}\n", "| arm | silent error rate (95% CI) | coverage | availability | RMSE usable (m) | edge | interior | "
              "handled share of affected px | detected trials | median frames to detect (ms at 30 Hz) |", "|---|" + "---|" * 9]
        for a in ARMS:
            if a in DUALS[1:] and c != "interference":
                continue
            M = metrics(D, c, a)
            dm = "-" if M["det_trials"] == 0 else (f"{M['det_median']:.0f} ({M['det_median'] * MS_PER_FRAME:.0f} ms)" if M["det_found"] else "never")
            hd = "-" if not np.isfinite(M["handled"]) else f"{M['handled']:.3f}"
            L.append(f"| {a} | {M['silent'][0]:.4f} ({M['silent'][1]:.4f}-{M['silent'][2]:.4f}) | {M['coverage']:.4f} | {M['availability']:.3f} | "
                     f"{M['rmse']:.4f} | {M['rmse_edge']:.4f} | {M['rmse_int']:.4f} | {hd} | {M['det_found']}/{M['det_trials']} | {dm} |")
    L += ["\n## Ratios: cheap-arbiter / premium arms (paired bootstrap 95% CI)\n",
          "| condition | silent rate / premium-single | silent rate / premium-dual | RMSE / premium-single | RMSE / premium-dual |", "|---|---|---|---|---|"]
    for c in CONDS:
        ca = D[c]["arms"]["cheap-arbiter"]
        cells = []
        for key, sq in (("n_sil", False), ("sse", True)):
            for b in ("premium-single", DUALS[0]):
                cells.append(fmt(boot(ca, D[c]["arms"][b], key, "n_use", sqrt=sq)))
        L.append(f"| {c} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    L += ["\n## Silent error rate per seed\n", "| condition | arm | " + " | ".join(str(crit["seeds"][i]["cnn"]) for i in idx) + " |", "|---|---|" + "---|" * len(idx)]
    for c in CONDS:
        for a in ["premium-single", DUALS[0], "cheap-arbiter"]:
            L.append(f"| {c} | {a} | " + " | ".join(f"{metrics(P, c, a)['silent'][0]:.4f}" for P in per_seed) + " |")
    L += ["\n## False handling on unaffected pixels (withheld or switched share of pixels outside the affected mask)\n",
          "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a in ["premium-single", DUALS[0], "cheap-arbiter"]:
        cells = []
        for c in CONDS:
            cells.append(f"{_rate(D[c]['arms'][a], 'n_unaff_h', 'n_unaff'):.4f}")
        L.append(f"| {a} | " + " | ".join(cells) + " |")
    L.append(f"\nArbiter switched region-frames, healthy (frames {F0}-{F1 - 1}): {D['healthy']['sw_rf'] / D['healthy']['rf']:.5f}")
    L += ["\n## CNN tiles per frame (frames 15-44)\n", "| arm | " + " | ".join(CONDS) + " |", "|---|" + "---|" * len(CONDS)]
    for a in CNN_ARMS:
        L.append(f"| {a} | " + " | ".join(f"{D[c]['cnn'][a]:.2f}" for c in CONDS) + " |")
    fl = flops_per_frame()
    L.append("\n## Check cost per frame (hand counts, FLOPs)\n")
    L += [f"- {k}: {v if isinstance(v, str) else f'{v:,}'}" for k, v in fl.items()]
    th = cal["thresholds"]
    L.append(f"\nCalibration (frozen procedure on the 30 Hz clock): k_arb {th['k_arb']:.4g}; tau_d {th['tau_d']:.4g} m; static A {th['static_A']:.4g} m^2")
    md = "\n".join(L) + "\n"
    report.save(os.path.join(RES, "premium.json"), dict(
        criteria_commit=crit_hash, code_commits=codes, criteria=ev,
        metrics={c: {a: metrics(D, c, a) for a in ARMS} for c in CONDS}, flops=fl))
    with open(os.path.join(RES, "premium.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--characterise", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--jobs", default="0:healthy")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.cnn_override and not args.dry:
        raise SystemExit("--cnn-override is for dry runs only")
    if args.characterise:
        return do_characterise(args)
    if args.calibrate:
        return do_calibrate(args)
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
