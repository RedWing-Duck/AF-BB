"""Arbiter confirmation (criteria/arbiter_confirm.yaml): A's faulted pixels (truth for K6) by condition and frame."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from usecases import arbiter as K  # noqa: E402


def test_a_fault_pixels_by_condition_and_frame():
    assert not K.a_fault_pixels("silent_A", 9).any() and K.a_fault_pixels("silent_A", 10).all()
    assert not K.a_fault_pixels("silent_A", 30).any()
    s = K.a_fault_pixels("sun_A", 15)
    assert s[:, K.W // 2:].all() and not s[:, : K.W // 2].any()
    t = K.a_fault_pixels("two_faults", 15)
    assert t[:, 0].all() and not t[:, -1].any()                # A's left third only
    for c in ("healthy", "silent_B", "silent_C"):
        assert not K.a_fault_pixels(c, 15).any()
