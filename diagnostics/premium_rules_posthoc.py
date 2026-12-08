"""POST-HOC diagnostic for REPORT_PREMIUM.md (not pre-registered; run after the premium results were final).
Which premium safety-map rule withholds the output camera P1's fault-affected pixels, per condition? Uses
usecases/premium.py unchanged on a non-study seed (12345, 50 trials, frames 15-44)."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from usecases import premium as P  # noqa: E402
from usecases import tof as T  # noqa: E402
from usecases import tof_twosensor as S  # noqa: E402


def main(seed=12345, trials=50):
    variants = P.O.moving_variants(np.random.default_rng(seed + 11), 10)
    row_var = np.arange(trials) % 10
    for cond in ("noise_ind", "noise_cm", "specular_ind", "scatter_ind"):
        kind = P.CONDS[cond][0]
        spec = ("A",) if kind == "specular" else ()
        rng = np.random.default_rng([seed, 0])
        bias = {"P1": rng.uniform(-1, 1, trials), "P2": rng.uniform(-1, 1, trials)}
        sim = P.Sim(cond, trials, bias)
        n = dict(aff=0, any=0, under=0, over=0, minr=0, iso=0)
        for k in range(P.F1):
            tr = P.truths_at(P.path_t(k), variants, row_var, spec)
            pos, yaw, pitch = P.F.path_pose(P.path_t(k))
            dr = P.Draws(rng, trials, pos, yaw, pitch)
            fr = sim.frame(k, tr, dr)
            if k < P.F0:
                continue
            # recompute P1's measurement exactly as Sim.frame does, keeping each rule separately
            tv = tr["A"]
            r, cs, al = P.signal(tv, kind == "specular", kind == "scatter")
            m, _, info = P.sense("premium", r, cs, al, tv["obj"], dr.z["P1"], bias=bias["P1"],
                                 noise_abs=(P.LEVEL * np.ones((P.H, P.W))[None] if kind == "noise" else None),
                                 scatter_on=kind == "scatter")
            assert np.array_equal(m, fr["m"]["P1"])
            aff = fr["aff"]["P1"]
            rules = dict(under=info["sigma_p"] > P.P_UNDER_SIG, over=info["A_tot"] / T.A0 > P.P_OVER_SIGNAL,
                         minr=m < P.P_MIN_RANGE, iso=P.isolated(m))
            n["aff"] += int(aff.sum()); n["any"] += int((aff & fr["inv"]["P1"][0.0]).sum())
            for key, x in rules.items():
                n[key] += int((aff & x).sum())
        print(cond, "affected px", n["aff"], "withheld share", round(n["any"] / n["aff"], 3),
              {key: round(n[key] / n["aff"], 3) for key in ("under", "over", "minr", "iso")}, flush=True)


if __name__ == "__main__":
    main()
