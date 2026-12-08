"""Metrics over a RunResult: failure rate with Wilson 95% CI, peak error, IAE, detection delay,
false-alarm rate on healthy data, actuator effort, compute time per step."""

import math

import numpy as np


def wilson(k, n, z=1.96):
    """Wilson score interval for k successes out of n. Returns (p, lo, hi)."""
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, centre - half), min(1.0, centre + half)


def summarize(res, healthy_index=None):
    """-> list of dict rows, one per (supervisor, severity).

    detection_delay: median over rows (that had not failed before onset) of first alarm time
    minus onset; inf rows (never alarmed) are counted in `detected`.
    false_alarms_per_min: alarm rising edges per minute before onset (all rows), and over the
    whole run for the healthy severity (healthy_index) if given."""
    L = res.layout
    n_sched = res.extra.get("scheduled_steps", res.steps)
    sup = L.sup_of_row()
    sev = L.sev_of_row()
    t0 = res.extra.get("metrics_from", 0.0)
    T = res.steps * res.dt - t0
    pre_minutes = (min(res.onset, res.steps * res.dt) - t0) / 60.0
    rows = []
    for s, name in enumerate(res.sup_names):
        per_step_us = 1e6 * res.sup_seconds[s] / n_sched / L.n_base
        for v, sv in enumerate(res.severities):
            m = (sup == s) & (sev == v)
            n = int(m.sum())
            k = int(res.failed[m].sum())
            p, lo, hi = wilson(k, n)
            fa = res.first_alarm_after_onset[m]
            det = np.isfinite(fa)
            delay = float(np.median(fa[det] - res.onset)) if det.any() else float("inf")
            fa_pre = res.alarm_edges_pre[m].sum() / (n * pre_minutes) if pre_minutes > 0 else float("nan")
            fa_healthy = (res.alarm_edges_all[m].sum() / (n * T / 60.0)
                          if healthy_index is not None and v == healthy_index else float("nan"))
            rows.append(dict(supervisor=name, severity=sv, n=n, fail=p, fail_lo=lo, fail_hi=hi,
                             peak=float(np.mean(res.peak[m])), iae=float(np.mean(res.iae[m])),
                             detected=float(det.mean()), delay=delay,
                             fa_pre_per_min=fa_pre, fa_healthy_per_min=fa_healthy,
                             effort=float(np.mean(res.effort[m])), us_per_step=per_step_us))
    return rows


def table(rows, keys=("fail", "peak", "iae", "detected", "delay", "fa_pre_per_min", "effort", "us_per_step")):
    head = f"{'supervisor':<13} {'sev':>8} | " + " ".join(f"{k:>12}" for k in keys) + "  fail 95% CI"
    lines = [head, "-" * len(head)]
    for r in rows:
        cells = []
        for k in keys:
            x = r[k]
            cells.append(f"{x:>12.3g}" if isinstance(x, float) else f"{x:>12}")
        lines.append(f"{r['supervisor']:<13} {r['severity']:>8.3g} | " + " ".join(cells)
                     + f"  [{r['fail_lo']:.3f}, {r['fail_hi']:.3f}]")
    return "\n".join(lines)
