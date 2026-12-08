"""Study A runner: per trial, draw a misaligned rig, calibrate on flat-wall data (distance kind and misalignment,
frozen), then record every study scene and analyse it with the pipeline. Everything the report needs is stored as
counts and sums per trial (so rates, medians against the tolerance, correlations and trial-block bootstrap CIs pool
exactly); no metric is computed here beyond those counts.

  python3 -m agreed_scene.run --pilot --jobs 4            # 50 trials per cell, throwaway seeds: timing and checks only
  python3 -m agreed_scene.run --jobs 4                     # the real run: 1000 trials per primary cell, 300 otherwise
                                                           # (only with criteria/agreed_scene.yaml committed)

Cells: spacing x rho x light x N (targets per zone). Primary: 2.5 cm, dark, N = 2, every rho. Sensitivity: 1.5 and 4 cm;
5 klx (a stress condition); N = 1; merge distance 0.3 m; each at every rho. Common random numbers: a trial's draws depend on the seed base,
the cell's (spacing, light, N) group index and the trial index, not on rho (sensor.simulate's draw order does not
depend on rho), so the rho levels are paired.
"""

import argparse
import json
import os
import resource
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agreed_scene import geometry as GM  # noqa: E402
from agreed_scene import params as PR  # noqa: E402
from agreed_scene import pipeline as PL  # noqa: E402
from agreed_scene import scenes as SC  # noqa: E402
from agreed_scene import schema as SH  # noqa: E402
from agreed_scene import sensor as SN  # noqa: E402

FRAMES = 60                 # per scene: 4 s at 15 Hz (two 30-frame windows)
CAL_FRAMES = 300            # calibration recording of the flat wall: 20 s at 15 Hz
MIS_MAX_DEG = 1.0           # misalignment: yaw and pitch per sensor ~ U(-1, 1) deg, fixed per trial
SEED_BASE = 20264100        # study seeds (confirmed unused in this repo and in precision-relay's copied code)
PILOT_SEED_BASE = 99990000  # throwaway pilot seeds
RHOS = (0.0, 0.3, 0.6, 0.9)
MODES = ("first", "all")
FORMS = ("difference", "covariance")
GROUPS = ("flat", "varied", "desk")
N_CAT = 4                   # disagreement location: edge, close, near max, elsewhere
TRIALS = {True: 1000, False: 300}   # per cell: primary, sensitivity (criteria/agreed_scene.yaml)
OUT_DIR = os.path.join(ROOT, "results", "agreed_scene")


def cells():
    """-> list of (name, dict(spacing, rho, light, n_max, merge, group, role)). group: the seed group, the index of
    (spacing, light, n_max); the merge-distance sensitivity shares the primary cells' seeds (paired with them)."""
    groups = [(0.025, "dark", 2, PR.MERGE_M, "primary", 0), (0.015, "dark", 2, PR.MERGE_M, "sens_spacing", 1),
              (0.04, "dark", 2, PR.MERGE_M, "sens_spacing", 2), (0.025, "5klx", 2, PR.MERGE_M, "sens_light", 3),
              (0.025, "dark", 1, PR.MERGE_M, "sens_n1", 4), (0.025, "dark", 2, 0.3, "sens_merge", 0)]
    out = []
    for sp, light, n, mg, role, gi in groups:
        for rho in RHOS:
            name = f"s{int(round(sp * 1000))}_rho{int(round(rho * 10))}_{light}_n{n}"
            name += "" if mg == PR.MERGE_M else f"_m{int(round(mg * 10))}"
            out.append((name, dict(spacing=sp, rho=rho, light=light, n_max=n, merge=mg, group=gi, role=role)))
    return out


def scene_group(name):
    return "desk" if name == "desk" else ("varied" if name in SC.DEPTH_VARIED else "flat")


def _zone_centred_sums(e, zone):
    """Errors e (n, 3) with zone labels -> (n, n_zones, sum of products (3, 3) after removing each zone's mean)."""
    uz, inv = np.unique(zone, return_inverse=True)
    cnt = np.bincount(inv)
    mu = np.stack([np.bincount(inv, e[:, i]) / cnt for i in range(3)], -1)
    ec = e - mu[inv]
    keep = cnt[inv] >= 2
    ec = ec[keep]
    return int(keep.sum()), int((cnt >= 2).sum()), ec.T @ ec


def analyse(rows, al, truth, frames=FRAMES, varied=False, light="dark", rho=0.0):
    """One scene recording in the input schema -> counts and sums (dict of arrays). truth: the simulator's noise-free
    targets (edges, error vs truth); all agreement and TC measures use the rows only."""
    fr = PL.parse(rows)
    r = {}
    r["invalid"] = np.array([int((rows["n_targets"][rows["sensor"] == s] == 0).sum()) for s in range(3)])
    r["overlap"] = np.array(PL.valid_overlap(fr, al)[1:])                   # (all three valid, A zone-frames)
    smp = {m: PL.pair_samples(fr, al, m) for m in MODES}
    trp = {m: PL.triples(fr, al, m) for m in MODES}
    # pair agreement (first targets) on zone-frames valid on all three
    s, t = smp["first"], trp["first"]
    all3 = np.zeros((frames, GM.ZN, GM.ZN), bool)
    all3[t["frame"], t["zone_row"], t["zone_col"]] = True
    on3 = all3[s["frame"], s["zone_row"], s["zone_col"]]
    ag = PL.agree(s)
    r["agree3"] = np.array([[int((on3 & (s["pair"] == p)).sum()), int((on3 & ag & (s["pair"] == p)).sum())]
                            for p in range(3)])
    # where disagreements fall (all pair-valid first-target samples)
    cat = PL.location(s, PL.edge_mask(al, truth), fr, light)
    loc = np.zeros((3, N_CAT, 2), np.int64)
    for p in range(3):
        for c in range(N_CAT):
            m = (s["pair"] == p) & (cat == c)
            loc[p, c] = (m.sum(), (m & ~ag).sum())
    r["loc"] = loc
    # errors vs truth in A's grid (first targets, triple-valid): e = reading - A's noise-free first target there
    tA = truth["dist"]["A"][..., 0][t["zone_row"], t["zone_col"]]
    e = np.stack([t["x"] - tA, t["y"] - tA, t["z"] - tA], -1)
    ok = np.isfinite(e).all(-1)
    e, zone = e[ok], (t["zone_row"] * GM.ZN + t["zone_col"])[ok]
    r["err_raw"] = np.concatenate([[len(e)], e.sum(0), (e.T @ e).ravel()])            # n, S_i (3), S_ij (9)
    n_c, nz, sc = _zone_centred_sums(e, zone) if len(e) else (0, 0, np.zeros((3, 3)))
    r["err_centred"] = np.concatenate([[n_c, nz], np.ravel(sc)])                     # n, zones, S_ij (9)
    # each sensor's own error in its own grid, zones with one true target reported as one
    own = np.zeros((3, 3))
    for i, cam in enumerate(GM.CAMS):
        one = truth["n_distinct"][cam] == 1
        d = fr.dist[i, ..., 0]
        rep1 = np.isfinite(d) & ~np.isfinite(fr.dist[i, ..., 1])
        ee = (d - truth["dist"][cam][..., 0][None])[rep1 & one[None]]
        own[i] = (len(ee), ee.sum(), (ee ** 2).sum())
    r["own_err"] = own
    # the minimum-information grid
    ga = np.zeros((len(MODES), len(PL.SIZES), len(PL.WINDOWS), 2), np.int64)
    # grid_tc truth axis: 0 = the full error variance sigma^2 (judged), 1 = the own-error variance (1 - rho) sigma^2
    gt = np.zeros((len(FORMS), len(MODES), len(PL.SIZES), len(PL.WINDOWS), 3, 2, len(PL.REL_EDGES) - 1), np.int64)
    for mi, m in enumerate(MODES):
        for si, size in enumerate(PL.SIZES):
            for wi, w in enumerate(PL.WINDOWS):
                for fi, form in enumerate(FORMS):
                    if form == "covariance" and not varied:
                        continue
                    g = PL.grid_point(smp[m], trp[m], size, w, frames, form, own_scale=1.0 - rho)
                    if fi == 0:
                        ga[mi, si, wi] = (g["n_units"], g["n_agree"])
                    for ci, cam in enumerate(GM.CAMS):
                        gt[fi, mi, si, wi, ci, 0] = g["tc"][cam]["hist"]
                        gt[fi, mi, si, wi, ci, 1] = g["tc"][cam]["hist_own"]
    r["grid_agree"], r["grid_tc"] = ga, gt
    return r


def calibrate(rig, cell, rng):
    rows, _ = SN.simulate(SC.board(1.0, "white"), rig, CAL_FRAMES, rho=cell["rho"], light=cell["light"],
                          n_max=cell["n_max"], dist_kind="radial", rng=rng, merge=cell["merge"])
    fr = PL.parse(rows)
    kind = PL.detect_distance_kind(fr)
    mis = PL.estimate_misalignment(fr, kind)
    return PL.Alignment(kind, mis, rig.spacing), kind, mis


def run_trial(cell, trial, seed_base, scenes=None):
    """-> dict of per-trial arrays (see analyse), calibration record."""
    ss = np.random.SeedSequence([seed_base, cell["group"], trial])
    kids = ss.spawn(2 + len(scenes))
    rmis = np.random.default_rng(kids[0])
    mis_true = {c: tuple(rmis.uniform(-MIS_MAX_DEG, MIS_MAX_DEG, 2)) for c in GM.CAMS}
    rig = GM.Rig(cell["spacing"], mis_true)
    al, kind, mis_est = calibrate(rig, cell, np.random.default_rng(kids[1]))
    out = {"per_scene": [], "kind": kind, "mis_true": mis_true, "mis_est": mis_est}
    for k, sc in enumerate(scenes):
        rig_s = GM.Rig(cell["spacing"], mis_true, base=sc.base)
        rows, truth = SN.simulate(sc, rig_s, FRAMES, rho=cell["rho"], light=cell["light"], n_max=cell["n_max"],
                                  dist_kind="radial", rng=np.random.default_rng(kids[2 + k]), merge=cell["merge"])
        out["per_scene"].append(analyse(rows, al, truth, varied=scene_group(sc.name) != "flat", light=cell["light"], rho=cell["rho"]))
    return out


def run_cell(name, cell, trials, seed_base, out_dir, check=False):
    scenes = SC.study_scenes()
    names = [s.name for s in scenes]
    gidx = np.array([GROUPS.index(scene_group(n)) for n in names])
    T, S, G = trials, len(scenes), len(GROUPS)
    nb = len(PL.REL_EDGES) - 1
    A = dict(invalid=np.zeros((T, S, 3), np.int64), overlap=np.zeros((T, S, 2), np.int64),
             agree3=np.zeros((T, S, 3, 2), np.int64), loc=np.zeros((T, G, 3, N_CAT, 2), np.int64),
             err_raw=np.zeros((T, G, 13)), err_centred=np.zeros((T, G, 11)), own_err=np.zeros((T, G, 3, 3)),
             grid_agree=np.zeros((T, G, len(MODES), len(PL.SIZES), len(PL.WINDOWS), 2), np.int64),
             grid_tc=np.zeros((T, G, len(FORMS), len(MODES), len(PL.SIZES), len(PL.WINDOWS), 3, 2, nb), np.int64),
             mis_true=np.zeros((T, 3, 2)), mis_est=np.zeros((T, 3, 2)), kind_radial=np.zeros(T, bool))
    t0 = time.time()
    for tr in range(T):
        res = run_trial(cell, tr, seed_base, scenes)
        A["kind_radial"][tr] = res["kind"] == "radial"
        A["mis_true"][tr] = [res["mis_true"][c] for c in GM.CAMS]
        A["mis_est"][tr] = [res["mis_est"][c] for c in GM.CAMS]
        for k, r in enumerate(res["per_scene"]):
            g = gidx[k]
            A["invalid"][tr, k], A["overlap"][tr, k], A["agree3"][tr, k] = r["invalid"], r["overlap"], r["agree3"]
            for key in ("loc", "err_raw", "err_centred", "own_err", "grid_agree", "grid_tc"):
                A[key][tr, g] += r[key]
    dt = time.time() - t0
    meta = dict(cell=name, **cell, trials=T, seed_base=seed_base, frames=FRAMES, cal_frames=CAL_FRAMES,
                scenes=names, groups=list(GROUPS), modes=list(MODES), forms=list(FORMS), sizes=list(PL.SIZES),
                windows=list(PL.WINDOWS), rel_edges=[float(x) for x in PL.REL_EDGES], seconds=dt,
                code_commit=_git("rev-parse", "HEAD"),
                criteria_commit=_git("log", "-1", "--format=%H", "--", "criteria/agreed_scene.yaml"), code_dirty=bool(_git("status", "--porcelain", "agreed_scene")))
    os.makedirs(out_dir, exist_ok=True)
    np.savez_compressed(os.path.join(out_dir, f"{name}.npz"), **A)
    json.dump(meta, open(os.path.join(out_dir, f"{name}.json"), "w"), indent=1)
    checks = consistency_checks(A, cell, seed_base, scenes) if check else {}
    return dt, checks


def consistency_checks(A, cell, seed_base, scenes):
    """Pilot checks, no metric values: counts consistent; the same trial re-run gives identical arrays; the analysis of
    a recording written to CSV and read back is identical; every trial's calibration detected a distance kind."""
    c = {}
    c["agree_le_n"] = bool((A["agree3"][..., 1] <= A["agree3"][..., 0]).all()
                           and (A["loc"][..., 1] <= A["loc"][..., 0]).all()
                           and (A["grid_agree"][..., 1] <= A["grid_agree"][..., 0]).all())
    c["overlap_le_total"] = bool((A["overlap"][..., 0] <= A["overlap"][..., 1]).all())
    c["finite_sums"] = bool(np.isfinite(A["err_raw"]).all() and np.isfinite(A["err_centred"]).all())
    c["cov_form_only_on_varied"] = bool((A["grid_tc"][:, GROUPS.index("flat"), 1] == 0).all())
    c["no_nan_in_calibration"] = bool(np.isfinite(A["mis_est"]).all())
    r1 = run_trial(cell, 0, seed_base, scenes[:2]); r2 = run_trial(cell, 0, seed_base, scenes[:2])
    c["deterministic"] = all(np.array_equal(r1["per_scene"][k][key], r2["per_scene"][k][key])
                             for k in range(2) for key in r1["per_scene"][k])
    # CSV round trip: analyse the same recording from memory and from its CSV
    import tempfile
    rig = GM.Rig(cell["spacing"], {cam: (0.2, -0.3) for cam in GM.CAMS})
    al = PL.Alignment.nominal(rig, "radial")
    rows, truth = SN.simulate(scenes[-1], GM.Rig(cell["spacing"], rig.misalign, base=scenes[-1].base), 10,
                              rho=cell["rho"], light=cell["light"], n_max=cell["n_max"], rng=np.random.default_rng(1),
                              merge=cell["merge"])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "rec.csv")
        SH.write_csv(rows, p)
        back = SH.read_csv(p)
    a, b = analyse(rows, al, truth, 10, True), analyse(back, al, truth, 10, True)
    c["csv_round_trip"] = all(np.allclose(a[k], b[k], equal_nan=True) for k in a)
    return c


def _git(*args):
    try:
        return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--cells", default="all", help="all | primary | comma-separated cell names")
    ap.add_argument("--trials", type=int, default=None, help="trials per cell (default: pilot 50; real run by role)")
    ap.add_argument("--jobs", type=int, default=1, help="parallel processes (at most 4)")
    ap.add_argument("--worker", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    allc = cells()
    sel = [c for c in allc if a.cells == "all" or (a.cells == "primary" and c[1]["role"] == "primary")
           or c[0] in a.cells.split(",")]
    base = PILOT_SEED_BASE if a.pilot else SEED_BASE
    out = a.out or (os.path.join(ROOT, "drafts", "agreed_scene_pilot") if a.pilot else OUT_DIR)
    if not a.pilot:
        crit = os.path.join(ROOT, "criteria", "agreed_scene.yaml")
        if not os.path.exists(crit) or _git("status", "--porcelain", crit) or _git("status", "--porcelain", "agreed_scene"):
            sys.exit("refusing a real run: criteria/agreed_scene.yaml missing or uncommitted, or agreed_scene/ modified")
    if a.worker is not None:
        names = a.worker.split(",")
        for name, cell in sel:
            if name in names:
                n = a.trials or (50 if a.pilot else TRIALS[cell["role"] == "primary"])
                dt, ch = run_cell(name, cell, n, base, out, check=a.pilot)
                print(json.dumps(dict(cell=name, seconds=round(dt, 1), checks=ch,
                                      peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))),
                      flush=True)
        return
    jobs = max(1, min(4, a.jobs))
    cost = lambda c: a.trials or (50 if a.pilot else TRIALS[c[1]["role"] == "primary"])
    lists, load = [[] for _ in range(jobs)], [0] * jobs
    for c in sorted(sel, key=cost, reverse=True):             # longest first onto the least-loaded worker
        i = load.index(min(load)); lists[i].append(c[0]); load[i] += cost(c)
    procs = [subprocess.Popen([sys.executable, "-m", "agreed_scene.run", "--worker", ",".join(L), "--cells", a.cells,
                               "--out", out] + (["--trials", str(a.trials)] if a.trials else [])
                              + (["--pilot"] if a.pilot else []), cwd=ROOT)
             for L in lists if L]
    for p in procs:
        p.wait()
    print(f"children's peak resident memory: {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024:.0f} MB")


if __name__ == "__main__":
    main()
