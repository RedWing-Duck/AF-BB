"""Study A sensor model: three VL53L5CX-like sensors observing a static scene, written in the input schema.

Per zone (8 x 8 sub-rays per zone footprint): the returns are split into targets (distinct surfaces) by sorting the
sub-ray ranges and cutting where consecutive ranges differ by more than the merge distance (params.MERGE_M); each
target's distance is the signal-weighted (albedo x cos / r^2) mean of its sub-rays' distances (radial, or plane =
radial x the ray's forward component, per dist_kind); its reflectance is sum(albedo x cos) / 64. Up to n_max targets,
closest first. Noise: the datasheet sigma for the target's range, reflectance and light (params.sigma); a shared error
component with correlation rho between sensors: e = sigma (sqrt(1 - rho) z_own + sqrt(rho) z_shared), z_shared common
to the three sensors for the same device zone, target slot and frame. Detection: params.p_detect against the datasheet
maximum range for the target's reflectance, light and zone (corner / inner); readings outside 20-4000 mm are invalid.
Invalid targets are reported as no target (empty fields), never zero. Frames are independent (15 Hz, synchronous).
Random draws per scene, in a fixed order that does not depend on rho (so every rho level sees the same draws):
detection uniforms (3, frames, 64, n_max), own normals (3, frames, 64, n_max), shared normals (frames, 64, n_max).
"""

import math

import numpy as np

from agreed_scene import geometry as GM
from agreed_scene import params as PR
from agreed_scene import schema as SH

EDGE_JUMP = 0.05                  # m: a zone is a depth-edge zone if two neighbouring sub-rays in it differ by more


def zone_blocks(x):
    """(64, 64) sub-ray image -> (8, 8, 64): each zone's 8 x 8 sub-rays."""
    return x.reshape(GM.ZN, GM.ZSUB, GM.ZN, GM.ZSUB).transpose(0, 2, 1, 3).reshape(GM.ZN, GM.ZN, GM.ZSUB * GM.ZSUB)


def footprint(scene, rig, cam):
    """Noise-free sub-ray returns of one sensor: range, cos, albedo, forward component of each ray (sensor frame)."""
    pos, R = rig.world_pose(cam)
    dw = np.einsum("ij,hwj->hwi", R, GM.DIRS_SUB)
    r, cs, al, _ = scene.cast(pos, dw)
    return r, cs, al, GM.DIRS_SUB[..., 0]


def zone_targets(r, cs, al, fwd, n_max, dist_kind, merge=PR.MERGE_M):
    """Sub-ray returns (64, 64) -> per zone (8, 8): target distances (8, 8, n_max) (nan: none), reflectances,
    number of distinct targets before the n_max cut, depth-edge flag."""
    rb, cb, ab, fb = (zone_blocks(x) for x in (r, cs, al, fwd))
    fin = np.isfinite(rb) & (rb > 0)
    order = np.argsort(np.where(fin, rb, np.inf), -1)
    rs, cs_, as_, fs, ok = (np.take_along_axis(x, order, -1) for x in (rb, cb, ab, fb, fin))
    gap = np.diff(np.where(ok, rs, 1e9), axis=-1)             # missing sub-rays sort last; labels ignored there
    lab = np.concatenate([np.zeros(rs.shape[:-1] + (1,), int), np.cumsum(gap > merge, -1)], -1)
    val = rs if dist_kind == "radial" else rs * fs
    w = np.where(ok, as_ * cs_ / np.maximum(rs, 1e-6) ** 2, 0.0)
    dist = np.full(rs.shape[:-1] + (n_max,), np.nan)
    rho = np.zeros(rs.shape[:-1] + (n_max,))
    val = np.where(ok, val, 0.0)
    for k in range(n_max):
        m = ok & (lab == k)
        sw = (w * m).sum(-1)
        dist[..., k] = np.where(sw > 0, (w * val * m).sum(-1) / np.where(sw > 0, sw, 1.0), np.nan)
        rho[..., k] = (as_ * cs_ * m).sum(-1) / rs.shape[-1]
    n_distinct = np.where(ok.any(-1), lab.max(-1, where=ok, initial=0) + 1, 0)
    # depth edges: neighbouring sub-rays within the zone differing by more than EDGE_JUMP (or one of them missing)
    rr = np.where(np.isfinite(r), r, 1e3)
    blk = rr.reshape(GM.ZN, GM.ZSUB, GM.ZN, GM.ZSUB).transpose(0, 2, 1, 3)
    # a sub-ray that hits nothing (1e3 m) next to one that hits counts as an edge
    jump = np.maximum(np.abs(np.diff(blk, axis=2)).max((2, 3)), np.abs(np.diff(blk, axis=3)).max((2, 3)))
    return dist, rho, n_distinct, jump > EDGE_JUMP


def simulate(scene, rig, frames, rho=0.0, light="dark", n_max=2, dist_kind="radial", noise=True, rng=None,
             merge=PR.MERGE_M):
    """-> rows in the input schema (3 sensors x frames x 64 zones), truth dict (per sensor: noise-free target
    distances and reflectances in the image grid; depth-edge flags per sensor 'edge' and A's 'edge_img'; true sigma per
    target). pipeline.edge_mask maps every sensor's edge zones into A's grid."""
    rng = np.random.default_rng() if rng is None else rng
    n_cam, nz = len(GM.CAMS), GM.ZN * GM.ZN
    u_det = rng.random((n_cam, frames, nz, n_max))
    z_own = rng.standard_normal((n_cam, frames, nz, n_max))
    z_sh = rng.standard_normal((frames, nz, n_max))
    rows = SH.empty(n_cam * frames * nz)
    truth = dict(dist={}, rho={}, sigma={}, n_distinct={}, edge={})
    ir, ic = GM.IMG_OF_DEV[:, 0], GM.IMG_OF_DEV[:, 1]
    corner = GM.CORNER[ir, ic]
    for s, cam in enumerate(GM.CAMS):
        dist_i, rho_i, nd_i, edge_i = zone_targets(*footprint(scene, rig, cam), n_max, dist_kind, merge)
        if cam == "A":
            truth["edge_img"] = edge_i
        truth["dist"][cam], truth["rho"][cam], truth["n_distinct"][cam] = dist_i, rho_i, nd_i
        truth["edge"][cam] = edge_i
        d0 = dist_i[ir, ic]                                   # (64, n_max) in device order
        rh = rho_i[ir, ic]
        sg = PR.sigma(np.nan_to_num(d0, nan=1.0), rh, light)
        truth["sigma"][cam] = sg
        rmax = PR.max_range(rh, light, corner[:, None])
        pdet = np.where(np.isfinite(d0), PR.p_detect(np.nan_to_num(d0, nan=1e3), rmax), 0.0)
        e = sg * (math.sqrt(1 - rho) * z_own[s] + math.sqrt(rho) * z_sh) if noise else 0.0
        meas = d0[None] + e                                   # (frames, 64, n_max)
        det = (u_det[s] < pdet[None]) & np.isfinite(meas) & (meas >= PR.R_MIN_M) & (meas <= PR.R_MAX_M)
        # compact the valid targets, closest first
        key = np.where(det, meas, np.inf)
        order = np.argsort(key, -1)
        meas_s = np.take_along_axis(key, order, -1)
        sg_s = np.take_along_axis(np.broadcast_to(sg, meas.shape), order, -1)
        sig_s = np.take_along_axis(np.broadcast_to(100.0 * rh / np.maximum(np.nan_to_num(d0, nan=1.0), 0.05) ** 2,
                                                   meas.shape), order, -1)
        nvalid = np.isfinite(meas_s).sum(-1)
        blk = slice(s * frames * nz, (s + 1) * frames * nz)
        rows["sensor"][blk] = s
        rows["frame_counter"][blk] = np.repeat(np.arange(frames), nz)
        rows["timestamp_ms"][blk] = np.repeat(np.arange(frames) * 1000.0 / PR.FPS, nz)
        rows["zone"][blk] = np.tile(np.arange(nz), frames)
        rows["n_targets"][blk] = nvalid.ravel()
        rows["ambient_kcps"][blk] = 1.0 if light == "5klx" else 0.0
        for k in range(min(n_max, SH.N_SLOTS)):
            v = np.isfinite(meas_s[..., k]).ravel()
            rows[f"distance_mm_{k}"][blk] = np.where(v, 1000.0 * meas_s[..., k].ravel(), np.nan)
            rows[f"sigma_mm_{k}"][blk] = np.where(v, 1000.0 * sg_s[..., k].ravel(), np.nan)
            rows[f"signal_kcps_{k}"][blk] = np.where(v, sig_s[..., k].ravel(), np.nan)
            rows[f"status_{k}"][blk] = np.where(v, SH.STATUS_VALID, SH.STATUS_NONE)
    SH.validate(rows)
    return rows, truth
