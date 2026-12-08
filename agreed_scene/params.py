"""Study A sensor parameters. Every VL53L5CX value is read from sensors/vl53l5cx_params.yaml (the user's file, from ST
DS13754 Rev 13); CITED records the field each constant comes from. Values the datasheet does not give are assumptions,
listed in ASSUMPTIONS and in drafts/agreed_scene.yaml."""

import math
import os

import numpy as np
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARAM_FILE = os.path.join(ROOT, "sensors", "vl53l5cx_params.yaml")
VL = yaml.safe_load(open(PARAM_FILE))

CITED = {}


def _cite(name, path):
    node = VL
    for k in path.split("."):
        node = node[k]
    CITED[name] = path
    return node


FOV_DEG = _cite("FOV_DEG", "geometry.fov_horizontal_deg")
FOV_V_DEG = _cite("FOV_V_DEG", "geometry.fov_vertical_deg")
ZONES = tuple(_cite("ZONES", "geometry.zones"))
ZONE_ORDER = _cite("ZONE_ORDER", "geometry.zone_order")                  # row_major
IMAGE_FLIPPED = _cite("IMAGE_FLIPPED", "geometry.image_flipped")         # True: zone 0 sees the top-right of the scene
FPS = _cite("FPS", "timing.frame_rate_hz_8x8")
R_MIN_M = _cite("R_MIN_M", "range.min_mm") / 1000.0
R_MAX_M = _cite("R_MAX_M", "range.max_mm") / 1000.0
SIGMA_SHORT_M = _cite("SIGMA_SHORT_M", "noise_sigma_derived.short_20_200mm_mm") / 1000.0   # 15 mm / 2.7
ACC_SHORT_MM = _cite("ACC_SHORT_MM", "accuracy_spec.short_20_200mm_8x8_gray.dark_mm")
ACC_LONG = _cite("ACC_LONG", "accuracy_spec.long_201_4000mm_8x8")         # % of range, 2.7 sigma
MAXR = _cite("MAXR", "max_range_mm_8x8")                                  # typ / min, dark / 5 klx, inner / corner
DETECT_BASIS = _cite("DETECT_BASIS", "detection.detection_rate_basis")   # 0.90 at the tabulated maximum range
SPEC_SIGMAS = 2.7                                                          # the accuracy spec's bound (params comment)
RHO_WHITE, RHO_GRAY = 0.88, 0.13     # white 88%; grey 17% measured 13% at 940 nm (max_range_mm_8x8.gray_17pct comment)

ASSUMPTIONS = {
    "n_targets_max": "2 targets per zone (UM2884, where the ULD's target settings are defined, is not reachable here); sensitivity N = 1",
    "target_order": "closest first",
    "merge_distance_m": 0.6,
    "merge_note": "sub-ray returns of a zone are split into targets where consecutive sorted ranges differ by more than the merge distance; closer surfaces form one target (signal-weighted mean range)",
    "detection": "p(detect) = 1 up to 0.8 x the tabulated maximum range, falling linearly to the datasheet's 0.90 at it and to 0 at 1.1 x it",
    "reflectance": "per target: sum over its sub-rays of albedo x cos(incidence) / 64 (a partial target returns less); power law in reflectance through the grey and white points",
    "corner_zones": "the 4 corner zones use the datasheet's corner maximum ranges",
    "status_codes": "5 = valid target, 255 = no target (ULD codes not verified: UM2884 not reachable)",
    "signal_ambient_units": "signal and ambient per SPAD in model units (reflectance / range^2 x 100; ambient 0 dark, 1 at 5 klx), not calibrated to the device",
    "reported_sigma": "the sensor's sigma field = the datasheet-derived model sigma of that target",
    "distance_kind": "radial (along the zone's rays) in the primary data; the pipeline detects radial vs plane from flat-wall data",
}
MERGE_M = ASSUMPTIONS["merge_distance_m"]


def _loglog(rho, v_g, v_w):
    b = math.log(v_w / v_g) / math.log(RHO_WHITE / RHO_GRAY)
    return v_g * (np.maximum(rho, 1e-3) / RHO_GRAY) ** b


def sigma(r, rho, light):
    """1 sigma (m): accuracy spec / 2.7. <= 200 mm: 15 mm / 2.7; above, a share of range: dark 5% (white, grey), 5 klx
    8% white / 11% grey, a power law in reflectance through the two points. 5 klx is a stress condition."""
    key = "ambient5klx_pct" if light == "5klx" else "dark_pct"
    pct = _loglog(rho, ACC_LONG["gray_17pct"][key], ACC_LONG["white_88pct"][key]) / 100.0
    return np.where(r <= 0.2, ACC_SHORT_MM / 1000.0 / SPEC_SIGMAS, pct * r / SPEC_SIGMAS)


def max_range(rho, light, corner):
    """Typical maximum range (m) at the datasheet's 90% detection rate, by reflectance, light and inner / corner zone."""
    key = "ambient5klx_typ" if light == "5klx" else "dark_typ"
    inner = _loglog(rho, MAXR["gray_17pct"]["inner"][key], MAXR["white_88pct"]["inner"][key]) / 1000.0
    corn = _loglog(rho, MAXR["gray_17pct"]["corner"][key], MAXR["white_88pct"]["corner"][key]) / 1000.0
    return np.where(corner, corn, inner)


def p_detect(r, rmax):
    """Detection probability (assumption; the datasheet gives 90% at the tabulated maximum range)."""
    x = r / rmax
    return np.clip(np.where(x <= 0.8, 1.0, np.where(x <= 1.0, 1.0 - (1.0 - DETECT_BASIS) * (x - 0.8) / 0.2,
                                                    DETECT_BASIS * (1.1 - x) / 0.1)), 0.0, 1.0)
