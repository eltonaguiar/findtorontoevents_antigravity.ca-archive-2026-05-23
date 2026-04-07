"""Verified Alpha guardrails should stay conservative.

VA is not just a display cohort; crypto VA rows can bypass anti-overfit in the
Smart Picks lane, so low-sample generic rows must not be auto-promoted.
"""

from audit_trail.dashboard_generator import (
    _extract_verified_alpha_audit,
    _is_verified_alpha_pick,
)


def test_is_verified_alpha_pick_empty() -> None:
    assert _is_verified_alpha_pick({}) is False
    assert _is_verified_alpha_pick({"source_system": "unknown"}) is False


def test_extract_verified_alpha_audit_optional() -> None:
    pick = {"forward_wr": 0.62, "forward_trades": 12}
    meta = _extract_verified_alpha_audit(pick)
    assert meta is None or isinstance(meta, dict)


def test_verified_alpha_keeps_prediction_market_provenance() -> None:
    pick = {
        "source_system": "pm_whale_signals",
        "strategy": "copy_pm_elpolloloco",
        "forward_wr": 0.51,
        "forward_trades": 4,
    }
    assert _is_verified_alpha_pick(pick) is True


def test_verified_alpha_rejects_generic_low_sample_forward_edge() -> None:
    pick = {
        "source_system": "super_signals",
        "strategy": "super_signal_trend",
        "forward_wr": 0.56,
        "forward_trades": 5,
        "score": 92,
        "trust_score": 7,
    }
    assert _is_verified_alpha_pick(pick) is False


def test_verified_alpha_requires_stronger_generic_evidence() -> None:
    pick = {
        "source_system": "alpha_engine",
        "strategy": "some_audited_strategy",
        "forward_wr": 0.64,
        "forward_trades": 18,
        "wf_p_value": 0.03,
    }
    assert _is_verified_alpha_pick(pick) is True
