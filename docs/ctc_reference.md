# Correlated Triple Collocation (CTC) reference

Source: González-Gambau, V., Turiel, A., González-Haro, C., Martínez, J., Olmedo, E., Oliva, R., Martín-Neira, M. (2020). Triple Collocation Analysis for Two Error-Correlated Datasets: Application to L-Band Brightness Temperatures over Land. *Remote Sensing* 12(20), 3381. https://doi.org/10.3390/rs12203381 (open access, CC BY 3.0).

Read from the publisher's HTML (Section 2.1, Equations 1–8) on 2026-09-29. Appendix A (full derivation) was not read.

**One correction:** the HTML shows `s23' = u*s12 + v*s23`. That does not recover the true values in simulation. `s23' = u*s13 + v*s23` does, and it is what the definition of x2' implies (see "Verification" below). Treat this as a probable typo or extraction error, and flag it in any write-up.

## Model and assumptions (paper Section 2.1.1)

Three collocated measurements of the same quantity θ:

```
x_i = a_i * θ + b_i + δ_i,   i = 1, 2, 3
```

- Errors are zero-mean and uncorrelated with θ.
- Errors of x1 and x2 are correlated, with unknown covariance φ12 = <δ1 δ2>.
- Error of x3 is uncorrelated with both: <δ1 δ3> = <δ2 δ3> = 0.
- The three datasets resolve similar spatial scales, so representativeness error is neglected.
- Intercalibration factors are taken as 1 (a1 = a2 = a3). The paper notes α12 = a1/a2 = s13/s23 can be used to recalibrate x2 first.

Notation: `s_i` = variance of x_i; `s_ij` = covariance of x_i and x_j (population form, divide by N).

## Classical baseline: least squared error TC (LSETC, paper Eq. 4–5)

```
σθ² = (s13 + s23) / 2
σδ1² = s1 − σθ²
σδ2² = s2 − σθ²
σδ3² = s3 − σθ²
φ12  = s12 − σθ²
```

## CTC (paper Eq. 6–8, with the s23' correction)

```
D  = s1 + s2 − 2*s12          # variance of (x1 − x2) = variance of (δ1 − δ2)
u  = (s2 − s12) / D
v  = (s1 − s12) / D           # note u + v = 1

s1'  = D                       # variance of x1' = x1 − x2
s2'  = u²*s1 + v²*s2 + 2*u*v*s12   # variance of x2' = u*x1 + v*x2
s23' = u*s13 + v*s23           # covariance of x2' with x3  (HTML shows u*s12; see correction)

σδ1² = v²*s1' + s2' − s23'
σδ2² = u²*s1' + s2' − s23'
σδ3² = s3 − s23'
φ12  = −u*v*s1' + s2' − s23'
```

The paper states the formulas are designed so that at least two of the three estimated variances are positive by construction, which gives faster convergence than LSETC for small samples. A negative estimate means the variance cannot be resolved at that sample size, not a negative error.

## Verification

Synthetic check: θ ~ N(0, 1), N = 2,000,000, a_i = 1, δ3 independent, δ1 and δ2 correlated with coefficient ρ.

| Case (σδ1, σδ2, σδ3, ρ) | True (σδ1², σδ2², σδ3², φ12) | CTC with u*s13 | CTC with u*s12 (as printed) |
| --- | --- | --- | --- |
| 0.5, 0.25, 0.1, 0.6 | 0.250, 0.0625, 0.010, 0.075 | 0.2498, 0.0622, 0.0102, 0.0748 | 0.2556, 0.0680, 0.0160, 0.0805 |
| 0.5, 0.5, 0.5, 0.9 | 0.250, 0.250, 0.250, 0.225 | 0.2500, 0.2508, 0.2500, 0.2254 | 0.1354, 0.1362, 0.1354, 0.1108 |
| 0.1, 0.25, 0.5, 0.3 | 0.010, 0.0625, 0.250, 0.0075 | 0.0101, 0.0626, 0.2497, 0.0076 | 0.0028, 0.0554, 0.2425, 0.0003 |

Reproduce this as a unit test before using the estimator anywhere else. The first three cases match the paper's synthetic setups ("small uncorrelated", "equal", "large uncorrelated"); the ρ values are ours.

## Reference implementation

```python
import numpy as np

def ctc(x1, x2, x3):
    """Correlated triple collocation. x1, x2 = error-correlated pair; x3 = independent.
    Returns (var_d1, var_d2, var_d3, phi12), or None if the pair is indistinguishable."""
    C = np.cov(np.vstack([x1, x2, x3]), bias=True)
    s1, s2, s3 = C[0, 0], C[1, 1], C[2, 2]
    s12, s13, s23 = C[0, 1], C[0, 2], C[1, 2]
    D = s1 + s2 - 2 * s12
    if D <= 1e-12 * max(s1, s2):
        return None  # x1 and x2 have (near-)identical errors: CTC cannot separate them
    u = (s2 - s12) / D
    v = (s1 - s12) / D
    s1p = D
    s2p = u * u * s1 + v * v * s2 + 2 * u * v * s12
    s23p = u * s13 + v * s23
    return (v * v * s1p + s2p - s23p,
            u * u * s1p + s2p - s23p,
            s3 - s23p,
            -u * v * s1p + s2p - s23p)
```

## Cautions for this project

1. **Fully common-mode faults break it.** D is the variance of (δ1 − δ2). If two ToF sensors share the same error exactly, D goes to zero and the estimator is undefined. Report that case as "pair errors indistinguishable", never as estimates.
2. **Sonar violates the similar-scale assumption.** One sonar reading covers a wide cone; each ToF zone covers about 5.6°. Comparing sonar with the nearest ToF zone inside its cone reduces this, but the representativeness error is not zero. Report it as a limitation.
3. **The minimum of noisy zones is biased low.** Taking the nearest (minimum) ToF reading in the cone shifts that value toward shorter distances as noise grows. Estimate this bias on healthy data and state it.
4. **CTC handles one correlated pair only.** With three identical ToF sensors all sharing a fault, no pair is independent of the third, so CTC does not apply. It fits the Study S design: two ToF sensors as the correlated pair, sonar as the independent third.
5. **Equal scale factors are assumed.** Recalibrate x2 with α12 = s13/s23 if needed, and check scale on the healthy baseline.
