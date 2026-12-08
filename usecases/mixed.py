"""AF-BB mixed sensor types (criteria/mixed.yaml): does mixing ToF and stereo catch faults that fool every camera of one
type, and does 'vote first, arbiter second' give a better coverage / silent-error trade-off than either method alone?

REPORT_VALIDITY.md's setup (usecases/premium.py unchanged: scene, 30 Hz clock, conditions, trial seeds, the same random
draws), cheap cameras only. Stereo cameras replace ToF cameras at B's and / or C's pose and draw from their own generator
[trial seed, chunk start, 11] (SB first, then SC, every frame), so the ToF stream is unchanged.
Camera sets: S1 = ToF A, B, C; S2 = ToF A, B + stereo at C; S3 = ToF A + stereo at B and C. A (ToF) is the reference.
Sensitivity sets S2-hi, S3-hi: as S2, S3 with stereo disparity noise 0.15 px instead of about 0.058 px (same draws).
Methods per set (raw depth, no CNN):
  vote        per-pixel median of the valid cameras, used only if >= 2 valid cameras agree within 100 mm
  arbiter     the frozen arbiter (gate.arbiter; drop-invalid fusion; k per set by the frozen procedure)
  vta         vote-then-arbiter: the vote where it decides; elsewhere the valid camera with the lowest TC variance in
              the pixel's region (the camera the arbiter's regional estimates trust most)
Stereo model (every parameter an assumption, criteria/mixed.yaml): sigma_z = C_ST z^2; invalid at its own depth edges;
textureless surfaces (boxes 0 and 2 always; the floor patch in textureless_st) invalid with probability 0.5, otherwise
10 x noise; low light (lowlight_st) 4 x noise and 20% of pixels invalid; unaffected by sunlight, ToF scattered light and
ToF interference; on the wet floor patch (specular conditions) it sees the reflected scene's apparent depth.

Run:  python3 -m usecases.mixed --calibrate
      python3 -m usecases.mixed --run --jobs i:cond,...
      python3 -m usecases.mixed --combine
      --dry (with --trials): smoke test / regression check; prints timing and the regression check only.
"""

import json
import math
import os
import sys
import time
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from usecases import blackbox as X  # noqa: E402
from usecases import gate as G  # noqa: E402
from usecases import hybrid as HY  # noqa: E402
from usecases import premium as P  # noqa: E402
from usecases import region as R  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_followup as F  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402
from usecases import validity as V  # noqa: E402

H, W, NY, NX = P.H, P.W, P.NY, P.NX
F0, F1, N_FR, SAFE_ACC = P.F0, P.F1, P.N_FR, P.SAFE_ACC

# --- stereo model (assumptions) ----------------------------------------------------------------------------------------
ST_SIGMA_2M = 0.0102            # m: cheap A's median 1 sigma over healthy-scene pixels at 1.9-2.1 m (characterisation)
C_ST = ST_SIGMA_2M / 2.0 ** 2   # sigma_z = C_ST z^2 = z^2 sigma_d / (f b)
ST_F_PX, ST_BASE = 457.0, 0.05  # equivalent focal length (640 px, 70 deg HFOV) and baseline (m)
ST_SIGMA_D = C_ST * ST_F_PX * ST_BASE      # disparity noise (px) implied: about 0.058 (primary)
ST_SIGMA_D_HI = 0.15            # px: sensitivity setting (real-time stereo), same baseline and focal length
C_ST_HI = ST_SIGMA_D_HI / (ST_F_PX * ST_BASE)
C_KIND = {"stereo": C_ST, "stereo_hi": C_ST_HI}
TL_BOXES = (0, 2)               # permanently textureless (plain) boxes
TL_P_INVALID, TL_NOISE = 0.5, 10.0
LL_NOISE, LL_P_INVALID = 4.0, 0.2
VOTE_TOL = 0.1

CONDS = dict(P.CONDS, textureless_st=("textureless", "stereo"), lowlight_st=("lowlight", "stereo"))
SINGLE = ["noise_ind", "specular_ind", "scatter_ind", "sun_ind", "contamination", "internal"]
TOFCOM = ["sun_cm", "scatter_cm", "interference", "specular_cm"]
STEREO = ["textureless_st", "lowlight_st"]
ALLF = SINGLE + TOFCOM + STEREO + ["noise_cm"]           # noise_ind_rel (= noise_ind for cheap cameras) not pooled
SETS = {"S1": ("tof", "tof"), "S2": ("tof", "stereo"), "S3": ("stereo", "stereo"),         # kinds at B, C
        "S2-hi": ("tof", "stereo_hi"), "S3-hi": ("stereo_hi", "stereo_hi")}                   # 0.15 px sensitivity
PRIMARY_SETS = ["S1", "S2", "S3"]
METHODS = ["vote", "arbiter", "vta"]
ARMS = ["cheap-A"] + [f"{s}-{m}" for s in SETS for m in METHODS]
REGRESS_V = {"cheap-A": "cheap-A", "S1-arbiter": "cheap-arbiter", "S1-vote": "cheap-vote-t100"}
M_CRIT = os.path.join(ROOT, "criteria", "mixed.yaml")
RES = os.path.join(ROOT, "results")
CAL_FILE = os.path.join(RES, "mixed_calibration.json")


def sim_cond(cond):
    """The ToF simulation's condition: stereo-only faults leave the ToF cameras healthy."""
    return "healthy" if CONDS[cond][1] == "stereo" else cond


def spec_cams(cond):
    return P.CHEAP if CONDS[cond][0] in ("specular", "textureless") else ()


class DrawsS:
    def __init__(self, rng_s, Tc):
        self.z = {c: rng_s.standard_normal((Tc, H, W)) for c in ("B", "C")}
        self.u1 = {c: rng_s.random((Tc, H, W)) for c in ("B", "C")}
        self.u2 = {c: rng_s.random((Tc, H, W)) for c in ("B", "C")}


def sense_stereo(tv, cond, k, ds, cam, c_st=C_ST):
    """Stereo camera at camera `cam`'s pose. -> measured range, sigma, valid (its own view)."""
    kind = CONDS[cond][0]
    active = F0 <= k < F1
    depth = tv["depth"]
    r = np.where(tv["patch"], tv["r_spec"], depth) if (active and kind == "specular") else depth
    sig = c_st * r ** 2
    tl = np.isin(tv["obj"], TL_BOXES)
    if active and kind == "textureless":
        tl = tl | tv["patch"]
    invalid = T.edge_mask(depth) | (tl & (ds.u2[cam] < TL_P_INVALID))
    sig = np.where(tl, TL_NOISE * sig, sig)
    if active and kind == "lowlight":
        sig = LL_NOISE * sig
        invalid = invalid | (ds.u1[cam] < LL_P_INVALID)
    return np.clip(r + sig * ds.z[cam], 0.05, F.DEPTH_MAX), sig, ~invalid


def stereo_view(m_st, sd, ok_st, pose_est, cam):
    pe, ye, pie = pose_est
    pose_c = (np.stack([X.cam_pose(pe[i], ye[i], pie[i], cam) for i in range(len(ye))]), ye, pie)
    r, _, ok, v2 = S.reproject(m_st, sd, pose_c, pose_est, ok_st.astype(float))
    return r, ok & (np.where(ok, v2, 0.0) > 0.5)


def set_view(tof_m, tof_valid, st, kinds):
    """Values (B, C filled with A's where invalid: the frozen fill rule) and validity for one camera set."""
    m, valid = {"A": tof_m["A"]}, {"A": tof_valid["A"]}
    for c, kind in zip(("B", "C"), kinds):
        if kind == "tof":
            m[c], valid[c] = tof_m[c], tof_valid[c]
        else:
            r, ok = st[kind][c]
            m[c], valid[c] = np.where(ok, r, tof_m["A"]), ok
    return m, valid


def vta(m, valid, v, vval, vuse):
    """Vote where it decides; elsewhere the valid camera with the lowest regional TC variance. -> value, chosen index."""
    vs = np.stack([np.where(valid[c], F.untile(v[c]), np.inf) for c in "ABC"])
    idx = np.argmin(vs, 0)
    fb = np.take_along_axis(np.stack([m[c] for c in "ABC"]), idx[None], 0)[0]
    return np.where(vuse, vval, fb), np.where(vuse, -1, idx)


# --- calibration ---------------------------------------------------------------------------------------------------------

def calibrate(seed=31, trials=200, n_frames=120):
    """premium.calibrate's pass 1 exactly (healthy static scene, seed 31, 200 trials, 30 Hz clock, 120 frames, gate.frame's
    draws), with the stereo cameras from their own generator [31, 11]: per set, k = 99th percentile over frames k >= 5 of
    the per-frame max over regions of min(v_A / v_B, v_A / v_C). S1's must equal the premium study's k_arb."""
    rng = np.random.default_rng(seed)
    rng_s = np.random.default_rng([seed, 11])
    tcs = {s: X.TripleCollocation() for s in SETS}
    rat = {s: [] for s in SETS}
    for k in range(n_frames):
        pos, yaw, pitch = F.path_pose(k / 3.0)
        truths, tv = {}, {}
        for c in P.CHEAP:
            q = X.cam_pose(pos, yaw, pitch, c)
            d, cs, al, ob = T.render(q[None], np.array([yaw]), np.array([pitch]))
            truths[c] = tuple(np.broadcast_to(x, (trials,) + x.shape[1:]) for x in (d, cs, al))
            tv[c] = {"depth": truths[c][0], "obj": np.broadcast_to(ob, (trials,) + ob.shape[1:]),
                     "patch": np.zeros((trials, H, W), bool), "r_spec": truths[c][0]}
        pose = (pos[None] + T.POSE_POS * rng.standard_normal((trials, 3)), yaw + T.POSE_ANG * rng.standard_normal(trials),
                pitch + T.POSE_ANG * rng.standard_normal(trials))
        m, valid = G.frame({}, None, k, truths, rng, pose)
        ds = DrawsS(rng_s, trials)
        st = {kind: {} for kind in C_KIND}
        for kind, cst in C_KIND.items():
            for c in ("B", "C"):
                ms, sd, okc = sense_stereo(tv[c], "healthy", k, ds, c, cst)
                st[kind][c] = stereo_view(ms, sd, okc, pose, c)
        for s, kinds in SETS.items():
            ms_, _ = set_view(m, valid, st, kinds)
            v = tcs[s].variances(ms_)
            if k >= 5:
                rat[s].append(np.minimum(v["A"] / v["B"], v["A"] / v["C"]).max((1, 2)))
    out = {f"k_{s}": float(np.quantile(np.concatenate(x), 0.99)) for s, x in rat.items()}
    out["k_S1_premium_study"] = json.load(open(P.CAL_FILE))["thresholds"]["k_arb"]
    return out


# --- one condition -------------------------------------------------------------------------------------------------------

def run_condition(cond, trials, seed, th, chunk=50):
    variants = P.O.moving_variants(np.random.default_rng(seed + 11), 10)
    acc = {a: P._acc(trials) for a in ARMS}
    for a in ARMS:
        del acc[a]["cnn"]
    spec = {s: {x: 0 for x in ("patch_px", "B_valid", "B_both_wrong", "B_agree_wrong", "C_valid", "C_both_wrong", "C_agree_wrong",
                               "A_wrong")} for s in SETS}
    tofcond = sim_cond(cond)
    for c0 in range(0, trials, chunk):
        Tc = min(chunk, trials - c0)
        rng = np.random.default_rng([seed, c0])
        rng_s = np.random.default_rng([seed, c0, 11])
        bias = {"P1": rng.uniform(-1, 1, Tc), "P2": rng.uniform(-1, 1, Tc)}
        ti = np.arange(c0, c0 + Tc)
        row_var = ti % len(variants)
        sim = P.Sim(tofcond, Tc, bias)
        tcs = {s: X.TripleCollocation() for s in SETS}
        for k in range(N_FR):
            t = P.path_t(k)
            tr = P.truths_at(t, variants, row_var, spec_cams(cond))
            depth = tr["A"]["depth"]
            pos, yaw, pitch = F.path_pose(t)
            dr = P.Draws(rng, Tc, pos, yaw, pitch)
            ds = DrawsS(rng_s, Tc)
            fr = sim.frame(k, tr, dr)
            tof_m, tof_valid = P.cheap_view(fr, dr.pose)
            st = {kind: {} for kind in C_KIND}
            for c in ("B", "C"):
                tvc = tr[c] if "patch" in tr[c] else dict(tr[c], patch=np.zeros((Tc, H, W), bool), r_spec=tr[c]["depth"])
                for kind, cst in C_KIND.items():
                    ms, sd, okc = sense_stereo(tvc, cond, k, ds, c, cst)
                    st[kind][c] = stereo_view(ms, sd, okc, dr.pose, c)
            views = {}
            for s, kinds in SETS.items():
                m, valid = set_view(tof_m, tof_valid, st, kinds)
                v = tcs[s].variances(m)
                views[s] = (m, valid, v)
            if not (F0 <= k < F1):
                continue
            none = np.zeros((Tc, H, W), bool)
            ones = np.ones((Tc, H, W), bool)
            nostop = np.zeros(Tc, bool)
            aff = fr["aff"]["A"]
            near = R.dilate(T.edge_mask(depth))
            arm = {"cheap-A": (tof_m["A"], ones, none)}
            for s, (m, valid, v) in views.items():
                fused, _, sw = G.arbiter(m, valid, v, th[f"k_{s}"], 1e-4)
                swp = F.untile(sw.astype(float)) > 0
                vals = [m["A"], m["B"], m["C"]]
                vv, vu, n = V.vote(vals, [valid["A"], valid["B"], valid["C"]], VOTE_TOL)
                arm[f"{s}-vote"] = (vv, vu, (n == 3) & (vv != m["A"]))
                arm[f"{s}-arbiter"] = (fused, ones, swp)
                tv_, idx = vta(m, valid, v, vv, vu)
                arm[f"{s}-vta"] = (tv_, ones, (vu & (vv != m["A"])) | (~vu & (idx != 0)))
                if CONDS[cond][0] == "specular":
                    p = tr["A"]["patch"]
                    wa = np.abs(m["A"] - depth) > SAFE_ACC
                    sp = spec[s]
                    sp["patch_px"] += int(p.sum()); sp["A_wrong"] += int((p & wa).sum())
                    for c in ("B", "C"):
                        pv = p & valid[c]
                        both = pv & wa & (np.abs(m[c] - depth) > SAFE_ACC)
                        sp[f"{c}_valid"] += int(pv.sum()); sp[f"{c}_both_wrong"] += int(both.sum())
                        sp[f"{c}_agree_wrong"] += int((both & (np.abs(m["A"] - m[c]) <= VOTE_TOL)).sum())
            for a, (val, use, repl) in arm.items():
                r_ = acc[a]
                e2 = (val - depth) ** 2
                e2u = np.where(use, e2, 0.0)
                r_["n_use"][ti] += use.sum((1, 2))
                r_["n_sil"][ti] += (use & (e2 > SAFE_ACC ** 2)).sum((1, 2))
                r_["sse"][ti] += e2u.sum((1, 2))
                r_["n_edge"][ti] += (use & near).sum((1, 2)); r_["sse_edge"][ti] += (e2u * near).sum((1, 2))
                r_["n_int"][ti] += (use & ~near).sum((1, 2)); r_["sse_int"][ti] += (e2u * ~near).sum((1, 2))
                r_["n_op"][ti] += ~nostop
                r_["n_opx"][ti] += H * W
                handled = none if a == "cheap-A" else (~use | (repl & use))
                r_["n_unaff"][ti] += (~aff).sum((1, 2)); r_["n_unaff_h"][ti] += (handled & ~aff).sum((1, 2))
                na = aff.sum((1, 2)); nh = (aff & handled).sum((1, 2))
                r_["n_aff"][ti] += na; r_["n_aff_h"][ti] += nh
                newly = (r_["det"][ti] < 0) & (na > 0) & (nh >= 0.5 * na)
                r_["det"][ti] = np.where(newly, k - F0, r_["det"][ti])
    rows = {a: {key: val.tolist() for key, val in acc[a].items()} for a in ARMS}
    return dict(rows=rows, window_frames=F1 - F0, px_per_frame=H * W, specular=spec)


def regression(res, si, cond, n=None):
    """cheap-A, S1-arbiter, S1-vote equal REPORT_VALIDITY.md's cheap-A, cheap-arbiter, cheap-vote-t100 per trial (ToF
    conditions; the stereo-only conditions are compared with validity's healthy, as the ToF cameras are healthy there)."""
    ref = json.load(open(os.path.join(RES, f"validity_seed{si}_{sim_cond(cond)}.json")))["rows"]
    ok = True
    for a, b in REGRESS_V.items():
        for key in HY.PREM_KEYS:
            x, y = np.asarray(res["rows"][a][key], float), np.asarray(ref[b][key], float)
            if n is not None:
                y = y[:n]
            ok &= bool(len(x) == len(y) and np.array_equal(x, y))
    return ok


# --- runner ---------------------------------------------------------------------------------------------------------------

def do_calibrate(args):
    from harness import report
    crit_hash = report.criteria_commit(M_CRIT)
    code, dirty = X.code_state()
    if dirty:
        raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
    t0 = time.time()
    th = calibrate()
    print(f"calibration {time.time() - t0:.0f} s; k_S1 equals the premium study's k_arb: {th['k_S1'] == th['k_S1_premium_study']}", flush=True)
    report.save(CAL_FILE, dict(criteria_commit=crit_hash, code_commit=code, thresholds=th))


def run(args):
    from harness import report
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    crit = report.load_criteria(M_CRIT)
    code, dirty = X.code_state()
    trials = args.trials or crit["trials_per_seed"]
    if args.dry:
        crit_hash = "dry-run"
        k1 = json.load(open(P.CAL_FILE))["thresholds"]["k_arb"]
        th = json.load(open(CAL_FILE))["thresholds"] if os.path.exists(CAL_FILE) else dict({f"k_{s}": 1.0 for s in SETS}, k_S1=k1)
        cal_code = None
    else:
        crit_hash = report.criteria_commit(M_CRIT)
        if dirty:
            raise RuntimeError("uncommitted changes in usecases/ or harness/: commit the code before the run")
        cal = json.load(open(CAL_FILE))
        same_code = not report.git("diff", cal["code_commit"], code, "--", "usecases", "harness", cwd=ROOT)
        assert cal["criteria_commit"] == crit_hash and same_code, "calibration from other criteria/code"
        th, cal_code = cal["thresholds"], cal["code_commit"]
    for j in args.jobs.split(","):
        si, cond = int(j.split(":")[0]), j.split(":")[1]
        sd = crit["seeds"][si]
        t0 = time.time()
        res = run_condition(cond, trials, sd["trials"], th)
        reg = regression(res, si, cond, n=trials if trials != crit["trials_per_seed"] else None)
        print(f"[seed {si}] {cond}: {time.time() - t0:.0f} s; regression {reg}", flush=True)
        if not args.dry:
            report.save(os.path.join(RES, f"mixed_seed{si}_{cond}.json"),
                        dict(criteria_commit=crit_hash, code_commit=code, calibration_code_commit=cal_code, seed=sd,
                             trials=trials, condition=cond, regression=reg, **res))


# --- pooling, criteria, plots ---------------------------------------------------------------------------------------------

def load(idx, crit_hash):
    D = {}
    for c in CONDS:
        fs = [json.load(open(os.path.join(RES, f"mixed_seed{i}_{c}.json"))) for i in idx]
        for d in fs:
            assert d["criteria_commit"] == crit_hash, "a run used different criteria"
        D[c] = dict(arms={a: {key: np.concatenate([np.asarray(d["rows"][a][key], float) for d in fs]) for key in HY.PREM_KEYS} for a in ARMS},
                    n=sum(d["trials"] for d in fs), frames=fs[0]["window_frames"],
                    spec={s: {x: sum(d["specular"][s][x] for d in fs) for x in fs[0]["specular"][s]} for s in SETS},
                    reg=all(d["regression"] for d in fs), code=sorted({d["code_commit"] for d in fs}))
    return D


def pooled(D, conds):
    return {"arms": {a: {key: np.concatenate([D[c]["arms"][a][key] for c in conds]) for key in HY.PREM_KEYS} for a in ARMS},
            "n": sum(D[c]["n"] for c in conds), "frames": D[conds[0]]["frames"]}


def pt(Dx, a):
    x = Dx["arms"][a]
    return P._rate(x, "n_sil", "n_use"), P._rate(x, "n_use", "n_opx")


def evaluate(D):
    out = []
    Dt, Ds, Da = pooled(D, TOFCOM), pooled(D, STEREO), pooled(D, ALLF)
    for s2, tag in (("S2", ""), ("S2-hi", " (sensitivity, 0.15 px)")):
        sfx = "" if s2 == "S2" else "-hi"
        r = P.boot(Dt["arms"][f"{s2}-vote"], Dt["arms"]["S1-vote"], "n_sil", "n_use")
        out.append(dict(id=f"M1-ToF-common{sfx}", passed=bool(r[0] <= 0.5), detail=[f"{s2}-vote / S1-vote silent rate, pooled {', '.join(TOFCOM)}{tag}: {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) vs <= 0.5"]))
        r = P.boot(Ds["arms"][f"{s2}-vote"], Ds["arms"]["S1-vote"], "n_sil", "n_use")
        out.append(dict(id=f"M2-stereo-specific{sfx}", passed=bool(r[0] <= 1.0), detail=[f"{s2}-vote / S1-vote silent rate, pooled {', '.join(STEREO)}{tag}: {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) vs <= 1"]))
        r = P.boot(D["healthy"]["arms"][f"{s2}-vote"], D["healthy"]["arms"]["S1-vote"], "sse", "n_use", sqrt=True)
        out.append(dict(id=f"M3-healthy-RMSE{sfx}", passed=bool(r[0] <= 1.05), detail=[f"{s2}-vote / S1-vote RMSE{tag}: {r[0]:.4f} ({r[1]:.4f}-{r[2]:.4f}) vs <= 1.05"]))
    for s in PRIMARY_SETS:
        sv, cv = pt(Da, f"{s}-vote"); st, ct = pt(Da, f"{s}-vta")
        r = P.boot(Da["arms"][f"{s}-vta"], Da["arms"][f"{s}-vote"], "n_sil", "n_use")
        ok = ct >= cv + 0.05 and r[0] <= 1.25
        out.append(dict(id=f"M4-{s}", passed=bool(ok), detail=[f"coverage {ct:.4f} vs vote {cv:.4f} + 0.05; silent ratio vta / vote {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) vs <= 1.25"]))
    for s in PRIMARY_SETS:
        sa, ca = pt(Da, f"{s}-arbiter"); st, ct = pt(Da, f"{s}-vta")
        r = P.boot(Da["arms"][f"{s}-vta"], Da["arms"][f"{s}-arbiter"], "n_sil", "n_use")
        ok = r[0] <= 0.75 and ct >= 0.97 * ca
        out.append(dict(id=f"M5-{s}", passed=bool(ok), detail=[f"silent ratio vta / arbiter {r[0]:.3f} ({r[1]:.3f}-{r[2]:.3f}) vs <= 0.75; coverage {ct:.4f} vs 0.97 x {ca:.4f}"]))
    det = []
    for c in ("specular_ind", "specular_cm"):
        for s in SETS:
            sp = D[c]["spec"][s]
            for cam in ("B", "C"):
                kind = SETS[s][0 if cam == "B" else 1]
                det.append(f"{c} {s} A vs {cam} ({kind}): of A's wrong patch pixels where {cam} is valid, {cam} also wrong "
                           f"{sp[f'{cam}_both_wrong'] / max(sp[f'{cam}_valid'], 1):.3f} of {cam}-valid patch px; agree within 100 mm on the wrong value "
                           f"{sp[f'{cam}_agree_wrong'] / max(sp[f'{cam}_valid'], 1):.3f}")
    out.append(dict(id="M6-specular", passed=None, detail=det))
    return out


def plots(D, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid, surf = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
    col = {"vote": "#2a78d6", "arbiter": "#1baf7a", "vta": "#eb6834"}
    mk = {"vote": "o", "arbiter": "D", "vta": "s"}
    lab = {"vote": "vote (100 mm)", "arbiter": "arbiter", "vta": "vote-then-arbiter"}
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": ink2, "axes.labelcolor": ink, "xtick.color": ink2,
                         "ytick.color": ink2, "figure.facecolor": surf, "axes.facecolor": surf})
    groups = [("all faults", ALLF), ("single-camera faults", SINGLE), ("faults common to all ToF", TOFCOM), ("stereo-specific faults", STEREO)]
    fig, axes = plt.subplots(len(groups), len(SETS), figsize=(19, 12), sharex=True, sharey=True)
    off = {"vote": (6, -4), "arbiter": (6, 7), "vta": (6, -13)}
    for i, (gname, conds) in enumerate(groups):
        Dx = pooled(D, conds)
        for j, s in enumerate(SETS):
            ax = axes[i, j]
            for mth in METHODS:
                sil, cov = pt(Dx, f"{s}-{mth}")
                ax.plot([max(sil, 1e-5)], [cov], mk[mth], color=col[mth], ms=8, markeredgecolor=surf, markeredgewidth=1.5, label=lab[mth])
                ax.annotate(f"{sil:.3f} / {cov:.3f}", (max(sil, 1e-5), cov), textcoords="offset points", xytext=off[mth], fontsize=7, color=col[mth] if mth != "arbiter" else ink2)
            sil, cov = pt(Dx, "cheap-A")
            ax.plot([max(sil, 1e-5)], [cov], "^", color=ink2, ms=7, markeredgecolor=surf, label="ToF A alone")
            ax.set_xscale("log")
            ax.set_xlim(0.01, 1.0); ax.set_ylim(0.3, 1.06)
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            ax.grid(True, color=grid, lw=0.6)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            desc = {"S1": "3 ToF", "S2": "2 ToF + 1 stereo", "S3": "1 ToF + 2 stereo", "S2-hi": "2 ToF + 1 stereo, 0.15 px",
                    "S3-hi": "1 ToF + 2 stereo, 0.15 px"}[s]
            ax.set_title(f"{s} ({desc})\n{gname}", fontsize=8, color=ink, loc="left")
            if i == len(groups) - 1:
                ax.set_xlabel("silent error rate (log)")
            if j == 0:
                ax.set_ylabel("coverage")
    axes[0, 0].legend(frameon=False, fontsize=7, labelcolor=ink, loc="lower left")
    fig.suptitle("Coverage against silent error rate per camera set (columns) and fault group (rows); labels: silent / coverage; "
                 "grey triangle: ToF A alone",
                 color=ink, fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def combine(args):
    from harness import report
    crit = report.load_criteria(M_CRIT)
    crit_hash = report.criteria_commit(M_CRIT)
    cal = json.load(open(CAL_FILE))
    idx = list(range(len(crit["seeds"])))
    D = load(idx, crit_hash)
    per_seed = [load([i], crit_hash) for i in idx]
    codes = sorted({x for c in CONDS for x in D[c]["code"]})
    reg = all(D[c]["reg"] for c in CONDS)
    ev = evaluate(D)
    L = [f"# Mixed sensor types (criteria {crit_hash[:7]}, code {', '.join(x[:7] for x in codes)}, calibration code {cal['code_commit'][:7]}, "
         f"{D['healthy']['n']} trials per condition pooled over {len(idx)} seeds)\n",
         f"Regression check (cheap-A, S1-arbiter, S1-vote equal REPORT_VALIDITY.md's cheap-A, cheap-arbiter, cheap-vote-t100 per trial; "
         f"stereo-only conditions against validity's healthy; all {len(idx) * len(CONDS)} files): **{'PASS' if reg else 'FAIL'}**\n",
         "## Criteria\n", "| criterion | result | detail |", "|---|---|---|"]
    for o in ev:
        L.append(f"| {o['id']} | {'reported' if o['passed'] is None else ('PASS' if o['passed'] else 'FAIL')} | {'<br>'.join(o['detail'])} |")
    L += ["\n## Criteria per seed\n", "| seed | " + " | ".join(o["id"] for o in ev if o["passed"] is not None) + " |",
          "|---|" + "---|" * sum(1 for o in ev if o["passed"] is not None)]
    for i, Q in enumerate(per_seed):
        L.append(f"| {crit['seeds'][i]['cnn']} | " + " | ".join(("PASS" if o["passed"] else "FAIL") + ": " + "; ".join(o["detail"])
                                                                for o in evaluate(Q) if o["passed"] is not None) + " |")
    L += ["\n## Coverage / silent error rate points, pooled by fault group\n", "| group | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
    for gname, conds in (("all faults", ALLF), ("single-camera", SINGLE), ("ToF-common", TOFCOM), ("stereo-specific", STEREO), ("healthy", ["healthy"])):
        Dx = pooled(D, conds)
        L.append(f"| {gname} | " + " | ".join(f"{pt(Dx, a)[0]:.4f} / {pt(Dx, a)[1]:.4f}" for a in ARMS) + " |")
    L += ["\n## Per condition: silent error rate (95% CI) / coverage\n", "| condition | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
    for c in CONDS:
        cells = []
        for a in ARMS:
            M = P.metrics(D, c, a)
            cells.append(f"{M['silent'][0]:.4f} ({M['silent'][1]:.4f}-{M['silent'][2]:.4f}) / {M['coverage']:.3f}")
        L.append(f"| {c} | " + " | ".join(cells) + " |")
    L += ["\n## Per condition: RMSE usable (m), edge / interior\n", "| condition | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
    for c in CONDS:
        L.append(f"| {c} | " + " | ".join(f"{P.metrics(D, c, a)['rmse']:.4f} ({P.metrics(D, c, a)['rmse_edge']:.3f} / {P.metrics(D, c, a)['rmse_int']:.3f})" for a in ARMS) + " |")
    L += ["\n## Time to detect (faults on ToF camera A): handled share of A's affected pixels; detected trials; median frames (ms at 30 Hz)\n",
          "| condition | " + " | ".join(ARMS[1:]) + " |", "|---|" + "---|" * (len(ARMS) - 1)]
    for c in CONDS:
        if c == "healthy" or CONDS[c][1] == "stereo":
            continue
        cells = []
        for a in ARMS[1:]:
            M = P.metrics(D, c, a)
            dm = "never" if not M["det_found"] else f"{M['det_median']:.0f} ({M['det_median'] * P.MS_PER_FRAME:.0f} ms)"
            cells.append(f"{M['handled']:.3f}; {M['det_found']}/{M['det_trials']}; {dm}")
        L.append(f"| {c} | " + " | ".join(cells) + " |")
    HW = H * W
    fl = P.flops_per_frame()
    L += ["\n## Check cost per frame (hand counts, FLOPs; stereo matching inside the camera not counted)\n",
          f"- vote: two reprojections {2 * fl['reprojection_per_camera']:,} + vote {HW * 20:,} = {2 * fl['reprojection_per_camera'] + HW * 20:,}",
          f"- arbiter: {fl['cheap_check_with_reprojection']:,} (TC, switch, two reprojections)",
          f"- vote-then-arbiter: {fl['cheap_check_with_reprojection'] + HW * 20 + HW * 6:,} (arbiter's TC and reprojections + vote + per-pixel choice)"]
    th = cal["thresholds"]
    L.append(f"\nCalibration (frozen procedure): k_S1 {th['k_S1']:.4g} (premium study's k_arb {th['k_S1_premium_study']:.4g}); "
             + "; ".join(f"k_{s} {th['k_' + s]:.4g}" for s in SETS if s != "S1"))
    md = "\n".join(L) + "\n"
    plots(D, os.path.join(RES, "mixed_tradeoff.png"))
    report.save(os.path.join(RES, "mixed.json"), dict(criteria_commit=crit_hash, code_commits=codes, regression=reg, criteria=ev,
                                                      metrics={c: {a: P.metrics(D, c, a) for a in ARMS} for c in CONDS},
                                                      specular={c: D[c]["spec"] for c in ("specular_ind", "specular_cm")}))
    with open(os.path.join(RES, "mixed.md"), "w") as f:
        f.write(md)
    print(md)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--jobs", default="0:healthy")
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.calibrate:
        return do_calibrate(args)
    if args.run:
        return run(args)
    if args.combine:
        return combine(args)
    ap.print_help()


if __name__ == "__main__":
    main()
