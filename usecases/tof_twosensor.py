"""Two ToF cameras under a 50% GPU budget, moving unmapped chair (criteria/tof_twosensor.yaml).

Reuses the oscillation test (moving obstacle, forward warp, rhythm) and the follow-up (corrected
geometry, retrained CNNs, sunlight shot-noise model, the relay's winsorized EWMA estimator).
New here: a co-located camera B (sunlight hits A only), confidence vs agreement fusion, tile schedulers
that give the CNN exactly 24 of 48 tiles per frame, and chair-specific metrics.

Run:  python3 -m usecases.tof_twosensor --first-pass          (then stop: FIRST_PASS_TWOSENSOR.md)
      python3 -m usecases.tof_twosensor --seed-index I         (full run, after the go-ahead)
"""

import math
import os
import sys
import time
import warnings

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_oscillation as O  # noqa: E402

H, W, NY, NX = T.H_IMG, T.W_IMG, T.NT_Y, T.NT_X
NT, BUDGET = NY * NX, NY * NX // 2
CHAIR = len(T.BOXES)                              # obstacle id of the chair
SPEED = {"slow": 0.6, "fast": 1.8}
W_ALARM = 0.25
ENTRY_PX = 8
STANDARD = ["checkerboard", "roi-priority", "change-triggered", "random"]
METHODS = STANDARD + ["rhythm-only", "xcheck-priority", "rhythm-xcheck", "full-gpu", "none"]
FIRST_PASS_2_METHODS = ["change-triggered", "xcheck-priority", "rhythm-xcheck", "full-gpu", "hybrid",
                        "fuse-conf", "fuse-agree"]
FUSION = {"checkerboard": "conf", "roi-priority": "conf", "change-triggered": "conf", "random": "conf",
          "rhythm-only": "conf", "xcheck-priority": "agree", "rhythm-xcheck": "agree", "full-gpu": "conf",
          "none": None, "hybrid": "agree", "fuse-conf": "conf", "fuse-agree": "agree"}
STALE = ("change-triggered", "hybrid")
FIRST_PASS_3_METHODS = ["ct-conf", "ct-agree", "ct-gated", "full-gpu", "fuse-conf", "fuse-agree", "fuse-gated"]
FUSION.update({"ct-conf": "conf", "ct-agree": "agree", "ct-gated": "gated", "fuse-gated": "gated"})
CT_RAW = ("ct-conf", "ct-agree", "ct-gated")
FIRST_PASS_4_METHODS = ["ct-conf", "ct-agree", "ct-gated", "ct-grubbs", "ct-vote", "full-gpu",
                        "fuse-conf", "fuse-agree", "fuse-gated", "fuse-grubbs", "fuse-vote"]
FUSION.update({"ct-grubbs": "grubbs", "fuse-grubbs": "grubbs", "ct-vote": "vote", "fuse-vote": "vote"})
GATED_MODES = {"gated": "q", "grubbs": "grubbs", "vote": "vote", "vote-r": "vote-r"}
FUSION.update({"ct-vote-r": "vote-r"})
CONFIRM_METHODS = ["ct-conf", "ct-agree", "full-gpu", "ct-vote-r"]
REGION = {"none": np.zeros((H, W), bool), "all": np.ones((H, W), bool), "right_half": F.SUN,
          "left_third": np.tile(np.arange(W) <= 20, (H, 1)), "right_third": np.tile(np.arange(W) >= 43, (H, 1))}
RECOVERY_FROM = T.ONSET + T.DURATION + 2          # frame 32: verdicts must be gone from here on
GATED_MODES.update({"vote-regional": "vote-regional"})
FUSION.update({"ct-vote-regional": "vote-regional"})
REALISM_METHODS = ["ct-conf", "ct-agree", "full-gpu", "ct-vote-r", "ct-vote-regional"]
FUSION.update({"ct-grubbs-fusion": "grubbsf"})          # criteria/agree_confirm.yaml (AF-BB)
REG_ID = (np.arange(NY)[:, None] >= 3).astype(int) * 3 + np.where(np.arange(NX) <= 2, 0, np.where(np.arange(NX) <= 5, 1, 2))[None, :]
B_OFFSET = np.array([0.0, 0.05, 0.0])             # 5 cm to A's left, in A's camera frame
_X = np.arange(W)
GRAD_FULL = np.tile(2.0 * _X / (W - 1), (H, 1))                                  # 0 at left edge -> 2 at right
GRAD_RIGHT = np.tile(np.where(_X >= W // 2, 2.0 * (_X - W // 2) / (W - 1 - W // 2), 0.0), (H, 1))
LEFT_THIRD = REGION["left_third"].astype(float)
EDGE_FRAC, MIN_VOTES = 0.05, 5
Q_RATIO = 2.0
COL = np.tile(np.arange(NX), (NY, 1))            # (NY, NX) column index
ROW = np.tile(np.arange(NY)[:, None], (1, NX))


# --- chair -------------------------------------------------------------------------------------------

def chair_boxes(kind, variant, k):
    """Map boxes + the chair at frame k. kind: slow | fast (moving; variant = (D, sign)) | static
    (variant = the follow-up's box list with the chair)."""
    if kind == "static":
        return variant
    D, sgn = variant
    pos, yaw, _ = F.path_pose(k)
    fwd = np.array([math.cos(yaw), math.sin(yaw)])
    lat = np.array([-math.sin(yaw), math.cos(yaw)])
    off = sgn * float(np.clip(SPEED[kind] * (k - 20) * F.DT, -O.MOVE_L, O.MOVE_L))
    c = pos[:2] + D * fwd + off * lat
    lo = [c[0] - O.MOVE_SIZE[0] / 2, c[1] - O.MOVE_SIZE[1] / 2, 0.0]
    hi = [c[0] + O.MOVE_SIZE[0] / 2, c[1] + O.MOVE_SIZE[1] / 2, O.MOVE_SIZE[2]]
    return T.BOXES + [(lo, hi, O.MOVE_ALB)]


def chair_variants(kind, seed, n=10):
    rng = np.random.default_rng(seed + 11)
    if kind == "static":
        return F.chair_positions(rng, n)
    return O.moving_variants(rng, n)


def truth(kind, variants, k):
    """Truth for both cameras (co-located): one render per variant. -> list of (depth, cos, alb, obj)."""
    pos, yaw, pitch = F.path_pose(k)
    return [tuple(x[0] for x in T.render(pos[None], np.array([yaw]), np.array([pitch]),
                                         boxes=chair_boxes(kind, v, k))) for v in variants]


# --- fusion ------------------------------------------------------------------------------------------

def conf_fusion(mA, mB, sA, sB):
    """Per-pixel inverse-variance fusion from each camera's own reported noise."""
    pa, pb = 1 / sA ** 2, 1 / sB ** 2
    wA = pa / (pa + pb)
    return wA * mA + (1 - wA) * mB, np.sqrt(1 / (pa + pb)), wA


def warp_values(geom_prev, vals_prev, pose0, pose1, fill):
    """Forward-warp a camera's previous raw range image along the geometry of the previous fused
    image (amendment A2): pixel correspondence and range change come from geom_prev, the value
    carried is vals_prev + (new geometric range - old geometric range). Nearest point wins."""
    pos0, yaw0, pit0 = pose0
    pos1, yaw1, pit1 = pose1
    B = geom_prev.shape[0]
    d0 = np.einsum("bij,hwj->bhwi", T.rot(yaw0, pit0), T.DIRS_CAM)
    p = pos0[:, None, None, :] + geom_prev[..., None] * d0
    q = np.einsum("bji,bhwj->bhwi", T.rot(yaw1, pit1), p - pos1[:, None, None, :])
    x = q[..., 0]
    xs = np.where(x > 0.05, x, 1.0)
    u = np.rint(-q[..., 1] / xs * O.F_PIX + W / 2 - 0.5).astype(int)
    v = np.rint(-q[..., 2] / xs * O.F_PIX + H / 2 - 0.5).astype(int)
    ok = (x > 0.05) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
    r = np.linalg.norm(q, axis=-1)
    idx = ((np.arange(B)[:, None, None] * H + v) * W + u)[ok]
    rng_ok, val_ok = r[ok], (vals_prev + r - geom_prev)[ok]
    order = np.argsort(-rng_ok)                      # far first, so the nearest point is written last
    out = np.full(B * H * W, np.nan)
    out[idx[order]] = val_ok[order]
    out = out.reshape(B, H, W)
    return np.where(np.isfinite(out), out, fill)


class Agreement:
    """Per-tile camera variances from the A-B residual and each camera's warped frame-to-frame residual,
    each through the relay's winsorized EWMA estimator."""

    def __init__(self):
        self.est = {}
        self.prev = None

    def _update(self, key, r):
        if key not in self.est:
            rel = F.Relay(r.shape[0], NY, NX, 1.0, lambda e: e, 1.0)
            rel.ewma = F.tiles(r ** 2, NY, NX).mean(-1)
            self.est[key] = rel
        else:
            self.est[key].step(r)
        return self.est[key].ewma

    def step(self, mA, mB, pose_now):
        d_ab = self._update("ab", mA - mB)
        if self.prev is None:
            vA = vB = d_ab / 2
        else:
            pA, pB, pose_prev, geom = self.prev
            d_a = self._update("a", mA - warp_values(geom, pA, pose_prev, pose_now, mA))
            d_b = self._update("b", mB - warp_values(geom, pB, pose_prev, pose_now, mB))
            vA = (d_ab + (d_a - d_b) / 2) / 2
            vB = (d_ab - (d_a - d_b) / 2) / 2
        vA, vB = np.maximum(vA, 1e-6), np.maximum(vB, 1e-6)
        wA = vB / (vA + vB)                                   # (B, NY, NX)
        wi = F.untile(wA)
        fused = wi * mA + (1 - wi) * mB
        self.prev = (mA, mB, pose_now, fused)
        sf = np.sqrt(F.untile(vA * vB / (vA + vB)))
        return fused, sf, wA


class GrubbsFusion:
    """Grubbs fusion (criteria/agree_confirm.yaml): per-tile weights from each camera's own noise, estimated
    with the amendment-4 gated-grubbs estimator and no confidence input. dX = X_k - warp(X_k-1) along this
    method's previous fused image; plain EWMAs (Gated._plain) of the tile means of dA^2, dB^2 and dA dB;
    own frame-to-frame noise n_X = E[dX^2] - E[dA dB] (a shared scene change cancels), per-frame variance
    v_X = n_X / 2, floored at 1e-6 as in Agreement; inverse-variance weights. First frame (no dX yet): both
    variances = tile mean of (A - B)^2 / 2, as Agreement's first frame (equal weights)."""

    def __init__(self):
        self.g = Gated(np.inf)                       # only its _plain EWMA is used
        self.prev = None

    def step(self, mA, mB, pose_now):
        if self.prev is None:
            vA = vB = F.tiles((mA - mB) ** 2, NY, NX).mean(-1) / 2     # as Agreement's first frame
        else:
            pA, pB, pose_prev, geom = self.prev
            ch_a = mA - warp_values(geom, pA, pose_prev, pose_now, mA)
            ch_b = mB - warp_values(geom, pB, pose_prev, pose_now, mB)
            eaa = self.g._plain("aa", F.tiles(ch_a ** 2, NY, NX).mean(-1))
            ebb = self.g._plain("bb", F.tiles(ch_b ** 2, NY, NX).mean(-1))
            eab = self.g._plain("ab", F.tiles(ch_a * ch_b, NY, NX).mean(-1))
            vA, vB = (eaa - eab) / 2, (ebb - eab) / 2
        vA, vB = np.maximum(vA, 1e-6), np.maximum(vB, 1e-6)
        wA = vB / (vA + vB)                                   # (B, NY, NX)
        wi = F.untile(wA)
        fused = wi * mA + (1 - wi) * mB
        self.prev = (mA, mB, pose_now, fused)
        return fused, np.sqrt(F.untile(vA * vB / (vA + vB))), wA


class Gated:
    """Consistency-gated confidence fusion (criteria/tof_twosensor3.yaml): confidence fusion by default;
    a tile is flagged when the EWMA of (A - B)^2 / (sigma_A^2 + sigma_B^2) exceeds tau_c; on a flagged
    tile the camera whose warped frame-to-frame residual is >= 2x more inconsistent with its own
    reported noise (q) than the other's has its variance multiplied by its q."""

    def __init__(self, tau_c, mode="q", tau_ch=None, tau_inst=None):
        self.tau_c, self.mode, self.tau_ch, self.tau_inst = tau_c, mode, tau_ch, tau_inst
        self.est = {}
        self.plain = {}
        self.prev = None

    def _plain(self, key, x):
        """Plain (not winsorized) EWMA of a per-tile value, same per-frame step as the relay estimator."""
        a_n = 1 - (1 - F.ALPHA) ** (TILE_N := T.TILE * T.TILE)
        self.plain[key] = x if key not in self.plain else (1 - a_n) * self.plain[key] + a_n * x
        return self.plain[key]

    def _ewma(self, key, r):
        if key not in self.est:
            self.est[key] = F.Relay(r.shape[0], NY, NX, 1.0, lambda e: e, 1.0)
        self.est[key].step(r)
        return self.est[key].ewma

    def step(self, mA, mB, sA, sB, pose_now):
        zt = self._ewma("z", (mA - mB) / np.sqrt(sA ** 2 + sB ** 2))
        flag = zt > self.tau_c
        if self.prev is None:
            qA = qB = fA = fB = np.ones_like(zt)
            changing = np.zeros_like(flag)
        else:
            pA, pB, psA, psB, pose_prev, geom = self.prev
            ch_a = mA - warp_values(geom, pA, pose_prev, pose_now, mA)
            ch_b = mB - warp_values(geom, pB, pose_prev, pose_now, mB)
            qA = self._ewma("a", ch_a / np.sqrt(sA ** 2 + psA ** 2))
            qB = self._ewma("b", ch_b / np.sqrt(sB ** 2 + psB ** 2))
            if self.mode == "grubbs":
                eaa = self._plain("aa", F.tiles(ch_a ** 2, NY, NX).mean(-1))
                ebb = self._plain("bb", F.tiles(ch_b ** 2, NY, NX).mean(-1))
                eab = self._plain("ab", F.tiles(ch_a * ch_b, NY, NX).mean(-1))
                fA = (eaa - eab) / F.tiles(sA ** 2 + psA ** 2, NY, NX).mean(-1)
                fB = (ebb - eab) / F.tiles(sB ** 2 + psB ** 2, NY, NX).mean(-1)
            if self.mode in ("vote", "vote-r", "vote-regional"):
                changing = np.median(F.tiles(np.minimum(np.abs(ch_a), np.abs(ch_b)), NY, NX), -1) > self.tau_ch
        if self.mode == "q":
            dA = flag & (qA >= Q_RATIO * qB)
            dB = flag & (qB >= Q_RATIO * qA)
            mulA, mulB = qA, qB
        elif self.mode == "grubbs":
            dA = flag & (fA > fB) & (fA > 1)
            dB = flag & (fB > fA) & (fB > 1)
            mulA, mulB = fA, fB
        else:
            wc = 1 / sA ** 2 / (1 / sA ** 2 + 1 / sB ** 2)
            edge = F.tiles(T.edge_mask(F.median5(wc * mA + (1 - wc) * mB)), NY, NX).mean(-1) >= EDGE_FRAC
            elig = flag & ~changing & ~edge
            nA = (elig & (qA > qB)).sum((1, 2))
            nB = (elig & (qB > qA)).sum((1, 2))
            enough = elig.sum((1, 2)) >= MIN_VOTES
            vA_ = enough & (nA > nB)
            vB_ = enough & (nB > nA)
            dA = flag & vA_[:, None, None]
            dB = flag & vB_[:, None, None]
            if self.mode == "vote-regional":             # own majority per region if >= 3 eligible votes
                tA = np.zeros(flag.shape, bool); tB = np.zeros(flag.shape, bool)
                for rid in range(6):
                    rm = REG_ID == rid
                    e = (elig & rm).sum((1, 2))
                    na = (elig & rm & (qA > qB)).sum((1, 2)); nb = (elig & rm & (qB > qA)).sum((1, 2))
                    own = e >= 3
                    rA = np.where(own, na > nb, vA_); rB = np.where(own, nb > na, vB_)
                    tA |= rm[None] & rA[:, None, None]; tB |= rm[None] & rB[:, None, None]
                dA, dB = flag & tA, flag & tB
            if self.mode in ("vote-r", "vote-regional"):  # recovery fix: no EWMA hold on the verdict
                inst = F.tiles((mA - mB) ** 2 / (sA ** 2 + sB ** 2), NY, NX).mean(-1) > self.tau_inst
                dA, dB = dA & inst, dB & inst
            mulA, mulB = qA, qB
        vA = sA ** 2 * F.untile(np.where(dA, np.maximum(mulA, 1.0), 1.0))
        vB = sB ** 2 * F.untile(np.where(dB, np.maximum(mulB, 1.0), 1.0))
        wA = vB / (vA + vB)
        fused = wA * mA + (1 - wA) * mB
        self.prev = (mA, mB, sA, sB, pose_now, fused)
        return fused, np.sqrt(vA * vB / (vA + vB)), wA, flag, dA, dB, zt


def calibrate_tau_inst(seed=31, trials=200, b_noise=2.0):
    """Per-frame 1% level of the current-frame statistic: 99th percentile over healthy frames (k >= 5) of
    the largest tile mean of z = (A - B)^2 / (sigma_A^2 + sigma_B^2) (same calibration data as tau_c)."""
    rng = np.random.default_rng(seed)
    mx = []
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                      T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((trials, 1, 1))
        mA, AA, ambA, _ = F.sense(d, c, a, z0, rng.standard_normal((trials, H, W)))
        mB, AB, ambB = sense_b(d, c, a, b_noise, 0.0, rng.standard_normal((trials, H, W)))
        z = (mA - mB) ** 2 / (F.snr_std(AA, ambA) ** 2 + (b_noise * F.snr_std(AB, ambB)) ** 2)
        if k >= 5:
            mx.append(F.tiles(z, NY, NX).mean(-1).max((1, 2)))
    return float(np.quantile(np.array(mx), 0.99))


def sense_a(depth, cos_inc, alb, s, z, region):
    """Camera A with sunlight on `region` (tof_followup.sense generalised from the right half)."""
    A = T.amplitude(depth, cos_inc, alb)
    amb = np.where(region, s ** 2, 0.0)
    std = np.sqrt(T.noise_std(A) ** 2 + (T.K_N * np.sqrt(amb) / np.maximum(A, 1e-6)) ** 2)
    return np.clip(depth + std * z, 0.05, F.DEPTH_MAX), A, amb


def calibrate_tau_c(seed=31, trials=200, b_noise=2.0):
    """Per-frame 1% false-flag threshold: 99th percentile over healthy frames (k >= 5) of the largest
    tile EWMA of (A - B)^2 / (sigma_A^2 + sigma_B^2)."""
    rng = np.random.default_rng(seed)
    g = Gated(np.inf)
    mx = []
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                      T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((trials, 1, 1))
        mA, AA, ambA, _ = F.sense(d, c, a, z0, rng.standard_normal((trials, H, W)))
        mB, AB, ambB = sense_b(d, c, a, b_noise, 0.0, rng.standard_normal((trials, H, W)))
        zt = g._ewma("z", (mA - mB) / np.sqrt(F.snr_std(AA, ambA) ** 2 + (b_noise * F.snr_std(AB, ambB)) ** 2))
        if k >= 5:
            mx.append(zt.max((1, 2)))
    return float(np.quantile(np.array(mx), 0.99))


def calibrate_tau_ch(seed=31, trials=200, b_noise=2.0):
    """95th percentile on healthy frames of the tile median of min(|dA|, |dB|) (warped frame changes,
    warp along the previous confidence-fused image)."""
    rng = np.random.default_rng(seed)
    vals, prev = [], None
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                      T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((trials, 1, 1))
        mA, AA, ambA, _ = F.sense(d, c, a, z0, rng.standard_normal((trials, H, W)))
        mB, AB, ambB = sense_b(d, c, a, b_noise, 0.0, rng.standard_normal((trials, H, W)))
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        fc = conf_fusion(mA, mB, F.snr_std(AA, ambA), b_noise * F.snr_std(AB, ambB))[0]
        if prev is not None:
            pA, pB, pp, geom = prev
            ch_a = mA - warp_values(geom, pA, pp, pose, mA)
            ch_b = mB - warp_values(geom, pB, pp, pose, mB)
            vals.append(np.median(F.tiles(np.minimum(np.abs(ch_a), np.abs(ch_b)), NY, NX), -1))
        prev = (mA, mB, pose, fc)
    return float(np.quantile(np.array(vals), 0.95))


# --- schedulers: each returns a (B, NY, NX) bool mask with exactly BUDGET tiles -----------------------

def top_k(score):
    """score (B, NY, NX), higher first; stable (ties keep tile order row-major)."""
    B = score.shape[0]
    idx = np.argsort(-score.reshape(B, NT), axis=1, kind="stable")[:, :BUDGET]
    m = np.zeros((B, NT), bool)
    np.put_along_axis(m, idx, True, 1)
    return m.reshape(B, NY, NX)


def sched_checkerboard(B, k):
    return np.broadcast_to((ROW + COL + k) % 2 == 0, (B, NY, NX)).copy()


def rhythm_activation(k):
    """Travelling wave across columns (period 4 frames, amendment A1): each column is processed on 2
    consecutive frames of every 4; tie-break: lower column, then row."""
    act = np.cos(2 * np.pi * (k - COL - 0.5) / 4)
    return np.round(act, 9) - 1e-6 * (COL * NY + ROW) / NT


def sched_rhythm(B, k):
    return top_k(np.broadcast_to(rhythm_activation(k), (B, NY, NX)))


def sched_roi(fused):
    med = np.median(F.tiles(fused, NY, NX), -1)
    return top_k(-(med - 1.0 * COL / (NX - 1)))


def sched_change(fused, prev_fused, k):
    if prev_fused is None:
        return sched_checkerboard(fused.shape[0], k)
    return top_k(F.tiles(np.abs(fused - prev_fused), NY, NX).mean(-1))


def sched_random(rng, B):
    return top_k(rng.random((B, NY, NX)))


def disagreement(mA, mB):
    return F.tiles((mA - mB) ** 2, NY, NX).mean(-1)


def sched_xcheck(dis):
    return top_k(dis)


def sched_rhythm_xcheck(dis, tau, k):
    act = np.broadcast_to(rhythm_activation(k), dis.shape)
    return top_k(np.where(dis > tau, 10.0 + dis, act))


def sense_b(depth, cos_inc, alb, b_noise, interference, z, region=None):
    """Camera B: healthy noise b_noise x camera A's; silent interference adds white noise
    interference * K_N / amplitude while B's reported amplitude/ambient (its confidence) stay normal."""
    A = T.amplitude(depth, cos_inc, alb)
    extra = interference * T.K_N / np.maximum(A, 1e-6)
    if region is not None:
        extra = np.where(region, extra, 0.0)
    std = np.sqrt((b_noise * T.noise_std(A)) ** 2 + extra ** 2)
    return np.clip(depth + std * z, 0.05, F.DEPTH_MAX), A, np.zeros_like(A)


# --- calibration ---------------------------------------------------------------------------------------

def calibrate_tau(seed=31, trials=200, b_noise=1.0):
    """99th percentile of the healthy tile mean (A - B)^2 along the path (both cameras healthy)."""
    rng = np.random.default_rng(seed)
    vals = []
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                      T.render(pos[None], np.array([yaw]), np.array([pitch])))
        z0 = np.zeros((trials, 1, 1))
        mA = F.sense(d, c, a, z0, rng.standard_normal((trials, H, W)))[0]
        mB = sense_b(d, c, a, b_noise, 0.0, rng.standard_normal((trials, H, W)))[0]
        vals.append(disagreement(mA, mB))
    return float(np.quantile(np.array(vals), 0.99))


# --- one condition -------------------------------------------------------------------------------------

def _cnn(net, depth, sigma):
    with torch.no_grad():
        amp = np.clip(T.K_N / np.maximum(sigma, 1e-6), 1e-3, 1e4)
        return net(torch.tensor(depth, dtype=torch.float32), torch.tensor(amp, dtype=torch.float32)).numpy().astype(float)


# --- realism (criteria/tof_realism.yaml) -----------------------------------------------------------------

def b_pose(pos, yaw, pitch):
    """Camera B's pose: A's pose shifted by B_OFFSET in A's camera frame (same orientation)."""
    R = T.rot(np.atleast_1d(yaw), np.atleast_1d(pitch))
    return pos + np.einsum("bij,j->bi", R, B_OFFSET).reshape(np.shape(pos))


LEAK_JUMP = 0.3                                   # m, the project's depth-edge jump


def reproject(rng_b, extra, pose_b, pose_a, extra2=None):
    """B's range image (and per-pixel extra values) into A's view: back-project with B's pose, project with
    A's to the nearest pixel, nearest point wins. Amendment RA1: a forward splat leaves gaps in foreground
    surfaces through which background points leak; a reprojected pixel more than LEAK_JUMP behind the nearest
    reprojected range in its 3 x 3 neighbourhood is treated as invalid (A only there).
    -> range in A's view, extra, valid mask (, extra2)."""
    pos0, yaw0, pit0 = pose_b
    pos1, yaw1, pit1 = pose_a
    B = rng_b.shape[0]
    d0 = np.einsum("bij,hwj->bhwi", T.rot(yaw0, pit0), T.DIRS_CAM)
    p = pos0[:, None, None, :] + rng_b[..., None] * d0
    q = np.einsum("bji,bhwj->bhwi", T.rot(yaw1, pit1), p - pos1[:, None, None, :])
    x = q[..., 0]
    xs = np.where(x > 0.05, x, 1.0)
    u = np.rint(-q[..., 1] / xs * O.F_PIX + W / 2 - 0.5).astype(int)
    v = np.rint(-q[..., 2] / xs * O.F_PIX + H / 2 - 0.5).astype(int)
    ok = (x > 0.05) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
    r = np.linalg.norm(q, axis=-1)
    idx = ((np.arange(B)[:, None, None] * H + v) * W + u)[ok]
    order = np.argsort(-r[ok])                     # far first: the nearest point is written last
    out_r = np.full(B * H * W, np.nan); out_e = np.full(B * H * W, np.nan)
    out_r[idx[order]] = r[ok][order]; out_e[idx[order]] = extra[ok][order]
    out_r = out_r.reshape(B, H, W); out_e = out_e.reshape(B, H, W)
    filled = np.where(np.isfinite(out_r), out_r, np.inf)
    local_min = T._minmax3(filled, np.minimum)
    valid = np.isfinite(out_r) & (out_r <= local_min + LEAK_JUMP)
    out_r = np.where(valid, out_r, np.nan)
    if extra2 is None:
        return out_r, out_e, valid
    out_2 = np.full(B * H * W, np.nan)
    out_2[idx[order]] = np.broadcast_to(extra2, rng_b.shape)[ok][order]
    return out_r, out_e, valid, out_2.reshape(B, H, W)


def sense_real(depth, cos_inc, alb, sun_s, sun_region, silent_map, z):
    """ToF measurement with visible sunlight on sun_region (reported in the ambient image) and silent extra
    noise silent_map * K_N / amplitude (not reported). silent_map broadcasts to (B, H, W)."""
    A = T.amplitude(depth, cos_inc, alb)
    amb = np.where(sun_region, sun_s ** 2, 0.0)
    std = np.sqrt(T.noise_std(A) ** 2 + (T.K_N * np.sqrt(amb) / np.maximum(A, 1e-6)) ** 2
                  + (silent_map * T.K_N / np.maximum(A, 1e-6)) ** 2)
    return np.clip(depth + std * z, 0.05, F.DEPTH_MAX), A, amb


REALISM_FAULTS = {   # sunlight on A (s, region), silent A map, silent B map, intermittent B
    "healthy": (0.0, "none", None, None, False),
    "sun_moderate_A": (16.0, "right_half", None, None, False),
    "silent_uniform_B": (0.0, "none", None, 16.0 * np.ones((H, W)), False),
    "silent_structured_B": (0.0, "none", None, 16.0 * GRAD_FULL, False),
    "silent_intermittent_B": (0.0, "none", None, 16.0 * np.ones((H, W)), True),
    "two_silent": (0.0, "none", 16.0 * LEFT_THIRD, 16.0 * GRAD_RIGHT, False),
    "both": (16.0, "right_half", None, 16.0 * np.ones((H, W)), False),
}


def intermittent_schedule(rng2, Tc):
    """(Tc, N_FRAMES) bool: on/off segments of 3-8 frames within frames 10-29, starting on."""
    on = np.zeros((Tc, T.N_FRAMES), bool)
    for t in range(Tc):
        k, state = T.ONSET, True
        while k < T.ONSET + T.DURATION:
            L = int(rng2.integers(3, 9))
            on[t, k:min(k + L, T.ONSET + T.DURATION)] = state
            k += L; state = not state
    return on


def realism_frame(cond, k, pos, yaw, pitch, depth, cos_inc, alb, truth_b, rng, cal, on_sched, pose_a_est):
    """Both cameras for one frame under the realism model. truth_b: B's (depth, cos, alb) from its own pose.
    Returns mA, sA_rep, mB (in A's view), sB_rep, fault pixel masks for A and B."""
    sun, sreg, silA, silB, inter = REALISM_FAULTS[cond]
    Tc = depth.shape[0]
    active = T.ONSET <= k < T.ONSET + T.DURATION
    zA = rng.standard_normal((Tc, H, W)); zB = rng.standard_normal((Tc, H, W))
    s_now = sun if active else 0.0
    mapA = (silA if (silA is not None and active) else np.zeros((H, W)))[None]
    mA, AA, ambA = sense_real(depth, cos_inc, alb, s_now, REGION[sreg], mapA, zA)
    if silB is not None and active:
        onB = on_sched[:, k] if inter else np.ones(Tc, bool)
        mapB = silB[None] * onB[:, None, None]
    else:
        mapB = np.zeros((1, H, W))
    dB_, cB_, aB_ = truth_b
    AB = T.amplitude(dB_, cB_, aB_)
    std_b = np.sqrt((2.0 * T.noise_std(AB)) ** 2 + (mapB * T.K_N / np.maximum(AB, 1e-6)) ** 2)
    mB_raw = np.clip(dB_ + std_b * zB, 0.05, F.DEPTH_MAX)
    sA_rep = cal[:, 0, None, None] * F.snr_std(AA, ambA)
    sB_raw = cal[:, 1, None, None] * 2.0 * F.snr_std(AB, np.zeros_like(AB))
    pe, ye, pie = pose_a_est
    pose_b_est = (np.stack([b_pose(pe[i], ye[i], pie[i]) for i in range(Tc)]), ye, pie)
    fB_raw = np.broadcast_to((mapB > 0) & active, (Tc, H, W)).astype(float)
    mB, sB, valid, fB = reproject(mB_raw, sB_raw, pose_b_est, pose_a_est, fB_raw)
    mB = np.where(valid, mB, mA); sB = np.where(valid, sB, 1e3)
    fB = np.where(valid, fB, 0.0) > 0.5                         # B's fault pixels, reprojected into A's view
    fA = ((REGION[sreg] & (s_now > 0))[None] | (mapA > 0)) & active
    return mA, sA_rep, mB, sB, np.broadcast_to(fA, (Tc, H, W)), fB


def truth_b_frame(kind, variants, k):
    pos, yaw, pitch = F.path_pose(k)
    pb = b_pose(pos, yaw, pitch)
    return [tuple(x[0] for x in T.render(pb[None], np.array([yaw]), np.array([pitch]),
                                         boxes=chair_boxes(kind, v, k)))[:3] for v in variants]


def calibrate_realism(seed=31, trials=200):
    """The frozen threshold procedure (tau_c 99% per-frame EWMA max, tau_inst 99% per-frame current max,
    tau_ch 95% changing statistic) on healthy frames under the realism sensor model."""
    rng = np.random.default_rng(seed)
    rng2 = np.random.default_rng([seed, 3])
    cal = rng2.uniform(0.8, 1.2, (trials, 2))
    g = Gated(np.inf)
    mx_c, mx_i, ch, prev = [], [], [], None
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = F.path_pose(k)
        d, c, a, _ = (np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                      T.render(pos[None], np.array([yaw]), np.array([pitch])))
        pb = b_pose(pos, yaw, pitch)
        tb = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in
                   T.render(pb[None], np.array([yaw]), np.array([pitch]))[:3])
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        mA, sA, mB, sB, _, _ = realism_frame("healthy", k, pos, yaw, pitch, d, c, a, tb, rng, cal, None, pose)
        zt = g._ewma("z", (mA - mB) / np.sqrt(sA ** 2 + sB ** 2))
        inst = F.tiles((mA - mB) ** 2 / (sA ** 2 + sB ** 2), NY, NX).mean(-1)
        fc = conf_fusion(mA, mB, sA, sB)[0]
        if prev is not None:
            pA, pB, pp, geom = prev
            ch_a = mA - warp_values(geom, pA, pp, pose, mA)
            ch_b = mB - warp_values(geom, pB, pp, pose, mB)
            ch.append(np.median(F.tiles(np.minimum(np.abs(ch_a), np.abs(ch_b)), NY, NX), -1))
        if k >= 5:
            mx_c.append(zt.max((1, 2))); mx_i.append(inst.max((1, 2)))
        prev = (mA, mB, pose, fc)
    return (float(np.quantile(np.array(mx_c), 0.99)), float(np.quantile(np.array(ch), 0.95)),
            float(np.quantile(np.array(mx_i), 0.99)))


def run_condition(cc, net, tau, trials, seed, methods, chunk=50, tau_c=None, tau_ch=None, tau_inst=None):
    sun, kind = float(cc["sunlight"]), cc["chair"]
    b_noise, interf = float(cc.get("b_noise", 1.0)), float(cc.get("interference", 0.0))
    reg_a = REGION[cc.get("region_A", "right_half")]
    reg_b = REGION[cc.get("region_B", "all")]
    tile_a = F.tiles(reg_a[None], NY, NX).any(-1)[0]
    tile_b = F.tiles(reg_b[None], NY, NX).any(-1)[0]
    variants = chair_variants(kind, seed)
    NF = T.N_FRAMES
    acc = {m: dict(chair_miss=np.zeros(trials, bool), all_miss=np.zeros(trials, bool), lat_sum=0.0, lat_n=0,
                   lat_never=0, sse_chair=0.0, n_chair=0, sse=0.0, npx=0, proc=0, chair_tiles=0,
                   alarm=np.zeros((trials, NF), bool), cpu=0.0, flagged=0, tile_frames=0, neither=0,
                   iso_n=0, iso_ok=0, dist_A=0, dist_B=0, iso_act_n=0, iso_act_ok=0,
                   sse_trial=np.zeros(trials), late=np.zeros(trials, bool)) for m in methods}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        rs = np.random.default_rng([seed, c0, 2])                  # random scheduler
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        agree = Agreement()
        grubbsf = GrubbsFusion()
        used = sorted({FUSION[m] for m in methods if FUSION.get(m) in GATED_MODES})
        gobj = {u: Gated(tau_c, GATED_MODES[u], tau_ch, tau_inst) for u in used}
        stale, prev_fc, prev_fa, prev_fgr = {}, None, None, None
        prev_g = {u: None for u in used}
        seen = {m: np.zeros((Tc, NY, NX), bool) for m in methods}
        pend = {m: np.full((Tc, NY, NX), -1) for m in methods}     # entry frame of undetected entries
        lat_state = {m: np.zeros((Tc, NY, NX), bool) for m in methods}  # entry currently counted
        realism = cc.get("realism")
        if realism:
            rng2 = np.random.default_rng([seed, c0, 3])
            cal = rng2.uniform(0.8, 1.2, (Tc, 2))
            on_sched = intermittent_schedule(rng2, Tc)
        for k in range(NF):
            pos, yaw, pitch = F.path_pose(k)
            rend = truth(kind, variants, k)
            depth, cos_inc, alb, obj = (np.stack([r[j] for r in rend])[row_var] for j in range(4))
            active = T.ONSET <= k < T.ONSET + T.DURATION
            if realism:
                tb = truth_b_frame(kind, variants, k)
                tb = tuple(np.stack([r[j] for r in tb])[row_var] for j in range(3))
                pe = pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3))
                ye = yaw + T.POSE_ANG * rng.standard_normal(Tc)
                pie = pitch + T.POSE_ANG * rng.standard_normal(Tc)
                pose_now = (pe, ye, pie)
                mA, sA_rep, mB, sB_rep, fpixA, fpixB = realism_frame(realism, k, pos, yaw, pitch, depth, cos_inc, alb,
                                                                      tb, rng, cal, on_sched, pose_now)
            else:
                sA = np.full((Tc, 1, 1), sun if active else 0.0)
                mA, AA, ambA = sense_a(depth, cos_inc, alb, sA, rng.standard_normal((Tc, H, W)), reg_a)
                mB, AB, ambB = sense_b(depth, cos_inc, alb, b_noise, interf if active else 0.0,
                                       rng.standard_normal((Tc, H, W)), reg_b)
                pe = pos[None] + T.POSE_POS * rng.standard_normal((Tc, 3))
                ye = yaw + T.POSE_ANG * rng.standard_normal(Tc)
                pie = pitch + T.POSE_ANG * rng.standard_normal(Tc)
                pose_now = (pe, ye, pie)
                sA_rep, sB_rep = F.snr_std(AA, ambA), b_noise * F.snr_std(AB, ambB)
            # fusions (cheap CPU; timed and charged to every method that uses them)
            t0 = time.perf_counter()
            fc, sfc, wAc = conf_fusion(mA, mB, sA_rep, sB_rep)
            t_conf = time.perf_counter() - t0
            t0 = time.perf_counter()
            need_agree = any(FUSION[m] == "agree" for m in methods)
            if need_agree:
                fa, sfa, wAa = agree.step(mA, mB, pose_now)
                dis = disagreement(mA, mB)
            t_agree = time.perf_counter() - t0
            t0 = time.perf_counter()
            need_grubbsf = any(FUSION[m] == "grubbsf" for m in methods)
            if need_grubbsf:
                fgr, sfgr, wAgr = grubbsf.step(mA, mB, pose_now)
            t_grubbsf = time.perf_counter() - t0
            G, t_g = {}, {}
            for u in used:
                t0 = time.perf_counter()
                G[u] = gobj[u].step(mA, mB, sA_rep, sB_rep, pose_now)
                t_g[u] = time.perf_counter() - t0
            cnn_c = _cnn(net, fc, sfc)
            cnn_a = _cnn(net, fa, sfa) if need_agree else None
            cnn_gr = _cnn(net, fgr, sfgr) if need_grubbsf else None
            cnn_g = {u: _cnn(net, G[u][0], G[u][1]) for u in used}
            outs, masks, alarms = {}, {}, {}
            for m in methods:
                t0 = time.perf_counter()
                if m == "none":
                    outs[m], masks[m], alarms[m] = mA, np.zeros((Tc, NY, NX), bool), np.zeros(Tc, bool)
                    acc[m]["cpu"] += time.perf_counter() - t0
                    continue
                if m == "full-gpu":
                    mask = np.ones((Tc, NY, NX), bool)
                elif m.startswith("fuse-"):
                    mask = np.zeros((Tc, NY, NX), bool)
                elif m == "ct-conf":
                    mask = sched_change(fc, prev_fc, k)
                elif m == "ct-agree":
                    mask = sched_change(fa, prev_fa, k)
                elif m == "ct-grubbs-fusion":
                    mask = sched_change(fgr, prev_fgr, k)
                elif m.startswith("ct-") and FUSION[m] in GATED_MODES:
                    mask = sched_change(G[FUSION[m]][0], prev_g[FUSION[m]], k)
                elif m == "hybrid":
                    mask = sched_change(fa, prev_fa, k)
                elif m == "checkerboard":
                    mask = sched_checkerboard(Tc, k)
                elif m == "roi-priority":
                    mask = sched_roi(fc)
                elif m == "change-triggered":
                    mask = sched_change(fc, prev_fc, k)
                elif m == "random":
                    mask = sched_random(rs, Tc)
                elif m == "rhythm-only":
                    mask = sched_rhythm(Tc, k)
                elif m == "xcheck-priority":
                    mask = sched_xcheck(dis)
                elif m == "rhythm-xcheck":
                    mask = sched_rhythm_xcheck(dis, tau, k)
                mi = F.untile(mask.astype(float)) > 0
                if FUSION[m] == "conf":
                    cnn, fused, wtile = cnn_c, fc, F.tiles(wAc, NY, NX).mean(-1)
                elif FUSION[m] in GATED_MODES:
                    cnn, fused, wtile = cnn_g[FUSION[m]], G[FUSION[m]][0], None
                elif FUSION[m] == "grubbsf":
                    cnn, fused, wtile = cnn_gr, fgr, wAgr
                else:
                    cnn, fused, wtile = cnn_a, fa, wAa
                if m in STALE:
                    base = stale.get(m, fused)
                    out = np.where(mi, cnn, base)
                    stale[m] = out
                else:
                    out = np.where(mi, cnn, fused)
                if FUSION[m] in GATED_MODES:
                    _, _, _, flag, dA, dB, _ = G[FUSION[m]]
                    alarms[m] = (flag & (dA | dB)).any((1, 2))
                    if realism:
                        fA = F.tiles(fpixA, NY, NX).any(-1); fB = F.tiles(fpixB, NY, NX).any(-1)
                    else:
                        fA = (tile_a[None] & (sun > 0) & active)
                        fB = (tile_b[None] & (interf > 0) & active)
                    a = acc[m]
                    a["flagged"] += int(flag.sum()); a["tile_frames"] += flag.size
                    a["neither"] += int((flag & ~dA & ~dB).sum())
                    a["dist_A"] += int(dA.sum()); a["dist_B"] += int(dB.sum())
                    a["iso_n"] += int(dA.sum() + dB.sum())
                    a["iso_ok"] += int((dA & fA).sum() + (dB & fB).sum())
                    if active:
                        a["iso_act_n"] += int(dA.sum() + dB.sum())
                        a["iso_act_ok"] += int((dA & fA).sum() + (dB & fB).sum())
                    if k >= RECOVERY_FROM:
                        a["late"][ti] |= (dA | dB).any((1, 2))
                else:
                    alarms[m] = (wtile < W_ALARM).any((1, 2))
                outs[m], masks[m] = out, mask
                acc[m]["cpu"] += time.perf_counter() - t0 + t_conf + (t_agree if FUSION[m] == "agree" else t_grubbsf if FUSION[m] == "grubbsf" else t_g.get(FUSION[m], 0.0))
            prev_fc = fc
            prev_fa = fa if need_agree else None
            prev_fgr = fgr if need_grubbsf else None
            prev_g = {u: G[u][0] for u in used}
            # metrics
            chair_px = obj == CHAIR
            n_chair = chair_px.sum((1, 2))
            chair_tile_px = F.tiles(chair_px, NY, NX).sum(-1)          # (Tc, NY, NX)
            in_tile = chair_tile_px >= ENTRY_PX
            for m in methods:
                a = acc[m]
                e = np.abs(outs[m] - depth)
                ec = np.where(chair_px, e, np.nan)
                with np.errstate(all="ignore"):
                    med = np.nanmedian(ec.reshape(Tc, -1), 1)
                vis = n_chair >= 20
                a["chair_miss"][ti] |= vis & (med > T.DETECT_TOL)
                allm = vis & (med > T.DETECT_TOL)
                for i in range(len(T.BOXES)):
                    pix = obj == i
                    cnt = pix.sum((1, 2))
                    with np.errstate(all="ignore"):
                        mi_ = np.nanmedian(np.where(pix, e, np.nan).reshape(Tc, -1), 1)
                    allm |= (cnt >= 20) & (mi_ > T.DETECT_TOL)
                a["all_miss"][ti] |= allm
                a["sse_chair"] += float((e ** 2 * chair_px).sum()); a["n_chair"] += int(n_chair.sum())
                if active:
                    a["sse"] += float((e ** 2).sum()); a["npx"] += e.size
                    a["sse_trial"][ti] += (e ** 2).sum((1, 2))
                a["proc"] += int((masks[m] & in_tile).sum()); a["chair_tiles"] += int(in_tile.sum())
                a["alarm"][ti, k] = alarms[m]
                # latency: tile entries
                new = in_tile & ~seen[m]
                seen[m] |= in_tile
                pend[m] = np.where(new, k, pend[m])
                with np.errstate(all="ignore"):
                    tmed = np.nanmedian(F.tiles(ec, NY, NX), -1)
                det = (pend[m] >= 0) & in_tile & (tmed <= T.DETECT_TOL)
                a["lat_sum"] += float((k - pend[m])[det].sum()); a["lat_n"] += int(det.sum())
                pend[m] = np.where(det, -1, pend[m])
        for m in methods:
            left = pend[m] >= 0
            acc[m]["lat_sum"] += float((NF - pend[m])[left].sum())
            acc[m]["lat_n"] += int(left.sum()); acc[m]["lat_never"] += int(left.sum())
    rows = []
    for m in methods:
        a = acc[m]
        al = a["alarm"]
        rows.append(dict(method=m, n=trials, chair_miss_k=int(a["chair_miss"].sum()), all_miss_k=int(a["all_miss"].sum()),
                         lat_sum=a["lat_sum"], lat_n=a["lat_n"], lat_never=a["lat_never"],
                         sse_chair=a["sse_chair"], n_chair=a["n_chair"], sse=a["sse"], npx=a["npx"],
                         proc=a["proc"], chair_tiles=a["chair_tiles"],
                         onsets=int(al[:, 0].sum() + (al[:, 1:] & ~al[:, :-1]).sum()), alarm_frames=int(al.sum()),
                         frames=int(al.size), cpu_us=1e6 * a["cpu"] / (trials * NF),
                         flagged=a["flagged"], tile_frames=a["tile_frames"], neither=a["neither"],
                         iso_n=a["iso_n"], iso_ok=a["iso_ok"], dist_A=a["dist_A"], dist_B=a["dist_B"],
                         iso_act_n=a["iso_act_n"], iso_act_ok=a["iso_act_ok"], late_k=int(a["late"].sum()),
                         sse_trial=a["sse_trial"].tolist(), npx_trial=T.DURATION * H * W))
    return rows


def finish(rows):
    from harness.metrics import wilson
    out = []
    for r in rows:
        p, lo, hi = wilson(r["chair_miss_k"], r["n"])
        q, qlo, qhi = wilson(r["all_miss_k"], r["n"])
        out.append(dict(method=r["method"], n=r["n"], chair_miss=p, chair_miss_lo=lo, chair_miss_hi=hi,
                        all_miss=q, all_miss_lo=qlo, all_miss_hi=qhi,
                        latency=r["lat_sum"] / max(r["lat_n"], 1), never=r["lat_never"] / max(r["lat_n"], 1),
                        entries=r["lat_n"], rmse_chair=math.sqrt(r["sse_chair"] / max(r["n_chair"], 1)),
                        rmse=math.sqrt(r["sse"] / max(r["npx"], 1)), chair_processed=r["proc"] / max(r["chair_tiles"], 1),
                        fa_per_min=r["onsets"] / (r["frames"] * F.DT / 60.0), cpu_us=r["cpu_us"],
                        **({} if "iso_n" not in r else dict(
                            flag_rate=r["flagged"] / max(r["tile_frames"], 1), neither=r["neither"], flagged=r["flagged"],
                            iso_n=r["iso_n"], iso_ok=r["iso_ok"], dist_A=r["dist_A"], dist_B=r["dist_B"]))))
    return out


def pool(rows_list):
    out = []
    for group in zip(*rows_list):
        r = dict(group[0])
        for k in r:
            if k not in ("method", "cpu_us"):
                r[k] = sum(g[k] for g in group)
        r["cpu_us"] = float(np.mean([g["cpu_us"] for g in group]))
        out.append(r)
    return out


# --- CLI ---------------------------------------------------------------------------------------------

FIRST_PASS_METHODS = ["change-triggered", "xcheck-priority", "rhythm-xcheck", "full-gpu"]


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    import argparse
    from harness import report
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-pass", action="store_true")
    ap.add_argument("--seed-index", type=int, default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--first-pass-2", action="store_true")
    ap.add_argument("--first-pass-3", action="store_true")
    ap.add_argument("--first-pass-4", action="store_true")
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--confirm-combine", action="store_true")
    ap.add_argument("--realism", action="store_true")
    ap.add_argument("--realism-combine", action="store_true")
    ap.add_argument("--cnn-override", type=int, default=None, help="smoke tests only (with --dry)")
    args = ap.parse_args()
    if args.realism:
        return realism_seed(args)
    if args.realism_combine:
        return realism_combine(args)
    if args.confirm:
        return confirm_seed(args)
    if args.confirm_combine:
        return confirm_combine(args)
    if args.first_pass_4:
        return first_pass_4(args)
    if args.first_pass_2:
        return first_pass_2(args)
    if args.first_pass_3:
        return first_pass_3(args)
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(1 if args.seed_index is not None else 4)
    res = os.path.join(ROOT, "results")
    i = 0 if args.first_pass else args.seed_index
    net = F.load_cnn(crit["cnn_seeds"][i])
    tau = calibrate_tau()
    print(f"tau (healthy 99th pct tile mean (A-B)^2) = {tau:.4g} m^2", flush=True)
    trials = args.trials or crit["trials_per_seed"]
    if args.first_pass:
        conds = {"sun_strong_slow": crit["conditions"]["sun_strong_slow"]}
        methods = FIRST_PASS_METHODS
    else:
        conds = {k: v for k, v in crit["conditions"].items() if k != "chair_notes"}
        methods = METHODS
    out = {}
    for c, cc in conds.items():
        t0 = time.time()
        out[c] = run_condition(cc, net, tau, trials, crit["trial_seeds"][i], methods)
        print(f"[seed {i}] {c}: {time.time() - t0:.0f} s", flush=True)
        for r in finish(out[c]):
            print(f"   {r['method']:<17} chair miss {r['chair_miss']:.3f} ({r['chair_miss_lo']:.3f}-{r['chair_miss_hi']:.3f})"
                  f"  latency {r['latency']:.2f} fr (never {r['never']:.3f}, {r['entries']} entries)"
                  f"  rmse {r['rmse']:.4f}  chair tiles processed {r['chair_processed']:.2f}", flush=True)
    if args.dry:
        return
    name = "tof_twosensor_firstpass.json" if args.first_pass else f"tof_twosensor_seed{i}.json"
    report.save(os.path.join(res, name), dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT),
                                              cnn_seed=crit["cnn_seeds"][i], trial_seed=crit["trial_seeds"][i],
                                              trials=trials, tau=tau, rows=out))


def evaluate2(crit, res):
    """U1-U4 on finished rows {condition: {method: row}}."""
    out = []
    for c in crit["criteria"]:
        a, b = c["supervisor"], c["baseline"]
        if c["id"].startswith("U3"):
            det, ok = [], True
            for part in c["parts"]:
                conds = list(res) if part["conditions"] == "all" else part["conditions"]
                va = float(np.mean([res[x][a][part["metric"]] for x in conds]))
                vb = float(np.mean([res[x][b][part["metric"]] for x in conds]))
                bound = vb + part.get("offset", 0.0)
                ok &= va <= bound
                det.append(f"{part['metric']} over {conds if part['conditions'] != 'all' else 'all six'}: {a} {va:.4g} <= {b} {vb:.4g} + {part.get('offset', 0.0)}: {'ok' if va <= bound else 'no'}")
            out.append(dict(id=c["id"], text=c["text"], passed=bool(ok), detail=det))
            continue
        conds = c.get("conditions", [c.get("condition")])
        det, ok = [], True
        for x in conds:
            va, vb = res[x][a][c["metric"]], res[x][b][c["metric"]]
            bound = c.get("factor", 1.0) * vb + c.get("offset", 0.0)
            ok &= va <= bound
            det.append(f"{x}: {a} {va:.4g} <= {c.get('factor', 1.0)} x {b} {vb:.4g} + {c.get('offset', 0.0)} = {bound:.4g}: {'ok' if va <= bound else 'no'}")
        out.append(dict(id=c["id"], text=c["text"], passed=bool(ok), detail=det))
    return out


def first_pass_2(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor2.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(4)
    net = F.load_cnn(crit["cnn_seed"])
    tau = calibrate_tau(b_noise=2.0)
    print(f"tau (healthy 99th pct tile mean (A-B)^2, B at 2x noise) = {tau:.4g} m^2", flush=True)
    trials = args.trials or crit["trials"]
    rows, fin = {}, {}
    for c, cc in crit["conditions"].items():
        conf = dict(sunlight=cc["sunlight_A"], chair="slow", b_noise=2.0, interference=16.0 if cc["interference_B"] else 0.0)
        t0 = time.time()
        rows[c] = run_condition(conf, net, tau, trials, crit["trial_seed"], FIRST_PASS_2_METHODS)
        fin[c] = {r["method"]: r for r in finish(rows[c])}
        print(f"{c}: {time.time() - t0:.0f} s", flush=True)
        for r in fin[c].values():
            print(f"   {r['method']:<17} chair miss {r['chair_miss']:.3f} ({r['chair_miss_lo']:.3f}-{r['chair_miss_hi']:.3f})"
                  f"  latency {r['latency']:.2f}  rmse {r['rmse']:.4f}  chair-px rmse {r['rmse_chair']:.4f}"
                  f"  chair tiles processed {r['chair_processed']:.2f}  fa/min {r['fa_per_min']:.1f}", flush=True)
    outcome = evaluate2(crit, fin)
    for o in outcome:
        print(f"{o['id']:<10} {'PASS' if o['passed'] else 'FAIL'}  " + " | ".join(o["detail"]))
    if not args.dry:
        report.save(os.path.join(ROOT, "results", "tof_twosensor_firstpass2.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), tau=tau,
                         trials=trials, cnn_seed=crit["cnn_seed"], trial_seed=crit["trial_seed"], rows=rows,
                         finished=fin, criteria=outcome))


def evaluate3(crit, fin):
    from harness.metrics import wilson
    out = []
    for c in crit["criteria"]:
        a = c["supervisor"]
        det, ok = [], True
        if c["id"].startswith("V5"):
            n = sum(fin[x][a]["iso_n"] for x in fin)
            k = sum(fin[x][a]["iso_ok"] for x in fin)
            p, lo, hi = wilson(k, n) if n else (float("nan"),) * 3
            ok = bool(n and p >= c["value"])
            det.append(f"correct {k} of {n} distrust decisions = {p:.3f} (95% CI {lo:.3f}-{hi:.3f}) >= {c['value']}")
        elif c["id"].startswith("V3"):
            for part in c["parts"]:
                for x in c["conditions"]:
                    va = fin[x][a][part["metric"]]
                    bound = part["value"] if "value" in part else part["factor"] * fin[x][part["baseline"]][part["metric"]]
                    ok &= va <= bound
                    det.append(f"{x} {part['metric']}: {a} {va:.4g} <= {bound:.4g}: {'ok' if va <= bound else 'no'}")
        else:
            for x in c["conditions"]:
                va = fin[x][a][c["metric"]]
                bases = c["baseline"] if isinstance(c["baseline"], list) else [c["baseline"]]
                vb = min(fin[x][b][c["metric"]] for b in bases)
                bound = c.get("factor", 1.0) * vb + c.get("offset", 0.0)
                ok &= va <= bound
                det.append(f"{x}: {a} {va:.4g} <= {c.get('factor', 1.0)} x {'min(' + ', '.join(bases) + ')' if len(bases) > 1 else bases[0]} "
                           f"{vb:.4g} + {c.get('offset', 0.0)} = {bound:.4g}: {'ok' if va <= bound else 'no'}")
        out.append(dict(id=c["id"], text=c["text"], passed=bool(ok), detail=det))
    return out


def first_pass_3(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor3.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    conds = report.load_criteria(os.path.join(ROOT, "criteria", "tof_twosensor2.yaml"))["conditions"]
    torch.set_num_threads(4)
    net = F.load_cnn(crit["cnn_seed"])
    tau_c = calibrate_tau_c()
    print(f"tau_c (healthy per-frame 1% flag threshold) = {tau_c:.4g}", flush=True)
    trials = args.trials or crit["trials"]
    rows, fin = {}, {}
    for c, cc in conds.items():
        conf = dict(sunlight=cc["sunlight_A"], chair="slow", b_noise=2.0, interference=16.0 if cc["interference_B"] else 0.0)
        t0 = time.time()
        rows[c] = run_condition(conf, net, None, trials, crit["trial_seed"], FIRST_PASS_3_METHODS, tau_c=tau_c)
        fin[c] = {r["method"]: r for r in finish(rows[c])}
        print(f"{c}: {time.time() - t0:.0f} s", flush=True)
        for r in fin[c].values():
            extra = (f"  flag rate {r['flag_rate']:.4f} distrust A/B {r['dist_A']}/{r['dist_B']} neither {r['neither']}"
                     f" iso {r['iso_ok']}/{r['iso_n']}") if "flag_rate" in r else ""
            print(f"   {r['method']:<11} chair miss {r['chair_miss']:.3f} ({r['chair_miss_lo']:.3f}-{r['chair_miss_hi']:.3f})"
                  f"  latency {r['latency']:.2f}  rmse {r['rmse']:.4f}  chair-px {r['rmse_chair']:.4f}"
                  f"  fa/min {r['fa_per_min']:.1f}{extra}", flush=True)
    outcome = evaluate3(crit, fin)
    for o in outcome:
        print(f"{o['id']:<13} {'PASS' if o['passed'] else 'FAIL'}  " + " | ".join(o["detail"]))
    if not args.dry:
        report.save(os.path.join(ROOT, "results", "tof_twosensor_firstpass3.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), tau_c=tau_c,
                         trials=trials, cnn_seed=crit["cnn_seed"], trial_seed=crit["trial_seed"], rows=rows,
                         finished=fin, criteria=outcome))


def first_pass_4(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor4.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    crit3 = report.load_criteria(os.path.join(ROOT, "criteria", "tof_twosensor3.yaml"))
    conds = report.load_criteria(os.path.join(ROOT, "criteria", "tof_twosensor2.yaml"))["conditions"]
    torch.set_num_threads(4)
    net = F.load_cnn(crit["cnn_seed"])
    tau_c, tau_ch = calibrate_tau_c(), calibrate_tau_ch()
    print(f"tau_c = {tau_c:.4g}; tau_ch (healthy 95th pct changing statistic) = {tau_ch:.4g} m", flush=True)
    trials = args.trials or crit["trials"]
    rows, fin = {}, {}
    for c, cc in conds.items():
        conf = dict(sunlight=cc["sunlight_A"], chair="slow", b_noise=2.0, interference=16.0 if cc["interference_B"] else 0.0)
        t0 = time.time()
        rows[c] = run_condition(conf, net, None, trials, crit["trial_seed"], FIRST_PASS_4_METHODS, tau_c=tau_c, tau_ch=tau_ch)
        fin[c] = {r["method"]: r for r in finish(rows[c])}
        print(f"{c}: {time.time() - t0:.0f} s", flush=True)
        for r in fin[c].values():
            extra = (f"  flag {r['flag_rate']:.4f} dA/dB {r['dist_A']}/{r['dist_B']} neither {r['neither']}"
                     f" iso {r['iso_ok']}/{r['iso_n']}") if "flag_rate" in r and r["flagged"] else ""
            print(f"   {r['method']:<12} miss {r['chair_miss']:.3f}  lat {r['latency']:.2f}  rmse {r['rmse']:.4f}"
                  f"  chair-px {r['rmse_chair']:.4f}  fa/min {r['fa_per_min']:.1f}{extra}", flush=True)
    outcome = {}
    for variant in ("ct-grubbs", "ct-vote", "ct-gated"):
        cv = dict(crit3)
        cv["criteria"] = [dict(c, supervisor=variant) for c in crit3["criteria"]]
        outcome[variant] = evaluate3(cv, fin)
        for o in outcome[variant]:
            print(f"{variant:<10} {o['id']:<13} {'PASS' if o['passed'] else 'FAIL'}  " + " | ".join(o["detail"]))
    if not args.dry:
        report.save(os.path.join(ROOT, "results", "tof_twosensor_firstpass4.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), tau_c=tau_c,
                         tau_ch=tau_ch, trials=trials, cnn_seed=crit["cnn_seed"], trial_seed=crit["trial_seed"],
                         rows=rows, finished=fin, criteria=outcome))


# --- confirmatory study (criteria/tof_twosensor_confirm.yaml) -----------------------------------------

CONFIRM_FAULTED = ["sun_moderate_A", "sun_strong_A", "silent_moderate_B", "silent_strong_B", "both", "split"]


def confirm_seed(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor_confirm.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(1)
    sd = crit["seeds"][args.seed_index]
    net = F.load_cnn(sd["cnn"])
    tau_c, tau_ch, tau_inst = calibrate_tau_c(), calibrate_tau_ch(), calibrate_tau_inst()
    print(f"[seed {args.seed_index}] tau_c {tau_c:.4g}, tau_ch {tau_ch:.4g} m, tau_inst {tau_inst:.4g}", flush=True)
    trials = args.trials or crit["trials_per_seed"]
    rows = {}
    for c, cc in crit["conditions"].items():
        if c == "notes":
            continue
        conf = dict(sunlight=cc["sunlight_A"], region_A=cc["region_A"], interference=float(cc["interference_B"]),
                    region_B=cc["region_B"], chair="slow", b_noise=2.0)
        t0 = time.time()
        rows[c] = run_condition(conf, net, None, trials, sd["trials"], CONFIRM_METHODS,
                                tau_c=tau_c, tau_ch=tau_ch, tau_inst=tau_inst)
        r = {x["method"]: x for x in rows[c]}
        ratio = math.sqrt(r["ct-vote-r"]["sse"] / r["ct-conf"]["sse"])
        print(f"[seed {args.seed_index}] {c}: {time.time() - t0:.0f} s; rmse ratio vote-r/conf {ratio:.3f}", flush=True)
    if not args.dry:
        report.save(os.path.join(ROOT, "results", f"tof_twosensor_confirm_seed{args.seed_index}.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), seed=sd,
                         trials=trials, tau_c=tau_c, tau_ch=tau_ch, tau_inst=tau_inst, rows=rows))


def confirm_summary(seed_rows):
    """seed_rows: list over seeds of {condition: [rows]} -> per-condition per-method pooled stats, and the
    per-trial SSE arrays for paired bootstrap."""
    from harness.metrics import wilson
    conds = list(seed_rows[0])
    out = {}
    for c in conds:
        out[c] = {}
        for m in CONFIRM_METHODS:
            rs = [next(r for r in sr[c] if r["method"] == m) for sr in seed_rows]
            n = sum(r["n"] for r in rs)
            sse_t = np.concatenate([r["sse_trial"] for r in rs])
            miss = sum(r["chair_miss_k"] for r in rs)
            p, lo, hi = wilson(miss, n)
            frames = sum(r["frames"] for r in rs)
            d = dict(n=n, rmse=math.sqrt(sse_t.sum() / (n * rs[0]["npx_trial"])),
                     rmse_chair=math.sqrt(sum(r["sse_chair"] for r in rs) / max(sum(r["n_chair"] for r in rs), 1)),
                     chair_miss=p, chair_miss_lo=lo, chair_miss_hi=hi,
                     latency=sum(r["lat_sum"] for r in rs) / max(sum(r["lat_n"] for r in rs), 1),
                     fa_per_min=sum(r["onsets"] for r in rs) / (frames * F.DT / 60.0),
                     chair_processed=sum(r["proc"] for r in rs) / max(sum(r["chair_tiles"] for r in rs), 1),
                     iso_act_n=sum(r.get("iso_act_n", 0) for r in rs), iso_act_ok=sum(r.get("iso_act_ok", 0) for r in rs),
                     late_k=sum(r.get("late_k", 0) for r in rs), dist_A=sum(r.get("dist_A", 0) for r in rs),
                     dist_B=sum(r.get("dist_B", 0) for r in rs), flagged=sum(r.get("flagged", 0) for r in rs),
                     tile_frames=sum(r.get("tile_frames", 0) for r in rs), sse_trial=sse_t)
            out[c][m] = d
    return out


def boot_ratio(a, b, n_boot=1000, seed=1):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (n_boot, len(a)))
    r = np.sqrt(a[idx].sum(1) / b[idx].sum(1))
    return float(np.sqrt(a.sum() / b.sum())), float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def confirm_evaluate(S_):
    from harness.metrics import wilson
    V, C = "ct-vote-r", "ct-conf"
    res = []

    def ratio(c):
        return boot_ratio(S_[c][V]["sse_trial"], S_[c][C]["sse_trial"])
    det, ok = [], True
    for c in ("silent_moderate_B", "silent_strong_B"):
        r, lo, hi = ratio(c); ok &= r <= 0.8
        det.append(f"{c}: ratio {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 0.8")
    res.append(dict(id="C1-silent", passed=bool(ok), detail=det))
    det, ok = [], True
    for c in ("sun_moderate_A", "sun_strong_A"):
        r, lo, hi = ratio(c); ok &= r <= 1.1
        det.append(f"{c}: ratio {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.1")
    res.append(dict(id="C2-sun", passed=bool(ok), detail=det))
    r, lo, hi = ratio("healthy"); fa = S_["healthy"][V]["fa_per_min"]
    res.append(dict(id="C3-healthy", passed=bool(fa <= 5 and r <= 1.1),
                    detail=[f"alarms {fa:.2f}/min <= 5", f"ratio {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.1"]))
    n = sum(S_[c][V]["iso_act_n"] for c in CONFIRM_FAULTED if c != "split")
    k = sum(S_[c][V]["iso_act_ok"] for c in CONFIRM_FAULTED if c != "split")
    p, lo, hi = wilson(k, n) if n else (float("nan"),) * 3
    res.append(dict(id="C4-isolation", passed=bool(n and p >= 0.95), detail=[f"{k} / {n} = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.95"]))
    n = sum(S_[c][V]["n"] for c in CONFIRM_FAULTED)
    k = n - sum(S_[c][V]["late_k"] for c in CONFIRM_FAULTED)
    p, lo, hi = wilson(k, n)
    res.append(dict(id="C5-recovery", passed=bool(p >= 0.95), detail=[f"{k} / {n} trials cleared by frame 32 = {p:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.95"]))
    r, lo, hi = ratio("split")
    res.append(dict(id="C6-split", passed=bool(r <= 1.0), detail=[f"split: ratio {r:.3f} (95% CI {lo:.3f}-{hi:.3f}) <= 1.0"]))
    return res


def confirm_combine(args):
    import json
    from harness import report
    crit_path = os.path.join(ROOT, "criteria", "tof_twosensor_confirm.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = report.criteria_commit(crit_path)
    seeds = [json.load(open(os.path.join(ROOT, "results", f"tof_twosensor_confirm_seed{i}.json"))) for i in range(3)]
    for sdat in seeds:
        assert sdat["criteria_commit"] == crit_hash, "a seed run used different criteria"
    pooled = confirm_summary([sdat["rows"] for sdat in seeds])
    outcome = confirm_evaluate(pooled)
    per_seed = [confirm_evaluate(confirm_summary([sdat["rows"]])) for sdat in seeds]
    strip = lambda S_: {c: {m: {k: v for k, v in d.items() if k != "sse_trial"} for m, d in S_[c].items()} for c in S_}
    report.save(os.path.join(ROOT, "results", "tof_twosensor_confirm.json"),
                dict(criteria_commit=crit_hash, code_commits=[sdat["code_commit"] for sdat in seeds],
                     seeds=[sdat["seed"] for sdat in seeds], thresholds={k: seeds[0][k] for k in ("tau_c", "tau_ch", "tau_inst")},
                     pooled=strip(pooled), per_seed_summary=[strip(confirm_summary([sdat["rows"]])) for sdat in seeds],
                     criteria=outcome, per_seed_criteria=per_seed))
    for o in outcome:
        print(f"{o['id']:<13} {'PASS' if o['passed'] else 'FAIL'}  " + " | ".join(o["detail"]))
    for i, ps in enumerate(per_seed):
        print(f"seed {i}: " + ", ".join(f"{o['id']} {'PASS' if o['passed'] else 'FAIL'}" for o in ps))


# --- realism study runner ---------------------------------------------------------------------------------

REALISM_CONDS = ["healthy", "sun_moderate_A", "silent_uniform_B", "silent_structured_B", "silent_intermittent_B",
                 "two_silent", "both"]


def realism_seed(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit_path = os.path.join(ROOT, "criteria", "tof_realism.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(1)
    sd = crit["seeds"][args.seed_index]
    cnn_seed = args.cnn_override if (args.dry and args.cnn_override) else sd["cnn"]
    net = F.load_cnn(cnn_seed)
    tau_c, tau_ch, tau_inst = calibrate_realism()
    print(f"[seed {args.seed_index}] tau_c {tau_c:.4g}, tau_ch {tau_ch:.4g} m, tau_inst {tau_inst:.4g}", flush=True)
    trials = args.trials or crit["trials_per_seed"]
    rows = {}
    for c in REALISM_CONDS:
        conf = dict(sunlight=0.0, chair="slow", b_noise=2.0, realism=c)
        t0 = time.time()
        rows[c] = run_condition(conf, net, None, trials, sd["trials"], REALISM_METHODS,
                                tau_c=tau_c, tau_ch=tau_ch, tau_inst=tau_inst)
        r = {x["method"]: x for x in rows[c]}
        rr = lambda m: math.sqrt(r[m]["sse"] / r["ct-conf"]["sse"])
        print(f"[seed {args.seed_index}] {c}: {time.time() - t0:.0f} s; rmse/conf vote-r {rr('ct-vote-r'):.3f} "
              f"regional {rr('ct-vote-regional'):.3f} agree {rr('ct-agree'):.3f}", flush=True)
    if not args.dry:
        report.save(os.path.join(ROOT, "results", f"tof_realism_seed{args.seed_index}.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), seed=sd,
                         trials=trials, tau_c=tau_c, tau_ch=tau_ch, tau_inst=tau_inst, rows=rows))


def realism_summary(seed_rows):
    global CONFIRM_METHODS
    saved = CONFIRM_METHODS
    CONFIRM_METHODS = REALISM_METHODS
    try:
        return confirm_summary(seed_rows)
    finally:
        CONFIRM_METHODS = saved


def realism_evaluate(S_):
    from harness.metrics import wilson
    C, V, G = "ct-conf", "ct-vote-r", "ct-vote-regional"
    br = lambda c, a, b: boot_ratio(S_[c][a]["sse_trial"], S_[c][b]["sse_trial"])
    fmt = lambda c, a, b, bound: (lambda r: (r[0] <= bound, f"{c}: {a}/{b} {r[0]:.3f} (95% CI {r[1]:.3f}-{r[2]:.3f}) <= {bound}"))(br(c, a, b))
    res = []
    parts = [fmt("healthy", V, C, 1.1), fmt("healthy", G, C, 1.1)]
    fa = [(S_["healthy"][m]["fa_per_min"] <= 5, f"healthy alarms {m} {S_['healthy'][m]['fa_per_min']:.2f}/min <= 5") for m in (V, G)]
    res.append(dict(id="R1-healthy", passed=all(p for p, _ in parts + fa), detail=[d for _, d in fa + parts]))
    p = fmt("silent_uniform_B", V, C, 0.8); res.append(dict(id="R2-silent-uniform", passed=bool(p[0]), detail=[p[1]]))
    ps = [fmt("silent_structured_B", V, C, 0.8), fmt("silent_intermittent_B", V, C, 0.8)]
    res.append(dict(id="R3-structured-intermittent", passed=all(p for p, _ in ps), detail=[d for _, d in ps]))
    ps = [fmt("two_silent", G, C, 1.0), fmt("two_silent", G, V, 1.0)]
    res.append(dict(id="R4-two-silent", passed=all(p for p, _ in ps), detail=[d for _, d in ps]))
    p = fmt("both", G, "ct-agree", 1.0); res.append(dict(id="R5-both", passed=bool(p[0]), detail=[p[1]]))
    iso = {}
    for m in (V, G):
        n = sum(S_[c][m]["iso_act_n"] for c in REALISM_CONDS if c not in ("healthy", "two_silent"))
        k = sum(S_[c][m]["iso_act_ok"] for c in REALISM_CONDS if c not in ("healthy", "two_silent"))
        n2, k2 = S_["two_silent"][m]["iso_act_n"], S_["two_silent"][m]["iso_act_ok"]
        iso[m] = (wilson(k, n) if n else (float("nan"),) * 3, k, n, wilson(k2, n2) if n2 else (float("nan"),) * 3, k2, n2)
    (pv, lo, hi), k, n, _, _, _ = iso[V]
    det = [f"ct-vote-r: {k} / {n} = {pv:.4f} (95% CI {lo:.4f}-{hi:.4f}) >= 0.95"]
    for m in (G, V):
        (p1, l1, h1), k1, n1, (p2, l2, h2), k2, n2 = iso[m]
        if m == G:
            det.append(f"(reported) ct-vote-regional: {k1} / {n1} = {p1:.4f} ({l1:.4f}-{h1:.4f})")
        det.append(f"(reported) {m} two_silent: {k2} / {n2} = {p2:.4f} ({l2:.4f}-{h2:.4f})")
    res.append(dict(id="R6-isolation", passed=bool(n and pv >= 0.95), detail=det))
    ps = [fmt(c, G, V, 1.05) for c in REALISM_CONDS if c != "two_silent"]
    res.append(dict(id="R7-regional-no-harm", passed=all(p for p, _ in ps), detail=[d for _, d in ps]))
    return res


def realism_combine(args):
    import json
    from harness import report
    crit_hash = report.criteria_commit(os.path.join(ROOT, "criteria", "tof_realism.yaml"))
    seeds = [json.load(open(os.path.join(ROOT, "results", f"tof_realism_seed{i}.json"))) for i in range(3)]
    for sdat in seeds:
        assert sdat["criteria_commit"] == crit_hash, "a seed run used different criteria"
    pooled = realism_summary([sdat["rows"] for sdat in seeds])
    outcome = realism_evaluate(pooled)
    per_seed_S = [realism_summary([sdat["rows"]]) for sdat in seeds]
    per_seed = [realism_evaluate(x) for x in per_seed_S]
    strip = lambda S_: {c: {m: {k: v for k, v in d.items() if k != "sse_trial"} for m, d in S_[c].items()} for c in S_}
    report.save(os.path.join(ROOT, "results", "tof_realism.json"),
                dict(criteria_commit=crit_hash, code_commits=[sdat["code_commit"] for sdat in seeds],
                     seeds=[sdat["seed"] for sdat in seeds],
                     thresholds=[{k: sdat[k] for k in ("tau_c", "tau_ch", "tau_inst")} for sdat in seeds],
                     pooled=strip(pooled), per_seed_summary=[strip(x) for x in per_seed_S],
                     criteria=outcome, per_seed_criteria=per_seed))
    for o in outcome:
        print(f"{o['id']:<27} {'PASS' if o['passed'] else 'FAIL'}  " + " | ".join(o["detail"]))
    for i, ps in enumerate(per_seed):
        print(f"seed {i}: " + ", ".join(f"{o['id']} {'PASS' if o['passed'] else 'FAIL'}" for o in ps))


if __name__ == "__main__":
    main()
