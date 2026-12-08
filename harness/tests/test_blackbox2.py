"""Phase B2 (criteria/agree_blackbox2.yaml): the fill rule drops a camera where it has no valid
reprojection, a single valid camera is used as is, and the error oracle down-weights a camera whose
actual error (including a reprojection offset) is large."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import blackbox2 as Y  # noqa: E402


def _imgs(B=2):
    return {c: np.full((B, Y.H, Y.W), v) for c, v in zip(Y.CAMS, (1.0, 2.0, 4.0))}


def test_invalid_camera_is_dropped_and_a_single_valid_camera_is_used_as_is():
    m = _imgs()
    valid = {c: np.ones((2, Y.H, Y.W), bool) for c in Y.CAMS}
    valid["B"][:, :, :10] = False                          # B invalid on the left: A and C only
    valid["C"][:, :5, :] = False                           # C invalid at the top
    f, s = Y.fuse_valid(m, {c: 1.0 for c in Y.CAMS}, valid)
    assert np.allclose(f[:, 10:, 10:], (1 + 2 + 4) / 3)   # all three valid
    assert np.allclose(f[:, 10:, :10], (1 + 4) / 2)        # B dropped (not replaced by A's value)
    assert np.allclose(f[:, :5, 10:], (1 + 2) / 2)         # C dropped
    assert np.allclose(f[:, :5, :10], 1.0)                 # only A valid: A as is
    assert np.all(np.isfinite(s))


def test_error_oracle_follows_actual_error_including_a_reprojection_offset():
    rng = np.random.default_rng(0)
    B = 3
    truth = np.full((B, Y.H, Y.W), 2.0)
    valid = {c: np.ones((B, Y.H, Y.W), bool) for c in Y.CAMS}
    orc = Y.ErrorOracle()
    for _ in range(8):
        m = {"A": truth + 0.05 * rng.standard_normal(truth.shape),
             "B": truth + 0.005 * rng.standard_normal(truth.shape) + 0.3,     # quiet but misregistered by 0.3 m
             "C": truth + 0.02 * rng.standard_normal(truth.shape)}
        f, _ = orc.step(m, valid, truth)
    assert np.all(orc.e["B"] > orc.e["C"])                  # B's offset counts as error
    assert np.abs(f - truth).mean() < 0.02
