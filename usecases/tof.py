"""Use case D (Phase 4b): time-of-flight depth camera in a simulated room.

Room 6 x 5 x 3 m (walls, floor, ceiling) with box obstacles, ray-cast in numpy. A 64 x 48 camera
(70 deg horizontal FOV) moves around the room on a known path at 10 frames/s. The "predicted
image" is the map rendered at the estimated pose (true pose + small pose noise per trial).

ToF sensor: returned amplitude A = A0 * albedo * cos(incidence) / d^2; per-pixel depth noise
std = K_N / A (capped at 0.5 m); the sensor also outputs the amplitude image, as real ToF
cameras do. Healthy data = this noise only.

Main: a small CNN depth denoiser (depth + log amplitude in, depth out) trained on clean
(healthy-noise) images only. Fallback / internal model: the predicted image.

Supervisors, per 8x8 tile (48 tiles):
  none            CNN output
  relay-switch    precision from the residual (measured - predicted depth), winsorized EWMA with
                  the relay's per-sample parameters (a tile-frame is 64 samples); the CNN's error at
                  that precision from an offline noise probe; while it exceeds the danger line
                  R2 = healthy variance of (truth - predicted), use the predicted image
  relay-blend     the static form of the bounded blend: the largest CNN share w with
                  w^2 V_cnn + (1 - w)^2 R2 <= R2 (prediction and CNN errors independent)
  nis             per-tile NIS of the residual against the amplitude-based noise model plus
                  R2, 3-frame window, chi-square 99%, calibrated on healthy data like elsewhere;
                  on alarm use the predicted image
  amplitude       standard practice: per pixel, CNN output where amplitude >= the healthy 5 cm
                  noise level, predicted image below it
  oracle          knows which tiles are faulty in which frames; predicted image there
Faults: sunlight (noise increase, amplitude unchanged), low-albedo region (an obstacle's
albedo falls, amplitude-aware), second-camera interference (bursty stripes of large errors,
amplitude unchanged), corner multipath (depth bias near concave corners), flying pixels
(mixed depths at depth edges).
Metrics: depth error per tile, obstacle-detection misses, phantom-obstacle false alarms;
a trial "fails" if any scored frame has a miss or a false alarm.
"""

import math
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
MODELS = os.path.join(ROOT, "models")

W_IMG, H_IMG, TILE = 64, 48, 8
FOV = math.radians(70)
ROOM = np.array([[0.0, 0.0, 0.0], [6.0, 5.0, 3.0]])
ROOM_ALB = {"floor": 0.35, "ceiling": 0.8, "wall": 0.6}
BOXES = [  # (min, max, albedo)
    ([1.0, 1.0, 0.0], [1.6, 1.6, 0.9], 0.5),
    ([4.2, 0.8, 0.0], [5.0, 1.4, 1.2], 0.7),
    ([2.6, 3.6, 0.0], [3.4, 4.2, 0.6], 0.3),
    ([4.6, 3.4, 0.0], [5.2, 4.4, 1.6], 0.6),
    ([0.6, 3.8, 0.0], [1.2, 4.4, 0.4], 0.8),
]
LOW_ALBEDO_BOX = 1
A0, K_N, SIGMA_CAP = 18.0, 0.01, 0.5
POSE_POS, POSE_ANG = 0.01, math.radians(0.3)
N_FRAMES, ONSET, DURATION = 40, 10, 20          # frames (10 Hz): healthy 0-9, fault 10-29, after
DETECT_TOL, PHANTOM_TOL, PHANTOM_FRAC = 0.15, 0.30, 0.2


# --- camera and ray casting ----------------------------------------------------------------

def _dirs_cam():
    f = (W_IMG / 2) / math.tan(FOV / 2)
    u = (np.arange(W_IMG) - W_IMG / 2 + 0.5) / f
    v = (np.arange(H_IMG) - H_IMG / 2 + 0.5) / f
    U, V = np.meshgrid(u, v)
    d = np.stack([np.ones_like(U), -U, -V], -1)          # camera x forward, y left, z up
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


DIRS_CAM = _dirs_cam()


def rot(yaw, pitch):
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    Rz = np.stack([np.stack([cy, -sy, 0 * cy], -1), np.stack([sy, cy, 0 * cy], -1),
                   np.stack([0 * cy, 0 * cy, 1 + 0 * cy], -1)], -2)
    Ry = np.stack([np.stack([cp, 0 * cp, sp], -1), np.stack([0 * cp, 1 + 0 * cp, 0 * cp], -1),
                   np.stack([-sp, 0 * cp, cp], -1)], -2)
    return Rz @ Ry


def path_pose(k):
    """True camera pose at frame k: circle of radius 1.4 m around the room centre, 1.2 m high,
    looking 60 deg inward of the direction of travel, 22 deg down.
    NOTE (found in the follow-up): rot() tilts the forward axis UP for negative pitch, so this path
    actually looks 22 deg up. Kept as is so results/tof.json reproduces; usecases/tof_followup.py
    uses the documented downward geometry."""
    a = 2 * np.pi * k / 80.0
    pos = np.array([3.0 + 1.4 * np.cos(a), 2.5 + 1.4 * np.sin(a), 1.2])
    yaw = a + np.pi / 2 + math.radians(60)
    return pos, yaw, math.radians(-22)


def render(pos, yaw, pitch, boxes=None, room=None):
    """pos (B, 3), yaw (B,), pitch (B,) -> depth (B,H,W), cos_inc, albedo, obj id (-1 = room).
    boxes / room default to the map (BOXES, ROOM); the follow-up passes perturbed ones."""
    boxes = BOXES if boxes is None else boxes
    room = ROOM if room is None else np.asarray(room, float)
    R = rot(yaw, pitch)                                   # (B, 3, 3)
    d = np.einsum("bij,hwj->bhwi", R, DIRS_CAM)           # (B, H, W, 3)
    o = pos[:, None, None, :]
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    # room: exit distance of the ray from inside the box
    t1 = (room[0] - o) * inv
    t2 = (room[1] - o) * inv
    tfar = np.maximum(t1, t2)
    axis = np.argmin(tfar, -1)
    t = np.min(tfar, -1)
    hit_max = np.take_along_axis(t2 >= t1, axis[..., None], -1)[..., 0]
    normal_sign = np.where(hit_max, -1.0, 1.0)          # inward normal
    alb = np.where(axis == 2, np.where(hit_max, ROOM_ALB["ceiling"], ROOM_ALB["floor"]), ROOM_ALB["wall"])
    obj = np.full(t.shape, -1)
    for i, (bmin, bmax, a) in enumerate(boxes):
        b1 = (np.array(bmin) - o) * inv
        b2 = (np.array(bmax) - o) * inv
        tn = np.minimum(b1, b2)
        tf = np.maximum(b1, b2)
        tnear = tn.max(-1)
        hit = (tnear <= tf.min(-1)) & (tnear > 1e-6) & (tnear < t)
        ax = np.argmax(tn, -1)
        ns = np.where(np.take_along_axis(b1 >= b2, ax[..., None], -1)[..., 0], 1.0, -1.0)
        t = np.where(hit, tnear, t)
        axis = np.where(hit, ax, axis)
        normal_sign = np.where(hit, ns, normal_sign)
        alb = np.where(hit, a, alb)
        obj = np.where(hit, i, obj)
    dn = np.take_along_axis(d, axis[..., None], -1)[..., 0]
    cos_inc = np.clip(np.abs(dn), 0.05, 1.0)
    depth = t * d[..., 0] * 0 + t                         # range along the ray
    return depth, cos_inc, alb, obj


def amplitude(depth, cos_inc, alb):
    return A0 * alb * cos_inc / np.maximum(depth, 0.1) ** 2


def noise_std(A):
    return np.minimum(K_N / np.maximum(A, 1e-6), SIGMA_CAP)


def corner_mask(depth, obj, pos, yaw, pitch):
    """Pixels within 0.4 m of a concave room edge (wall-wall or wall-floor), where multipath
    adds path length."""
    R = rot(yaw, pitch)
    d = np.einsum("bij,hwj->bhwi", R, DIRS_CAM)
    p = pos[:, None, None, :] + depth[..., None] * d
    dist = np.minimum(np.minimum(p[..., 0], ROOM[1, 0] - p[..., 0]), np.minimum(p[..., 1], ROOM[1, 1] - p[..., 1]))
    near_two = (np.sort(np.stack([p[..., 0], ROOM[1, 0] - p[..., 0], p[..., 1], ROOM[1, 1] - p[..., 1], p[..., 2]], -1), -1)[..., 1] < 0.4)
    return near_two & (obj < 0)


def edge_mask(depth):
    """Depth discontinuities (> 0.3 m to a 4-neighbour)."""
    e = np.zeros(depth.shape, bool)
    dx = np.abs(np.diff(depth, axis=-1)) > 0.3
    dy = np.abs(np.diff(depth, axis=-2)) > 0.3
    e[..., :, 1:] |= dx; e[..., :, :-1] |= dx
    e[..., 1:, :] |= dy; e[..., :-1, :] |= dy
    return e


# --- CNN denoiser ------------------------------------------------------------------------------

class Denoiser(nn.Module):
    def __init__(self, ch=24):
        super().__init__()
        self.net = nn.Sequential(nn.Conv2d(2, ch, 3, padding=1), nn.ReLU(),
                                 nn.Conv2d(ch, ch, 3, padding=1), nn.ReLU(),
                                 nn.Conv2d(ch, ch, 3, padding=1), nn.ReLU(),
                                 nn.Conv2d(ch, 1, 3, padding=1))

    def forward(self, depth, amp):
        x = torch.stack([depth / 5.0, torch.log(amp.clamp(min=1e-3)) / 3.0], 1)
        return depth + self.net(x)[:, 0] * 0.5


def random_views(n, rng):
    pos = np.stack([rng.uniform(0.6, 5.4, n), rng.uniform(0.6, 4.4, n), rng.uniform(0.6, 2.0, n)], 1)
    return pos, rng.uniform(-np.pi, np.pi, n), rng.uniform(math.radians(-30), math.radians(10), n)


def healthy_frames(n, rng):
    pos, yaw, pitch = random_views(n, rng)
    depth, cos_inc, alb, obj = render(pos, yaw, pitch)
    A = amplitude(depth, cos_inc, alb)
    meas = depth + noise_std(A) * rng.standard_normal(depth.shape)
    return meas, A, depth


def train_cnn(seed=20261005, steps=1500, batch=32):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = Denoiser()
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for i in range(steps):
        meas, A, depth = (torch.tensor(x, dtype=torch.float32) for x in healthy_frames(batch, rng))
        loss = ((net(meas, A) - depth).abs()).mean()
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        if i % 250 == 0 or i == steps - 1:
            print(f"    step {i:>4}  L1 {loss.item():.4f} m", flush=True)
    return net


def load_cnn():
    path = os.path.join(MODELS, "tof_cnn.pt")
    net = Denoiser()
    if os.path.exists(path):
        net.load_state_dict(torch.load(path))
    else:
        print("  training ToF CNN on clean images")
        net = train_cnn()
        os.makedirs(MODELS, exist_ok=True)
        torch.save(net.state_dict(), path)
    net.eval()
    return net


# --- faults ------------------------------------------------------------------------------------

FAULTS = ["sunlight", "low_albedo", "interference", "multipath", "flying"]


def apply_fault(kind, sev, depth, A, obj, cmask, emask, noise):
    """Image-space faults. sev: (B,1,1). depth/A: healthy measured depth and amplitude (B,H,W).
    Returns faulty depth, reported amplitude, and the affected-pixel mask (for the oracle).
    All random draws are made whatever the severity (common random numbers)."""
    B = depth.shape[0]
    z = noise.normal(H_IMG, W_IMG)
    u = noise.uniform(H_IMG, W_IMG)
    rows = noise.uniform(H_IMG, 1)
    on = sev > 0
    if kind == "sunlight":
        m = np.zeros(depth.shape, bool); m[..., W_IMG // 2:] = True
        return depth + np.where(m, sev * 0.01 * z, 0.0), A, m & on
    if kind == "low_albedo":
        # handled by rendering with reduced albedo: here only the mask; see measure()
        m = obj == LOW_ALBEDO_BOX
        return depth, A, m & on
    if kind == "interference":
        m = np.broadcast_to(rows < 0.1, depth.shape)
        return depth + np.where(m, sev * 0.05 * z, 0.0), A, m & on
    if kind == "multipath":
        return depth + np.where(cmask, sev * 0.05, 0.0), A * np.where(cmask & on, 1.1, 1.0), cmask & on
    if kind == "flying":
        lo = _minmax3(depth, np.minimum)
        hi = _minmax3(depth, np.maximum)
        flip = emask & (u < np.minimum(sev, 1.0))
        return np.where(flip, lo + (hi - lo) * rows[..., :1] * 0 + (hi - lo) * u, depth), A, flip
    raise ValueError(kind)


def _minmax3(x, fn):
    p = np.pad(x, ((0, 0), (1, 1), (1, 1)), mode="edge")
    out = x.copy()
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out = fn(out, p[:, dy:dy + H_IMG, dx:dx + W_IMG])
    return out


# --- supervisors (per tile) ----------------------------------------------------------------------

SUPS = ["none", "relay-switch", "relay-blend", "nis", "amplitude", "oracle"]
RELAY_ALPHA, RELAY_CLIP, RELAY_BURST, RELAY_HYST = 0.02, 9.0, 25, 0.2   # as in harness.supervisors
NT_Y, NT_X = H_IMG // TILE, W_IMG // TILE
A_THRESH = K_N / 0.05          # amplitude at which the healthy noise model gives 5 cm
NIS_WINDOW = 3


def tiles(x):
    """(B,H,W) -> (B, NT_Y, NT_X, TILE*TILE)."""
    B = x.shape[0]
    return x.reshape(B, NT_Y, TILE, NT_X, TILE).transpose(0, 1, 3, 2, 4).reshape(B, NT_Y, NT_X, TILE * TILE)


def untile_weight(w):
    """(B, NT_Y, NT_X) -> (B, H, W)."""
    return np.repeat(np.repeat(w, TILE, 1), TILE, 2)


class RelayTiles:
    def __init__(self, B, model, switch):
        self.m, self.switch = model, switch
        self.ewma = np.full((B, NT_Y, NT_X), 2 * model["R2"])
        self.instinct = np.zeros((B, NT_Y, NT_X), bool)

    def step(self, resid):
        r2 = tiles(resid) ** 2
        cap = RELAY_CLIP * self.ewma[..., None]
        burst = (r2 > cap).sum(-1) > RELAY_BURST
        r2c = np.where(burst[..., None], r2, np.minimum(r2, cap))
        a_n = 1 - (1 - RELAY_ALPHA) ** r2.shape[-1]          # 64 samples per tile-frame
        self.ewma = (1 - a_n) * self.ewma + a_n * r2c.mean(-1)
        noise_var = np.maximum(self.ewma - self.m["R2"], 0.1 * self.ewma)
        V = np.interp(np.log(1.0 / noise_var), self.m["log_pi"], self.m["V"])
        R2 = self.m["R2"]
        if self.switch:
            self.instinct = np.where(self.instinct, V > R2 * (1 - RELAY_HYST), V > R2)
            return np.where(self.instinct, 0.0, 1.0)
        return np.where(V <= R2, 1.0, np.clip(2 * R2 / (V + R2), 0.0, 1.0))


class NISTiles:
    def __init__(self, B, model):
        self.m = model
        self.buf = np.zeros((NIS_WINDOW, B, NT_Y, NT_X)); self.k = 0

    def step(self, resid, A):
        q = tiles(resid ** 2 / (noise_std(A) ** 2 + self.m["R2"])).mean(-1) / self.m["nis_norm"]
        self.buf[self.k % NIS_WINDOW] = q; self.k += 1
        return np.where(self.buf.sum(0) > self.m["nis_thresh"], 0.0, 1.0)


# --- one run: all supervisors, all severities, all trials ------------------------------------------

class _Noise:
    def __init__(self, n, rng):
        self.n_base, self.rng = n, rng

    def normal(self, *s):
        return self.rng.standard_normal((self.n_base,) + s)

    def uniform(self, *s):
        return self.rng.random((self.n_base,) + s)


def measure(kind, sev_b, pos_t, yaw_t, pitch_t, B, noise):
    """Healthy render + ToF noise + fault for B = sev x trial images."""
    depth, cos_inc, alb, obj = render(pos_t[None], np.array([yaw_t]), np.array([pitch_t]))
    depth, cos_inc, alb, obj = (np.broadcast_to(x, (B,) + x.shape[1:]).copy() for x in (depth, cos_inc, alb, obj))
    if kind == "low_albedo":
        alb = np.where(obj == LOW_ALBEDO_BOX, alb / (1 + sev_b), alb)
    A = amplitude(depth, cos_inc, alb)
    meas = depth + noise_std(A) * noise.normal(H_IMG, W_IMG)
    cm = corner_mask(depth[:1], obj[:1], pos_t[None], np.array([yaw_t]), np.array([pitch_t]))
    cm = np.broadcast_to(cm, depth.shape)
    em = np.broadcast_to(edge_mask(depth[:1]), depth.shape)
    meas, A_rep, affected = apply_fault(kind, sev_b, meas, A, obj, cm, em, noise)
    return depth, obj, np.maximum(meas, 0.05), A_rep, affected


def run_fault(kind, severities, trials, model, net, seed):
    rng = np.random.default_rng(seed)
    V_, T_ = len(severities), trials
    B = V_ * T_
    sev_b = np.repeat(np.asarray(severities, float), T_)[:, None, None]
    noise = _Noise(B, rng)
    pose_rng = np.random.default_rng(seed + 1)
    relays = {"relay-switch": RelayTiles(B, model, True), "relay-blend": RelayTiles(B, model, False)}
    nis = NISTiles(B, model)
    fail = {s: np.zeros(B, bool) for s in SUPS}
    miss = {s: np.zeros(B) for s in SUPS}
    phantom = {s: np.zeros(B) for s in SUPS}
    err = {s: np.zeros(B) for s in SUPS}
    alarm_first = {s: np.full(B, np.inf) for s in SUPS}
    fa_healthy = {s: np.zeros(B) for s in SUPS}
    sup_time = {s: 0.0 for s in SUPS}
    for k in range(N_FRAMES):
        pos, yaw, pitch = path_pose(k)
        active = ONSET <= k < ONSET + DURATION
        depth, obj, meas, A, affected = measure(kind if active else "sunlight", sev_b if active else 0 * sev_b,
                                                pos, yaw, pitch, B, noise)
        # predicted image at the estimated pose (per trial, shared across severities)
        pe = pos[None] + POSE_POS * pose_rng.standard_normal((T_, 3))
        ye = yaw + POSE_ANG * pose_rng.standard_normal(T_)
        pie = pitch + POSE_ANG * pose_rng.standard_normal(T_)
        pred = np.tile(render(pe, ye, pie)[0], (V_, 1, 1))
        with torch.no_grad():
            cnn = net(torch.tensor(meas, dtype=torch.float32), torch.tensor(A, dtype=torch.float32)).numpy().astype(float)
        resid = meas - pred
        outs, alarms = {}, {}
        t0 = time.perf_counter(); outs["none"] = cnn; alarms["none"] = np.zeros(B, bool); sup_time["none"] += time.perf_counter() - t0
        for name, rel in relays.items():
            t0 = time.perf_counter()
            w = rel.step(resid)
            outs[name] = untile_weight(w) * cnn + (1 - untile_weight(w)) * pred
            alarms[name] = (w < 0.5).any((1, 2))
            sup_time[name] += time.perf_counter() - t0
        t0 = time.perf_counter()
        w = nis.step(resid, A)
        outs["nis"] = untile_weight(w) * cnn + (1 - untile_weight(w)) * pred
        alarms["nis"] = (w < 0.5).any((1, 2)); sup_time["nis"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        okA = A >= A_THRESH
        outs["amplitude"] = np.where(okA, cnn, pred)
        alarms["amplitude"] = (~okA).mean((1, 2)) > 0.05; sup_time["amplitude"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        ftile = tiles(affected).any(-1) if active else np.zeros((B, NT_Y, NT_X), bool)
        outs["oracle"] = np.where(untile_weight(ftile), pred, cnn)
        alarms["oracle"] = ftile.any((1, 2)); sup_time["oracle"] += time.perf_counter() - t0
        # metrics
        for s in SUPS:
            o = outs[s]
            e = np.abs(o - depth)
            err[s] += e.mean((1, 2)) / N_FRAMES
            m_frame = np.zeros(B, bool)
            for i in range(len(BOXES)):
                pix = obj[0] == i
                if pix.sum() >= 20:
                    med = np.median(e[:, pix], axis=1)
                    m_frame |= med > DETECT_TOL
            bg_t = tiles(np.broadcast_to(obj[:1] < 0, depth.shape)).all(-1)
            ph = tiles(o < depth - PHANTOM_TOL).mean(-1) >= PHANTOM_FRAC
            p_frame = (ph & bg_t).any((1, 2))
            miss[s] += m_frame; phantom[s] += p_frame
            fail[s] |= m_frame | p_frame
            if active:
                alarm_first[s] = np.where(np.isinf(alarm_first[s]) & alarms[s], (k - ONSET) / 10.0, alarm_first[s])
            elif k < ONSET:
                fa_healthy[s] += alarms[s]
    rows = []
    from harness.metrics import wilson
    for s in SUPS:
        for v, sv in enumerate(severities):
            sl = slice(v * T_, (v + 1) * T_)
            kf = int(fail[s][sl].sum())
            p, lo, hi = wilson(kf, T_)
            det = np.isfinite(alarm_first[s][sl])
            rows.append(dict(supervisor=s, severity=float(sv), n=T_, fail=p, fail_lo=lo, fail_hi=hi,
                             depth_err=float(err[s][sl].mean()), misses=float(miss[s][sl].mean()),
                             phantoms=float(phantom[s][sl].mean()), detected=float(det.mean()),
                             delay=float(np.median(alarm_first[s][sl][det])) if det.any() else float("inf"),
                             healthy_alarm_frames=float(fa_healthy[s][sl].mean()),
                             us_per_frame=1e6 * sup_time[s] / N_FRAMES / B))
    return rows


# --- relay model, calibration ---------------------------------------------------------------------

PROBE_PI = np.logspace(0, 5, 16)


@torch.no_grad()
def probe_cnn(net, seed=7, n=64):
    """CNN output error variance per pixel when the input depth noise is white at precision Pi
    (amplitude image unchanged, like sunlight)."""
    rng = np.random.default_rng(seed)
    pos, yaw, pitch = random_views(n, rng)
    depth, cos_inc, alb, _ = render(pos, yaw, pitch)
    A = amplitude(depth, cos_inc, alb)
    V = []
    for pi in PROBE_PI:
        meas = depth + rng.standard_normal(depth.shape) / math.sqrt(pi)
        out = net(torch.tensor(meas, dtype=torch.float32), torch.tensor(A, dtype=torch.float32)).numpy()
        V.append(float(((out - depth) ** 2).mean()))
    return np.array(V)


def healthy_calibration(net, seed=31, trials=200):
    """On healthy frames along the path: R2 = var(truth - predicted) (pose-noise prediction error),
    and the NIS normalization and 3-frame threshold (99.95% quantile)."""
    rng = np.random.default_rng(seed)
    noise = _Noise(trials, rng)
    d2, qs = [], []
    buf = []
    for k in range(N_FRAMES):
        pos, yaw, pitch = path_pose(k)
        depth, obj, meas, A, _ = measure("sunlight", np.zeros((trials, 1, 1)), pos, yaw, pitch, trials, noise)
        pe = pos[None] + POSE_POS * rng.standard_normal((trials, 3))
        pred = render(pe, yaw + POSE_ANG * rng.standard_normal(trials), pitch + POSE_ANG * rng.standard_normal(trials))[0]
        d2.append(((depth - pred) ** 2).mean())
        buf.append((meas - pred, A))
    R2 = float(np.mean(d2))
    q = np.array([tiles(r ** 2 / (noise_std(a) ** 2 + R2)).mean(-1) for r, a in buf])   # (frames, B, ty, tx)
    norm = float(q.mean())
    qn = q / norm
    w = qn[2:] + qn[1:-1] + qn[:-2]
    thresh = float(np.quantile(w, 0.9995))
    return R2, norm, thresh


def main():
    import argparse
    import json
    from harness import report
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    crit_path = os.path.join(ROOT, "criteria", "tof.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(4)
    net = load_cnn()
    V = probe_cnn(net)
    R2, norm, thresh = healthy_calibration(net)
    model = dict(R2=R2, log_pi=np.log(PROBE_PI), V=V, nis_norm=norm, nis_thresh=thresh)
    print(f"R2 (healthy prediction error variance) {R2:.4g} m^2; NIS norm {norm:.3g}, 3-frame threshold {thresh:.3g}")
    print("CNN error variance vs input precision: " + ", ".join(f"Pi {p:.2g}: {v:.3g}" for p, v in zip(PROBE_PI, V)))
    trials = args.trials or crit["trials"]
    rows_by_fault = {}
    for name, fc in crit["faults"].items():
        t0 = time.time()
        rows = run_fault(fc["kind"], fc["severities"], trials, model, net, crit["seed"])
        rows_by_fault[name] = rows
        print(f"\n=== tof: {name}, {trials} trials, {time.time() - t0:.0f} s ===")
        print(f"{'supervisor':<13} {'sev':>7} | {'fail':>6} {'misses':>7} {'phantoms':>8} {'depth_err':>9} {'detected':>8} {'delay':>6} {'h_alarm':>7}")
        for r in rows:
            print(f"{r['supervisor']:<13} {r['severity']:>7.3g} | {r['fail']:>6.3f} {r['misses']:>7.2f} {r['phantoms']:>8.2f} "
                  f"{r['depth_err']:>9.4f} {r['detected']:>8.2f} {r['delay']:>6.2f} {r['healthy_alarm_frames']:>7.2f}", flush=True)
    outcome = report.evaluate(crit, rows_by_fault)
    print("\nPre-registered criteria")
    for cid, ok, detail in outcome:
        print(f"  {cid:<20} {'PASS' if ok else 'FAIL'}")
        for f, fok, d in detail:
            print(f"      {f:<13} {'ok ' if fok else 'no '} {d}")
    if args.dry:
        return
    report.save(os.path.join(ROOT, "results", "tof.json"),
                dict(usecase="tof", criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT),
                     trials=trials, relay_model=dict(R2=R2, pi=PROBE_PI.tolist(), V=V.tolist(), nis_norm=norm,
                                                      nis_thresh=thresh),
                     rows=rows_by_fault,
                     criteria=[dict(id=c, passed=ok, detail=[list(x) for x in d]) for c, ok, d in outcome]))
    report.plot_failure_vs_severity(rows_by_fault, os.path.join(ROOT, "figures", "tof_failure.png"),
                                    f"tof: failure rate (any obstacle miss or phantom) vs severity, {trials} trials per point",
                                    {k: v.get("severity_unit", "severity")[:80] for k, v in crit["faults"].items()},
                                    sups=SUPS)


if __name__ == "__main__":
    main()
