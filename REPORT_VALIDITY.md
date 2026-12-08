# Validity output vs voting

Pre-registered in `criteria/validity.yaml`: first committed at `76a662c`, final at `48f15b8` (a smoke test disclosed: timing
and the regression check only). Code `710690f`. The runs record `565169a` for all 39 files; it differs from `710690f` only in
the criteria, the calibration and its log. The calibration records `48f15b8` (`results/validity_calibration.json`).

After the run, one commit changed only the plot layout (`91891d8`): shorter panel titles, no minor log-tick labels and label
offsets. No metric changed; every table comes from the run files. The tables come from `results/validity.md` / `.json`, and the
plots from `python3 -m usecases.validity --combine`. Results are final.

The setup is REPORT_HYBRID_B.md's exactly: the same seeds (20263501–3, reused by instruction), draws, conditions, 30 Hz clock
and premium model. You state that the premium values were checked against SICK document 8027550; this environment cannot read
the document. There are two triples:
- **cheap:** cameras A, B, C;
- **premium:** P1, P2, P3 in the cheap layout, with interference catch fraction f0.

900 trials per condition. Raw depth, no CNN.

**Regression check: PASS.** premium-single, premium-dual (f0, f50, f100), cheap-A, cheap-arbiter, the 50 mm cheap and premium
votes, premium-triple-ref and premium-triple-arbiter all equal REPORT_HYBRID_B.md's per-trial rows in all 39 files. The
recomputed k_3P (42.38) equals REPORT_HYBRID_B.md's.

**Short answer: no. With a validity output, the arbiter does not offer a better trade-off than 2-of-3 voting.**
- **W1 fails for both triples.** At the setting whose silent rate is closest to the 50 mm vote's, it gains 0.9% coverage
  (cheap) or loses 11% (premium). Even that closest setting lets through more silent errors than the vote: 0.057 vs 0.035
  cheap, 0.024 vs 0.0008 premium.
- **W4's pre-registered reading says some settings lie "above" the vote curve for both triples.** For the premium triple that
  comes only from the rule's flat extension beyond the vote curve's range, 10× higher in silent error than any vote setting.
  For the cheap triple it comes from coverage being measured over operating frames. The cheap system with validity stops on
  41% of frames in the pooled faults; counting those frames, it keeps far fewer pixels than the vote (section 4).

## 1. The trade-off plots

![Coverage against silent error rate, pooled](results/validity_tradeoff.png)

- **Pooled plot:** pooled over noise_ind, specular_ind, scatter_ind, contamination and internal.
- **Curves:** the vote at agreement tolerances 25–200 mm (blue, circles) and arbiter + validity at tau_v 25–200 mm (orange,
  squares).
- **Single points:** the plain arbiter (green diamond) and the reference camera alone (grey triangle).
- **Axes:** coverage is usable pixels on operating frames; silent error rate is on a log scale.

Per condition: [cheap triple](results/validity_tradeoff_cheap_conditions.png),
[premium triple](results/validity_tradeoff_premium_conditions.png).

## 2. Criteria

| criterion | result | detail |
|---|---|---|
| W1-cheap | FAIL | closest tau_v 50 mm: silent 0.0569 vs vote-50 0.0350; coverage 0.7959 vs 0.7887; ratio 1.009 (1.006-1.012) vs >= 1.05 |
| W1-premium | FAIL | closest tau_v 25 mm: silent 0.0239 vs vote-50 0.0008; coverage 0.7699 vs 0.8672; ratio 0.888 (0.884-0.892) vs >= 1.05 |
| W2-cheap | PASS | contamination: reference camera flagged within 3 frames of onset in 1.000 of trials<br>internal: reference camera flagged within 3 frames of onset in 1.000 of trials<br>healthy: trials with any camera flag 0.0000 vs <= 0.01 |
| W2-premium | FAIL | contamination: reference camera flagged within 3 frames of onset in 1.000 of trials<br>internal: reference camera flagged within 3 frames of onset in 0.027 of trials<br>healthy: trials with any camera flag 0.0078 vs <= 0.01 |
| W3-cheap | PASS | at tau_v 50 mm: 0.8696 (0.8693-0.8700) vs <= 1.02; all tau_v: 25 mm 0.8745; 50 mm 0.8696; 100 mm 0.9239; 200 mm 0.9765 |
| W3-premium | FAIL | at tau_v 25 mm: 3.3150 (3.2137-3.4197) vs <= 1.02; all tau_v: 25 mm 3.3150; 50 mm 3.2449; 100 mm 3.2359; 200 mm 3.2359 |
| W4-cheap | some setting above the vote curve | tau_v 25 mm: not above the vote curve<br>tau_v 50 mm: not above the vote curve<br>tau_v 100 mm: above the vote curve<br>tau_v 200 mm: above the vote curve |
| W4-premium | some setting above the vote curve | tau_v 25 mm: not above the vote curve<br>tau_v 50 mm: not above the vote curve<br>tau_v 100 mm: above the vote curve<br>tau_v 200 mm: above the vote curve |

Per seed:

| seed | W1-cheap | W1-premium | W2-cheap | W2-premium | W3-cheap | W3-premium | W4-cheap | W4-premium |
|---|---|---|---|---|---|---|---|---|
| 20263401 | FAIL: closest tau_v 50 mm: silent 0.0572 vs vote-50 0.0350; coverage 0.7956 vs 0.7878; ratio 1.010 (1.005-1.015) vs >= 1.05 | FAIL: closest tau_v 25 mm: silent 0.0240 vs vote-50 0.0008; coverage 0.7747 vs 0.8672; ratio 0.893 (0.886-0.900) vs >= 1.05 | PASS: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 1.000 of trials; healthy: trials with any camera flag 0.0000 vs <= 0.01 | FAIL: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 0.033 of trials; healthy: trials with any camera flag 0.0167 vs <= 0.01 | PASS: at tau_v 50 mm: 0.8705 (0.8698-0.8712) vs <= 1.02; all tau_v: 25 mm 0.8760; 50 mm 0.8705; 100 mm 0.9242; 200 mm 0.9765 | FAIL: at tau_v 25 mm: 3.4750 (3.2965-3.6869) vs <= 1.02; all tau_v: 25 mm 3.4750; 50 mm 3.3987; 100 mm 3.3886; 200 mm 3.3886 | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve |
| 20263402 | FAIL: closest tau_v 50 mm: silent 0.0569 vs vote-50 0.0351; coverage 0.7964 vs 0.7887; ratio 1.010 (1.005-1.014) vs >= 1.05 | FAIL: closest tau_v 25 mm: silent 0.0239 vs vote-50 0.0009; coverage 0.7661 vs 0.8664; ratio 0.884 (0.876-0.891) vs >= 1.05 | PASS: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 1.000 of trials; healthy: trials with any camera flag 0.0000 vs <= 0.01 | FAIL: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 0.020 of trials; healthy: trials with any camera flag 0.0033 vs <= 0.01 | PASS: at tau_v 50 mm: 0.8695 (0.8689-0.8701) vs <= 1.02; all tau_v: 25 mm 0.8743; 50 mm 0.8695; 100 mm 0.9240; 200 mm 0.9767 | FAIL: at tau_v 25 mm: 3.3844 (3.1648-3.6030) vs <= 1.02; all tau_v: 25 mm 3.3844; 50 mm 3.3164; 100 mm 3.3075; 200 mm 3.3074 | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve |
| 20263403 | FAIL: closest tau_v 50 mm: silent 0.0566 vs vote-50 0.0349; coverage 0.7958 vs 0.7896; ratio 1.008 (1.003-1.012) vs >= 1.05 | FAIL: closest tau_v 25 mm: silent 0.0239 vs vote-50 0.0008; coverage 0.7689 vs 0.8681; ratio 0.886 (0.878-0.893) vs >= 1.05 | PASS: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 1.000 of trials; healthy: trials with any camera flag 0.0000 vs <= 0.01 | FAIL: contamination: reference camera flagged within 3 frames of onset in 1.000 of trials; internal: reference camera flagged within 3 frames of onset in 0.027 of trials; healthy: trials with any camera flag 0.0033 vs <= 0.01 | PASS: at tau_v 50 mm: 0.8689 (0.8684-0.8695) vs <= 1.02; all tau_v: 25 mm 0.8732; 50 mm 0.8689; 100 mm 0.9235; 200 mm 0.9764 | FAIL: at tau_v 25 mm: 3.0862 (2.9573-3.2361) vs <= 1.02; all tau_v: 25 mm 3.0862; 50 mm 3.0201; 100 mm 3.0122; 200 mm 3.0122 | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve | above: tau_v 25 mm: not above the vote curve; tau_v 50 mm: not above the vote curve; tau_v 100 mm: above the vote curve; tau_v 200 mm: above the vote curve |

**How to read these results:**
- **W1** compares coverage at a setting that is not at equal silent error. No arbiter + validity setting reaches the 50 mm
  vote's silent rate in either triple:
  - cheap: its lowest pooled silent rate is 0.057, at tau_v 50 mm, against the vote's 0.035;
  - premium: its lowest is 0.024, at tau_v 25 mm, against the vote's 0.0008.
- **W2, premium, fails on the frozen image.** P1 is flagged within 3 frames of onset in only 2.7% of internal-fault trials.
  It is flagged later in 100%, but a frozen image drifts away from the scene only as the platform moves, and TC needs several
  frames to see that. Under contamination the flag is on time in 100% of trials. Healthy false flags are 0.78%, within the
  1% limit, though seed 20263401 is at 1.7%.
- **W3, premium, fails at 3.3×.** When P1 is invalid, the premium arbiter fills its pixels with fused P2/P3 values, as in
  REPORT_HYBRID_B.md, and those fills carry reprojection error at depth edges. The validity rule does not catch them, because
  P2 and P3 agree with each other there: healthy edge RMSE is 0.12 m, against 0.015 m for the reference. The cheap triple
  passes W3 (0.87×), because validity withholds some of camera A's noisiest pixels.

## 3. Trade-off points and per-condition results

### Trade-off points, pooled over noise_ind, specular_ind, scatter_ind, contamination, internal (silent error rate / coverage)

| triple | ref | arbiter | vote 25 | vote 50 | vote 100 | vote 200 | arb+val 25 | arb+val 50 | arb+val 100 | arb+val 200 |
|---|---|---|---|---|---|---|---|---|---|---|
| cheap | 0.5326 / 1.0000 | 0.1451 / 1.0000 | 0.0236 / 0.6149 | 0.0350 / 0.7887 | 0.0604 / 0.8866 | 0.0841 / 0.9224 | 0.0610 / 0.5805 | 0.0569 / 0.7959 | 0.0710 / 0.9282 | 0.0851 / 0.9682 |
| premium | 0.1343 / 0.6708 | 0.0464 / 0.9767 | 0.0006 / 0.7011 | 0.0008 / 0.8672 | 0.0015 / 0.9194 | 0.0026 / 0.9261 | 0.0239 / 0.7699 | 0.0283 / 0.9217 | 0.0339 / 0.9694 | 0.0368 / 0.9748 |

### Silent error rate (95% CI) / coverage / availability per condition

#### cheap triple

| condition | cheap-A | cheap-arbiter | cheap-vote-t25 | cheap-vote-t50 | cheap-vote-t100 | cheap-vote-t200 | cheap-arbiter-validity-t25 | cheap-arbiter-validity-t50 | cheap-arbiter-validity-t100 | cheap-arbiter-validity-t200 |
|---|---|---|---|---|---|---|---|---|---|---|
| healthy | 0.0448 (0.0448-0.0449) / 1.000 / 1.000 | 0.0448 (0.0448-0.0449) / 1.000 / 1.000 | 0.0158 (0.0158-0.0158) / 0.798 / 1.000 | 0.0212 (0.0212-0.0213) / 0.906 / 1.000 | 0.0272 (0.0271-0.0273) / 0.942 / 1.000 | 0.0320 (0.0320-0.0321) / 0.954 / 1.000 | 0.0304 (0.0304-0.0305) / 0.668 / 1.000 | 0.0291 (0.0290-0.0292) / 0.876 / 1.000 | 0.0359 (0.0358-0.0360) / 0.974 / 1.000 | 0.0430 (0.0429-0.0431) / 0.996 / 1.000 |
| noise_ind | 0.8004 (0.7996-0.8011) / 1.000 / 1.000 | 0.1697 (0.1695-0.1700) / 1.000 / 1.000 | 0.0354 (0.0353-0.0355) / 0.507 / 1.000 | 0.0507 (0.0506-0.0507) / 0.720 / 1.000 | 0.0862 (0.0861-0.0864) / 0.856 / 1.000 | 0.1193 (0.1192-0.1195) / 0.907 / 1.000 | 0.0745 (0.0742-0.0747) / 0.530 / 0.633 | 0.0699 (0.0697-0.0701) / 0.754 / 0.633 | 0.0940 (0.0939-0.0942) / 0.906 / 0.633 | 0.1159 (0.1157-0.1161) / 0.955 / 0.633 |
| noise_ind_rel | 0.8004 (0.7996-0.8011) / 1.000 / 1.000 | 0.1697 (0.1695-0.1700) / 1.000 / 1.000 | 0.0354 (0.0353-0.0355) / 0.507 / 1.000 | 0.0507 (0.0506-0.0507) / 0.720 / 1.000 | 0.0862 (0.0861-0.0864) / 0.856 / 1.000 | 0.1193 (0.1192-0.1195) / 0.907 / 1.000 | 0.0745 (0.0742-0.0747) / 0.530 / 0.633 | 0.0699 (0.0697-0.0701) / 0.754 / 0.633 | 0.0940 (0.0939-0.0942) / 0.906 / 0.633 | 0.1159 (0.1157-0.1161) / 0.955 / 0.633 |
| noise_cm | 0.8004 (0.7996-0.8011) / 1.000 / 1.000 | 0.7926 (0.7918-0.7934) / 1.000 / 1.000 | 0.5193 (0.5162-0.5222) / 0.108 / 1.000 | 0.5412 (0.5384-0.5439) / 0.189 / 1.000 | 0.5743 (0.5720-0.5765) / 0.300 / 1.000 | 0.6132 (0.6113-0.6150) / 0.423 / 1.000 | 0.7975 (0.7968-0.7982) / 0.609 / 0.067 | 0.7716 (0.7707-0.7725) / 0.658 / 0.067 | 0.7497 (0.7487-0.7507) / 0.732 / 0.067 | 0.7466 (0.7456-0.7476) / 0.824 / 0.067 |
| specular_ind | 0.1981 (0.1972-0.1990) / 1.000 / 1.000 | 0.0554 (0.0554-0.0555) / 1.000 / 1.000 | 0.0169 (0.0169-0.0170) / 0.756 / 1.000 | 0.0225 (0.0224-0.0225) / 0.894 / 1.000 | 0.0298 (0.0297-0.0299) / 0.939 / 1.000 | 0.0349 (0.0348-0.0350) / 0.951 / 1.000 | 0.0506 (0.0503-0.0510) / 0.589 / 0.997 | 0.0462 (0.0459-0.0464) / 0.812 / 0.997 | 0.0534 (0.0532-0.0537) / 0.941 / 0.997 | 0.0607 (0.0605-0.0610) / 0.977 / 0.997 |
| specular_cm | 0.1981 (0.1972-0.1990) / 1.000 / 1.000 | 0.1980 (0.1972-0.1989) / 1.000 / 1.000 | 0.0842 (0.0838-0.0846) / 0.695 / 1.000 | 0.1060 (0.1055-0.1066) / 0.821 / 1.000 | 0.1293 (0.1286-0.1300) / 0.878 / 1.000 | 0.1462 (0.1455-0.1470) / 0.903 / 1.000 | 0.1744 (0.1735-0.1752) / 0.706 / 0.721 | 0.1635 (0.1626-0.1643) / 0.868 / 0.721 | 0.1730 (0.1722-0.1738) / 0.960 / 0.721 | 0.1870 (0.1861-0.1878) / 0.991 / 0.721 |
| scatter_ind | 0.1280 (0.1271-0.1288) / 1.000 / 1.000 | 0.0940 (0.0934-0.0945) / 1.000 / 1.000 | 0.0188 (0.0187-0.0188) / 0.773 / 1.000 | 0.0263 (0.0262-0.0263) / 0.885 / 1.000 | 0.0363 (0.0363-0.0364) / 0.930 / 1.000 | 0.0454 (0.0453-0.0454) / 0.946 / 1.000 | 0.0551 (0.0545-0.0557) / 0.616 / 1.000 | 0.0510 (0.0506-0.0515) / 0.817 / 1.000 | 0.0611 (0.0608-0.0615) / 0.935 / 1.000 | 0.0734 (0.0731-0.0738) / 0.971 / 1.000 |
| scatter_cm | 0.1280 (0.1271-0.1288) / 1.000 / 1.000 | 0.1280 (0.1271-0.1288) / 1.000 / 1.000 | 0.0679 (0.0677-0.0682) / 0.796 / 1.000 | 0.0797 (0.0794-0.0800) / 0.901 / 1.000 | 0.0891 (0.0888-0.0894) / 0.936 / 1.000 | 0.0948 (0.0944-0.0952) / 0.948 / 1.000 | 0.1125 (0.1116-0.1133) / 0.685 / 1.000 | 0.1109 (0.1101-0.1116) / 0.883 / 1.000 | 0.1195 (0.1187-0.1202) / 0.976 / 1.000 | 0.1262 (0.1253-0.1270) / 0.997 / 1.000 |
| sun_ind | 0.4189 (0.4184-0.4193) / 1.000 / 1.000 | 0.1103 (0.1100-0.1106) / 1.000 / 1.000 | 0.0239 (0.0239-0.0240) / 0.654 / 1.000 | 0.0352 (0.0352-0.0353) / 0.810 / 1.000 | 0.0576 (0.0575-0.0577) / 0.898 / 1.000 | 0.0792 (0.0791-0.0793) / 0.933 / 1.000 | 0.0693 (0.0690-0.0695) / 0.536 / 0.905 | 0.0629 (0.0627-0.0630) / 0.760 / 0.905 | 0.0784 (0.0783-0.0785) / 0.911 / 0.905 | 0.0944 (0.0943-0.0946) / 0.958 / 0.905 |
| sun_cm | 0.4189 (0.4184-0.4193) / 1.000 / 1.000 | 0.4137 (0.4132-0.4142) / 1.000 / 1.000 | 0.0732 (0.0731-0.0734) / 0.458 / 1.000 | 0.1072 (0.1069-0.1074) / 0.555 / 1.000 | 0.1543 (0.1539-0.1546) / 0.629 / 1.000 | 0.2049 (0.2043-0.2053) / 0.696 / 1.000 | 0.3832 (0.3824-0.3839) / 0.617 / 0.067 | 0.3339 (0.3332-0.3348) / 0.750 / 0.067 | 0.3265 (0.3257-0.3273) / 0.853 / 0.067 | 0.3465 (0.3458-0.3472) / 0.913 / 0.067 |
| contamination | 0.9807 (0.9799-0.9815) / 1.000 / 1.000 | 0.2445 (0.2441-0.2448) / 1.000 / 1.000 | 0.0226 (0.0225-0.0226) / 0.439 / 1.000 | 0.0391 (0.0390-0.0391) / 0.665 / 1.000 | 0.0866 (0.0864-0.0867) / 0.822 / 1.000 | 0.1308 (0.1307-0.1310) / 0.880 / 1.000 | 0.0986 (0.0976-0.0997) / 0.532 / 0.112 | 0.0911 (0.0904-0.0920) / 0.747 / 0.112 | 0.1221 (0.1213-0.1230) / 0.900 / 0.112 | 0.1499 (0.1490-0.1509) / 0.950 / 0.112 |
| internal | 0.5560 (0.5545-0.5576) / 1.000 / 1.000 | 0.1621 (0.1616-0.1626) / 1.000 / 1.000 | 0.0288 (0.0288-0.0289) / 0.599 / 1.000 | 0.0411 (0.0411-0.0412) / 0.779 / 1.000 | 0.0690 (0.0689-0.0691) / 0.887 / 1.000 | 0.0953 (0.0952-0.0955) / 0.928 / 1.000 | 0.0860 (0.0855-0.0864) / 0.552 / 0.219 | 0.0829 (0.0824-0.0834) / 0.769 / 0.219 | 0.1081 (0.1075-0.1087) / 0.916 / 0.219 | 0.1309 (0.1304-0.1315) / 0.963 / 0.219 |
| interference | 0.1208 (0.1204-0.1212) / 1.000 / 1.000 | 0.1061 (0.1058-0.1064) / 1.000 / 1.000 | 0.0203 (0.0202-0.0203) / 0.719 / 1.000 | 0.0289 (0.0288-0.0290) / 0.855 / 1.000 | 0.0423 (0.0422-0.0425) / 0.917 / 1.000 | 0.0552 (0.0550-0.0554) / 0.942 / 1.000 | 0.0696 (0.0686-0.0707) / 0.636 / 0.122 | 0.0644 (0.0635-0.0653) / 0.804 / 0.122 | 0.0761 (0.0753-0.0770) / 0.911 / 0.122 | 0.0967 (0.0958-0.0977) / 0.962 / 0.122 |

#### premium triple

| condition | premium-triple-ref | premium-triple-arbiter | premium-vote-t25 | premium-vote-t50 | premium-vote-t100 | premium-vote-t200 | premium-arbiter-validity-t25 | premium-arbiter-validity-t50 | premium-arbiter-validity-t100 | premium-arbiter-validity-t200 |
|---|---|---|---|---|---|---|---|---|---|---|
| healthy | 0.0000 (0.0000-0.0000) / 0.974 / 1.000 | 0.0017 (0.0016-0.0017) / 0.987 / 1.000 | 0.0002 (0.0002-0.0002) / 0.905 / 1.000 | 0.0002 (0.0002-0.0003) / 0.954 / 1.000 | 0.0003 (0.0003-0.0003) / 0.960 / 1.000 | 0.0003 (0.0003-0.0003) / 0.960 / 1.000 | 0.0018 (0.0017-0.0018) / 0.930 / 1.000 | 0.0017 (0.0016-0.0018) / 0.979 / 1.000 | 0.0017 (0.0016-0.0018) / 0.985 / 1.000 | 0.0017 (0.0016-0.0018) / 0.985 / 1.000 |
| noise_ind | 0.5471 (0.5445-0.5497) / 0.137 / 1.000 | 0.0636 (0.0628-0.0646) / 0.969 / 1.000 | 0.0006 (0.0006-0.0007) / 0.591 / 1.000 | 0.0008 (0.0007-0.0008) / 0.819 / 1.000 | 0.0017 (0.0016-0.0018) / 0.899 / 1.000 | 0.0049 (0.0048-0.0049) / 0.911 / 1.000 | 0.0105 (0.0102-0.0109) / 0.644 / 1.000 | 0.0091 (0.0089-0.0094) / 0.879 / 1.000 | 0.0131 (0.0128-0.0134) / 0.959 / 1.000 | 0.0166 (0.0162-0.0170) / 0.968 / 1.000 |
| noise_ind_rel | 0.3351 (0.3340-0.3361) / 0.438 / 1.000 | 0.1417 (0.1408-0.1427) / 0.975 / 1.000 | 0.0026 (0.0025-0.0027) / 0.666 / 1.000 | 0.0030 (0.0029-0.0031) / 0.859 / 1.000 | 0.0047 (0.0046-0.0049) / 0.921 / 1.000 | 0.0071 (0.0069-0.0072) / 0.931 / 1.000 | 0.0156 (0.0153-0.0160) / 0.648 / 1.000 | 0.0147 (0.0145-0.0149) / 0.882 / 1.000 | 0.0147 (0.0145-0.0149) / 0.960 / 1.000 | 0.0150 (0.0148-0.0152) / 0.969 / 1.000 |
| noise_cm | 0.5471 (0.5445-0.5497) / 0.137 / 1.000 | 0.5440 (0.5420-0.5461) / 0.247 / 1.000 | 0.1806 (0.1779-0.1832) / 0.022 / 1.000 | 0.1984 (0.1956-0.2010) / 0.035 / 1.000 | 0.2219 (0.2191-0.2247) / 0.051 / 1.000 | 0.2447 (0.2419-0.2476) / 0.062 / 1.000 | 0.5614 (0.5596-0.5633) / 0.203 / 1.000 | 0.5459 (0.5439-0.5480) / 0.217 / 1.000 | 0.5370 (0.5349-0.5392) / 0.232 / 1.000 | 0.5398 (0.5378-0.5419) / 0.243 / 1.000 |
| specular_ind | 0.0883 (0.0878-0.0889) / 0.896 / 1.000 | 0.0131 (0.0126-0.0136) / 0.987 / 1.000 | 0.0002 (0.0002-0.0002) / 0.874 / 1.000 | 0.0002 (0.0002-0.0003) / 0.953 / 1.000 | 0.0003 (0.0003-0.0003) / 0.959 / 1.000 | 0.0003 (0.0003-0.0004) / 0.959 / 1.000 | 0.0107 (0.0103-0.0111) / 0.892 / 1.000 | 0.0129 (0.0124-0.0134) / 0.977 / 1.000 | 0.0129 (0.0124-0.0134) / 0.985 / 1.000 | 0.0129 (0.0124-0.0134) / 0.985 / 1.000 |
| specular_cm | 0.0883 (0.0878-0.0889) / 0.896 / 1.000 | 0.1002 (0.0996-0.1008) / 0.923 / 1.000 | 0.0749 (0.0744-0.0753) / 0.807 / 1.000 | 0.0781 (0.0776-0.0785) / 0.864 / 1.000 | 0.0797 (0.0793-0.0802) / 0.872 / 1.000 | 0.0799 (0.0794-0.0803) / 0.872 / 1.000 | 0.0970 (0.0964-0.0976) / 0.856 / 1.000 | 0.0986 (0.0981-0.0992) / 0.913 / 1.000 | 0.0999 (0.0994-0.1005) / 0.921 / 1.000 | 0.1000 (0.0995-0.1006) / 0.921 / 1.000 |
| scatter_ind | 0.0570 (0.0564-0.0577) / 0.939 / 1.000 | 0.0568 (0.0562-0.0575) / 0.986 / 1.000 | 0.0006 (0.0006-0.0007) / 0.871 / 1.000 | 0.0010 (0.0009-0.0011) / 0.932 / 1.000 | 0.0022 (0.0021-0.0024) / 0.951 / 1.000 | 0.0036 (0.0034-0.0037) / 0.954 / 1.000 | 0.0311 (0.0306-0.0317) / 0.897 / 1.000 | 0.0416 (0.0411-0.0422) / 0.959 / 1.000 | 0.0498 (0.0492-0.0504) / 0.978 / 1.000 | 0.0519 (0.0513-0.0526) / 0.982 / 1.000 |
| scatter_cm | 0.0570 (0.0564-0.0577) / 0.939 / 1.000 | 0.0622 (0.0614-0.0629) / 0.956 / 1.000 | 0.0376 (0.0372-0.0379) / 0.871 / 1.000 | 0.0422 (0.0419-0.0426) / 0.916 / 1.000 | 0.0446 (0.0442-0.0450) / 0.923 / 1.000 | 0.0454 (0.0449-0.0458) / 0.924 / 1.000 | 0.0549 (0.0544-0.0553) / 0.901 / 1.000 | 0.0584 (0.0579-0.0590) / 0.947 / 1.000 | 0.0605 (0.0599-0.0612) / 0.954 / 1.000 | 0.0613 (0.0606-0.0620) / 0.955 / 1.000 |
| sun_ind | 0.0000 (0.0000-0.0000) / 0.486 / 1.000 | 0.0094 (0.0091-0.0097) / 0.975 / 1.000 | 0.0003 (0.0003-0.0004) / 0.736 / 1.000 | 0.0004 (0.0004-0.0004) / 0.870 / 1.000 | 0.0004 (0.0004-0.0005) / 0.923 / 1.000 | 0.0005 (0.0004-0.0005) / 0.930 / 1.000 | 0.0066 (0.0063-0.0068) / 0.668 / 1.000 | 0.0052 (0.0050-0.0054) / 0.890 / 1.000 | 0.0078 (0.0076-0.0081) / 0.961 / 1.000 | 0.0104 (0.0101-0.0108) / 0.969 / 1.000 |
| sun_cm | 0.0000 (0.0000-0.0000) / 0.486 / 1.000 | 0.0016 (0.0015-0.0017) / 0.507 / 1.000 | 0.0001 (0.0001-0.0001) / 0.455 / 1.000 | 0.0002 (0.0002-0.0002) / 0.478 / 1.000 | 0.0002 (0.0002-0.0002) / 0.481 / 1.000 | 0.0002 (0.0002-0.0002) / 0.481 / 1.000 | 0.0017 (0.0016-0.0017) / 0.481 / 1.000 | 0.0016 (0.0015-0.0017) / 0.503 / 1.000 | 0.0016 (0.0015-0.0017) / 0.506 / 1.000 | 0.0016 (0.0015-0.0017) / 0.506 / 1.000 |
| contamination | 0.9337 (0.9330-0.9345) / 0.991 / 0.067 | 0.0685 (0.0676-0.0695) / 0.971 / 1.000 | 0.0005 (0.0005-0.0006) / 0.577 / 1.000 | 0.0006 (0.0006-0.0007) / 0.813 / 1.000 | 0.0013 (0.0012-0.0014) / 0.892 / 1.000 | 0.0022 (0.0021-0.0023) / 0.902 / 1.000 | 0.0732 (0.0702-0.0765) / 0.746 / 0.533 | 0.0891 (0.0849-0.0940) / 0.895 / 0.533 | 0.1006 (0.0961-0.1059) / 0.959 / 0.533 | 0.1038 (0.0992-0.1092) / 0.965 / 0.533 |
| internal | 0.2014 (0.1991-0.2035) / 0.964 / 0.067 | 0.0306 (0.0297-0.0314) / 0.970 / 1.000 | 0.0013 (0.0012-0.0013) / 0.592 / 1.000 | 0.0015 (0.0014-0.0015) / 0.820 / 1.000 | 0.0019 (0.0018-0.0019) / 0.896 / 1.000 | 0.0020 (0.0019-0.0021) / 0.905 / 1.000 | 0.0154 (0.0150-0.0159) / 0.658 / 0.989 | 0.0169 (0.0167-0.0172) / 0.885 / 0.989 | 0.0246 (0.0240-0.0253) / 0.961 / 0.989 | 0.0304 (0.0296-0.0312) / 0.970 / 0.989 |
| interference | 0.0691 (0.0687-0.0696) / 0.945 / 1.000 | 0.0703 (0.0699-0.0707) / 0.984 / 1.000 | 0.0015 (0.0014-0.0015) / 0.806 / 1.000 | 0.0026 (0.0026-0.0027) / 0.898 / 1.000 | 0.0059 (0.0058-0.0060) / 0.925 / 1.000 | 0.0120 (0.0119-0.0122) / 0.935 / 1.000 | 0.0433 (0.0425-0.0440) / 0.835 / 1.000 | 0.0533 (0.0527-0.0539) / 0.927 / 1.000 | 0.0583 (0.0576-0.0588) / 0.957 / 1.000 | 0.0643 (0.0638-0.0648) / 0.971 / 1.000 |

### Healthy RMSE (m, usable pixels) and edge / interior

| arm | RMSE | edge | interior |
|---|---|---|---|
| cheap-A | 0.0243 | 0.0303 | 0.0230 |
| cheap-arbiter | 0.0243 | 0.0303 | 0.0230 |
| cheap-vote-t25 | 0.0180 | 0.0253 | 0.0166 |
| cheap-vote-t50 | 0.0195 | 0.0268 | 0.0181 |
| cheap-vote-t100 | 0.0208 | 0.0283 | 0.0194 |
| cheap-vote-t200 | 0.0220 | 0.0300 | 0.0205 |
| cheap-arbiter-validity-t25 | 0.0213 | 0.0290 | 0.0192 |
| cheap-arbiter-validity-t50 | 0.0211 | 0.0279 | 0.0196 |
| cheap-arbiter-validity-t100 | 0.0225 | 0.0284 | 0.0211 |
| cheap-arbiter-validity-t200 | 0.0237 | 0.0294 | 0.0225 |
| premium-triple-ref | 0.0145 | 0.0146 | 0.0145 |
| premium-triple-arbiter | 0.0467 | 0.1145 | 0.0146 |
| premium-vote-t25 | 0.0132 | 0.0228 | 0.0112 |
| premium-vote-t50 | 0.0141 | 0.0259 | 0.0112 |
| premium-vote-t100 | 0.0141 | 0.0258 | 0.0112 |
| premium-vote-t200 | 0.0141 | 0.0259 | 0.0112 |
| premium-arbiter-validity-t25 | 0.0482 | 0.1218 | 0.0145 |
| premium-arbiter-validity-t50 | 0.0472 | 0.1170 | 0.0145 |
| premium-arbiter-validity-t100 | 0.0471 | 0.1160 | 0.0145 |
| premium-arbiter-validity-t200 | 0.0471 | 0.1159 | 0.0145 |

### Camera-level flags (arbiter + validity; independent of tau_v)

| triple | condition | reference flagged within 3 frames of onset | reference ever flagged in frames 15-59 | any camera flagged (frames 5-59) | mean flagged frames in 15-44 (A / B / C) | degraded frames per trial |
|---|---|---|---|---|---|---|
| cheap | healthy | 0.000 | 0.000 | 0.000 | 0.00 / 0.00 / 0.00 | 0.00 |
| cheap | noise_ind | 1.000 | 1.000 | 1.000 | 28.00 / 0.01 / 10.99 | 11.00 |
| cheap | noise_ind_rel | 1.000 | 1.000 | 1.000 | 28.00 / 0.01 / 10.99 | 11.00 |
| cheap | noise_cm | 0.000 | 1.000 | 1.000 | 23.10 / 28.00 / 28.00 | 28.00 |
| cheap | specular_ind | 0.007 | 0.988 | 0.992 | 14.02 / 0.03 / 0.13 | 0.08 |
| cheap | specular_cm | 0.000 | 0.016 | 0.959 | 0.03 / 11.50 / 13.07 | 8.36 |
| cheap | scatter_ind | 0.002 | 0.748 | 0.748 | 7.78 / 0.00 / 0.00 | 0.00 |
| cheap | scatter_cm | 0.000 | 0.000 | 0.000 | 0.00 / 0.00 / 0.00 | 0.00 |
| cheap | sun_ind | 1.000 | 1.000 | 1.000 | 28.00 / 0.00 / 2.86 | 2.86 |
| cheap | sun_cm | 0.000 | 0.980 | 1.000 | 14.12 / 28.00 / 28.00 | 28.00 |
| cheap | contamination | 1.000 | 1.000 | 1.000 | 28.00 / 3.13 / 26.57 | 26.64 |
| cheap | internal | 1.000 | 1.000 | 1.000 | 27.79 / 0.00 / 23.43 | 23.43 |
| cheap | interference | 0.412 | 1.000 | 1.000 | 24.69 / 25.69 / 25.00 | 26.33 |
| premium | healthy | 0.007 | 0.008 | 0.008 | 0.20 / 0.00 / 0.00 | 0.00 |
| premium | noise_ind | 1.000 | 1.000 | 1.000 | 28.01 / 0.00 / 0.00 | 0.00 |
| premium | noise_ind_rel | 1.000 | 1.000 | 1.000 | 28.01 / 0.00 / 0.00 | 0.00 |
| premium | noise_cm | 0.006 | 0.007 | 0.007 | 0.01 / 0.00 / 0.00 | 0.00 |
| premium | specular_ind | 0.023 | 0.033 | 0.033 | 0.75 / 0.00 / 0.00 | 0.00 |
| premium | specular_cm | 0.006 | 0.011 | 0.011 | 0.19 / 0.00 / 0.00 | 0.00 |
| premium | scatter_ind | 0.019 | 0.026 | 0.026 | 0.59 / 0.00 / 0.00 | 0.00 |
| premium | scatter_cm | 0.006 | 0.007 | 0.007 | 0.16 / 0.00 / 0.00 | 0.00 |
| premium | sun_ind | 0.353 | 1.000 | 1.000 | 25.39 / 0.00 / 0.00 | 0.00 |
| premium | sun_cm | 0.006 | 0.007 | 0.007 | 0.01 / 0.00 / 0.00 | 0.00 |
| premium | contamination | 1.000 | 1.000 | 1.000 | 28.01 / 7.00 / 7.00 | 14.00 |
| premium | internal | 0.027 | 1.000 | 1.000 | 24.94 / 0.00 / 0.34 | 0.34 |
| premium | interference | 0.050 | 0.243 | 0.262 | 3.36 / 0.03 / 0.06 | 0.00 |

### Baselines (premium-single, premium-dual-f0): silent error rate / coverage

| condition | premium-single | premium-dual-f0 |
|---|---|---|
| healthy | 0.0000 / 0.9745 | 0.0002 / 0.8907 |
| noise_ind | 0.5471 / 0.1369 | 0.0065 / 0.0579 |
| noise_ind_rel | 0.3351 / 0.4380 | 0.0135 / 0.2670 |
| noise_cm | 0.5471 / 0.1369 | 0.1819 / 0.0162 |
| specular_ind | 0.0883 / 0.8960 | 0.0002 / 0.7339 |
| specular_cm | 0.0883 / 0.8960 | 0.0697 / 0.7865 |
| scatter_ind | 0.0570 / 0.9385 | 0.0013 / 0.8248 |
| scatter_cm | 0.0570 / 0.9385 | 0.0366 / 0.8547 |
| sun_ind | 0.0000 / 0.4855 | 0.0001 / 0.4590 |
| sun_cm | 0.0000 / 0.4855 | 0.0001 / 0.4410 |
| contamination | 0.9337 / 0.9907 | 0.0113 / 0.0559 |
| internal | 0.2014 / 0.9644 | 0.0301 / 0.7493 |
| interference | 0.0000 / 0.9745 | 0.0013 / 0.7213 |

Calibration: k_cheap 0.8602; k_3P 42.38 (recomputed 42.38); cheap: k_c 0.9577, ref A 0.000208, B 0.00184, C 0.00127; premium: k_c 6.02, ref A 0.000182, B 0.000579, C 0.00052

## 4. What the validity output does, and what it costs

The following are post-hoc readings of the run data (arithmetic on the saved per-trial counts), not pre-registered criteria.

**Counting stopped frames.** The pre-registered coverage is over operating frames. Arbiter + validity is the only arm here
that stops, besides premium-triple-ref on a P1 camera-level error:
- **Cheap triple:** when fewer than two cameras are unflagged it stops. Its availability is 0.63 under noise_ind, 0.11 under
  contamination, 0.22 under internal and 0.12 under interference; 0.592 pooled over the five conditions.
- **Premium triple:** 0.53 under contamination; 0.904 pooled.

Counted over all frames in the fault window:

| setting | usable share, cheap | usable share, premium |
|---|---|---|
| vote 50 mm | 0.789 | 0.867 |
| vote 100 mm | 0.887 | 0.919 |
| vote 200 mm | 0.922 | 0.926 |
| arbiter + validity 25 mm | 0.344 | 0.696 |
| arbiter + validity 50 mm | 0.471 | 0.834 |
| arbiter + validity 100 mm | 0.550 | 0.877 |
| arbiter + validity 200 mm | 0.574 | 0.882 |

Counted this way, every arbiter + validity setting keeps fewer pixels than the vote at the same tolerance, and lets more
silent errors through. The cheap point "above the curve" disappears.

**Why the cheap system stops.** A fault on camera A also raises another camera's triple-collocation variance, so a second
camera gets flagged: for example camera C under contamination (26.6 flagged frames of 30) and under the internal fault (23.4).
With two cameras flagged the system is degraded. The flag factor that the frozen procedure gave (k_c 0.958, below 1) is low
enough for this leakage to cross it. Healthy frames never flagged a cheap camera.

**Why the validity output leaves errors that the vote removes.** The vote requires two cameras to agree at every pixel. The
arbiter's validity output checks agreement only among the cameras it trusts, and it trusts per 8×8 region:
- where the region is not switched and B and C agree with each other, A's pixel passes even if A alone is wrong at that pixel;
- where A is switched out, the fusion carries B's or C's reprojection error whenever B and C agree with each other within
  tau_v.

**Tighter tau_v is not safer for the cheap triple.** At 25 mm its pooled silent rate (0.061) is higher than at 50 mm (0.057)
while coverage drops to 0.58. Tight tolerances withhold correct pixels where noise makes B and C disagree, and keep the
pixels the arbiter's output takes from A.

## 5. Every loss and tie

- **Arbiter + validity vs the 50 mm vote, silent error rate:** higher in every condition, at every tau_v, for both triples
  (the per-condition tables in section 3). There is no exception.
- **Coverage over operating frames:** arbiter + validity is higher than the 50 mm vote in every condition at tau_v ≥ 100 mm
  (cheap) and at tau_v ≥ 50 mm (premium). It is lower in most conditions at 25 mm for both triples, and at 50 mm for the cheap
  triple.
- **Availability:** arbiter + validity loses to the vote wherever it stops:
  - cheap: noise_ind, noise_ind_rel, noise_cm, specular_cm, sun_ind, sun_cm, contamination, internal, interference;
  - premium: contamination (0.53) and internal (0.99).
- **Ties:** none among the criteria; W1-cheap's coverage ratio is 1.009 (1.006–1.012).
- **W2:** cheap passes in every seed. Premium fails in every seed on the internal fault, and in seed 20263401 also on
  healthy false flags (1.7%).
- **W3:** cheap passes in every seed (0.869–0.871); premium fails in every seed (3.09–3.48×).

## 6. Limitations

- **Everything in REPORT_PREMIUM.md §9, REPORT_HYBRID.md §8 and REPORT_HYBRID_B.md §9 applies.** In particular:
  - it is a simulation;
  - the premium values are the quoted ones;
  - at 64 × 48 the premium's isolated-pixel rule flags edge and halo pixels;
  - the cheap model has no systematic error;
  - edge flying pixels are not modelled;
  - each fault has a single magnitude;
  - independent faults are always on the reference camera;
  - k_3P = 42 comes from the premium systematic-error model.
- **The validity and flag rules are one pre-registered reading of the prompt:** the per-camera isolation test reuses the
  arbiter's k; flags use hysteresis; a flagged camera is dropped. Other readings could behave differently. The cheap flag factor
  below 1 comes from calibrating on a static scene with a per-trial 1% target.
- **Coverage over operating frames flatters arms that stop.** Section 4 gives the all-frames reading post hoc.
- **The seeds are reused,** so the results are not independent of REPORT_PREMIUM.md, REPORT_HYBRID.md and REPORT_HYBRID_B.md.

## 7. Conclusion

**Adding a pixel validity output and a camera-level flag to the frozen arbiter does not beat standard 2-of-3 voting on the
trade-off between coverage and silent errors, for cheap or premium cameras:**
- **No setting reaches the vote's silent error rate:** the premium arbiter's best is 30× the vote's.
- **Where the arbiter keeps more coverage, it does so at more silent errors.** Counting the frames on which its camera flag
  stops the system, it keeps fewer pixels as well.
- **The camera-level flag works for gross faults:** contamination is flagged within 3 frames in every trial.
- **It is slow on a frozen image** (premium), **and in the cheap triple it drags a healthy camera down with the faulted one.**

**Voting stays the better trade-off here. The arbiter's advantage remains keeping every pixel with no validity output.** Whether
that matters in use is the question the navigation study on the roadmap can answer.

Stopped here, as instructed.
