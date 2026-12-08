"""Study A geometry: three parallel VL53L5CX sensors side by side, their zone directions, the device's zone order and
lens flip, misalignment rotations, and reprojection into sensor A's zone grid.

Frames: sensor frame x forward, y left, z up. Image convention (as the sensor looks at the scene): image row 0 = top,
col 0 = left. Device zone IDs (params geometry.zone_order row_major, geometry.image_flipped): zone z = 8 * r + c on the
SPAD array, r counted from the array's bottom row, c from its left column; the lens flips the image horizontally and
vertically, so zone 0 (bottom-left of the array) sees the top-right of the scene: image row r, image col 7 - c.
"""

import math

import numpy as np

from agreed_scene import params as PR

CAMS = ("A", "B", "C")
ZN = PR.ZONES[0]
ZSUB = 8                                              # sub-rays per zone side (the footprint is sampled 8 x 8)
ZG = ZN * ZSUB
HALF_FOV = math.radians(PR.FOV_DEG) / 2
F_SUB = (ZG / 2) / math.tan(HALF_FOV)
F_ZONE = (ZN / 2) / math.tan(HALF_FOV)


def _dirs(n, f):
    u = (np.arange(n) - n / 2 + 0.5) / f
    U, V = np.meshgrid(u, u)                          # U along columns (right), V along rows (down)
    d = np.stack([np.ones_like(U), -U, -V], -1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


DIRS_SUB = _dirs(ZG, F_SUB)                           # (64, 64, 3) image convention
DIRS_ZONE = _dirs(ZN, F_ZONE)                         # (8, 8, 3) zone centres, image convention
CORNER = np.zeros((ZN, ZN), bool)
CORNER[[0, 0, -1, -1], [0, -1, 0, -1]] = True


def device_to_image(z):
    """Device zone ID -> (image row, image col)."""
    r, c = divmod(int(z), ZN)
    return (r, ZN - 1 - c) if PR.IMAGE_FLIPPED else (ZN - 1 - r, c)


def image_to_device(row, col):
    return int(row) * ZN + (ZN - 1 - int(col)) if PR.IMAGE_FLIPPED else (ZN - 1 - int(row)) * ZN + int(col)


DEV_OF_IMG = np.array([[image_to_device(r, c) for c in range(ZN)] for r in range(ZN)])    # (8, 8)
IMG_OF_DEV = np.array([device_to_image(z) for z in range(ZN * ZN)])                        # (64, 2)


def rz(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])


def ry_up(deg):
    """Tilts the forward axis up by deg."""
    a = math.radians(deg)
    return np.array([[math.cos(a), 0.0, -math.sin(a)], [0.0, 1.0, 0.0], [math.sin(a), 0.0, math.cos(a)]])


def mis_rot(yaw_deg, pitch_deg):
    """A sensor's mounting misalignment: sensor frame -> rig frame (yaw left positive, pitch up positive)."""
    return rz(yaw_deg) @ ry_up(pitch_deg)


class Rig:
    """Three parallel sensors: A in the middle, B spacing to its left, C spacing to its right (rig frame = A's nominal
    frame). misalign: {cam: (yaw_deg, pitch_deg)}, fixed per trial. base: (position (3,), rotation (3, 3)) of the rig in
    the world."""

    def __init__(self, spacing, misalign, base=(np.zeros(3), np.eye(3))):
        self.spacing = spacing
        self.misalign = dict(misalign)
        self.off = {"A": np.zeros(3), "B": np.array([0.0, spacing, 0.0]), "C": np.array([0.0, -spacing, 0.0])}
        self.base = base

    def rot(self, cam):
        """sensor frame -> rig frame"""
        return mis_rot(*self.misalign[cam])

    def world_pose(self, cam):
        p0, R0 = self.base
        return p0 + R0 @ self.off[cam], R0 @ self.rot(cam)


def to_zone_image(p):
    """Points in sensor A's frame (..., 3) -> (row, col) in A's zone grid (image convention), and inside-FoV mask."""
    fin = np.isfinite(p).all(-1)
    p = np.where(fin[..., None], p, 0.0)
    x = p[..., 0]
    xs = np.where(x > 1e-6, x, 1.0)
    col = np.rint(np.clip(-p[..., 1] / xs * F_ZONE + ZN / 2 - 0.5, -1, ZN)).astype(int)
    row = np.rint(np.clip(-p[..., 2] / xs * F_ZONE + ZN / 2 - 0.5, -1, ZN)).astype(int)
    ok = fin & (x > 1e-6) & (col >= 0) & (col < ZN) & (row >= 0) & (row < ZN)
    return np.where(ok, row, 0), np.where(ok, col, 0), ok
