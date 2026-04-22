"""Tests for alpha_engine.drift_aware_scoring."""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from alpha_engine.drift_aware_scoring import (
    SEVERITY_MONITOR,
    SEVERITY_NONE,
    SEVERITY_RETRAIN,
    SEVERITY_URGENT,
    ShadowPredictor,
    apply_drift_conservatism,
    detect_simple_drift,
    format_drift_alert,
    severity_at_least,
)


# ---------------------------------------------------------------------------
# detect_simple_drift
# ---------------------------------------------------------------------------

def test_detect_drift_returns_none_when_distributions_match():
    rng = random.Random(42)
    base = [rng.gauss(0.0, 0.02) for _ in range(500)]
    same = [rng.gauss(0.0, 0.02) for _ in range(200)]
    assert detect_simple_drift(same, base) == SEVERITY_NONE


def test_detect_drift_urgent_on_large_shift():
    rng = random.Random(42)
    base = [rng.gauss(0.0, 0.02) for _ in range(500)]
    shifted = [rng.gauss(-0.05, 0.04) for _ in range(200)]
    sev = detect_simple_drift(shifted, base)
    assert severity_at_least(sev, SEVERITY_RETRAIN), f"got {sev}"


def test_detect_drift_returns_none_below_min_n():
    rng = random.Random(42)
    base = [rng.gauss(0.0, 0.02) for _ in range(500)]
    tiny = [rng.gauss(-0.5, 0.04) for _ in range(5)]
    assert detect_simple_drift(tiny, base, min_n=30) == SEVERITY_NONE


def test_detect_drift_constant_distributions_safe():
    # Both distributions are identical constants -- KS should not crash.
    a = [0.0] * 50
    b = [0.0] * 50
    sev = detect_simple_drift(a, b)
    assert sev == SEVERITY_NONE


def test_detect_drift_raises_on_non_numeric_recent():
    historical = [0.01] * 50
    with pytest.raises(ValueError, match="recent"):
        detect_simple_drift(["not", "a", "number"], historical)  # type: ignore


def test_detect_drift_raises_on_non_numeric_historical():
    recent = [0.01] * 50
    with pytest.raises(ValueError, match="historical"):
        detect_simple_drift(recent, [0.01, "bad", 0.02])  # type: ignore


def test_severity_at_least_ordering():
    assert severity_at_least(SEVERITY_URGENT, SEVERITY_RETRAIN)
    assert severity_at_least(SEVERITY_RETRAIN, SEVERITY_MONITOR)
    assert severity_at_least(SEVERITY_NONE, SEVERITY_NONE)
    assert not severity_at_least(SEVERITY_MONITOR, SEVERITY_URGENT)


# ---------------------------------------------------------------------------
# apply_drift_conservatism
# ---------------------------------------------------------------------------

def test_apply_conservatism_none_preserves_confidence():
    pick = {"symbol": "BTCUSDT", "confidence": 0.8}
    out = apply_drift_conservatism(pick, SEVERITY_NONE)
    assert out["confidence"] == pytest.approx(0.8)
    assert out["position_size_multiplier"] == 1.0
    assert out["drift_warning"] is False


def test_apply_conservatism_urgent_halves_both():
    pick = {"symbol": "BTCUSDT", "confidence": 0.9}
    out = apply_drift_conservatism(pick, SEVERITY_URGENT)
    assert out["confidence"] == pytest.approx(0.45)
    assert out["position_size_multiplier"] == 0.5
    assert out["drift_warning"] is True
    assert out["drift_severity"] == SEVERITY_URGENT


def test_apply_conservatism_does_not_mutate_input():
    pick = {"symbol": "BTCUSDT", "confidence": 0.8}
    out = apply_drift_conservatism(pick, SEVERITY_RETRAIN)
    # Original untouched
    assert pick["confidence"] == 0.8
    assert "position_size_multiplier" not in pick
    # Returned copy modified
    assert out["confidence"] == pytest.approx(0.56)  # 0.8 * 0.7
    assert out["position_size_multiplier"] == 0.7


def test_apply_conservatism_clamps_confidence_to_unit_interval():
    pick = {"confidence": 1.5}  # invalid input
    out = apply_drift_conservatism(pick, SEVERITY_NONE)
    assert out["confidence"] == 1.0
    pick2 = {"confidence": -0.3}
    out2 = apply_drift_conservatism(pick2, SEVERITY_NONE)
    assert out2["confidence"] == 0.0


def test_apply_conservatism_handles_missing_confidence():
    pick = {"symbol": "BTCUSDT"}  # no confidence
    out = apply_drift_conservatism(pick, SEVERITY_RETRAIN)
    assert out["confidence"] == 0.0
    assert out["position_size_multiplier"] == 0.7


def test_apply_conservatism_unknown_severity_treated_as_none():
    pick = {"confidence": 0.8}
    out = apply_drift_conservatism(pick, "garbage_severity_string")
    assert out["confidence"] == pytest.approx(0.8)
    assert out["drift_severity"] == SEVERITY_NONE


# ---------------------------------------------------------------------------
# ShadowPredictor
# ---------------------------------------------------------------------------

def test_shadow_predictor_returns_production_value():
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=lambda x: {"score": 80},
    )
    result = sp.predict({"symbol": "BTCUSDT"})
    assert result == {"score": 60}  # production wins


def test_shadow_predictor_counts_divergence():
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=lambda x: {"score": 80},
    )
    for _ in range(5):
        sp.predict({"symbol": "BTC"})
    assert sp.calls == 5
    assert sp.divergence_count == 5  # always diverges in this setup


def test_shadow_predictor_no_divergence_when_equal():
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=lambda x: {"score": 60},
    )
    sp.predict({"symbol": "BTC"})
    sp.predict({"symbol": "BTC"})
    assert sp.divergence_count == 0


def test_shadow_predictor_writes_jsonl_log(tmp_path: Path):
    log = tmp_path / "shadow.jsonl"
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=lambda x: {"score": 80},
        log_path=log,
    )
    sp.predict({"symbol": "BTCUSDT", "strategy": "demo", "direction": "LONG"})
    sp.predict({"symbol": "ETHUSDT", "strategy": "demo", "direction": "SHORT"})
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    e1 = json.loads(lines[0])
    assert e1["inputs_summary"] == {
        "symbol": "BTCUSDT", "strategy": "demo", "direction": "LONG"
    }
    assert e1["production"] == {"score": 60}
    assert e1["shadow"] == {"score": 80}
    assert e1["diverged"] is True
    assert "timestamp" in e1


def test_shadow_predictor_handles_shadow_exception(tmp_path: Path):
    def boom(_):
        raise RuntimeError("shadow exploded")

    log = tmp_path / "shadow.jsonl"
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=boom,
        log_path=log,
    )
    # Production result still returned despite shadow failure
    result = sp.predict({"symbol": "BTC"})
    assert result == {"score": 60}
    # Log entry should record the error
    line = log.read_text(encoding="utf-8").strip().splitlines()[0]
    e = json.loads(line)
    assert e["shadow"] is None
    assert e["shadow_error"].startswith("RuntimeError")
    assert e["diverged"] is False  # shadow errored, no divergence claim
    # Divergence counter NOT incremented on shadow errors
    assert sp.divergence_count == 0


def test_shadow_predictor_no_log_when_log_path_none():
    # Should be valid to use without persistence (e.g., in-memory analysis)
    sp = ShadowPredictor(
        production_fn=lambda x: 1,
        shadow_fn=lambda x: 2,
    )
    sp.predict("anything")
    assert sp.calls == 1
    assert sp.divergence_count == 1


def test_shadow_predictor_custom_diverge_callable():
    # Diverge only when score difference exceeds 10
    sp = ShadowPredictor(
        production_fn=lambda x: {"score": 60},
        shadow_fn=lambda x: {"score": 65},
        diverge_key=lambda p, s: abs(p["score"] - s["score"]) > 10,
    )
    sp.predict({"symbol": "BTC"})  # diff 5, no divergence
    assert sp.divergence_count == 0


# ---------------------------------------------------------------------------
# format_drift_alert
# ---------------------------------------------------------------------------

def test_format_alert_basic_shape():
    alert = format_drift_alert(SEVERITY_RETRAIN, asset_class="CRYPTO")
    assert alert["severity"] == SEVERITY_RETRAIN
    assert alert["tag"] == "[retrain]"
    assert alert["action"] == "schedule_retrain"
    assert alert["asset_class"] == "CRYPTO"
    assert "timestamp" in alert
    assert "summary" in alert  # auto-generated when not provided


def test_format_alert_urgent_action():
    alert = format_drift_alert(SEVERITY_URGENT)
    assert alert["action"] == "halt_picks_pending_retrain"
    assert alert["tag"] == "[URGENT]"


def test_format_alert_includes_drifted_features():
    alert = format_drift_alert(
        SEVERITY_MONITOR,
        drifted_features=["rsi_at_entry", "volume_ratio"],
        drift_score=0.15,
    )
    assert alert["drifted_features"] == ["rsi_at_entry", "volume_ratio"]
    assert alert["drift_score"] == pytest.approx(0.15)


def test_format_alert_unknown_severity_falls_back_to_none():
    alert = format_drift_alert("garbage")
    assert alert["severity"] == SEVERITY_NONE
    assert alert["action"] == "no_action"


def test_format_alert_does_not_clobber_known_keys_with_extra():
    alert = format_drift_alert(
        SEVERITY_RETRAIN,
        extra={"severity": "OVERRIDE_ATTEMPT", "custom_key": "value"},
    )
    assert alert["severity"] == SEVERITY_RETRAIN  # not overridden
    assert alert["custom_key"] == "value"  # extras pass through


def test_format_alert_caller_summary_takes_precedence():
    alert = format_drift_alert(
        SEVERITY_RETRAIN, summary="custom message from caller"
    )
    assert alert["summary"] == "custom message from caller"
