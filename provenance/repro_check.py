"""Reproduction check driver (new in AF-BB; not a copied file). Usage:
    python3 provenance/repro_check.py WEIGHTS.pt REF_SEED0.json TRIALS COND[,COND...] OUT.json
Runs the copied realism code unmodified:
same calls as tof_twosensor.realism_seed for seed index 0, but on a subset of conditions/trials, and
prints per-method RMSE and gate stats next to the reference seed-0 run (results/tof_realism_seed0.json @ bae6483)."""
import json, math, sys, time, warnings
import numpy as np, torch
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from usecases import tof as T
from usecases import tof_twosensor as S
warnings.filterwarnings("ignore", category=RuntimeWarning)
torch.set_num_threads(1)
weights, ref_path, trials = sys.argv[1], sys.argv[2], int(sys.argv[3])
conds = sys.argv[4].split(",")
net = T.Denoiser(); net.load_state_dict(torch.load(weights)); net.eval()
ref = json.load(open(ref_path))
t0 = time.time()
tau_c, tau_ch, tau_inst = S.calibrate_realism()
print(f"calibration {time.time()-t0:.0f}s: tau_c {tau_c:.6g} (ref {ref['tau_c']:.6g})  tau_ch {tau_ch:.6g} (ref {ref['tau_ch']:.6g})  "
      f"tau_inst {tau_inst:.6g} (ref {ref['tau_inst']:.6g})", flush=True)
out = {}
for c in conds:
    t0 = time.time()
    rows = S.run_condition(dict(sunlight=0.0, chair="slow", b_noise=2.0, realism=c), net, None, trials, ref["seed"]["trials"],
                           S.REALISM_METHODS, tau_c=tau_c, tau_ch=tau_ch, tau_inst=tau_inst)
    r = {x["method"]: x for x in rows}
    R = {x["method"]: x for x in ref["rows"][c]}
    print(f"\n== {c}  ({trials} trials, {time.time()-t0:.0f}s; reference: {ref['trials']} trials)")
    rm = lambda x, n=None: math.sqrt(np.sum(x["sse_trial"][:n]) / (len(x["sse_trial"][:n]) * x["npx_trial"]))
    for m in S.REALISM_METHODS:
        a, b = r[m], R[m]
        same = np.allclose(a["sse_trial"], np.asarray(b["sse_trial"])[:trials], rtol=1e-9, atol=0)
        print(f"  {m:18s} RMSE {rm(a):.4f}  ref-all {rm(b):.4f}  ref-first{trials} {rm(b, trials):.4f}  "
              f"ratio/conf {math.sqrt(a['sse']/r['ct-conf']['sse']):.3f} (ref {math.sqrt(b['sse']/R['ct-conf']['sse']):.3f})  "
              f"distA/B {a['dist_A']}/{a['dist_B']} (ref {b['dist_A']}/{b['dist_B']})  iso {a['iso_act_ok']}/{a['iso_act_n']} "
              f"(ref {b['iso_act_ok']}/{b['iso_act_n']})  per-trial SSE == ref first {trials}: {same}", flush=True)
    out[c] = {m: dict(rmse=rm(r[m]), sse_trial=list(map(float, r[m]["sse_trial"])), dist_A=int(r[m]["dist_A"]), dist_B=int(r[m]["dist_B"]),
                      iso_act_ok=int(r[m]["iso_act_ok"]), iso_act_n=int(r[m]["iso_act_n"]), onsets=int(r[m]["onsets"])) for m in S.REALISM_METHODS}
json.dump(dict(tau=[tau_c, tau_ch, tau_inst], trials=trials, rows=out), open(sys.argv[5], "w"))
