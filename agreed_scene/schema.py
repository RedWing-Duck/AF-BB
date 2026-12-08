"""Study A input schema: one row per sensor, frame and zone, as a VL53L5CX recording will be logged. Simulated data are
written in exactly this schema, so real recordings go through the same pipeline unchanged.

Columns: sensor (0 = A, 1 = B, 2 = C), frame_counter, timestamp_ms, zone (device zone ID 0-63, row-major on the SPAD
array, lens-flipped: see geometry.py), n_targets (valid targets reported), then for each target slot t = 0..3 (nearest
first): distance_mm_t, status_t, sigma_mm_t, signal_kcps_t; and ambient_kcps (per zone). A slot without a valid target
has status STATUS_NONE and empty distance, sigma and signal fields (NaN in memory): never zero.
"""

import csv

import numpy as np

N_SLOTS = 4                                           # the schema's target capacity (the ULD reports up to 4 per zone)
STATUS_VALID, STATUS_NONE = 5, 255                    # assumed codes (UM2884 not reachable; see params.ASSUMPTIONS)
_FIELDS = [("sensor", "i1"), ("frame_counter", "i4"), ("timestamp_ms", "f8"), ("zone", "i2"), ("n_targets", "i1")]
for _t in range(N_SLOTS):
    _FIELDS += [(f"distance_mm_{_t}", "f8"), (f"status_{_t}", "i2"), (f"sigma_mm_{_t}", "f8"), (f"signal_kcps_{_t}", "f8")]
_FIELDS += [("ambient_kcps", "f8")]
DTYPE = np.dtype(_FIELDS)
COLUMNS = tuple(n for n, _ in _FIELDS)


def empty(n):
    rows = np.zeros(n, DTYPE)
    for t in range(N_SLOTS):
        for k in ("distance_mm", "sigma_mm", "signal_kcps"):
            rows[f"{k}_{t}"] = np.nan
        rows[f"status_{t}"] = STATUS_NONE
    return rows


def validate(rows):
    """Consistency: n_targets valid slots first, valid slots have finite distance > 0, others are empty."""
    for t in range(N_SLOTS):
        v = rows[f"status_{t}"] == STATUS_VALID
        d = rows[f"distance_mm_{t}"]
        assert np.all(np.isfinite(d[v]) & (d[v] > 0)), "a valid target without a positive distance"
        assert np.all(np.isnan(d[~v])), "an invalid slot with a distance (invalid must be empty, never zero)"
        assert np.all(v == (t < rows["n_targets"])), "valid slots must come first"
    return True


def _fmt(x, kind):
    if kind == "f":
        return "" if np.isnan(x) else repr(float(x))
    return str(int(x))


def write_csv(rows, path):
    validate(rows)
    kinds = [rows.dtype[n].kind for n in COLUMNS]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([_fmt(r[n], k) for n, k in zip(COLUMNS, kinds)])


def read_csv(path):
    with open(path, newline="") as f:
        rd = csv.reader(f)
        head = next(rd)
        assert tuple(head) == COLUMNS, "unexpected columns"
        data = list(rd)
    rows = np.zeros(len(data), DTYPE)
    for j, n in enumerate(COLUMNS):
        k = DTYPE[n].kind
        col = [r[j] for r in data]
        rows[n] = [float(x) if x != "" else np.nan for x in col] if k == "f" else [int(x) for x in col]
    validate(rows)
    return rows
