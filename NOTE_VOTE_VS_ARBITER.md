# Post-hoc note: the plain arbiter vs the vote at 100 and 200 mm

**POST HOC.** This comparison was not pre-registered. It used no new run, and it changed no code or results. It reads only the
saved per-trial files of the validity study (`results/validity_seed<i>_<condition>.json`, criteria `48f15b8`, code `565169a`,
900 trials per condition over seeds 20263501–3):
- **The plain arbiters** there (`cheap-arbiter`, `premium-triple-arbiter`) equal REPORT_HYBRID_B.md's rows per trial; this was
  the validity study's regression check, which passed in all 39 files.
- **The votes at 100 and 200 mm** (`cheap-vote-t100/t200`, `premium-vote-t100/t200`) come from REPORT_VALIDITY.md's sweep.

## Question

For each triple (cheap A, B, C; premium P1, P2, P3), does any vote setting at 100 or 200 mm match or beat the plain arbiter's
coverage, with fewer silent errors?

## Definitions

- **Coverage:** usable pixels over all pixels of frames 15–44, counting stopped frames as zero coverage.
  - None of these six arms ever stops: availability is 1.000 in every condition. So this equals coverage over operating
    frames.
  - The arbiter + validity arms that did stop (REPORT_VALIDITY.md §4) are not part of this comparison.
- **Silent error rate:** usable pixels with |error| > 50 mm, over usable pixels, with a paired bootstrap 95% CI over trials
  (1000 resamples, seed 1).
- **A vote "matches or beats" the arbiter** if its coverage ≥ the arbiter's and its silent rate < the arbiter's.
- **Pooled rows:** the validity study's five pooled conditions (noise_ind, specular_ind, scatter_ind, contamination, internal),
  and all 12 faulted conditions.

## Results

Each cell is coverage / silent error rate (95% CI).

### cheap triple

| condition | cheap-arbiter: coverage / silent (95% CI) | cheap-vote-t100: coverage / silent (95% CI) | cheap-vote-t200: coverage / silent (95% CI) | vote matches or beats arbiter coverage with fewer silent errors? |
|---|---|---|---|---|
| healthy | 1.0000 / 0.0448 (0.0448-0.0449) | 0.9422 / 0.0272 (0.0271-0.0273) | 0.9539 / 0.0320 (0.0320-0.0321) | no |
| noise_ind | 1.0000 / 0.1697 (0.1695-0.1700) | 0.8558 / 0.0862 (0.0861-0.0864) | 0.9070 / 0.1193 (0.1192-0.1195) | no |
| noise_ind_rel | 1.0000 / 0.1697 (0.1695-0.1700) | 0.8558 / 0.0862 (0.0861-0.0864) | 0.9070 / 0.1193 (0.1192-0.1195) | no |
| noise_cm | 1.0000 / 0.7926 (0.7918-0.7934) | 0.2996 / 0.5743 (0.5720-0.5765) | 0.4234 / 0.6132 (0.6113-0.6150) | no |
| specular_ind | 1.0000 / 0.0554 (0.0554-0.0555) | 0.9385 / 0.0298 (0.0297-0.0299) | 0.9506 / 0.0349 (0.0348-0.0350) | no |
| specular_cm | 1.0000 / 0.1980 (0.1972-0.1989) | 0.8775 / 0.1293 (0.1286-0.1300) | 0.9028 / 0.1462 (0.1455-0.1470) | no |
| scatter_ind | 1.0000 / 0.0940 (0.0934-0.0945) | 0.9297 / 0.0363 (0.0363-0.0364) | 0.9460 / 0.0454 (0.0453-0.0454) | no |
| scatter_cm | 1.0000 / 0.1280 (0.1271-0.1288) | 0.9360 / 0.0891 (0.0888-0.0894) | 0.9477 / 0.0948 (0.0944-0.0952) | no |
| sun_ind | 1.0000 / 0.1103 (0.1100-0.1106) | 0.8977 / 0.0576 (0.0575-0.0577) | 0.9329 / 0.0792 (0.0791-0.0793) | no |
| sun_cm | 1.0000 / 0.4137 (0.4132-0.4142) | 0.6288 / 0.1543 (0.1539-0.1546) | 0.6962 / 0.2049 (0.2043-0.2053) | no |
| contamination | 1.0000 / 0.2445 (0.2441-0.2448) | 0.8217 / 0.0866 (0.0864-0.0867) | 0.8804 / 0.1308 (0.1307-0.1310) | no |
| internal | 1.0000 / 0.1621 (0.1616-0.1626) | 0.8874 / 0.0690 (0.0689-0.0691) | 0.9280 / 0.0953 (0.0952-0.0955) | no |
| interference | 1.0000 / 0.1061 (0.1058-0.1064) | 0.9171 / 0.0423 (0.0422-0.0425) | 0.9421 / 0.0552 (0.0550-0.0554) | no |
| pooled: POOL (5) | 1.0000 / 0.1451 (0.1432-0.1471) | 0.8866 / 0.0604 (0.0597-0.0612) | 0.9224 / 0.0841 (0.0829-0.0853) | no |
| pooled: all 12 faulted | 1.0000 / 0.2203 (0.2166-0.2240) | 0.8205 / 0.0912 (0.0900-0.0925) | 0.8637 / 0.1202 (0.1186-0.1218) | no |

### premium triple

| condition | premium-triple-arbiter: coverage / silent (95% CI) | premium-vote-t100: coverage / silent (95% CI) | premium-vote-t200: coverage / silent (95% CI) | vote matches or beats arbiter coverage with fewer silent errors? |
|---|---|---|---|---|
| healthy | 0.9868 / 0.0017 (0.0016-0.0017) | 0.9602 / 0.0003 (0.0003-0.0003) | 0.9603 / 0.0003 (0.0003-0.0003) | no |
| noise_ind | 0.9693 / 0.0636 (0.0628-0.0646) | 0.8988 / 0.0017 (0.0016-0.0018) | 0.9109 / 0.0049 (0.0048-0.0049) | no |
| noise_ind_rel | 0.9750 / 0.1417 (0.1408-0.1427) | 0.9208 / 0.0047 (0.0046-0.0049) | 0.9306 / 0.0071 (0.0069-0.0072) | no |
| noise_cm | 0.2469 / 0.5440 (0.5420-0.5461) | 0.0508 / 0.2219 (0.2191-0.2247) | 0.0619 / 0.2447 (0.2419-0.2476) | no |
| specular_ind | 0.9868 / 0.0131 (0.0126-0.0136) | 0.9591 / 0.0003 (0.0003-0.0003) | 0.9592 / 0.0003 (0.0003-0.0004) | no |
| specular_cm | 0.9232 / 0.1002 (0.0996-0.1008) | 0.8718 / 0.0797 (0.0793-0.0802) | 0.8720 / 0.0799 (0.0794-0.0803) | no |
| scatter_ind | 0.9863 / 0.0568 (0.0562-0.0575) | 0.9510 / 0.0022 (0.0021-0.0024) | 0.9544 / 0.0036 (0.0034-0.0037) | no |
| scatter_cm | 0.9558 / 0.0622 (0.0614-0.0629) | 0.9230 / 0.0446 (0.0442-0.0450) | 0.9238 / 0.0454 (0.0449-0.0458) | no |
| sun_ind | 0.9751 / 0.0094 (0.0091-0.0097) | 0.9233 / 0.0004 (0.0004-0.0005) | 0.9303 / 0.0005 (0.0004-0.0005) | no |
| sun_cm | 0.5065 / 0.0016 (0.0015-0.0017) | 0.4811 / 0.0002 (0.0002-0.0002) | 0.4811 / 0.0002 (0.0002-0.0002) | no |
| contamination | 0.9707 / 0.0685 (0.0676-0.0695) | 0.8922 / 0.0013 (0.0012-0.0014) | 0.9015 / 0.0022 (0.0021-0.0023) | no |
| internal | 0.9702 / 0.0306 (0.0297-0.0314) | 0.8960 / 0.0019 (0.0018-0.0019) | 0.9047 / 0.0020 (0.0019-0.0021) | no |
| interference | 0.9835 / 0.0703 (0.0699-0.0707) | 0.9252 / 0.0059 (0.0058-0.0060) | 0.9354 / 0.0120 (0.0119-0.0122) | no |
| pooled: POOL (5) | 0.9767 / 0.0464 (0.0457-0.0472) | 0.9194 / 0.0015 (0.0014-0.0015) | 0.9261 / 0.0026 (0.0025-0.0026) | no |
| pooled: all 12 faulted | 0.8708 / 0.0699 (0.0688-0.0710) | 0.8077 / 0.0143 (0.0139-0.0148) | 0.8138 / 0.0161 (0.0156-0.0166) | no |

Availability is 1.000 for all six arms in every condition.

## Answer

**No vote setting matches or beats the plain arbiter's coverage with fewer silent errors, in any condition or pooled, for
either triple.**
- **Coverage:** the plain arbiter keeps more pixels than the vote at 100 and at 200 mm in every one of the 13 conditions:
  - cheap: 1.000 against at most 0.954;
  - premium: 0.977 against 0.926 pooled over the five conditions.
- **Silent errors:** the vote lets through fewer in every condition, at both tolerances, with no overlapping CIs:

  | pooled over the five conditions | vote 100 mm | vote 200 mm |
  |---|---|---|
  | cheap | 0.42× the arbiter's | 0.58× |
  | premium | 0.032× | 0.056× |

**The two methods therefore do not order.** At 200 mm, the vote gives up coverage to cut silent errors:

| pooled over the five conditions | coverage given up | silent errors |
|---|---|---|
| cheap | 7.8 points (1.000 → 0.922) | 0.145 → 0.084 |
| premium | 5.1 points (0.977 → 0.926) | 0.046 → 0.0026 |

Neither is better on both axes in any condition. Whether the arbiter's extra 5–8 points of coverage are worth 1.7× (cheap) or
18× (premium) the silent errors is not something this data decides. That is the question the navigation study on the roadmap
is meant to answer.

## Reproduction

This is the script that produced the tables, run from the repository root. It reads the saved results only:

```python
import json, numpy as np
CONDS = ["healthy","noise_ind","noise_ind_rel","noise_cm","specular_ind","specular_cm","scatter_ind","scatter_cm","sun_ind","sun_cm","contamination","internal","interference"]
POOL = ["noise_ind","specular_ind","scatter_ind","contamination","internal"]
FAULTED = CONDS[1:]
ARMS = {"cheap": ["cheap-arbiter","cheap-vote-t100","cheap-vote-t200"], "premium": ["premium-triple-arbiter","premium-vote-t100","premium-vote-t200"]}
K = ("n_use","n_sil","n_op")
D = {c: {a: {k: np.concatenate([np.asarray(json.load(open(f"results/validity_seed{i}_{c}.json"))["rows"][a][k], float) for i in range(3)])
             for k in K} for a in sum(ARMS.values(), [])} for c in CONDS}
FR, PX = 30, 3072
def pts(conds, a):
    u = np.concatenate([D[c][a]["n_use"] for c in conds]); s = np.concatenate([D[c][a]["n_sil"] for c in conds])
    op = np.concatenate([D[c][a]["n_op"] for c in conds])
    return u, s, op
def boot(num, den, n=1000, seed=1):
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(num), (n, len(num)))
    r = num[idx].sum(1) / den[idx].sum(1); return np.quantile(r, [0.025, 0.975])
out = {}
for tri, arms in ARMS.items():
    for lab, conds in [(c, [c]) for c in CONDS] + [("pooled: POOL (5)", POOL), ("pooled: all 12 faulted", FAULTED)]:
        row = {}
        for a in arms:
            u, s, op = pts(conds, a)
            cov = u.sum() / (len(u) * FR * PX)
            sil = s.sum() / u.sum()
            lo, hi = boot(s, u)
            row[a] = (cov, sil, lo, hi, op.sum() / (len(op) * FR))
        arb = row[arms[0]]
        beats = [a for a in arms[1:] if row[a][0] >= arb[0] and row[a][1] < arb[1]]
        out[(tri, lab)] = (row, beats)
for tri, arms in ARMS.items():
    print(f"\n### {tri} triple\n")
    print("| condition | " + " | ".join(f"{a}: coverage / silent (95% CI)" for a in arms) + " | vote matches or beats arbiter coverage with fewer silent errors? |")
    print("|---|" + "---|" * (len(arms) + 1))
    for (t, lab), (row, beats) in out.items():
        if t != tri: continue
        cells = [f"{row[a][0]:.4f} / {row[a][1]:.4f} ({row[a][2]:.4f}-{row[a][3]:.4f})" for a in arms]
        print(f"| {lab} | " + " | ".join(cells) + f" | {'yes: ' + ', '.join(b.split('-')[-1] for b in beats) if beats else 'no'} |")
    print("availability (frames not stopped), all arms, all conditions:", sorted({round(v[4], 4) for (t, _), (r, _) in out.items() if t == tri for v in r.values()}))
```
