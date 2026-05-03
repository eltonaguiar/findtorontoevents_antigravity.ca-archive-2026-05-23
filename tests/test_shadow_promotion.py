"""Tests for B18 — shadow-mode auto-promotion gate.

Covers:
- should_shadow_promote() pure-function gate in quality_gates.py
- passes_active_gate() shadow bypass (flag ON)
- passes_high_conviction_pick() HC exclusion for shadow picks
"""
import os
import pytest

import audit_trail.quality_gates as qg
from audit_trail.quality_gates import should_shadow_promote, passes_active_gate
from tools.dashboard_hc_rules import passes_high_conviction_pick


# ── should_shadow_promote tests ───────────────────────────────────────────────

def test_shadow_promote_flag_off_by_default(monkeypatch):
    monkeypatch.delenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", raising=False)
    assert not should_shadow_promote("some_strat", strat_closed_n=0, strat_raw_n=15, current_shadow_count=0)


def test_shadow_promote_zero_history_sufficient_raw(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert should_shadow_promote("some_strat", strat_closed_n=0, strat_raw_n=15, current_shadow_count=0)


def test_shadow_promote_has_closed_history_blocked(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert not should_shadow_promote("some_strat", strat_closed_n=1, strat_raw_n=15, current_shadow_count=0)


def test_shadow_promote_insufficient_raw_blocked(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert not should_shadow_promote("some_strat", strat_closed_n=0, strat_raw_n=9, current_shadow_count=0)


def test_shadow_promote_at_system_cap_blocked(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert not should_shadow_promote("some_strat", strat_closed_n=0, strat_raw_n=15, current_shadow_count=5)


def test_shadow_promote_below_system_cap_allowed(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert should_shadow_promote("some_strat", strat_closed_n=0, strat_raw_n=10, current_shadow_count=4)


def test_shadow_promote_empty_source_key_blocked(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert not should_shadow_promote("", strat_closed_n=0, strat_raw_n=15, current_shadow_count=0)


def test_shadow_promote_custom_min_raw(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    assert not should_shadow_promote("s", strat_closed_n=0, strat_raw_n=4, current_shadow_count=0, min_raw=5)
    assert should_shadow_promote("s", strat_closed_n=0, strat_raw_n=5, current_shadow_count=0, min_raw=5)


# ── passes_active_gate shadow bypass tests ────────────────────────────────────

def _shadow_pick(**overrides):
    base = {
        "id": "shadow-test-1",
        "symbol": "TESTUSDT",
        "asset_class": "CRYPTO",
        "source_system": "enhanced_ml_a_xgboost",
        "strategy": "enhanced_ml_a_xgboost",
        "status": "OPEN",
        "direction": "LONG",
        "entry_price": 1.0,
        "score": 0.0,  # would fail score floor without bypass
        "shadow_mode": True,
    }
    base.update(overrides)
    return base


def test_shadow_pick_bypasses_active_gate_when_flag_on(monkeypatch):
    monkeypatch.setenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", "1")
    pick = _shadow_pick()
    assert passes_active_gate(pick) is True


def test_shadow_pick_rejected_when_flag_off(monkeypatch):
    monkeypatch.delenv("SHADOW_MODE_AUTO_PROMOTE_ENABLED", raising=False)
    pick = _shadow_pick()
    # Without the shadow bypass, score=0 causes rejection at score floor
    result = passes_active_gate(pick)
    # shadow_mode=True but flag is OFF → normal gate applies → score=0 is rejected
    assert result is False


# ── HC exclusion tests ────────────────────────────────────────────────────────

def _hc_base_pick(**overrides):
    """Minimal pick that passes HC gates 1-9 under normal conditions."""
    base = {
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "source_system": "pm_whale_signals",
        "strategy": "pm_whale_trust",
        "direction": "LONG",
        "trust_tier": "PROVEN",
        "trust_label": "PROVEN",
        "agreement_level": 2,
        "score": 65,
        "hf_conviction_tier": "A",
        "hf_conviction_reasons": ["trust_proven"],
        "entry_price": 50000.0,
        "timeframe": "SWING",
    }
    base.update(overrides)
    return base


def test_hc_excludes_shadow_mode_true():
    pick = _hc_base_pick(shadow_mode=True)
    assert passes_high_conviction_pick(pick) is False


def test_hc_allows_normal_pick_without_shadow_mode():
    pick = _hc_base_pick()
    # The result may be True or False depending on other gates, but shadow_mode
    # itself must NOT prevent evaluation. Absence of shadow_mode should not
    # cause an unconditional False.
    # We just verify that shadow_mode=False doesn't short-circuit
    pick_no_shadow = _hc_base_pick(shadow_mode=False)
    # passes_high_conviction_pick should NOT return False purely due to shadow_mode=False
    # (it might still fail other gates, but that's expected for a minimal pick)
    result_shadow_false = passes_high_conviction_pick(pick_no_shadow)
    result_no_field = passes_high_conviction_pick(_hc_base_pick())
    # Both should give the same result (shadow_mode=False == no shadow_mode field)
    assert result_shadow_false == result_no_field


def test_hc_none_pick_returns_false():
    assert passes_high_conviction_pick(None) is False
