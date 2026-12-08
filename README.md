# AF-BB: agreement fusion, then black-box sensors

A pre-registered simulation testbed for multi-camera depth fusion, built around
one question: can agreement between cameras replace the cameras' own confidence
output when one of them fails silently?

## What this is

1. **Phase A** confirmed agreement fusion as a pre-registered claim: per-tile
   camera variances estimated from the A-B residual and each camera's warped
   frame-to-frame residual (not from reported confidence) were the best fusion
   under silent faults once camera B was offset 5 cm.
2. **Phase B onward** tested whether the same ideas survive on sensors with no
   confidence output at all (black-box sensors), then worked through a frozen
   arbiter design, voting comparisons, premium-sensor comparisons, hybrids,
   mixed sensor types, and a minimum-information agreed-scene study.

Every study is pre-registered in `criteria/<name>.yaml` and committed before any
real run: designs, comparators, conditions, seeds, trial counts, metrics, and
pass rules with numeric thresholds. Reports list every criterion with pass/fail,
pooled and per-seed numbers with 95% CIs, and every loss or tie, not just the
wins. Results are final whatever they show.

## Status

All studies listed in `CLAUDE.md` (the running project log) are complete and
stopped for review, with final results. Studies S, F, and E were built and
dry-run but never pre-registered or run; they are paused (see `PAUSED.md`).

## CLAUDE.md, summarised

`CLAUDE.md` is the running project log this repo was developed under. The
summary below covers it; line numbers point to the details.

- **Goal** (CLAUDE.md line 3): confirm agreement fusion as a pre-registered
  claim, then test it on sensors with no confidence output.
- **Rules** (line 24): every test is pre-registered in `criteria/` and
  committed before any run; new seeds only; thresholds calibrated on healthy
  data only by a frozen procedure; no amendments after a run starts; reports
  show every criterion, every loss and tie. The Phase A stop rule is at
  line 39: if A1 or A2 had failed, Phase B would not have run.
- **Status, study by study** (line 51): Phase A passed pooled (A1-A5; A5
  fails in 1 of 3 seeds; Grubbs fusion ties or beats agreement in 3 of 6
  conditions). Phase B/B2 (black-box sensors): mixed, C2-C4 pass, C1 and C5
  fail in every seed. Phase C/C2 (gating): the arbiter arm passes, the gate
  arms mostly fail. Arbiter confirmation: K1, K2, K5, K6 pass; K3 and K4 fail
  by small margins. Region-size sensitivity: no size meets R1. Fault-management
  cycle vs arbiter: F1-F5 all fail. Parameter sweep: no knob beats the frozen
  design by 2%, so the frozen arbiter is final. Perfection test: replication
  passes in every seed; the largest remaining gap is the floor gap (1.089).
  Premium comparison: a single premium sensor beats the cheap arbiter on
  silent errors (P1 fails); the arbiter catches no common-mode fault. Hybrids:
  premium + 2 cheap + arbiter passes against premium-single (H1, H2 pass;
  H3 fails); in the follow-up the median vote beats the arbiter on silent
  errors in every condition, while the arbiter keeps more pixels. Validity vs
  voting: voting stays the better trade-off. Mixed sensor types: mixing helps
  only when the other technology is the majority; specular error is
  common-mode across ToF and stereo in this model. Study A (agreed scene):
  A1 passes, A2 fails; agreement is met at 1 zone x 1 frame, and the
  covariance form of triple collocation meets on depth-varied scenes at
  4-16 zones x 15 frames. Study A2: B1, B2 pass; slope raises pooled
  agreement 0.965 to 0.979. Studies S, F, E: built and dry-run, never run,
  paused (see `PAUSED.md`).
- **The frozen arbiter, in brief** (full design at line 122): three depth
  images in camera A's view; per-region pairwise disagreement tracked by a
  winsorised EWMA over 8x8-pixel regions; per-camera error variances from
  triple collocation; a region switches away from A only when TC names A the
  clear outlier against both B and C (single threshold k, calibrated so about
  1% of healthy frames switch); switched regions output the inverse-variance
  fusion of the valid cameras. It can only ever leave A, it never repairs a
  fault on B or C, and a fault shared by two cameras is invisible to it.
- **Arbiter-4 derivation** (line 147): with a fourth sensor that is an exact
  copy of A, least-squares variance estimation credits the copied pair with
  precision it does not have (v_A falls to a/3), so arbiter-4 does not reduce
  to arbiter-3. Perfectly correlated sensors look more trustworthy; that is a
  documented finding of this repo, not a bug.
- **Roadmap** (line 179): validity-vs-voting and mixed-sensor tests (both
  done), then a navigation study, a final confirmation on fresh seeds, a
  paper update, and a desk test with real sensors.

## Layout

- `usecases/` — the sensor, scene, and fusion study code
- `harness/` — metrics, reporting, and the test suite
- `criteria/` — the pre-registration file for every study
- `results/` — raw per-run results plus the summary tables
- `REPORT_*.md`, `RESULTS_*.md`, `FIRST_PASS_*.md` — the study reports
- `CLAUDE.md` — the running project log: goals, rules, status, and the frozen
  arbiter design in full
- `PROVENANCE.md` — where the copied code came from, blob by blob, and the
  reproduction check (the source repository is private; the hashes here are
  the verifiable record)
- `REPRODUCIBILITY.md` — how the numbers in this repo were produced and checked

## Running the tests

Requires Python with numpy, scipy, pyyaml, matplotlib, and torch.

```
python3 -m pytest -q harness/tests
```

## Provenance of this public copy

This repository is a clean export of a private working repository, published
with a fresh history. The content is the working tree as of 2026-12-08,
unmodified except for the addition of this README and the LICENSE file.

## License

MIT — see `LICENSE`.
