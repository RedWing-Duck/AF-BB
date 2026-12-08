"""Oscillating, phase-driven sensor gain for ToF depth supervision (criteria/tof_oscillation.yaml).

Reuses the ToF follow-up (usecases/tof_followup.py): corrected downward camera, retrained CNNs,
sunlight shot-noise model, map render at the estimated pose, obstacle-miss rule, calibration of the
relay and residual-threshold baselines. New here: rhythmic CNN/map gains, a three-source (past =
map, present = CNN, future = previous fused frame warped by odometry) phase blend and phase select,
their non-rhythmic controls, a moving unmapped obstacle, per-frame miss counts, and timing.

Run:  python3 -m usecases.tof_oscillation --seed-index I      (one CNN seed; I = 0, 1, 2)
      python3 -m usecases.tof_oscillation --timing            (dedicated compute run)
      python3 -m usecases.tof_oscillation --combine           (pool, criteria, tables, figures)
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
from usecases import tof_followup as F  # noqa: E402

H, W = T.H_IMG, T.W_IMG
NY, NX = T.NT_Y, T.NT_X
W_MID = 0.5
GAIN_VARIANTS = [(p, a) for p in (2, 4, 8, 16) for a in (0.25, 0.5)]
SRC_PERIODS = (3, 6, 12)
MOVE_SIZE, MOVE_ALB, MOVE_L = (0.4, 0.4, 1.0), 0.5, 1.2

OSC = ([f"osc-gain-T{p}-A{a}" for p, a in GAIN_VARIANTS] + [f"osc-3src-T{p}" for p in SRC_PERIODS]
       + [f"osc-3src-select-T{p}" for p in SRC_PERIODS])
CONTROLS = ["mean-gain", "random-gain-A0.25", "random-gain-A0.5", "mean-3src", "median-3"]
BASELINES = ["none", "snr-conf", "resid-thresh", "relay-blend", "oracle"]
SUPS = BASELINES + OSC + CONTROLS
PHASE_CHECK = [f"osc-gain-T16-A0.5-ph{o}" for o in (0, 90, 180, 270)] + ["osc-gain-T16-A0.5-phrand"]
ALARMING = ("snr-conf", "resid-thresh", "relay-blend")


# --- the rhythms ----------------------------------------------------------------------------------

def osc_weight(k, period, amp, w_mid=W_MID):
    """CNN weight at frame k: w_mid + A cos(2 pi k / T)."""
    return w_mid + amp * np.cos(2 * np.pi * np.asarray(k, float) / period)


def src_weights(k, period):
    """(past, present, future) weights at frame k; sum to 1."""
    s = np.arange(3)
    return (1 + np.cos(2 * np.pi * (k / period - s / 3))) / 3


def median3(a, b, c):
    return np.maximum(np.minimum(a, b), np.minimum(np.maximum(a, b), c))


# --- future source: forward warp by odometry ----------------------------------------------------

F_PIX = (W / 2) / math.tan(T.FOV / 2)


def warp_forward(rng_prev, pose0, pose1, fill):
    """Forward-warp range images (B,H,W) from camera poses pose0 = (pos, yaw, pitch) (per row) to
    pose1: back-project, transform, project to the nearest pixel, keep the nearest point per pixel.
    Pixels no point lands on take `fill`."""
    pos0, yaw0, pit0 = pose0
    pos1, yaw1, pit1 = pose1
    B = rng_prev.shape[0]
    d0 = np.einsum("bij,hwj->bhwi", T.rot(yaw0, pit0), T.DIRS_CAM)
    p = pos0[:, None, None, :] + rng_prev[..., None] * d0
    q = np.einsum("bji,bhwj->bhwi", T.rot(yaw1, pit1), p - pos1[:, None, None, :])   # R1^T (p - pos1)
    x = q[..., 0]
    xs = np.where(x > 0.05, x, 1.0)
    u = np.rint(-q[..., 1] / xs * F_PIX + W / 2 - 0.5).astype(int)
    v = np.rint(-q[..., 2] / xs * F_PIX + H / 2 - 0.5).astype(int)
    ok = (x > 0.05) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
    r = np.linalg.norm(q, axis=-1)
    idx = (np.arange(B)[:, None, None] * H + v) * W + u
    out = np.full(B * H * W, np.inf)
    np.minimum.at(out, idx[ok], r[ok])
    out = out.reshape(B, H, W)
    return np.where(np.isfinite(out), out, fill)


# --- conditions -------------------------------------------------------------------------------------

def moving_variants(rng, n):
    return [(rng.uniform(1.5, 2.5), 1.0 if i % 2 == 0 else -1.0) for i in range(n)]


def moving_boxes(variant, k):
    """Map boxes + the moving obstacle at frame k (placed from the TRUE camera pose)."""
    D, sgn = variant
    pos, yaw, _ = F.path_pose(k)
    fwd = np.array([math.cos(yaw), math.sin(yaw)])
    lat = np.array([-math.sin(yaw), math.cos(yaw)])
    c = pos[:2] + D * fwd + sgn * (-MOVE_L + 2 * MOVE_L * k / (T.N_FRAMES - 1)) * lat
    lo = [c[0] - MOVE_SIZE[0] / 2, c[1] - MOVE_SIZE[1] / 2, 0.0]
    hi = [c[0] + MOVE_SIZE[0] / 2, c[1] + MOVE_SIZE[1] / 2, MOVE_SIZE[2]]
    return T.BOXES + [(lo, hi, MOVE_ALB)]


def build_condition(name, cc, seed):
    if name != "moving":
        return F.build_condition(name, cc, seed)
    rng = np.random.default_rng(seed + 11)
    lv = cc["sunlight"]
    var = moving_variants(rng, cc["variants"])
    return dict(levels=lv, sun=lv, pose=[(1, 0.3)] * len(lv), moving=var, scenes=None)


# --- supervisors ------------------------------------------------------------------------------------

class Bank:
    """All supervisors for one chunk of B rows; step() -> {name: (output, alarm or None)}, timings."""

    def __init__(self, B, Tc, L, m, rng, names=None):
        self.B, self.Tc, self.L, self.m, self.rng = B, Tc, L, m, rng
        self.names = set(names or SUPS)
        # post-hoc phase check (not pre-registered): T16-A0.5 at fixed offsets and a random phase per trial
        self.phase_rand = np.tile(2 * np.pi * rng.random(Tc), L)[:, None, None]
        self.rel = F.Relay(B, NY, NX, m["R2"], F.eq2_vfun(m), m["ewma0"])
        self.thr = F.Relay(B, NY, NX, m["R2"], F.thresh_vfun(m["R2"], m["tau"]), m["ewma0"])
        self.prev = {}                      # previous fused output per three-source supervisor
        self.choice = {p: np.ones((B, NY, NX), int) for p in SRC_PERIODS}
        self.time = {s: 0.0 for s in list(SUPS) + PHASE_CHECK}

    def _t(self, name, fn):
        if name not in self.names:
            return None
        t0 = time.perf_counter()
        out = fn()
        self.time[name] += time.perf_counter() - t0
        return out

    def step(self, k, ctx):
        cnn, pred, resid, A, amb = ctx["cnn"], ctx["pred"], ctx["resid"], ctx["A"], ctx["amb"]
        out = {}
        out["none"] = self._t("none", lambda: (cnn, None))

        def snr():
            ok = F.snr_std(A, amb) <= F.CONF_STD
            return np.where(ok, cnn, pred), (~ok).mean((1, 2)) > 0.05
        out["snr-conf"] = self._t("snr-conf", snr)

        def relay(r):
            def f():
                w = r.step(resid)
                wi = F.untile(w)
                return wi * cnn + (1 - wi) * pred, (w < 0.5).any((1, 2))
            return f
        out["relay-blend"] = self._t("relay-blend", relay(self.rel))
        out["resid-thresh"] = self._t("resid-thresh", relay(self.thr))

        def oracle():
            ft = ctx["fault_tiles"]
            return np.where(F.untile(ft.astype(float)) > 0, pred, cnn), None
        out["oracle"] = self._t("oracle", oracle)

        for p, a in GAIN_VARIANTS:
            def g(p=p, a=a):
                w = osc_weight(k, p, a)                        # same phase for every tile
                return w * cnn + (1 - w) * pred, None
            out[f"osc-gain-T{p}-A{a}"] = self._t(f"osc-gain-T{p}-A{a}", g)
        out["mean-gain"] = self._t("mean-gain", lambda: (W_MID * cnn + (1 - W_MID) * pred, None))
        u = self.rng.random((self.Tc, NY, NX))                 # drawn every frame (CRN across levels)
        for a in (0.25, 0.5):
            def rg(a=a):
                w = F.untile(np.tile(osc_weight(u, 1.0, a), (self.L, 1, 1)))
                return w * cnn + (1 - w) * pred, None
            out[f"random-gain-A{a}"] = self._t(f"random-gain-A{a}", rg)

        def future(name):
            prev = self.prev.get(name)
            if prev is None:
                return cnn
            return warp_forward(prev, ctx["pose_prev"], ctx["pose_now"], cnn)

        for p in SRC_PERIODS:
            name = f"osc-3src-T{p}"
            def b3(name=name, p=p):
                wp, wc, wf = src_weights(k, p)
                return wp * pred + wc * cnn + wf * future(name), None
            out[name] = self._t(name, b3)
            name = f"osc-3src-select-T{p}"
            def sel(name=name, p=p):
                srcs = np.stack([pred, cnn, future(name)])     # (3, B, H, W)
                if k % p == 0:
                    med = median3(*srcs)
                    dist = np.stack([F.tiles(np.abs(s - med), NY, NX).mean(-1) for s in srcs])
                    self.choice[p] = dist.argmin(0)
                c = F.untile(self.choice[p].astype(float)).astype(int)
                return np.take_along_axis(srcs, c[None], 0)[0], None
            out[name] = self._t(name, sel)
        out["mean-3src"] = self._t("mean-3src", lambda: ((pred + cnn + future("mean-3src")) / 3, None))
        out["median-3"] = self._t("median-3", lambda: (median3(pred, cnn, future("median-3")), None))
        for off in (0, 90, 180, 270):
            name = f"osc-gain-T16-A0.5-ph{off}"
            out[name] = self._t(name, lambda off=off: self._phase_blend(k, math.radians(off), cnn, pred))
        out["osc-gain-T16-A0.5-phrand"] = self._t("osc-gain-T16-A0.5-phrand",
                                                   lambda: self._phase_blend(k, self.phase_rand, cnn, pred))
        for name in [s for s in SUPS if "3src" in s or s == "median-3"]:
            if out.get(name) is not None:
                self.prev[name] = out[name][0]
        return {k_: v for k_, v in out.items() if v is not None}

    @staticmethod
    def _phase_blend(k, phase, cnn, pred):
        w = W_MID + 0.5 * np.cos(2 * np.pi * k / 16 + phase)
        return w * cnn + (1 - w) * pred, None


# --- one condition ----------------------------------------------------------------------------------

def run_condition(name, cc, net, m, trials, seed, chunk=50, names=None):
    names = list(names or SUPS)
    cond = build_condition(name, cc, seed)
    L = len(cond["levels"])
    pose = np.array(cond["pose"], float)
    NF = T.N_FRAMES
    acc = {s: dict(miss=np.zeros((L, trials), bool), frame_miss=np.zeros((L, NF), int), sse=np.zeros((L, trials)),
                   alarm=np.zeros((L, trials, NF), bool)) for s in names}
    tsum = {s: 0.0 for s in names}
    rows_frames = 0
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        B = L * Tc
        rng = np.random.default_rng([seed, c0])
        li = np.repeat(np.arange(L), Tc)
        ti = np.tile(np.arange(c0, c0 + Tc), L)
        bank = Bank(B, Tc, L, m, np.random.default_rng([seed, c0, 1]), names)
        sun_b = np.array(cond["sun"], float)[li][:, None, None]
        pos_sd = (pose[li, 0] / 100.0)[:, None]
        ang_sd = np.radians(pose[li, 1])
        pose_prev = None
        for k in range(NF):
            pos, yaw, pitch = F.path_pose(k)
            active = T.ONSET <= k < T.ONSET + T.DURATION
            # truth scenes this frame
            if cond.get("moving") is not None:
                var = cond["moving"]
                scene_objs = [(moving_boxes(v, k), None) for v in var]
                row_scene = ti % len(var)
                scenes = scene_objs
            else:
                keys, row_scene = {}, np.zeros(B, int)
                for r in range(B):
                    sc = cond["scenes"][li[r]]
                    obj_ = sc[ti[r] % len(sc)]
                    if id(obj_) not in keys:
                        keys[id(obj_)] = (len(keys), obj_)
                    row_scene[r] = keys[id(obj_)][0]
                scenes = [v[1] for v in sorted(keys.values(), key=lambda x: x[0])]
            rend = [T.render(pos[None], np.array([yaw]), np.array([pitch]), boxes=b, room=rm) for b, rm in scenes]
            depth, cos_inc, alb, obj = (np.stack([x[j][0] for x in rend])[row_scene] for j in range(4))
            z = np.tile(rng.standard_normal((Tc, H, W)), (L, 1, 1))
            s = sun_b if active else 0 * sun_b
            meas, A, amb, _ = F.sense(depth, cos_inc, alb, s, z)
            zp = np.tile(rng.standard_normal((Tc, 3)), (L, 1)); za = np.tile(rng.standard_normal((Tc, 2)), (L, 1))
            pe = pos[None] + pos_sd * zp
            ye = yaw + ang_sd * za[:, 0]
            pie = pitch + ang_sd * za[:, 1]
            pred = T.render(pe, ye, pie)[0]
            with torch.no_grad():
                cnn = net(torch.tensor(meas, dtype=torch.float32), torch.tensor(A, dtype=torch.float32)).numpy().astype(float)
            pose_now = (pe, ye, pie)
            ft = (F.SUN_T[None] & (s[:, 0, 0] > 0)[:, None, None]) if active else np.zeros((B, NY, NX), bool)
            ctx = dict(cnn=cnn, pred=pred, resid=meas - pred, A=A, amb=amb, fault_tiles=ft,
                       pose_prev=pose_prev if pose_prev is not None else pose_now, pose_now=pose_now)
            outs = bank.step(k, ctx)
            pose_prev = pose_now
            # metrics
            miss_f = {nm: np.zeros(B, bool) for nm in names}
            for g in range(len(scenes)):
                rows = np.nonzero(row_scene == g)[0]
                if len(rows) == 0:
                    continue
                og = obj[rows[0]]
                pix_sets = [og == i for i in range(len(T.BOXES) + 1) if (og == i).sum() >= 20]
                if not pix_sets:
                    continue
                dg = depth[rows]
                for nm in names:
                    e = np.abs(outs[nm][0][rows] - dg)
                    mf = np.zeros(len(rows), bool)
                    for pix in pix_sets:
                        mf |= np.median(e[:, pix], axis=1) > T.DETECT_TOL
                    miss_f[nm][rows] = mf
            for nm in names:
                a = acc[nm]
                a["miss"][li, ti] |= miss_f[nm]
                np.add.at(a["frame_miss"][:, k], li, miss_f[nm].astype(int))
                if active:
                    a["sse"][li, ti] += ((outs[nm][0] - depth) ** 2).sum((1, 2))
                if outs[nm][1] is not None:
                    a["alarm"][li, ti, k] = outs[nm][1]
        rows_frames += B * NF
        for nm in names:
            tsum[nm] += bank.time[nm]
    rows = []
    for nm in names:
        a = acc[nm]
        for l, lv in enumerate(cond["levels"]):
            al = a["alarm"][l]
            onsets = int(al[:, 0].sum() + (al[:, 1:] & ~al[:, :-1]).sum())
            rows.append(dict(supervisor=nm, level=float(lv), sun=float(cond["sun"][l]), n=trials,
                             miss_k=int(a["miss"][l].sum()), frame_miss=a["frame_miss"][l].tolist(),
                             sse=float(a["sse"][l].sum()), npx=trials * T.DURATION * H * W,
                             onsets=onsets if nm in ALARMING else None,
                             alarm_frames=int(al.sum()) if nm in ALARMING else None, frames=int(al.size),
                             us_per_frame=1e6 * tsum[nm] / rows_frames))
    return rows


# --- pooling, criteria, tables, figures ---------------------------------------------------------------

COND_NAMES = ["sunlight", "pose_sun0", "map_sun0", "chair", "moving"]
LEVEL_NAME = {"sunlight": "sunlight s", "pose_sun0": "pose error cm (sun 0)", "map_sun0": "map error cm (sun 0)",
              "chair": "unmapped chair, sunlight s", "moving": "moving obstacle, sunlight s"}


def pool(rows_list):
    out = []
    for group in zip(*rows_list):
        r = dict(group[0])
        for k in ("n", "miss_k", "sse", "npx", "frames"):
            r[k] = sum(g[k] for g in group)
        for k in ("onsets", "alarm_frames"):
            r[k] = None if group[0][k] is None else sum(g[k] for g in group)
        r["frame_miss"] = np.sum([g["frame_miss"] for g in group], 0).tolist()
        r["us_per_frame"] = float(np.mean([g["us_per_frame"] for g in group]))
        out.append(r)
    return out


def finish(rows):
    from harness.metrics import wilson
    out = []
    for r in rows:
        p, lo, hi = wilson(r["miss_k"], r["n"])
        d = dict(supervisor=r["supervisor"], level=r["level"], sun=r["sun"], n=r["n"], miss=p, miss_lo=lo, miss_hi=hi,
                 rmse=math.sqrt(r["sse"] / r["npx"]), frame_miss=r["frame_miss"], us_per_frame=r["us_per_frame"],
                 fa_per_min=None, alarm_frac=None)
        if r["onsets"] is not None:
            d["fa_per_min"] = r["onsets"] / (r["frames"] * F.DT / 60.0)
            d["alarm_frac"], d["alarm_lo"], d["alarm_hi"] = wilson(r["alarm_frames"], r["frames"])
        out.append(d)
    return out


def control_of(name):
    if name.startswith("osc-gain"):
        return "mean-gain"
    if name.startswith("osc-3src-select"):
        return "median-3"
    return "mean-3src"


def best_variant(sun_rows):
    lv = F._levels(sun_rows, "faulted")
    score = [(F._val(sun_rows, s, "miss", lv), F._val(sun_rows, s, "rmse", lv), s) for s in OSC]
    return min(score)[2]


def evaluate(crit, pooled, per_seed, timing):
    best = best_variant(pooled["sunlight"])
    ctrl = control_of(best)
    out = []
    for c in crit["criteria"]:
        c = {k: (best if v == "BEST" else ctrl if v == "CONTROL" else v) for k, v in c.items()}
        if c["kind"] == "compute":
            a, b = timing[c["supervisor"]], timing[c["baseline"]]
            out.append(dict(id=c["id"], text=c["text"], passed=bool(F.OPS[c["op"]](a, b)),
                            detail=[f"{c['supervisor']} {a:.1f} us/frame {c['op']} {c['baseline']} {b:.1f} us/frame"]))
            continue
        ok, det = F._check(c, pooled[c["condition"]])
        seeds = []
        for s, rows in per_seed.items():
            oks, d = F._check(c, rows[c["condition"]])
            seeds.append(f"seed {s}: {'ok' if oks else 'no'} ({d[0].split(': ', 1)[-1]})")
        out.append(dict(id=c["id"], text=c["text"], passed=ok, detail=det, per_seed=seeds))
    return best, ctrl, out


def phase_breakdown(sun_rows):
    """Per periodic variant: miss-frame rate per phase bin (k mod T) over frames 10-29, pooled over
    faulted severities, with the bin's CNN weight or dominant source."""
    lv = F._levels(sun_rows, "faulted")
    frames = np.arange(T.ONSET, T.ONSET + T.DURATION)
    out = {}
    for s in OSC + ["mean-gain", "mean-3src", "median-3"]:
        p = int(s.split("-T")[1].split("-")[0]) if "-T" in s else (4 if s == "mean-gain" else 6)
        a = float(s.split("-A")[1]) if "-A" in s else 0.0
        rs = [r for r in sun_rows if r["supervisor"] == s and r["level"] in lv]
        fm = np.sum([r["frame_miss"] for r in rs], 0)
        n = sum(r["n"] for r in rs)
        bins = []
        for b in range(p):
            ks = frames[frames % p == b]
            rate = float(fm[ks].sum() / (n * len(ks))) if len(ks) else float("nan")
            if s.startswith("osc-gain") or s == "mean-gain":
                tag = f"w={osc_weight(b, p, a):.2f}"
            else:
                tag = "src=" + ["past", "present", "future"][int(np.argmax(src_weights(b, p)))] if "3src-T" in s else "select"
            bins.append(dict(phase=b, rate=rate, tag=tag))
        out[s] = dict(period=p, bins=bins)
    return out


def _cell(r):
    return f"{r['miss']:.3f} ({r['miss_lo']:.3f}–{r['miss_hi']:.3f})"


def table(rows, sups, fmt="miss"):
    lv = sorted({r["level"] for r in rows})
    lines = ["| supervisor | " + " | ".join(f"{x:g}" for x in lv) + " |", "|---|" + "---|" * len(lv)]
    for s in sups:
        rs = {r["level"]: r for r in rows if r["supervisor"] == s}
        if fmt == "miss":
            cells = [_cell(rs[x]) for x in lv]
        else:
            cells = [f"{rs[x]['rmse']:.4f}" for x in lv]
        lines.append(f"| {s} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def results_md(pooled, best, ctrl, outcome, timing, phases, crit_hash, n_total):
    L = [f"# ToF oscillation results (criteria {crit_hash[:7]}, {n_total} trials per cell, 3 CNN seeds)\n",
         f"Best oscillating variant (selected on sunlight misses): **{best}**; its control: **{ctrl}**.\n"]
    for c in COND_NAMES:
        L += [f"\n## {c} ({LEVEL_NAME[c]}): obstacle-miss rate (95% Wilson CI)\n", table(pooled[c], SUPS),
              f"\n{c}: per-pixel depth RMSE (m), frames 10-29\n", table(pooled[c], SUPS, "rmse")]
        h = [r for r in pooled[c] if r["sun"] == 0 and r["fa_per_min"] is not None]
        if h:
            L += [f"\n{c}: healthy (sunlight 0) alarm onsets per minute; alarmed-frame fraction\n",
                  "| supervisor | level | onsets/min | alarmed frames (95% CI) |", "|---|---|---|---|"]
            L += [f"| {r['supervisor']} | {r['level']:g} | {r['fa_per_min']:.1f} | {r['alarm_frac']:.3f} "
                  f"({r['alarm_lo']:.3f}–{r['alarm_hi']:.3f}) |" for r in h]
    L += ["\n## Compute (dedicated timing run): supervisor us per image per frame\n", "| supervisor | us/frame |", "|---|---|"]
    L += [f"| {s} | {timing[s]:.1f} |" for s in sorted(timing, key=timing.get)]
    L += ["\n## Phase breakdown (sunlight, frames 10-29, faulted severities pooled): miss-frame rate per phase bin\n"]
    for s, ph in phases.items():
        L.append(f"- {s} (T={ph['period']}): " + "; ".join(f"{b['tag']}: {b['rate']:.3f}" for b in ph["bins"]))
    L += ["\n## Pre-registered criteria\n", "| id | result | detail | per seed |", "|---|---|---|---|"]
    L += [f"| {o['id']} | {'PASS' if o['passed'] else 'FAIL'} | {'<br>'.join(o['detail'])} | "
          f"{'<br>'.join(o.get('per_seed', []))} |" for o in outcome]
    return "\n".join(L) + "\n"


def plots(pooled, best, ctrl, phases, fig_dir, n_total):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from harness.report import PALETTE
    ink, muted, grid = "#1f2328", "#59636e", "#d8dee4"
    show = ["none", "snr-conf", "relay-blend", best, ctrl, "random-gain-A0.5"]
    show = list(dict.fromkeys(show))
    mk = ["o", "s", "v", "D", "^", "x"]

    def style(ax, title, xl, yl):
        ax.set_title(title, color=ink, loc="left", fontsize=10)
        ax.set_xlabel(xl, color=ink, fontsize=8); ax.set_ylabel(yl, color=ink, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(colors=muted, labelsize=7); ax.grid(True, color=grid, lw=0.6)

    fig, axes = plt.subplots(1, len(COND_NAMES), figsize=(4.2 * len(COND_NAMES), 3.8), sharey=True)
    for ax, c in zip(axes, COND_NAMES):
        rows = pooled[c]
        lv = sorted({r["level"] for r in rows})
        x = np.arange(len(lv))
        for j, s in enumerate(show):
            rs = [next(r for r in rows if r["supervisor"] == s and r["level"] == v) for v in lv]
            ax.plot(x, [r["miss"] for r in rs], color=PALETTE[j], marker=mk[j], ms=4, lw=1.5, label=s)
            ax.fill_between(x, [r["miss_lo"] for r in rs], [r["miss_hi"] for r in rs], color=PALETTE[j], alpha=0.12, lw=0)
        ax.set_xticks(x); ax.set_xticklabels([f"{v:g}" for v in lv], fontsize=7)
        style(ax, c, LEVEL_NAME[c], "obstacle-miss rate (95% CI)")
        ax.set_ylim(-0.02, 1.02)
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle(f"ToF oscillation: miss rate by condition ({n_total} trials per point)", color=ink, fontsize=11, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(os.path.join(fig_dir, "tof_osc_conditions.png"), dpi=120); plt.close(fig)
    # osc-gain family vs its control on sunlight, and the phase breakdown of the best periodic variants
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    rows = pooled["sunlight"]
    lv = sorted({r["level"] for r in rows}); x = np.arange(len(lv))
    fam = ["mean-gain", "osc-gain-T2-A0.5", "osc-gain-T4-A0.5", "osc-gain-T16-A0.5", "random-gain-A0.5", "snr-conf"]
    for j, s in enumerate(fam):
        rs = [next(r for r in rows if r["supervisor"] == s and r["level"] == v) for v in lv]
        axes[0].plot(x, [r["miss"] for r in rs], color=PALETTE[j], marker=mk[j], ms=4, lw=1.5, label=s)
        axes[0].fill_between(x, [r["miss_lo"] for r in rs], [r["miss_hi"] for r in rs], color=PALETTE[j], alpha=0.12, lw=0)
    axes[0].set_xticks(x); axes[0].set_xticklabels([f"{v:g}" for v in lv], fontsize=7)
    style(axes[0], "sunlight: oscillating gain vs its controls", "sunlight s", "obstacle-miss rate (95% CI)")
    axes[0].legend(frameon=False, fontsize=7)
    for j, s in enumerate(["osc-gain-T4-A0.5", "osc-gain-T8-A0.5", "osc-3src-T6", "osc-3src-select-T6"]):
        ph = phases[s]
        axes[1].plot([b["phase"] / ph["period"] for b in ph["bins"]], [b["rate"] for b in ph["bins"]],
                     color=PALETTE[j], marker=mk[j], ms=4, lw=1.5, label=f"{s}")
    style(axes[1], "sunlight: miss-frame rate by phase (frames 10-29, s 4-256)", "phase (fraction of cycle)",
          "frames with a miss / frames")
    axes[1].legend(frameon=False, fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(fig_dir, "tof_osc_phase.png"), dpi=120); plt.close(fig)


# --- CLI ------------------------------------------------------------------------------------------------

def main():
    import argparse
    import json
    from harness import report
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed-index", type=int, default=None)
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--conditions", default=None)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--phase-check", type=int, default=None, help="post-hoc phase check for seed index I")
    args = ap.parse_args()
    crit_path = os.path.join(ROOT, "criteria", "tof_oscillation.yaml")
    crit = report.load_criteria(crit_path)
    crit_hash = "dry-run" if args.dry else report.criteria_commit(crit_path)
    res = os.path.join(ROOT, "results")
    torch.set_num_threads(1)
    conds = {k: v for k, v in crit["conditions"].items() if k != "notes"}
    if args.conditions:
        conds = {k: conds[k] for k in args.conditions.split(",")}
    if args.phase_check is not None:
        i = args.phase_check
        net = F.load_cnn(crit["cnn_seeds"][i])
        m = F.calibrate(net)
        names = ["none", "snr-conf", "mean-gain", "osc-gain-T16-A0.5"] + PHASE_CHECK
        rows = run_condition("sunlight", conds["sunlight"], net, m, args.trials or crit["trials_per_seed"],
                             crit["trial_seeds"][i], names=names)
        if not args.dry:
            report.save(os.path.join(res, f"tof_oscillation_phasecheck_seed{i}.json"),
                        dict(post_hoc=True, note="not pre-registered; tests whether the O2 result depends on the fixed phase",
                             criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT),
                             cnn_seed=crit["cnn_seeds"][i], trial_seed=crit["trial_seeds"][i], rows=rows))
        for r in finish(rows):
            if r["level"] in (24, 32):
                print(f"  {r['supervisor']:<28} s={r['level']:g} miss {r['miss']:.3f}")
        return
    if args.timing:
        net = F.load_cnn(crit["cnn_seeds"][0])
        m = F.calibrate(net)
        rows = run_condition("sunlight", conds["sunlight"], net, m, args.trials or 100, crit["trial_seeds"][0])
        timing = {r["supervisor"]: r["us_per_frame"] for r in rows if r["level"] == 0}
        for s in sorted(timing, key=timing.get):
            print(f"  {s:<24} {timing[s]:8.1f} us/frame")
        if not args.dry:
            report.save(os.path.join(res, "tof_oscillation_timing.json"), dict(criteria_commit=crit_hash, timing=timing,
                        trials=args.trials or 100, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT)))
        return
    if args.seed_index is not None:
        i = args.seed_index
        net = F.load_cnn(crit["cnn_seeds"][i])
        m = F.calibrate(net)
        trials = args.trials or crit["trials_per_seed"]
        out = {}
        for c, cc in conds.items():
            t0 = time.time()
            out[c] = run_condition(c, cc, net, m, trials, crit["trial_seeds"][i])
            print(f"[seed {i}] {c}: {time.time() - t0:.0f} s", flush=True)
            if args.dry:
                for r in finish(out[c]):
                    if r["supervisor"] in ("none", "snr-conf", "mean-gain", "osc-gain-T4-A0.5", "osc-3src-T6", "median-3"):
                        print(f"   {r['supervisor']:<20} {r['level']:>5g} miss {r['miss']:.3f} rmse {r['rmse']:.4f}")
        if not args.dry:
            report.save(os.path.join(res, f"tof_oscillation_seed{i}.json"),
                        dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT),
                             cnn_seed=crit["cnn_seeds"][i], trial_seed=crit["trial_seeds"][i], trials=trials,
                             calibration=m, rows=out))
        return
    if args.combine:
        seeds = [json.load(open(os.path.join(res, f"tof_oscillation_seed{i}.json"))) for i in range(len(crit["cnn_seeds"]))]
        for s in seeds:
            assert s["criteria_commit"] == crit_hash, "seed run used different criteria"
        timing = json.load(open(os.path.join(res, "tof_oscillation_timing.json")))["timing"]
        pooled = {c: finish(pool([s["rows"][c] for s in seeds])) for c in COND_NAMES}
        per_seed = {s["cnn_seed"]: {c: finish(s["rows"][c]) for c in COND_NAMES} for s in seeds}
        best, ctrl, outcome = evaluate(crit, pooled, per_seed, timing)
        phases = phase_breakdown(pooled["sunlight"])
        n_total = sum(s["trials"] for s in seeds)
        md = results_md(pooled, best, ctrl, outcome, timing, phases, crit_hash, n_total)
        open(os.path.join(res, "tof_oscillation.md"), "w").write(md)
        report.save(os.path.join(res, "tof_oscillation.json"),
                    dict(criteria_commit=crit_hash, code_commit=report.git("rev-parse", "HEAD", cwd=ROOT), best=best,
                         control=ctrl, criteria=outcome, timing=timing, phases=phases, pooled=pooled,
                         per_seed={str(k): v for k, v in per_seed.items()}))
        plots(pooled, best, ctrl, phases, os.path.join(ROOT, "figures"), n_total)
        print(md)


if __name__ == "__main__":
    main()
