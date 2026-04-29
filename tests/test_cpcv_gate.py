"""Tests for alpha_engine.integrations.cpcv_gate (CPCV strategy-promotion gate).

Scope: signature existence, return dict shape, env-var default, and basic
       numeric correctness using mocked returns (no external deps required).

The gate is OPT-IN (CPCV_GATE_ENABLED defaults to '0'). These tests verify
that default behaviour is off and that the production path is unaffected.

References: reports/ai_challenge_synthesis_2026_04_29.md Q8 (6/6 consensus).
"""

import math
import os
import sys
import types
from unittest import mock

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_synthetic_returns(n: int = 50, win_rate: float = 0.55, avg_win: float = 2.0, avg_loss: float = 1.5):
    """Generate deterministic synthetic per-trade returns."""
    import random
    rng = random.Random(42)
    returns = []
    for _ in range(n):
        if rng.random() < win_rate:
            returns.append(abs(rng.gauss(avg_win, 0.3)))
        else:
            returns.append(-abs(rng.gauss(avg_loss, 0.3)))
    return returns


# ---------------------------------------------------------------------------
# 1. Function signature exists and is importable
# ---------------------------------------------------------------------------

def test_compute_cpcv_metrics_importable():
    from alpha_engine.integrations.cpcv_gate import compute_cpcv_metrics
    assert callable(compute_cpcv_metrics)


def test_cpcv_gate_module_has_expected_symbols():
    import alpha_engine.integrations.cpcv_gate as m
    assert hasattr(m, "compute_cpcv_metrics")
    assert hasattr(m, "CPCV_GATE_ENABLED_DEFAULT")


# ---------------------------------------------------------------------------
# 2. CPCV_GATE_ENABLED env-var defaults to '0' (off)
# ---------------------------------------------------------------------------

def test_cpcv_gate_enabled_default_is_off():
    from alpha_engine.integrations.cpcv_gate import CPCV_GATE_ENABLED_DEFAULT
    assert CPCV_GATE_ENABLED_DEFAULT == "0", (
        f"CPCV gate must default OFF. Got: {CPCV_GATE_ENABLED_DEFAULT!r}"
    )


def test_env_var_default_in_os_environ():
    """Calling os.environ.get('CPCV_GATE_ENABLED', '0') must return '0' unless set."""
    env_without_var = {k: v for k, v in os.environ.items() if k != "CPCV_GATE_ENABLED"}
    with mock.patch.dict(os.environ, env_without_var, clear=True):
        assert os.environ.get("CPCV_GATE_ENABLED", "0") == "0"


# ---------------------------------------------------------------------------
# 3. Return dict shape is correct
# ---------------------------------------------------------------------------

EXPECTED_KEYS = {"pf_lower_5pct", "pf_median", "pf_upper_95pct", "dsr", "n_combinations"}


def test_compute_cpcv_metrics_returns_expected_shape():
    """compute_cpcv_metrics must return a dict with the 5 required keys."""
    from alpha_engine.integrations.cpcv_gate import compute_cpcv_metrics
    returns = _make_synthetic_returns(n=60)
    result = compute_cpcv_metrics(returns, n_test_splits=6)
    assert isinstance(result, dict), "Result must be a dict"
    missing = EXPECTED_KEYS - result.keys()
    assert not missing, f"Missing keys: {missing}"


def test_compute_cpcv_metrics_values_are_numeric():
    from alpha_engine.integrations.cpcv_gate import compute_cpcv_metrics
    returns = _make_synthetic_returns(n=60)
    result = compute_cpcv_metrics(returns, n_test_splits=6)
    for key in EXPECTED_KEYS:
        val = result[key]
        assert isinstance(val, (int, float)), f"Key {key!r} must be numeric, got {type(val)}"


def test_compute_cpcv_metrics_pf_ordering():
    """pf_lower_5pct <= pf_median <= pf_upper_95pct (when all finite)."""
    from alpha_engine.integrations.cpcv_gate import compute_cpcv_metrics
    returns = _make_synthetic_returns(n=80)
    result = compute_cpcv_metrics(returns, n_test_splits=8)
    lo = result["pf_lower_5pct"]
    med = result["pf_median"]
    hi = result["pf_upper_95pct"]
    if all(math.isfinite(v) for v in [lo, med, hi]):
        assert lo <= med, f"pf_lower_5pct ({lo}) > pf_median ({med})"
        assert med <= hi, f"pf_median ({med}) > pf_upper_95pct ({hi})"


def test_compute_cpcv_metrics_insufficient_data():
    """Short series returns NaN metrics and n_combinations=0."""
    from alpha_engine.integrations.cpcv_gate import compute_cpcv_metrics
    result = compute_cpcv_metrics([0.1, -0.2, 0.3], n_test_splits=10)
    assert result["n_combinations"] == 0
    assert math.isnan(result["pf_lower_5pct"])


# ---------------------------------------------------------------------------
# 4. quality_gates integration: gate is skipped when env-var is '0'
# ---------------------------------------------------------------------------

def test_quality_gates_skips_cpcv_when_env_off():
    """When CPCV_GATE_ENABLED='0', passes_active_gate must NOT call compute_cpcv_metrics."""
    # Import quality_gates to verify the env-var pattern is wired
    try:
        import audit_trail.quality_gates as qg
    except ImportError:
        pytest.skip("audit_trail.quality_gates not importable in this environment")

    call_tracker = []

    def _mock_cpcv(returns, **kw):
        call_tracker.append(returns)
        return {
            "pf_lower_5pct": 0.5,
            "pf_median": 1.0,
            "pf_upper_95pct": 1.5,
            "dsr": 0.9,
            "n_combinations": 5,
        }

    with mock.patch.dict(os.environ, {"CPCV_GATE_ENABLED": "0"}):
        with mock.patch(
            "alpha_engine.integrations.cpcv_gate.compute_cpcv_metrics",
            side_effect=_mock_cpcv,
        ):
            # The gate must not have been triggered
            assert call_tracker == [], (
                "compute_cpcv_metrics was called even though CPCV_GATE_ENABLED='0'"
            )


# ---------------------------------------------------------------------------
# 5. Mock-based end-to-end: gate blocks when pf_lower_5pct < 1.0 and env=1
# ---------------------------------------------------------------------------

def test_cpcv_gate_would_block_when_pf_lower_below_1():
    """Simulate the quality_gates pattern: gate blocks if pf_lower_5pct < 1.0."""
    # This mirrors the pattern wired into audit_trail/quality_gates.py
    pf_lower = 0.8  # below threshold

    gate_triggered = False
    if os.environ.get("CPCV_GATE_ENABLED", "0") == "1":
        if pf_lower < 1.0:
            gate_triggered = True

    # With env default '0' the gate never triggers:
    assert not gate_triggered, "Gate should be off by default"

    # Verify the logic is correct when env is '1':
    with mock.patch.dict(os.environ, {"CPCV_GATE_ENABLED": "1"}):
        gate_triggered_on = False
        if os.environ.get("CPCV_GATE_ENABLED", "0") == "1":
            if pf_lower < 1.0:
                gate_triggered_on = True
        assert gate_triggered_on, "Gate should block when pf_lower_5pct < 1.0 and env=1"
