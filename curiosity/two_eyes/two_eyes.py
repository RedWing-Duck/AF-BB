"""EXPLORATORY side curiosity (not part of AF-BB or Focus 1; no criteria, no pass / fail).

Two "eyes", each a row of three VL53L5CX (Study A sensor model, 2.5 cm spacing, N = 2, dark), eye centres `baseline`
apart horizontally (left eye at +baseline/2, right eye at -baseline/2), both facing forward, mounted parallel (no
misalignment between the eyes' rig frames; each sensor has its own U(-1, 1) deg yaw / pitch, as in Study A). Each eye
is calibrated on its own (Study A's 300-frame flat-wall calibration) and processed with Study A2's sloped reprojection
and data-derived edge flag; its triple is fused into one 8 x 8 map per frame (median of the valid values, >= 2 of 3).
The right eye's fused map is then reprojected into the left eye's A grid (the common frame), again with the sloped
reprojection (normals from the left eye's A).

Shared error: rho in {0, 0.6}; 'eye': the shared component is common to the three sensors of one eye (independent
between eyes); 'all': common to all six (same device zone, slot and frame). Implemented by passing the Study A sensor
model a random-number object whose second normal draw (the shared component) comes from a per-eye or a common stream.

Study A / A2 code is imported read-only; nothing in agreed_scene/ is changed.

  python3 curiosity/two_eyes/two_eyes.py [--trials 100] [--jobs 4]
"""

import argparse
import json
import math
import os
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from agreed_scene import a2 as A2  # noqa: E402
from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import run as RN  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

SEED = 20265000                 # fresh (not found in this repo)
SPACING = 0.025
BASELINES = (0.03, 0.06, 0.10)
SETTINGS = (("rho0", 0.0, "eye"), ("rho0.6_eye", 0.6, "eye"), ("rho0.6_all", 0.6, "all"))
KS = (3.0, 5.0)
GROUPS = ("flat", "angled", "step", "desk")
FLAGS = ("two_eye_k3", "two_eye_k3_occ", "two_eye_k5", "two_eye_k5_occ", "single_eye", "single_or_two_k3_occ")
EDGES = ("step_50", "step_100", "box_left", "box_right")
MEDIAN_VAR = {2: 0.5, 3: 0.4487}        # variance of the median of n iid normals / sigma^2 (n = 3: exact 0.4487)
OUT = os.path.join(HERE, "results")


def group(name):
    return "angled" if name.startswith("angled") else "step" if name.startswith("step") else \
        "desk" if name == "desk" else "flat"


class SharedRng:
    """Duck-typed rng for sensor.simulate: random() and the first standard_normal() (own noise) from the eye's own
    stream; the second standard_normal() (the shared component) from `shared` (a per-eye or a common stream)."""

    def __init__(self, own, shared):
        self.own, self.shared, self.n = own, shared, 0

    def random(self, shape):
        return self.own.random(shape)

    def standard_normal(self, shape):
        self.n += 1
        return self.own.standard_normal(shape) if self.n == 1 else self.shared.standard_normal(shape)


def rngs(trial, eye, k, mode):
    own = np.random.default_rng([SEED, trial, 1, eye, k])
    shared = np.random.default_rng([SEED, trial, 2, eye, k]) if mode == "eye" else np.random.default_rng([SEED, trial, 3, k])
    return SharedRng(own, shared)


def eye_offset(eye, baseline):
    return np.array([0.0, baseline / 2 if eye == 0 else -baseline / 2, 0.0])


def fuse(fr, al):
    V = PL.views(fr, al, "first")
    val = np.stack([V[c][0][0] for c in GM.CAMS])        # (3, F, 8, 8)
    sig = np.stack([V[c][0][1] for c in GM.CAMS])
    ok = np.isfinite(val)
    n = ok.sum(0)
    with np.errstate(all="ignore"):
        med = np.nanmedian(np.where(ok, val, np.nan), 0)
        s2 = np.nanmean(np.where(ok, sig ** 2, np.nan), 0)
    fac = np.where(n >= 3, MEDIAN_VAR[3], MEDIAN_VAR[2])
    good = n >= 2
    return np.where(good, med, np.nan), np.where(good, np.sqrt(fac * s2), np.nan)


def to_left(val, sig, kind, misL, misR, baseline, normals):
    """Right eye's fused map (its A grid) -> the left eye's A grid (sloped reprojection, nearest wins)."""
    F_ = val.shape[0]
    shape = (3, F_, GM.ZN, GM.ZN, 4)
    dist, sg = np.full(shape, np.nan), np.full(shape, np.nan)
    dist[1, ..., 0], sg[1, ..., 0] = val, sig
    fr = PL.Frames(dist, sg, np.full(shape, np.nan), 0, 0)
    al = A2.SlopeAlignment(kind, misL, SPACING, "line", normals)
    al.rot = {"A": GM.mis_rot(*misL["A"]), "B": GM.mis_rot(*misR["A"])}
    al.off = {"A": eye_offset(0, baseline), "B": eye_offset(1, baseline)}
    return PL.reproject(fr, al, "B", 0), al


def mask_to_left(mask_r, dist_r, al):
    pA = al.to_A("B", PL.points(dist_r, "radial"))
    r, c, ok = GM.to_zone_image(pA)
    ok &= mask_r & np.isfinite(pA).all(-1)
    m = np.zeros((GM.ZN, GM.ZN), bool)
    m[r[ok], c[ok]] = True
    return m


# --- edge localisation ----------------------------------------------------------------------------------------------------

def edge_specs(scene):
    if scene.name.startswith("step"):
        d = float(scene.name.split("_")[1]) / 100
        return [dict(name=scene.name, y_true=0.0, near_left=True,
                     near=lambda p, d=d: (p[..., 1] > 0.005) & (np.abs(p[..., 0] - d) < 0.05),
                     far=lambda p, d=d: (p[..., 1] < -0.005) & (np.abs(p[..., 0] - d - SC.STEP_DEPTH) < 0.05))]
    if scene.name == "desk":
        from usecases import desk as DK
        x0, y0 = SC.DESK_LAYOUT["box"]
        bx, by, bz = DK.BOX_SIZE
        inbox = lambda p: (np.abs(p[..., 0] - x0) <= bx / 2 + 0.01) & (np.abs(p[..., 1] - y0) <= by / 2 + 0.01) & \
            (p[..., 2] >= DK.TABLE_Z - 0.005) & (p[..., 2] <= DK.TABLE_Z + bz + 0.01)
        far = lambda p: p[..., 0] > x0 + 0.3
        return [dict(name="box_left", y_true=y0 + by / 2, near_left=False, near=inbox, far=far),
                dict(name="box_right", y_true=y0 - by / 2, near_left=True, near=inbox, far=far)]
    return []


def locate(fr_s, truth_dist, pose_true, pose_est, spec):
    """One sensor: per frame and qualifying row, the edge's world y. -> array of estimates."""
    pos_t, R_t = pose_true
    P = pos_t + np.einsum("ij,rcj->rci", R_t, truth_dist[..., None] * GM.DIRS_ZONE)        # truth zone points (world)
    near, far = spec["near"](P) & np.isfinite(truth_dist), spec["far"](P) & np.isfinite(truth_dist)
    out = []
    pos_e, R_e = pose_est
    for r in range(GM.ZN):
        cols = range(GM.ZN)
        for i in cols:
            if not near[r, i]:
                continue
            for gap in (1, 2):
                j = i + gap if spec["near_left"] else i - gap
                if not (0 <= j < GM.ZN and far[r, j]):
                    continue
                if gap == 2 and (near[r, (i + j) // 2] or far[r, (i + j) // 2]):
                    continue
                k = (i + j) // 2 if gap == 2 else None
                xi, si = fr_s.dist[:, r, i, 0], fr_s.signal[:, r, i, 0]
                xj = fr_s.dist[:, r, j, 0]
                if k is None:
                    a_n = np.zeros_like(xi)
                else:
                    x0, x1, s0 = fr_s.dist[:, r, k, 0], fr_s.dist[:, r, k, 1], fr_s.signal[:, r, k, 0]
                    two = np.isfinite(x1)
                    a_two = np.clip(s0 * x0 ** 2 / (si * xi ** 2), 0, 1)
                    phi = np.clip((x0 - xi) / (xj - xi), 0, 1)
                    wn, wf = 1 / xi ** 2, 1 / xj ** 2
                    a_one = 1 - phi * wn / (wf * (1 - phi) + phi * wn)
                    a_n = np.where(two, a_two, a_one)
                u = (i + 1 + a_n) if spec["near_left"] else (i - a_n)
                U = (u - GM.ZN / 2) / GM.F_ZONE
                Vr = (r + 0.5 - GM.ZN / 2) / GM.F_ZONE
                dvec = np.stack([np.ones_like(U), -U, np.full_like(U, -Vr)], -1)
                xplane = xi * GM.DIRS_ZONE[r, i, 0]
                p = dvec * (xplane / dvec[..., 0])[..., None]
                w = pos_e + p @ R_e.T
                y = w[..., 1]
                out.append(y[np.isfinite(y)])
                break
    return np.concatenate(out) if out else np.zeros(0)


# --- one trial -------------------------------------------------------------------------------------------------------------

def run_trial(trial, baseline, rho, mode, scenes):
    cell = dict(spacing=SPACING, rho=rho, light="dark", n_max=2, merge=RN.PR.MERGE_M, group=0)
    eyes = []
    for e in (0, 1):
        m = np.random.default_rng([SEED, trial, 9, e]).uniform(-RN.MIS_MAX_DEG, RN.MIS_MAX_DEG, (3, 2))
        mis_true = {c: tuple(m[i]) for i, c in enumerate(GM.CAMS)}
        rig = GM.Rig(SPACING, mis_true)
        _, kind, mis_est = RN.calibrate(rig, cell, rngs(trial, e, 0, mode))
        eyes.append(dict(mis_true=mis_true, mis_est=mis_est, kind=kind))
    G = len(GROUPS)
    rec = dict(flags=np.zeros((G, len(FLAGS), 4), np.int64),          # TP, FP, FN, TN
               err=np.zeros((G, 2, 6)),                                # [raw, zone-centred]: n, nz, Sxx, Syy, Sxy, (sum x+y)
               valid=np.zeros((G, 3), np.int64),                       # L-valid zone-frames, both-valid zone-frames, L-valid zones
               edges={})
    for k, sc in enumerate(scenes):
        g = GROUPS.index(group(sc.name))
        per = []
        for e in (0, 1):
            p0, R0 = sc.base
            base = (p0 + R0 @ eye_offset(e, baseline), R0)
            rig = GM.Rig(SPACING, eyes[e]["mis_true"], base=base)
            rows, truth = SN.simulate(sc, rig, RN.FRAMES, rho=rho, light="dark", n_max=2, dist_kind="radial",
                                      rng=rngs(trial, e, k + 1, mode), merge=cell["merge"])
            fr = PL.parse(rows)
            kind = eyes[e]["kind"]
            flag = A2.data_edge_flag(fr, kind)
            N, _ = A2.slope_normals(fr, kind, flag)
            al = A2.SlopeAlignment(kind, eyes[e]["mis_est"], SPACING, "line", N)
            val, sig = fuse(fr, al)
            per.append(dict(fr=fr, truth=truth, flag=flag, N=N, al=al, val=val, sig=sig, rig=rig, base=base))
        L, R = per
        (vR, sR), alLR = to_left(R["val"], R["sig"], eyes[0]["kind"], eyes[0]["mis_est"], eyes[1]["mis_est"], baseline, L["N"])
        # 4. validity
        lv, bv = np.isfinite(L["val"]), np.isfinite(L["val"]) & np.isfinite(vR)
        Lzone = lv.mean(0) > 0.5
        rec["valid"][g] += (int(lv.sum()), int(bv.sum()), int(Lzone.sum()))
        # 1. edge detection
        truth_edge = PL.edge_mask(L["al"], L["truth"]) | mask_to_left(PL.edge_mask(R["al"], R["truth"]),
                                                                      R["truth"]["dist"]["A"][..., 0], alLR)
        nb = bv.sum(0)
        occ = Lzone & (nb < 0.5 * lv.sum(0))
        fl = {}
        for kk in KS:
            dis = bv & (np.abs(L["val"] - vR) > kk * np.sqrt(L["sig"] ** 2 + sR ** 2))
            two = (nb >= 10) & (dis.sum(0) > 0.5 * np.maximum(nb, 1))
            fl[f"two_eye_k{int(kk)}"], fl[f"two_eye_k{int(kk)}_occ"] = two, two | occ
        fl["single_eye"] = L["flag"]
        fl["single_or_two_k3_occ"] = L["flag"] | fl["two_eye_k3_occ"]
        for fi, name in enumerate(FLAGS):
            f, t = fl[name] & Lzone, truth_edge & Lzone
            rec["flags"][g, fi] += ((f & t).sum(), (f & ~t).sum(), (~f & t & Lzone).sum(), (~f & ~t & Lzone).sum())
        # 2. shared error: each eye's fused error against its own truth, paired by device zone (same viewing direction)
        eL = L["val"] - L["truth"]["dist"]["A"][..., 0][None]
        eR = R["val"] - R["truth"]["dist"]["A"][..., 0][None]
        ok = np.isfinite(eL) & np.isfinite(eR)
        x, y = eL[ok], eR[ok]
        zone = np.broadcast_to(np.arange(64).reshape(8, 8), eL.shape)[ok]
        rec["err"][g, 0] += (len(x), 0, (x * x).sum(), (y * y).sum(), (x * y).sum(), (x + y).sum())
        if len(x):
            cnt = np.bincount(zone, minlength=64).astype(float)
            mx, my = np.bincount(zone, x, 64) / np.maximum(cnt, 1), np.bincount(zone, y, 64) / np.maximum(cnt, 1)
            keep = cnt[zone] >= 2
            xc, yc = (x - mx[zone])[keep], (y - my[zone])[keep]
            rec["err"][g, 1] += (keep.sum(), (cnt >= 2).sum(), (xc * xc).sum(), (yc * yc).sum(), (xc * yc).sum(), 0)
        # 3. edge localisation
        for spec in edge_specs(sc):
            ests = []
            for e, P in enumerate(per):
                p0, R0 = P["base"]
                for s, cam in enumerate(GM.CAMS):
                    pose_t = P["rig"].world_pose(cam)
                    pose_e = (p0 + R0 @ P["rig"].off[cam], R0 @ GM.mis_rot(*eyes[e]["mis_est"][cam]))
                    fs = PL.Frames(P["fr"].dist[s], P["fr"].sigma[s], P["fr"].signal[s], 0, 0)
                    ests.append(locate(fs, P["truth"]["dist"][cam][..., 0], pose_t, pose_e, spec))
            rec["edges"][spec["name"]] = dict(y_true=spec["y_true"],
                                              sensors=[(float(a.sum()), float((a * a).sum()), int(len(a))) for a in ests])
    return rec


def run_cell(args):
    baseline, (sname, rho, mode), trials = args
    scenes = SC.study_scenes()
    t0 = time.time()
    recs = [run_trial(t, baseline, rho, mode, scenes) for t in range(trials)]
    dt = time.time() - t0
    name = f"b{int(round(baseline * 100))}_{sname}"
    np.savez_compressed(os.path.join(OUT, name + ".npz"),
                        flags=np.stack([r["flags"] for r in recs]), err=np.stack([r["err"] for r in recs]),
                        valid=np.stack([r["valid"] for r in recs]),
                        edges=np.array([[[s for s in r["edges"][e]["sensors"]] for e in EDGES] for r in recs]),
                        y_true=np.array([recs[0]["edges"][e]["y_true"] for e in EDGES]))
    meta = dict(cell=name, baseline=baseline, rho=rho, mode=mode, trials=trials, seconds=dt, seed=SEED,
                peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))
    json.dump(meta, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    jobs = [(b, s, a.trials) for b in BASELINES for s in SETTINGS]
    with ProcessPoolExecutor(min(4, a.jobs)) as ex:
        for meta in ex.map(run_cell, jobs):
            print(json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
