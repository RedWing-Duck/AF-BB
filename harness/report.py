"""Experiment protocol and reporting: pre-registered criteria, commit hashes, results files,
and failure-rate-vs-severity plots for the six supervisors."""

import json
import os
import subprocess

import numpy as np
import yaml

# categorical slots 1-6 of the validated reference palette, fixed order (one per supervisor)
COLORS = {"none": "#2a78d6", "relay-switch": "#eb6834", "relay-blend": "#1baf7a", "nis": "#eda100",
          "akf": "#e87ba4", "oracle": "#008300"}
MARKERS = {"none": "o", "relay-switch": "s", "relay-blend": "D", "nis": "^", "akf": "v", "oracle": "x"}


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def criteria_commit(path):
    """Commit hash that last touched the criteria file; refuses if the file is uncommitted or
    modified, so results always point at criteria fixed before the run."""
    d = os.path.dirname(os.path.abspath(path))
    if git("status", "--porcelain", os.path.basename(path), cwd=d):
        raise RuntimeError(f"{path} has uncommitted changes: commit the criteria before running")
    h = git("log", "-n", "1", "--format=%H", "--", os.path.basename(path), cwd=d)
    if not h:
        raise RuntimeError(f"{path} is not committed")
    return h


def load_criteria(path):
    with open(path) as f:
        return yaml.safe_load(f)


def _mean(rows, sup, fault, metric, sevs):
    vals = [r[metric] for r in rows[fault] if r["supervisor"] == sup and r["severity"] in sevs]
    vals = [v for v in vals if np.isfinite(v)]
    return float(np.mean(vals)) if vals else float("nan")


def evaluate(criteria, rows_by_fault):
    """criteria['criteria']: list of dicts with
         id, text, kind: compare | absolute, metric, supervisor, faults (list or 'all'),
         severities: 'faulted' | 'healthy' | 'all',
         compare: baseline, factor, offset, op ('le' | 'lt' | 'ge')
                                                   -> mean(sup) op factor * mean(baseline) + offset
         absolute: op, value                                   -> mean(sup) op value
       Returns list of (id, pass, detail)."""
    out = []
    ops = {"le": lambda a, b: a <= b, "lt": lambda a, b: a < b, "ge": lambda a, b: a >= b, "gt": lambda a, b: a > b}
    for c in criteria["criteria"]:
        faults = list(rows_by_fault) if c.get("faults", "all") == "all" else c["faults"]
        results = []
        for f in faults:
            sev_all = sorted({r["severity"] for r in rows_by_fault[f]})
            which = c.get("severities", "faulted")
            sevs = sev_all if which == "all" else ([s for s in sev_all if s == 0] if which == "healthy"
                                                   else [s for s in sev_all if s != 0])
            a = _mean(rows_by_fault, c["supervisor"], f, c["metric"], sevs)
            if c["kind"] == "compare":
                b = _mean(rows_by_fault, c["baseline"], f, c["metric"], sevs)
                bound = c.get("factor", 1.0) * b + c.get("offset", 0.0)
                ok = ops[c["op"]](a, bound) if np.isfinite(a) and np.isfinite(b) else False
                results.append((f, ok, f"{c['supervisor']} {a:.4g} {c['op']} {bound:.4g} "
                                       f"({c.get('factor', 1.0)} x {c['baseline']} {b:.4g} + {c.get('offset', 0.0)})"))
            else:
                ok = ops[c["op"]](a, c["value"]) if np.isfinite(a) else False
                results.append((f, ok, f"{c['supervisor']} {a:.4g} {c['op']} {c['value']}"))
        need = c.get("require", "all")
        passed = all(r[1] for r in results) if need == "all" else sum(r[1] for r in results) >= int(need)
        out.append((c["id"], passed, results))
    return out


def save(path, payload):
    def conv(x):
        if isinstance(x, (np.floating, np.integer)):
            return x.item()
        if isinstance(x, float) and not np.isfinite(x):
            return str(x)
        raise TypeError(type(x))
    with open(path, "w") as f:
        json.dump(payload, f, indent=1, default=conv)


PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
MARKER_CYCLE = ["o", "s", "D", "^", "v", "x"]


def plot_failure_vs_severity(rows_by_fault, path, title, sev_label=None, sups=None):
    """sups: up to six supervisor names to plot (default: the six standard ones)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    faults = list(rows_by_fault)
    ncol = min(3, len(faults))
    nrow = int(np.ceil(len(faults) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.6 * ncol, 3.6 * nrow), squeeze=False, sharey=True)
    ink, muted, grid = "#1f2328", "#59636e", "#d8dee4"
    for ax, f in zip(axes.ravel(), faults):
        rows = rows_by_fault[f]
        sevs = sorted({r["severity"] for r in rows})
        x = np.arange(len(sevs))
        names = sups or list(COLORS)
        for j, sup in enumerate(names):
            color = PALETTE[j] if sups else COLORS[sup]
            marker = MARKER_CYCLE[j] if sups else MARKERS[sup]
            rs = [next(r for r in rows if r["supervisor"] == sup and r["severity"] == s) for s in sevs
                  if any(r["supervisor"] == sup and r["severity"] == s for r in rows)]
            if not rs:
                continue
            p = [r["fail"] for r in rs]
            lo = [r["fail_lo"] for r in rs]
            hi = [r["fail_hi"] for r in rs]
            ax.fill_between(x, lo, hi, color=color, alpha=0.12, lw=0)
            ax.plot(x, p, color=color, lw=1.6, marker=marker, ms=5, label=sup)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{s:g}" for s in sevs], fontsize=7, rotation=45)
        ax.set_title(f, color=ink, loc="left", fontsize=10)
        ax.set_xlabel((sev_label or {}).get(f, "severity"), color=ink, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(colors=muted, labelsize=7)
        ax.grid(True, color=grid, lw=0.6)
        ax.set_ylim(-0.02, 1.02)
    for ax in axes.ravel()[len(faults):]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("failure rate (95% CI)", color=ink, fontsize=9)
    axes.ravel()[0].legend(frameon=False, fontsize=7, loc="upper left")
    fig.suptitle(title, color=ink, fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
