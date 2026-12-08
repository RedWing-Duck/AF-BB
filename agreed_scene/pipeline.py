"""Study A analysis pipeline. Input: rows in the schema (agreed_scene/schema.py), simulated or recorded; nothing here
depends on the simulator. Steps: parse (zone order and lens flip undone) -> distance kind (radial vs plane) and
misalignment from flat-wall data, frozen -> reprojection of B and C into A's zone grid -> measures (agreement within k
datasheet sigma, where disagreements fall, overlap of valid zones) -> the minimum-information grid (decision size x
frame window x first / all targets: agreement rate and triple-collocation error variances)."""

import math

import numpy as np

from agreed_scene import geometry as GM
from agreed_scene import params as PR
from agreed_scene import schema as SH

K_AGREE = 3.0                         # agreement: |d_i - d_j| <= K sqrt(sigma_i^2 + sigma_j^2) (datasheet sigma)
CLOSE_M = 0.40                        # 'close range': the reading below this (the 30 cm boards read 0.30-0.33 m radial)
NEAR_MAX = 0.8                        # 'near maximum range': above this share of the datasheet maximum range
PAIRS = (("A", "B"), ("A", "C"), ("B", "C"))
SIZES = (64, 16, 4, 1)                # decision sizes (zones)
WINDOWS = (1, 3, 5, 15, 30)           # frame windows
TOL_TC = 0.30                         # TC variances 'within tolerance': median |v_est / v_true - 1| <= this ...
MAX_NEG = 0.05                        # ... for every sensor, with at most this share of negative estimates
AGREE_RATE = 0.90                     # agreement 'meets the criterion' at this rate


class Frames:
    """Parsed recording: dist, sigma, signal (3, frames, 8, 8, slots) in m / m / model units, image grid, nan = none."""

    def __init__(self, dist, sigma, signal, n_invalid, n_rows):
        self.dist, self.sigma, self.signal, self.n_invalid, self.n_rows = dist, sigma, signal, n_invalid, n_rows
        self.frames = dist.shape[1]


def parse(rows):
    s = rows["sensor"].astype(int)
    f = rows["frame_counter"] - rows["frame_counter"].min()
    ir, ic = GM.IMG_OF_DEV[rows["zone"].astype(int)].T
    F_ = int(f.max()) + 1
    shape = (len(GM.CAMS), F_, GM.ZN, GM.ZN, SH.N_SLOTS)
    dist, sig, sgn = np.full(shape, np.nan), np.full(shape, np.nan), np.full(shape, np.nan)
    for t in range(SH.N_SLOTS):
        v = rows[f"status_{t}"] == SH.STATUS_VALID
        dist[s[v], f[v], ir[v], ic[v], t] = rows[f"distance_mm_{t}"][v] / 1000.0
        sig[s[v], f[v], ir[v], ic[v], t] = rows[f"sigma_mm_{t}"][v] / 1000.0
        sgn[s[v], f[v], ir[v], ic[v], t] = rows[f"signal_kcps_{t}"][v]
    return Frames(dist, sig, sgn, int((rows["n_targets"] == 0).sum()), len(rows))


def points(dist, kind):
    """Zone readings (..., 8, 8) -> 3D points in the sensor frame along the zone-centre rays."""
    d = GM.DIRS_ZONE
    rr = dist if kind == "radial" else dist / d[..., 0]
    return rr[..., None] * d


def _plane_fit(p):
    p = p[np.isfinite(p).all(-1)]
    c = p.mean(0)
    _, sv, vt = np.linalg.svd(p - c, full_matrices=False)
    n = vt[-1]
    n = n if n[0] > 0 else -n
    res = (p - c) @ n
    return n, float(np.sqrt(np.mean(res ** 2)))


def _time_mean(d):
    """nan-mean over frames (axis 1) without warnings; nan where a zone never reports (e.g. corner zones beyond range)."""
    n = np.isfinite(d).sum(1)
    return np.where(n > 0, np.nansum(d, 1) / np.maximum(n, 1), np.nan)


def detect_distance_kind(fr):
    """Flat-wall data: fit a plane to each sensor's time-averaged first-target points under both hypotheses; the
    hypothesis with the smaller residual (summed over sensors) wins."""
    m = _time_mean(fr.dist[..., 0])                          # (3, 8, 8)
    res = {k: sum(_plane_fit(points(m[s], k))[1] for s in range(len(GM.CAMS))) for k in ("radial", "plane")}
    return min(res, key=res.get)


def estimate_misalignment(fr, kind):
    """Flat wall perpendicular to the rig's nominal axis: each sensor's plane normal in its own frame n = R^T e_x for
    R = Rz(yaw) Ry_up(pitch), so n = (cos p cos y, -sin y, -sin p cos y): yaw = -asin(n_y), pitch = -atan2(n_z, n_x)."""
    m = _time_mean(fr.dist[..., 0])
    out = {}
    for s, cam in enumerate(GM.CAMS):
        n, _ = _plane_fit(points(m[s], kind))
        out[cam] = (math.degrees(-math.asin(np.clip(n[1], -1, 1))), math.degrees(-math.atan2(n[2], n[0])))
    return out


class Alignment:
    """Frozen alignment: distance kind, each sensor's rotation (sensor -> rig) and nominal offset."""

    def __init__(self, kind, mis, spacing):
        self.kind = kind
        self.rot = {c: GM.mis_rot(*mis[c]) for c in GM.CAMS}
        self.off = GM.Rig(spacing, mis).off

    @classmethod
    def nominal(cls, rig, kind):
        return cls(kind, {c: (0.0, 0.0) for c in GM.CAMS}, rig.spacing)

    def to_A(self, cam, p):
        """Points in sensor cam's frame -> sensor A's frame."""
        pw = p @ self.rot[cam].T + self.off[cam]
        return (pw - self.off["A"]) @ self.rot["A"]

    def value(self, pA, row, col):
        """A point in A's frame landing in A's zone (row, col) -> the distance A would report there, assuming the
        surface is locally perpendicular to A's axis (plane: x; radial: x / the zone-centre ray's forward component).
        |pA| would be off by the angle between the point and A's zone-centre ray (up to half a zone: ~2% at the edge
        zones on a flat wall)."""
        x = pA[..., 0]
        return x / GM.DIRS_ZONE[row, col, 0] if self.kind == "radial" else x


def reproject(fr, al, cam, slot):
    """One sensor's targets of one slot, reprojected into A's zone grid: (frames, 8, 8) value in A's distance kind and
    sigma (nearest point wins where several zones land in one A zone); nan where none lands."""
    s = GM.CAMS.index(cam)
    F_ = fr.frames
    if cam == "A":
        return fr.dist[0, ..., slot], fr.sigma[0, ..., slot]
    pA = al.to_A(cam, points(fr.dist[s, ..., slot], al.kind))            # (F, 8, 8, 3)
    r, c, ok = GM.to_zone_image(pA)
    val = al.value(pA, r, c)
    ok &= np.isfinite(val)
    out_v = np.full((F_, GM.ZN, GM.ZN), np.inf); out_s = np.full((F_, GM.ZN, GM.ZN), np.nan)
    fi = np.broadcast_to(np.arange(F_)[:, None, None], ok.shape)
    idx = np.ravel_multi_index((fi[ok], r[ok], c[ok]), out_v.shape)
    order = np.argsort(-val[ok])                                           # far first: the nearest is written last
    flat_v, flat_s = out_v.ravel(), out_s.ravel()
    flat_v[idx[order]] = val[ok][order]
    flat_s[idx[order]] = fr.sigma[s, ..., slot][ok][order]
    out_v = np.where(np.isfinite(out_v), out_v, np.nan)
    return out_v, out_s


def edge_mask(al, truth):
    """Simulation truth -> depth-edge zones in A's grid (8, 8): A's own edge zones, plus every A zone that a B or C
    edge zone lands in (their noise-free first targets reprojected). A B or C footprint can straddle an edge that A's
    footprint does not (parallax, or an edge on a zone boundary of A), so A's flags alone miss those zones. Recorded
    data have no truth; there the edge flag has to come from the data (not needed in Study A)."""
    m = truth["edge"]["A"].copy()
    for cam in GM.CAMS[1:]:
        pA = al.to_A(cam, points(truth["dist"][cam][..., 0], al.kind))
        r, c, ok = GM.to_zone_image(pA)
        ok &= truth["edge"][cam] & np.isfinite(pA).all(-1)
        m[r[ok], c[ok]] = True
    return m


def views(fr, al, mode):
    """-> {cam: list of (value, sigma) arrays (frames, 8, 8) in A's grid}: slot 0 only ('first') or every slot ('all')."""
    slots = [0] if mode == "first" else list(range(SH.N_SLOTS))
    return {cam: [reproject(fr, al, cam, t) for t in slots] for cam in GM.CAMS}


def _match(va, vb):
    """Pair each of vb's targets with va's closest target at the same zone and frame. -> a, sa, b, sb (flattened
    per target of vb) and the zone/frame indices."""
    A = np.stack([v for v, _ in va], -1); SA = np.stack([s for _, s in va], -1)
    outs = []
    for vb_, sb_ in vb:
        dd = np.abs(A - vb_[..., None])
        dd = np.where(np.isfinite(dd), dd, np.inf)
        j = np.argmin(dd, -1)
        a = np.take_along_axis(A, j[..., None], -1)[..., 0]
        sa = np.take_along_axis(SA, j[..., None], -1)[..., 0]
        ok = np.isfinite(a) & np.isfinite(vb_)
        outs.append((a, sa, vb_, sb_, ok))
    return outs


def pair_samples(fr, al, mode="first"):
    """Pairwise samples in A's zone grid for AB, AC, BC. -> dict of flat arrays: pair (0-2), frame, zone_row, zone_col,
    v1, v2, s1, s2, diff = v1 - v2."""
    V = views(fr, al, mode)
    cols = {k: [] for k in ("pair", "frame", "zone_row", "zone_col", "v1", "v2", "s1", "s2")}
    F_ = fr.frames
    fi, ri, ci = np.meshgrid(np.arange(F_), np.arange(GM.ZN), np.arange(GM.ZN), indexing="ij")
    for p, (c1, c2) in enumerate(PAIRS):
        for a, sa, b, sb, ok in _match(V[c1], V[c2]):
            cols["pair"].append(np.full(ok.sum(), p)); cols["frame"].append(fi[ok]); cols["zone_row"].append(ri[ok])
            cols["zone_col"].append(ci[ok]); cols["v1"].append(a[ok]); cols["v2"].append(b[ok])
            cols["s1"].append(sa[ok]); cols["s2"].append(sb[ok])
    out = {k: np.concatenate(v) if v else np.array([]) for k, v in cols.items()}
    out["diff"] = out["v1"] - out["v2"]
    return out


def triples(fr, al, mode="first"):
    """Samples where A, B and C all report at the same A zone and frame (first targets; 'all': B and C targets matched
    to A's closest target). -> dict: frame, zone_row, zone_col, x (A), y (B), z (C), sx, sy, sz."""
    V = views(fr, al, mode)
    F_ = fr.frames
    fi, ri, ci = np.meshgrid(np.arange(F_), np.arange(GM.ZN), np.arange(GM.ZN), indexing="ij")
    mb, mc = _match(V["A"], V["B"]), _match(V["A"], V["C"])
    cols = {k: [] for k in ("frame", "zone_row", "zone_col", "x", "y", "z", "sx", "sy", "sz")}
    for (a1, sa1, b, sb, ok1), (a2, sa2, c, sc, ok2) in zip(mb, mc):
        ok = ok1 & ok2 & (a1 == a2)
        for k, v in (("frame", fi), ("zone_row", ri), ("zone_col", ci), ("x", a1), ("y", b), ("z", c), ("sx", sa1),
                     ("sy", sb), ("sz", sc)):
            cols[k].append(v[ok])
    return {k: np.concatenate(v) for k, v in cols.items()}


def agree(samples, k=K_AGREE):
    return np.abs(samples["diff"]) <= k * np.sqrt(samples["s1"] ** 2 + samples["s2"] ** 2)


def valid_overlap(fr, al):
    """Share of A's zone-frames where A, B (reprojected) and C (reprojected) all report a first target."""
    V = views(fr, al, "first")
    ok = np.isfinite(V["A"][0][0]) & np.isfinite(V["B"][0][0]) & np.isfinite(V["C"][0][0])
    return float(ok.mean()), int(ok.sum()), int(ok.size)


def location(samples, edge_img, fr, light="dark"):
    """Where each sample falls (edge_img: edge_mask's A-grid flags): 0 depth edge, 1 close range (< CLOSE_M), 2 near maximum range (> NEAR_MAX x the
    datasheet maximum range for the reflectance implied by A's signal), 3 elsewhere (first match wins)."""
    r, c = samples["zone_row"], samples["zone_col"]
    v = samples["v1"]
    sa = fr.signal[0, ..., 0]
    n = np.isfinite(sa).sum(0)
    sgn = np.where(n > 0, np.nansum(sa, 0) / np.maximum(n, 1), np.nan)[r, c]      # A's mean signal (nan: never valid)
    rho = np.clip(sgn * v ** 2 / 100.0, 1e-3, 1.0)
    corner = GM.CORNER[r, c]
    rmax = np.where(np.isfinite(rho), PR.max_range(rho, light, corner), np.inf)
    cat = np.full(len(v), 3)
    cat = np.where(v > NEAR_MAX * rmax, 2, cat)
    cat = np.where(v < CLOSE_M, 1, cat)
    cat = np.where(edge_img[r, c], 0, cat)
    return cat


# --- triple collocation ---------------------------------------------------------------------------------------------------

def tc_difference(x, y, z, axis=-1):
    """Difference form: v_X = (d_XY + d_XZ - d_YZ) / 2 with d the mean squared difference (no centring)."""
    dxy, dxz, dyz = (np.mean((a - b) ** 2, axis) for a, b in ((x, y), (x, z), (y, z)))
    return (dxy + dxz - dyz) / 2, (dxy + dyz - dxz) / 2, (dxz + dyz - dxy) / 2


def tc_covariance(x, y, z, axis=-1):
    """Covariance form (classic): v_X = C_XX - C_XY C_XZ / C_YZ (needs the truth to vary)."""
    x, y, z = (a - np.mean(a, axis, keepdims=True) for a in (x, y, z))
    c = lambda a, b: np.mean(a * b, axis)
    with np.errstate(divide="ignore", invalid="ignore"):
        return (c(x, x) - c(x, y) * c(x, z) / c(y, z), c(y, y) - c(x, y) * c(y, z) / c(x, z),
                c(z, z) - c(x, z) * c(y, z) / c(x, y))


# --- the minimum-information grid ---------------------------------------------------------------------------------------

def _unit(zr, zc, fr_, size, window):
    """Decision unit of a sample: its region (square blocks of `size` zones: 64 = the whole image, 1 = one zone) and its
    frame block of `window` frames."""
    side = int(round(math.sqrt(size)))
    return (zr // side) * GM.ZN + (zc // side), fr_ // window


# relative error bins for TC estimates, rel = v_est / v_true - 1. Edges include -1 (rel < -1 <=> a negative estimate)
# and +-TOL_TC, so 'median |rel| <= TOL_TC' <=> the share in [-TOL_TC, TOL_TC] >= 1/2, exactly, from pooled counts.
REL_EDGES = np.array([-np.inf, -1.0, -0.5, -TOL_TC, -0.1, 0.0, 0.1, TOL_TC, 0.5, 1.0, 2.0, np.inf])
MIN_TRIPLES = {"difference": 1, "covariance": 3}


def grid_point(samples, trip, size, window, frames, form="difference", own_scale=None):
    """One point of the minimum-information grid. Units: regions of `size` zones x non-overlapping blocks of `window`
    frames (a partial last block is dropped).
    Agreement of a unit and pair: |mean difference| <= K sqrt(mean(sigma_1^2 + sigma_2^2) / n).
    TC per unit with >= MIN_TRIPLES[form] triples (difference form: one triple gives (x - y)(x - z)); the truth is the
    mean reported (datasheet) sigma^2 of the unit's samples.
    own_scale: if given (simulation: 1 - rho), also a histogram of rel against the own-error variance own_scale x the
    truth ('hist_own', descriptive; the full variance stays the judged truth).
    -> dict: n_units, n_agree (pair units); per sensor a histogram of rel over REL_EDGES and the unit count."""
    nblk = frames // window
    keep = samples["frame"] < nblk * window
    rg, blk = _unit(samples["zone_row"][keep], samples["zone_col"][keep], samples["frame"][keep], size, window)
    key = (samples["pair"][keep] * 100 + rg) * 1000 + blk
    _, inv = np.unique(key, return_inverse=True)
    n = np.bincount(inv)
    m = np.bincount(inv, samples["diff"][keep]) / n
    s2 = np.bincount(inv, samples["s1"][keep] ** 2 + samples["s2"][keep] ** 2) / n
    out = dict(n_units=int(len(n)), n_agree=int((np.abs(m) <= K_AGREE * np.sqrt(s2 / n)).sum()))
    keep = trip["frame"] < nblk * window
    rg, blk = _unit(trip["zone_row"][keep], trip["zone_col"][keep], trip["frame"][keep], size, window)
    _, inv = np.unique(rg * 1000 + blk, return_inverse=True)
    cnt = np.bincount(inv).astype(float) if len(inv) else np.zeros(0)
    mean = lambda v: np.bincount(inv, v, minlength=len(cnt)) / cnt
    x, y, z = (trip[k][keep] for k in ("x", "y", "z"))
    if form == "difference":
        dxy, dxz, dyz = mean((x - y) ** 2), mean((x - z) ** 2), mean((y - z) ** 2)
        est = ((dxy + dxz - dyz) / 2, (dxy + dyz - dxz) / 2, (dxz + dyz - dxy) / 2)
    else:
        mx, my, mz = mean(x), mean(y), mean(z)
        cxx, cyy, czz = mean(x * x) - mx * mx, mean(y * y) - my * my, mean(z * z) - mz * mz
        cxy, cxz, cyz = mean(x * y) - mx * my, mean(x * z) - mx * mz, mean(y * z) - my * mz
        with np.errstate(divide="ignore", invalid="ignore"):
            est = (cxx - cxy * cxz / cyz, cyy - cxy * cyz / cxz, czz - cxz * cyz / cxy)
    good = cnt >= MIN_TRIPLES[form]
    tc = {}
    for c, e, k in zip(GM.CAMS, est, ("sx", "sy", "sz")):
        tru = mean(trip[k][keep] ** 2)
        with np.errstate(divide="ignore", invalid="ignore"):
            rel = e[good] / tru[good] - 1
        rel = np.where(np.isfinite(rel), rel, np.inf)          # an undefined estimate counts as failed
        tc[c] = dict(hist=np.histogram(rel, REL_EDGES)[0].astype(int).tolist(), n=int(good.sum()))
        if own_scale is not None:
            with np.errstate(divide="ignore", invalid="ignore"):
                ro = e[good] / (own_scale * tru[good]) - 1
            ro = np.where(np.isfinite(ro), ro, np.inf)
            tc[c]["hist_own"] = np.histogram(ro, REL_EDGES)[0].astype(int).tolist()
    out["tc"] = tc
    return out


def tc_summary(tc):
    """Pooled TC histograms -> per sensor: share within tolerance, negative share, median-direction (share above 0)."""
    edges = REL_EDGES
    within = (edges[:-1] >= -TOL_TC) & (edges[1:] <= TOL_TC)
    neg, pos = edges[1:] <= -1.0, edges[:-1] >= 0.0
    out = {}
    for c, d in tc.items():
        h = np.asarray(d["hist"], float); n = h.sum()
        out[c] = dict(n=int(n), within=float(h[within].sum() / n) if n else float("nan"),
                      neg=float(h[neg].sum() / n) if n else float("nan"), above=float(h[pos].sum() / n) if n else float("nan"))
    return out


def tc_ok(tc):
    """TC 'within tolerance': for every sensor, median |rel| <= TOL_TC (share within >= 1/2) and negative share <= MAX_NEG."""
    s = tc_summary(tc)
    return bool(all(np.isfinite(v["within"]) and v["within"] >= 0.5 and v["neg"] <= MAX_NEG for v in s.values()))
