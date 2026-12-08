"""ToF follow-up (criteria/tof_followup.yaml): why the relay won on sunlight, and does the win
survive stronger baselines, ablations and realistic map errors.

Reuses usecases/tof.py (room, camera path, ray casting, CNN denoiser, obstacle-miss rule). New here:
  - sunlight as ambient light: ambient level B = s^2 on the sunlit (right) half, shot noise
    K_N sqrt(B) / A added to the depth noise, amplitude unchanged, ambient image reported;
  - the fixed-gain Eq. 2 relay (G from the CNN noise probe, lambda / Sigma / R2 from healthy data);
  - baselines: SNR/ambient confidence, per-pixel Mehra AKF, NIS, amplitude; ablations: residual
    threshold (no Eq. 2), self-reference (no map), global (no tiles), switch (no blend);
  - conditions: sunlight sweep, pose-error sweep, map-geometry error, an unmapped chair.
Run: python3 -m usecases.tof_followup [--trials N] [--seeds K] [--dry]
"""

import math
import os
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import tof as T  # noqa: E402

DT = 0.1                                        # frame period (s)
H, W, TILE = T.H_IMG, T.W_IMG, T.TILE
SUN = np.zeros((H, W), bool); SUN[:, W // 2:] = True
SUN_T = T.tiles(SUN[None]).any(-1)[0]           # (NT_Y, NT_X) sunlit tiles
DEPTH_MAX = 10.0
CONF_STD = 0.05                                  # 5 cm confidence threshold (amplitude, snr-conf)
ALPHA, CLIP, BURST, HYST = T.RELAY_ALPHA, T.RELAY_CLIP, T.RELAY_BURST, T.RELAY_HYST
AKF_WIN = 5
TAU_Q = 0.995
CHAIR_SIZE, CHAIR_ALB = (0.5, 0.5, 0.9), 0.5
SUPS = ["none", "amplitude", "snr-conf", "nis", "akf", "relay-blend",
        "resid-thresh", "self-ref", "global", "switch", "oracle"]
CNN_FILE = "tof_fu_cnn_s{}.pt"


# --- camera geometry (amendment A4) -----------------------------------------------------------------
# tof.rot() tilts the forward axis up for negative pitch, so the benchmark path (pitch -22 deg,
# documented as "22 deg down") looked 22 deg UP and the training views (-30..10 deg) were mostly
# upward too. Obstacles almost never reached 20 px in the fault window, so every benchmark sunlight
# failure was a phantom. The follow-up uses the documented geometry: path 22 deg down, training
# views 30 deg down to 10 deg up.

def path_pose(k):
    pos, yaw, pitch = T.path_pose(k)
    return pos, yaw, -pitch


def random_views(n, rng):
    pos, yaw, pitch = T.random_views(n, rng)
    return pos, yaw, -pitch


def healthy_frames(n, rng):
    pos, yaw, pitch = random_views(n, rng)
    depth, cos_inc, alb, _ = T.render(pos, yaw, pitch)
    A = T.amplitude(depth, cos_inc, alb)
    return depth + T.noise_std(A) * rng.standard_normal(depth.shape), A, depth


def train_cnn(seed, steps=1500, batch=32):
    """tof.train_cnn's recipe on the corrected view distribution; healthy data only."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = T.Denoiser()
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for i in range(steps):
        meas, A, depth = (torch.tensor(x, dtype=torch.float32) for x in healthy_frames(batch, rng))
        loss = ((net(meas, A) - depth).abs()).mean()
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        if i % 500 == 0 or i == steps - 1:
            print(f"    step {i:>4}  L1 {loss.item():.4f} m", flush=True)
    return net


# --- sensor ---------------------------------------------------------------------------------------

def sense(depth, cos_inc, alb, s, z):
    """depth etc. (B,H,W); s (B,1,1) sunlight severity (sqrt of ambient); z (B,H,W) N(0,1).
    -> measured depth, amplitude, ambient image, true noise std."""
    A = T.amplitude(depth, cos_inc, alb)
    amb = np.where(SUN, s ** 2, 0.0)
    std = np.sqrt(T.noise_std(A) ** 2 + (T.K_N * np.sqrt(amb) / np.maximum(A, 1e-6)) ** 2)
    meas = np.clip(depth + std * z, 0.05, DEPTH_MAX)
    return meas, A, amb, std


def snr_std(A, amb):
    """Per-pixel depth noise the sensor reports from amplitude and ambient (shot-noise model)."""
    return T.K_N * np.sqrt(1.0 + amb) / np.maximum(A, 1e-6)


def median5(x):
    p = np.pad(x, ((0, 0), (2, 2), (2, 2)), mode="edge")
    v = np.lib.stride_tricks.sliding_window_view(p, (5, 5), axis=(1, 2))
    return np.median(v.reshape(v.shape[:3] + (25,)), -1)


# --- tiling (any tile grid) -----------------------------------------------------------------------

def tiles(x, ny, nx):
    B = x.shape[0]
    return x.reshape(B, ny, H // ny, nx, W // nx).transpose(0, 1, 3, 2, 4).reshape(B, ny, nx, -1)


def untile(w):
    B, ny, nx = w.shape
    return np.repeat(np.repeat(w, H // ny, 1), W // nx, 2)


# --- the relay ------------------------------------------------------------------------------------

def eq2(G, pi, lam, Sigma):
    """Fixed-gain Eq. 2: steady-state error variance of a gain-G filter on an OU latent."""
    return (Sigma + 0.5 * G ** 2 / pi) / (lam + G)


def solve_gain(V, pi, lam, Sigma):
    """Larger G with eq2(G, pi) = V; None if no real root (V below Eq. 2's minimum)."""
    disc = V ** 2 - 2 * (Sigma - V * lam) / pi
    if disc < 0:
        return None
    return pi * (V + math.sqrt(disc))


def opt_gain(pi, lam, Sigma):
    """The G minimizing Eq. 2 at precision pi (amendment A1 uses it when no G reproduces the probe)."""
    return math.sqrt(lam ** 2 + 2 * Sigma * pi) - lam


class Relay:
    """Tile relay. EWMA precision estimator as in the benchmark (winsorized, per-sample alpha,
    64 samples per tile-frame whatever the tile size). V from `vfun(ewma)`; weight from the
    bounded blend (mode 'blend') or a hysteresis switch (mode 'switch')."""

    def __init__(self, B, ny, nx, R2, vfun, ewma0, mode="blend"):
        self.ny, self.nx, self.R2, self.vfun, self.mode = ny, nx, R2, vfun, mode
        self.ewma = np.full((B, ny, nx), float(ewma0))
        self.on = np.zeros((B, ny, nx), bool)
        self.a_n = 1 - (1 - ALPHA) ** (TILE * TILE)

    def step(self, resid):
        r2 = tiles(resid, self.ny, self.nx) ** 2
        n = r2.shape[-1]
        cap = CLIP * self.ewma[..., None]
        burst = (r2 > cap).sum(-1) > BURST * n / (TILE * TILE)
        r2c = np.where(burst[..., None], r2, np.minimum(r2, cap))
        self.ewma = (1 - self.a_n) * self.ewma + self.a_n * r2c.mean(-1)
        V = self.vfun(self.ewma)
        if self.mode == "switch":
            self.on = np.where(self.on, V > self.R2 * (1 - HYST), V > self.R2)
            return np.where(self.on, 0.0, 1.0)
        return np.minimum(1.0, 2 * self.R2 / (V + self.R2))


def eq2_vfun(m):
    """ewma -> V: tile noise variance n = max(ewma - R2, 0.1 ewma), Pi = 1 / (n dt), fixed-gain Eq. 2."""
    def f(ewma):
        n = np.maximum(ewma - m["R2"], 0.1 * ewma)
        return eq2(m["G"], 1.0 / (n * DT), m["lam"], m["Sigma"])
    return f


def thresh_vfun(R2, tau):
    return lambda ewma: R2 * ewma / tau


# --- scenes ---------------------------------------------------------------------------------------

def perturbed_scene(rng, e):
    """Map-geometry error: every box face and room wall plane moved by N(0, e^2)."""
    room = T.ROOM + e * rng.standard_normal((2, 3))
    boxes = []
    for bmin, bmax, a in T.BOXES:
        lo = np.array(bmin) + e * rng.standard_normal(3)
        hi = np.array(bmax) + e * rng.standard_normal(3)
        lo[2] = 0.0                                   # boxes stand on the floor
        hi = np.maximum(hi, lo + 0.1)
        boxes.append((lo.tolist(), hi.tolist(), a))
    return boxes, room


def chair_positions(rng, n):
    out = []
    for _ in range(n):
        r, a = 0.8 * math.sqrt(rng.random()), 2 * math.pi * rng.random()
        c = np.array([3.0 + r * math.cos(a), 2.5 + r * math.sin(a)])
        lo = [c[0] - CHAIR_SIZE[0] / 2, c[1] - CHAIR_SIZE[1] / 2, 0.0]
        hi = [c[0] + CHAIR_SIZE[0] / 2, c[1] + CHAIR_SIZE[1] / 2, CHAIR_SIZE[2]]
        out.append(T.BOXES + [(lo, hi, CHAIR_ALB)])
    return out


def build_condition(name, cc, seed):
    """-> dict(levels, sun (per level), pose (cm, deg per level), scenes per level (list of
    (boxes, room) variants; trial i uses variant i mod len))."""
    rng = np.random.default_rng(seed + 7)
    nominal = [(None, None)]
    if name == "sunlight":
        lv = cc["severities"]
        return dict(levels=lv, sun=lv, pose=[(1, 0.3)] * len(lv), scenes=[nominal] * len(lv))
    if name.startswith("pose"):
        lv = [p[0] for p in cc["pose_levels_cm_deg"]]
        return dict(levels=lv, sun=[cc["sunlight"]] * len(lv), pose=[tuple(p) for p in cc["pose_levels_cm_deg"]],
                    scenes=[nominal] * len(lv))
    if name.startswith("map"):
        lv = cc["map_error_cm"]
        scenes = [[perturbed_scene(rng, e / 100.0) for _ in range(cc["variants_per_level"])] if e > 0 else nominal
                  for e in lv]
        return dict(levels=lv, sun=[cc["sunlight"]] * len(lv), pose=[(1, 0.3)] * len(lv), scenes=scenes)
    if name == "chair":
        lv = cc["sunlight"]
        ch = [(b, None) for b in chair_positions(rng, cc["chairs"])]
        return dict(levels=lv, sun=lv, pose=[(1, 0.3)] * len(lv), scenes=[ch] * len(lv))
    raise ValueError(name)


# --- calibration (healthy data only) --------------------------------------------------------------

def _path_frames(trials, seed):
    """Healthy frames along the path at the nominal pose noise: yields depth, obj, meas, A, pred."""
    rng = np.random.default_rng(seed)
    for k in range(T.N_FRAMES):
        pos, yaw, pitch = path_pose(k)
        d, c, a, o = T.render(pos[None], np.array([yaw]), np.array([pitch]))
        d, c, a, o = (np.broadcast_to(x, (trials,) + x.shape[1:]).copy() for x in (d, c, a, o))
        meas, A, _, _ = sense(d, c, a, np.zeros((trials, 1, 1)), rng.standard_normal((trials, H, W)))
        pe = pos[None] + T.POSE_POS * rng.standard_normal((trials, 3))
        pred = T.render(pe, yaw + T.POSE_ANG * rng.standard_normal(trials),
                        pitch + T.POSE_ANG * rng.standard_normal(trials))[0]
        yield d, o, meas, A, pred


def _ou_fit(errs):
    """errs (frames, trials, H, W) -> lambda, Sigma, R2, rho1 (pooled lag-1 autocorrelation)."""
    e = np.asarray(errs)
    R2 = float((e ** 2).mean())
    rho = float((e[1:] * e[:-1]).mean() / (e ** 2).mean())
    lam = -math.log(max(rho, 1e-3)) / DT
    return lam, lam * R2, R2, rho


@torch.no_grad()
def probe_at(net, sigma, seed=7, n=64):
    """CNN output error variance per pixel with white input noise of std sigma (amplitude image
    unchanged, as under sunlight)."""
    rng = np.random.default_rng(seed)
    pos, yaw, pitch = random_views(n, rng)
    depth, cos_inc, alb, _ = T.render(pos, yaw, pitch)
    A = T.amplitude(depth, cos_inc, alb)
    meas = depth + sigma * rng.standard_normal(depth.shape)
    out = net(torch.tensor(meas, dtype=torch.float32), torch.tensor(A, dtype=torch.float32)).numpy()
    return float(((out - depth) ** 2).mean())


def calibrate(net, seed=31, trials=200):
    e_map, e_self, noise_var, resid, resid_self, amps = [], [], [], [], [], []
    for d, o, meas, A, pred in _path_frames(trials, seed):
        ref = median5(meas)
        e_map.append(d - pred); e_self.append(d - ref)
        noise_var.append(float((T.noise_std(A) ** 2).mean()))
        resid.append(meas - pred); resid_self.append(meas - ref); amps.append(A)
    lam, Sig, R2, rho = _ou_fit(e_map)
    lam_s, Sig_s, R2_s, rho_s = _ou_fit(e_self)
    var_h = float(np.mean(noise_var))
    pi_h = 1.0 / (var_h * DT)
    V_probe = probe_at(net, math.sqrt(var_h))
    G_root = solve_gain(V_probe, pi_h, lam, Sig)
    G = opt_gain(pi_h, lam, Sig) if G_root is None else G_root       # amendment A1
    m = dict(lam=lam, Sigma=Sig, R2=R2, rho1=rho, var_h=var_h, pi_h=pi_h, V_probe=V_probe, G_root=G_root,
             G=G, V_healthy_eq2=eq2(G, pi_h, lam, Sig),
             self=dict(lam=lam_s, Sigma=Sig_s, R2=R2_s, rho1=rho_s, G=G))
    # healthy tile EWMA: its mean seeds every relay; its 99.5% quantile is the ablation threshold
    ny, nx = T.NT_Y, T.NT_X
    rel = Relay(trials, ny, nx, R2, lambda x: 0 * x, (np.asarray(resid[0]) ** 2).mean())
    rs = Relay(trials, ny, nx, R2_s, lambda x: 0 * x, (np.asarray(resid_self[0]) ** 2).mean())
    rg = Relay(trials, 1, 1, R2, lambda x: 0 * x, (np.asarray(resid[0]) ** 2).mean())
    ew, ews, ewg = [], [], []
    for r, rself in zip(resid, resid_self):
        rel.step(r); rs.step(rself); rg.step(r)
        ew.append(rel.ewma.copy()); ews.append(rs.ewma.copy()); ewg.append(rg.ewma.copy())
    ew, ews, ewg = np.array(ew[5:]), np.array(ews[5:]), np.array(ewg[5:])   # after the start-up
    m.update(ewma0=float(ew.mean()), tau=float(np.quantile(ew, TAU_Q)), ewma0_global=float(ewg.mean()))
    m["self"]["ewma0"] = float(ews.mean())
    # NIS (benchmark definition)
    q = np.array([T.tiles(r ** 2 / (T.noise_std(a) ** 2 + R2)).mean(-1) for r, a in zip(resid, amps)])
    norm = float(q.mean())
    qn = q / norm
    wsum = qn[2:] + qn[1:-1] + qn[:-2]
    m.update(nis_norm=norm, nis_thresh=float(np.quantile(wsum, 0.9995)))
    return m


# --- CNNs -----------------------------------------------------------------------------------------

def load_cnn(seed):
    path = os.path.join(T.MODELS, CNN_FILE.format(seed))
    net = T.Denoiser()
    if os.path.exists(path):
        net.load_state_dict(torch.load(path))
    else:
        print(f"  training ToF CNN seed {seed} on healthy images", flush=True)
        net = train_cnn(seed)
        torch.save(net.state_dict(), path)
    net.eval()
    return net


# --- one condition: all supervisors, all levels, one CNN ------------------------------------------

ALARM_SUPS_TILE = ("relay-blend", "resid-thresh", "self-ref", "global", "switch", "nis")


def _supervisors(B, m):
    ny, nx = T.NT_Y, T.NT_X
    ms = dict(m["self"])
    return {
        "relay-blend": Relay(B, ny, nx, m["R2"], eq2_vfun(m), m["ewma0"]),
        "resid-thresh": Relay(B, ny, nx, m["R2"], thresh_vfun(m["R2"], m["tau"]), m["ewma0"]),
        "self-ref": Relay(B, ny, nx, ms["R2"], eq2_vfun(ms), ms["ewma0"]),
        "global": Relay(B, 1, 1, m["R2"], eq2_vfun(m), m["ewma0_global"]),
        "switch": Relay(B, ny, nx, m["R2"], eq2_vfun(m), m["ewma0"], mode="switch"),
        "nis": T.NISTiles(B, dict(R2=m["R2"], nis_norm=m["nis_norm"], nis_thresh=m["nis_thresh"])),
    }


def run_condition(name, cc, net, m, trials, seed, chunk=50):
    """-> list of per-(supervisor, level) count rows for one CNN."""
    cond = build_condition(name, cc, seed)
    L = len(cond["levels"])
    pose = np.array(cond["pose"], float)                             # (L, 2) cm, deg
    same_pose = bool((pose == pose[0]).all())
    acc = {s: dict(miss=np.zeros((L, trials), bool), phantom=np.zeros((L, trials), bool),
                   sse=np.zeros((L, trials)), alarm=np.zeros((L, trials, T.N_FRAMES), bool),
                   share=np.zeros((L, trials, T.N_FRAMES))) for s in SUPS}
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        B = L * Tc
        rng = np.random.default_rng([seed, c0])
        li = np.repeat(np.arange(L), Tc)
        ti = np.tile(np.arange(c0, c0 + Tc), L)
        # unique truth scenes and each row's scene
        keys, row_scene = {}, np.zeros(B, int)
        for r in range(B):
            sc = cond["scenes"][li[r]]
            key = id(sc[ti[r] % len(sc)])                            # the same scene object = one render
            if key not in keys:
                keys[key] = (len(keys), sc[ti[r] % len(sc)])
            row_scene[r] = keys[key][0]
        scenes = [v[1] for v in sorted(keys.values(), key=lambda x: x[0])]
        sups = _supervisors(B, m)
        akf_buf = np.zeros((AKF_WIN, B, T.NT_Y, T.NT_X))
        sun_b = np.array(cond["sun"], float)[li][:, None, None]
        pos_sd = (pose[li, 0] / 100.0)[:, None]
        ang_sd = np.radians(pose[li, 1])
        for k in range(T.N_FRAMES):
            pos, yaw, pitch = path_pose(k)
            active = T.ONSET <= k < T.ONSET + T.DURATION
            rend = [T.render(pos[None], np.array([yaw]), np.array([pitch]), boxes=b, room=rm) for b, rm in scenes]
            depth, cos_inc, alb, obj = (np.stack([x[j][0] for x in rend])[row_scene] for j in range(4))
            z = np.tile(rng.standard_normal((Tc, H, W)), (L, 1, 1))
            s = sun_b if active else 0 * sun_b
            meas, A, amb, _ = sense(depth, cos_inc, alb, s, z)
            zp = rng.standard_normal((Tc, 3)); za = rng.standard_normal((Tc, 2))
            if same_pose:
                pred = np.tile(T.render(pos[None] + pose[0, 0] / 100 * zp, yaw + math.radians(pose[0, 1]) * za[:, 0],
                                        pitch + math.radians(pose[0, 1]) * za[:, 1])[0], (L, 1, 1))
            else:
                pred = T.render(pos[None] + pos_sd * np.tile(zp, (L, 1)), yaw + ang_sd * np.tile(za[:, 0], L),
                                pitch + ang_sd * np.tile(za[:, 1], L))[0]
            with torch.no_grad():
                cnn = net(torch.tensor(meas, dtype=torch.float32), torch.tensor(A, dtype=torch.float32)).numpy().astype(float)
            resid = meas - pred
            outs, alarms, share = {}, {}, {}
            outs["none"] = cnn; alarms["none"] = np.zeros(B, bool); share["none"] = np.ones(B)
            for nm in ("relay-blend", "resid-thresh", "switch", "global"):
                w = sups[nm].step(resid)
                wi = untile(w)
                outs[nm] = wi * cnn + (1 - wi) * pred
                alarms[nm] = (w < 0.5).any((1, 2))
                share[nm] = w[:, SUN_T].mean(1) if nm != "global" else w[:, 0, 0]
            ref = median5(meas)
            w = sups["self-ref"].step(meas - ref)
            outs["self-ref"] = untile(w) * cnn + (1 - untile(w)) * ref
            alarms["self-ref"] = (w < 0.5).any((1, 2)); share["self-ref"] = w[:, SUN_T].mean(1)
            w = sups["nis"].step(resid, A)
            outs["nis"] = untile(w) * cnn + (1 - untile(w)) * pred
            alarms["nis"] = (w < 0.5).any((1, 2)); share["nis"] = w[:, SUN_T].mean(1)
            okA = A >= T.A_THRESH
            outs["amplitude"] = np.where(okA, cnn, pred)
            alarms["amplitude"] = (~okA).mean((1, 2)) > 0.05; share["amplitude"] = okA[:, SUN].mean(1)
            okS = snr_std(A, amb) <= CONF_STD
            outs["snr-conf"] = np.where(okS, cnn, pred)
            alarms["snr-conf"] = (~okS).mean((1, 2)) > 0.05; share["snr-conf"] = okS[:, SUN].mean(1)
            # Mehra AKF: per-tile excess noise by covariance matching over the last AKF_WIN frames
            var0 = T.noise_std(A) ** 2
            akf_buf[k % AKF_WIN] = T.tiles(resid ** 2 - var0 - m["R2"]).mean(-1)
            exc = np.maximum(akf_buf[:min(k + 1, AKF_WIN)].mean(0), 0.0)
            K = m["R2"] / (m["R2"] + var0 + untile(exc))
            outs["akf"] = pred + K * resid
            alarms["akf"] = (exc > 0).any((1, 2)); share["akf"] = K[:, SUN].mean(1)
            ftile = (SUN_T[None] & (s[:, 0, 0] > 0)[:, None, None]) if active else np.zeros((B,) + SUN_T.shape, bool)
            outs["oracle"] = np.where(untile(ftile.astype(float)) > 0, pred, cnn)
            alarms["oracle"] = ftile.any((1, 2)); share["oracle"] = 1.0 - ftile[:, SUN_T].mean(1)
            # metrics: obstacle misses (per scene group), phantoms, squared error
            miss_f = {nm: np.zeros(B, bool) for nm in SUPS}
            ph_f = {nm: np.zeros(B, bool) for nm in SUPS}
            for g in range(len(scenes)):
                rows = np.nonzero(row_scene == g)[0]
                og = obj[rows[0]]
                bg = T.tiles((og < 0)[None]).all(-1)[0]
                dg = depth[rows]
                for nm in SUPS:
                    e = np.abs(outs[nm][rows] - dg)
                    mf = np.zeros(len(rows), bool)
                    for i in range(len(T.BOXES) + 1):
                        pix = og == i
                        if pix.sum() >= 20:
                            mf |= np.median(e[:, pix], axis=1) > T.DETECT_TOL
                    miss_f[nm][rows] = mf
                    ph = T.tiles(outs[nm][rows] < dg - T.PHANTOM_TOL).mean(-1) >= T.PHANTOM_FRAC
                    ph_f[nm][rows] = (ph & bg[None]).any((1, 2))
            for nm in SUPS:
                a = acc[nm]
                a["miss"][li, ti] |= miss_f[nm]
                a["phantom"][li, ti] |= ph_f[nm]
                if active:
                    a["sse"][li, ti] += ((outs[nm] - depth) ** 2).sum((1, 2))
                a["alarm"][li, ti, k] = alarms[nm]
                a["share"][li, ti, k] = share[nm]
    rows = []
    fault = slice(T.ONSET, T.ONSET + T.DURATION)
    for nm in SUPS:
        a = acc[nm]
        for l, lv in enumerate(cond["levels"]):
            al = a["alarm"][l]
            onsets = int(al[:, 0].sum() + (al[:, 1:] & ~al[:, :-1]).sum())
            rows.append(dict(supervisor=nm, level=float(lv), sun=float(cond["sun"][l]), n=trials,
                             miss_k=int(a["miss"][l].sum()), phantom_k=int(a["phantom"][l].sum()),
                             sse=float(a["sse"][l].sum()), npx=trials * T.DURATION * H * W,
                             onsets=onsets, alarm_frames=int(al.sum()), frames=int(al.size),
                             share_frames=a["share"][l].sum(0).tolist(),
                             share_sun=float(a["share"][l][:, fault].mean())))
    return rows


def finish(rows):
    """Count rows (possibly summed over seeds) -> rates with Wilson CIs."""
    from harness.metrics import wilson
    out = []
    for r in rows:
        p, lo, hi = wilson(r["miss_k"], r["n"])
        af, afl, afh = wilson(r["alarm_frames"], r["frames"])
        minutes = r["frames"] * DT / 60.0
        out.append(dict(supervisor=r["supervisor"], level=r["level"], sun=r["sun"], n=r["n"],
                        miss=p, miss_lo=lo, miss_hi=hi, phantom=r["phantom_k"] / r["n"],
                        rmse=math.sqrt(r["sse"] / r["npx"]), fa_per_min=r["onsets"] / minutes,
                        alarm_frac=af, alarm_lo=afl, alarm_hi=afh, w_sun=r["share_sun"],
                        w_frames=[x / r["n"] for x in r["share_frames"]]))
    return out


def pool(rows_list):
    """Sum count rows over seeds (same supervisor, level)."""
    out = []
    for group in zip(*rows_list):
        r = dict(group[0])
        for k in ("n", "miss_k", "phantom_k", "sse", "npx", "onsets", "alarm_frames", "frames"):
            r[k] = sum(g[k] for g in group)
        r["share_frames"] = np.sum([g["share_frames"] for g in group], 0).tolist()
        r["share_sun"] = float(np.average([g["share_sun"] for g in group], weights=[g["n"] for g in group]))
        out.append(r)
    return out


# --- criteria, tables, figures ----------------------------------------------------------------------

def _levels(rows, which):
    lv = sorted({r["level"] for r in rows})
    if which == "faulted":
        return [x for x in lv if x != 0]
    if which == "healthy":
        return [x for x in lv if x == 0]
    return lv if which == "all" else [float(x) for x in which]


def _val(rows, sup, metric, levels):
    v = [r[metric] for r in rows if r["supervisor"] == sup and r["level"] in levels]
    return float(np.mean(v)) if v else float("nan")


OPS = {"le": lambda a, b: a <= b, "ge": lambda a, b: a >= b, "lt": lambda a, b: a < b, "gt": lambda a, b: a > b}


def _check(c, rows):
    """-> (pass, detail) for one criterion on one set of finished rows."""
    lv = _levels(rows, c.get("severities", "faulted"))
    groups = [[x] for x in lv] if c.get("each") else [lv]
    oks, det = [], []
    for g in groups:
        if c["kind"] == "sev_compare":
            a = _val(rows, c["supervisor"], c["metric"], [float(c["a"])])
            b = _val(rows, c["supervisor"], c["metric"], [float(c["b"])])
            bound = b + c.get("offset", 0.0)
            det.append(f"{c['supervisor']} {c['metric']}@{c['a']} {a:.4g} {c['op']} {c['metric']}@{c['b']} {b:.4g} + {c.get('offset', 0.0)}")
        elif c["kind"] == "compare":
            a = _val(rows, c["supervisor"], c["metric"], g)
            b = _val(rows, c["baseline"], c["metric"], g)
            bound = c.get("factor", 1.0) * b + c.get("offset", 0.0)
            det.append(f"levels {[f'{x:g}' for x in g]}: {c['supervisor']} {a:.4g} {c['op']} {bound:.4g} "
                       f"({c.get('factor', 1.0)} x {c['baseline']} {b:.4g} + {c.get('offset', 0.0)})")
        else:
            a = _val(rows, c["supervisor"], c["metric"], g)
            bound = c["value"]
            det.append(f"levels {[f'{x:g}' for x in g]}: {c['supervisor']} {a:.4g} {c['op']} {bound}")
        oks.append(bool(np.isfinite(a) and np.isfinite(bound) and OPS[c["op"]](a, bound)))
    return all(oks), det


def evaluate(crit, pooled, per_seed):
    out = []
    for c in crit["criteria"]:
        if c.get("per_seed"):
            res = [(_check(c, seed_rows[c["condition"]]), s) for s, seed_rows in per_seed.items()]
            out.append(dict(id=c["id"], text=c["text"], passed=all(r[0][0] for r in res),
                            detail=[f"seed {s}: {'ok' if ok else 'no'}; " + "; ".join(d) for (ok, d), s in res]))
        else:
            ok, d = _check(c, pooled[c["condition"]])
            out.append(dict(id=c["id"], text=c["text"], passed=ok, detail=d))
    return out


LEVEL_NAME = {"sunlight": "sunlight s", "pose_sun0": "pose err cm (sun 0)", "pose_sun32": "pose err cm (sun 32)",
              "map_sun0": "map err cm (sun 0)", "map_sun32": "map err cm (sun 32)", "chair": "chair, sunlight s"}


def tables_md(pooled):
    lines = []
    for cname, rows in pooled.items():
        lv = sorted({r["level"] for r in rows})
        lines += [f"\n### {cname} ({LEVEL_NAME[cname]}), obstacle-miss rate [95% CI], {rows[0]['n']} trials per cell\n",
                  "| supervisor | " + " | ".join(f"{x:g}" for x in lv) + " |",
                  "|---|" + "---|" * len(lv)]
        for s in SUPS:
            rs = {r["level"]: r for r in rows if r["supervisor"] == s}
            lines.append(f"| {s} | " + " | ".join(f"{rs[x]['miss']:.3f} [{rs[x]['miss_lo']:.3f}, {rs[x]['miss_hi']:.3f}]"
                                                  for x in lv) + " |")
        lines += [f"\n{cname}: per-pixel depth RMSE (m), frames 10-29\n",
                  "| supervisor | " + " | ".join(f"{x:g}" for x in lv) + " |", "|---|" + "---|" * len(lv)]
        for s in SUPS:
            rs = {r["level"]: r for r in rows if r["supervisor"] == s}
            lines.append(f"| {s} | " + " | ".join(f"{rs[x]['rmse']:.4f}" for x in lv) + " |")
        lines += [f"\n{cname}: mean CNN weight on the sunlit half, frames 10-29\n",
                  "| supervisor | " + " | ".join(f"{x:g}" for x in lv) + " |", "|---|" + "---|" * len(lv)]
        for s in SUPS:
            rs = {r["level"]: r for r in rows if r["supervisor"] == s}
            lines.append(f"| {s} | " + " | ".join(f"{rs[x]['w_sun']:.3f}" for x in lv) + " |")
        healthy = [x for x in lv if rows[0]["sun"] == 0 or x == 0] if cname != "chair" else [0.0]
        healthy = [x for x in lv if any(r["level"] == x and r["sun"] == 0 for r in rows)]
        if healthy:
            lines += [f"\n{cname}: healthy (sunlight 0) alarms: onsets per minute; alarmed-frame fraction [95% CI]\n",
                      "| supervisor | " + " | ".join(f"{x:g}" for x in healthy) + " |", "|---|" + "---|" * len(healthy)]
            for s in SUPS:
                rs = {r["level"]: r for r in rows if r["supervisor"] == s}
                lines.append(f"| {s} | " + " | ".join(f"{rs[x]['fa_per_min']:.2f}; {rs[x]['alarm_frac']:.3f} "
                                                      f"[{rs[x]['alarm_lo']:.3f}, {rs[x]['alarm_hi']:.3f}]" for x in healthy) + " |")
    return "\n".join(lines)


def plots(pooled, fig_dir, trials_total):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from harness.report import PALETTE
    ink, muted, grid = "#1f2328", "#59636e", "#d8dee4"
    show = ["none", "snr-conf", "akf", "relay-blend", "resid-thresh", "self-ref"]
    mk = ["o", "s", "v", "D", "^", "x"]

    def style(ax, title, xl, yl):
        ax.set_title(title, color=ink, loc="left", fontsize=10)
        ax.set_xlabel(xl, color=ink, fontsize=8); ax.set_ylabel(yl, color=ink, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(colors=muted, labelsize=7); ax.grid(True, color=grid, lw=0.6)

    def curve(ax, rows, metric, ci=True):
        lv = sorted({r["level"] for r in rows})
        x = np.arange(len(lv))
        for j, s in enumerate(show):
            rs = [next(r for r in rows if r["supervisor"] == s and r["level"] == v) for v in lv]
            ax.plot(x, [r[metric] for r in rs], color=PALETTE[j], marker=mk[j], ms=4, lw=1.5, label=s)
            if ci and metric == "miss":
                ax.fill_between(x, [r["miss_lo"] for r in rs], [r["miss_hi"] for r in rs], color=PALETTE[j], alpha=0.12, lw=0)
        ax.set_xticks(x); ax.set_xticklabels([f"{v:g}" for v in lv], fontsize=7)

    # 1: sunlight severity, miss and RMSE, and weight over time
    rows = pooled["sunlight"]
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.8))
    curve(axes[0], rows, "miss"); style(axes[0], "obstacle-miss rate (95% CI)", "sunlight s (ambient B = s^2)", "fraction of trials")
    axes[0].set_ylim(-0.02, 1.02); axes[0].legend(frameon=False, fontsize=7)
    curve(axes[1], rows, "rmse", ci=False); axes[1].set_yscale("log")
    style(axes[1], "per-pixel depth RMSE, frames 10-29", "sunlight s", "m")
    lv = sorted({r["level"] for r in rows})
    for j, s in enumerate(["relay-blend", "resid-thresh", "snr-conf"]):
        for v, ls in zip([8, 32, 256], ["-", "--", ":"]):
            r = next(r for r in rows if r["supervisor"] == s and r["level"] == v)
            axes[2].plot(np.arange(T.N_FRAMES), r["w_frames"], color=PALETTE[[3, 4, 1][j]], ls=ls, lw=1.4,
                         label=f"{s}, s={v}")
    axes[2].axvspan(T.ONSET, T.ONSET + T.DURATION, color=grid, alpha=0.4, lw=0)
    style(axes[2], "CNN share on the sunlit half over time", "frame (10 Hz); shaded = sunlight on", "weight")
    axes[2].legend(frameon=False, fontsize=6, ncol=1)
    fig.suptitle(f"ToF follow-up: sunlight sweep ({trials_total} trials per point, 3 CNN seeds pooled)",
                 color=ink, fontsize=11, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(os.path.join(fig_dir, "tof_followup_sunlight.png"), dpi=120); plt.close(fig)
    # 2: realism sweeps
    names = ["pose_sun0", "pose_sun32", "map_sun0", "map_sun32", "chair"]
    fig, axes = plt.subplots(1, 5, figsize=(20, 3.8), sharey=True)
    for ax, n in zip(axes, names):
        curve(ax, pooled[n], "miss"); style(ax, n, LEVEL_NAME[n], "obstacle-miss rate (95% CI)")
        ax.set_ylim(-0.02, 1.02)
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle("ToF follow-up: pose error, map error and an unmapped chair", color=ink, fontsize=11, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(os.path.join(fig_dir, "tof_followup_realism.png"), dpi=120); plt.close(fig)


def main():
    import argparse
    from harness import report
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--seeds", type=int, default=None)
    ap.add_argument("--conditions", default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    crit_path = os.path.join(ROOT, "criteria", "tof_followup.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    torch.set_num_threads(4)
    trials = args.trials or crit["trials_per_seed"]
    seeds = crit["cnn_seeds"][:args.seeds or None]
    conds = {k: v for k, v in crit["conditions"].items() if k != "notes"}
    if args.conditions:
        conds = {k: conds[k] for k in args.conditions.split(",")}
    per_seed_counts, per_seed, calib = {}, {}, {}
    for sd in seeds:
        net = load_cnn(sd)
        m = calibrate(net)
        calib[sd] = m
        print(f"[CNN {sd}] lambda {m['lam']:.3g}/s (rho1 {m['rho1']:.3f}), R2 {m['R2']:.4g} m^2, Sigma {m['Sigma']:.4g}, "
              f"Pi_h {m['pi_h']:.4g}, V_probe {m['V_probe']:.3g}, G_root {m['G_root']}, G {m['G']:.4g}, "
              f"V_eq2(Pi_h) {m['V_healthy_eq2']:.3g}; tau {m['tau']:.4g}, ewma0 {m['ewma0']:.4g}; "
              f"self: R2 {m['self']['R2']:.4g} lambda {m['self']['lam']:.3g}", flush=True)
        per_seed_counts[sd] = {}
        for cname, cc in conds.items():
            t0 = time.time()
            per_seed_counts[sd][cname] = run_condition(cname, cc, net, m, trials, crit["seed"])
            print(f"  {cname}: {time.time() - t0:.0f} s", flush=True)
        per_seed[sd] = {c: finish(r) for c, r in per_seed_counts[sd].items()}
    pooled = {c: finish(pool([per_seed_counts[sd][c] for sd in seeds])) for c in conds}
    md = tables_md(pooled)
    print(md)
    outcome = evaluate(crit, pooled, per_seed) if set(conds) == set(k for k in crit["conditions"] if k != "notes") else []
    print("\nPre-registered criteria")
    for o in outcome:
        print(f"  {o['id']:<18} {'PASS' if o['passed'] else 'FAIL'}  {o['text']}")
        for d in o["detail"]:
            print(f"      {d}")
    if args.dry:
        return
    report.save(os.path.join(ROOT, "results", "tof_followup.json"),
                dict(usecase="tof_followup", criteria_commit=crit_hash,
                     code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), trials_per_seed=trials, seeds=seeds,
                     calibration={str(k): v for k, v in calib.items()}, pooled=pooled,
                     per_seed={str(k): v for k, v in per_seed.items()}, criteria=outcome))
    with open(os.path.join(ROOT, "results", "tof_followup.md"), "w") as f:
        f.write(f"# ToF follow-up results (criteria {crit_hash[:7]}, {trials} trials x {len(seeds)} CNN seeds)\n")
        f.write(md + "\n\n## Pre-registered criteria\n\n| id | result | detail |\n|---|---|---|\n")
        for o in outcome:
            f.write(f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} |\n")
    plots(pooled, os.path.join(ROOT, "figures"), trials * len(seeds))


if __name__ == "__main__":
    main()
