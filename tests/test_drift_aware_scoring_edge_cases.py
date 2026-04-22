# Edge case tests for drift_aware_scoring

import pytest
from alpha_engine.drift_aware_scoring import (
    SEVERITY_NONE,
    SEVERITY_RETRAIN,
    SEVERITY_URGENT,
    detect_simple_drift,
    apply_drift_conservatism,
)


def test_detect_simple_drift_empty_inputs():
    # Both recent and historical empty should return NONE without error
    assert detect_simple_drift([], []) == SEVERITY_NONE


def test_detect_simple_drift_historical_too_short():
    recent = [0.1, 0.2]
    historical = [0.0]
    # min_n defaults to 30, historical length insufficient -> should return NONE
    assert detect_simple_drift(recent, historical) == SEVERITY_NONE


def test_detect_simple_drift_non_iterable_inputs():
    # Plain scalar fails with TypeError — not iterable at all.
    with pytest.raises(TypeError):
        detect_simple_drift(123, [0.0, 0.1])
    # A string is iterable but its elements are chars, not numbers — the
    # function raises ValueError ("All elements must be numeric") which is
    # the correct semantic: type is iterable, but value content is invalid.
    with pytest.raises(ValueError):
        detect_simple_drift([0.0, 0.1], "not a list")


def test_apply_drift_conservatism_missing_keys_and_invalid_confidence():
    # Missing confidence defaults to 0.0 and multiplier applied correctly
    pick = {"symbol": "BTCUSDT"}
    out = apply_drift_conservatism(pick, SEVERITY_RETRAIN)
    assert out["confidence"] == 0.0
    assert out["position_size_multiplier"] == 0.7

    # Confidence >1 clamped to 1 before multiplier
    pick2 = {"confidence": 2.5}
    out2 = apply_drift_conservatism(pick2, SEVERITY_NONE)
    assert out2["confidence"] == 1.0

    # Confidence <0 clamped to 0
    pick3 = {"confidence": -0.3}
    out3 = apply_drift_conservatism(pick3, SEVERITY_NONE)
    assert out3["confidence"] == 0.0


def test_apply_drift_conservatism_invalid_severity():
    pick = {"confidence": 0.5}
    out = apply_drift_conservatism(pick, "invalid")
    # Should treat unknown severity as NONE
    assert out["confidence"] == pytest.approx(0.5)
    assert out["position_size_multiplier"] == 1.0
    assert out["drift_severity"] == SEVERITY_NONE

# End of file
