"""Unit tests for UEPS long-horizon active-gate bypass.

Plan: reports/UEPS_GATE_FIX_PLAN_2026_05_01.md (3-AI unanimous Option B,
final SHIP-WITH-MINOR-EDITS reviewer added test 7).

Bypass surface: when UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED=1 AND
source_system=ueps AND trade_timeframe=POSITION, three short-term-calibrated
filters are skipped: raw-score-55 floor, BLOCKED_SYMBOLS, elite_grade D.
All real-safety gates remain active.
"""
from __future__ import annotations

import importlib
import os

import pytest


def _reload_gates():
    import audit_trail.quality_gates as q
    importlib.reload(q)
    return q


def _ueps_pick(**overrides):
    """Build a UEPS-shaped pick from the empirical dashboard data."""
    base = {
        "id": "test_ueps_pick",
        "symbol": "META",
        "source_system": "ueps",
        "strategy": "magic_formula_x_piotroski_x_acquirers",
        "asset_class": "EQUITY",
        "direction": "LONG",
        "entry_price": 250.0,
        "take_profit": 270.0,
        "stop_loss": 238.0,
        "score": 19,
        "confidence": 0.74,
        "trust_score": 3,
        "trust_tier": "RELIABLE",
        "status": "OPEN",
        "trade_timeframe": "POSITION",
        "elite_grade": "B",
        "wf_verdict": None,
    }
    base.update(overrides)
    return base


@pytest.fixture(autouse=True)
def _restore_env(monkeypatch):
    monkeypatch.delenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", raising=False)
    yield


# ── Test 1 — Default-OFF safety: current behavior preserved ────────────────
def test_default_off_blocks_low_score_ueps(monkeypatch):
    monkeypatch.delenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", raising=False)
    q = _reload_gates()
    pick = _ueps_pick(symbol="META", score=19)
    assert q.passes_active_gate(pick) is False


# ── Test 2 — Flag ON skips raw-score floor for UEPS POSITION ──────────────
def test_flag_on_bypasses_score_floor(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    pick = _ueps_pick(symbol="META", score=19)
    assert q.passes_active_gate(pick) is True


# ── Test 3 — Flag ON skips BLOCKED_SYMBOLS for UEPS, not for others ───────
def test_flag_on_bypasses_blocked_symbols_only_for_ueps(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    # NVDA is in BLOCKED_SYMBOLS
    assert "NVDA" in q.BLOCKED_SYMBOLS
    ueps_nvda = _ueps_pick(symbol="NVDA", score=70, elite_grade="A")
    assert q.passes_active_gate(ueps_nvda) is True
    non_ueps_nvda = _ueps_pick(
        symbol="NVDA",
        score=70,
        elite_grade="A",
        source_system="kimi_riseoftheclaw",
    )
    assert q.passes_active_gate(non_ueps_nvda) is False


# ── Test 4 — Flag ON skips elite_grade=D for UEPS only ────────────────────
def test_flag_on_bypasses_elite_grade_d(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    pick = _ueps_pick(symbol="IBM", score=70, elite_grade="D")
    assert q.passes_active_gate(pick) is True
    # Grade F still hard-blocked (no exemption)
    pick_f = _ueps_pick(symbol="IBM", score=70, elite_grade="F")
    assert q.passes_active_gate(pick_f) is False


# ── Test 5 — Non-UEPS sources unaffected by the flag ──────────────────────
def test_non_ueps_unaffected_by_flag(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    # kimi POSITION pick with score=19 must still be rejected
    other = _ueps_pick(
        symbol="META",
        score=19,
        source_system="kimi_riseoftheclaw",
    )
    # kimi is in _NC_SCORE_EXEMPT_SOURCES so it bypasses 55-floor too,
    # but is still subject to the universal 40-floor; score=19 must reject.
    assert q.passes_active_gate(other) is False


# ── Test 6 — Status-closed real-safety gate still blocks UEPS ─────────────
def test_status_closed_still_blocks(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    pick = _ueps_pick(symbol="GOOGL", score=70, status="SL_HIT")
    assert q.passes_active_gate(pick) is False


# ── Test 7 — Forward-WR floor still enforced under bypass (final-review) ──
def test_forward_wr_floor_still_enforced_under_bypass(monkeypatch):
    """When UEPS picks accumulate >=20 closed trades, the forward-WR floor
    must still hard-reject sub-edge cohorts. The bypass only skips three
    short-term-calibrated filters; it must NOT skip realized-evidence gates.
    """
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    # Synthesize a UEPS pick with enough forward trades and a sub-edge WR.
    pick = _ueps_pick(
        symbol="MSFT",
        score=70,
        elite_grade="A",
        forward_wr=0.20,           # 20% WR — well below non-crypto floor
        forward_trades=50,         # >= ACTIVE_NON_CRYPTO_MIN_FORWARD_TRADES (20)
        strat_fwd_wr=0.20,
        strat_fwd_trades=50,
    )
    assert q.passes_active_gate(pick) is False


# ── TF-guard: bypass only fires for trade_timeframe=POSITION ──────────────
def test_bypass_only_applies_to_position_timeframe(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    # UEPS pick with INTRADAY tf — should NOT bypass
    pick = _ueps_pick(symbol="META", score=19, trade_timeframe="INTRADAY")
    assert q.passes_active_gate(pick) is False


# ── Helper invariants (defense-in-depth) ──────────────────────────────────
def test_helper_returns_false_when_flag_unset(monkeypatch):
    monkeypatch.delenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", raising=False)
    q = _reload_gates()
    pick = _ueps_pick()
    assert q._ueps_long_horizon_bypass_active(pick) is False


def test_helper_returns_true_when_all_conditions_met(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    pick = _ueps_pick()
    assert q._ueps_long_horizon_bypass_active(pick) is True


def test_helper_rejects_non_ueps_source(monkeypatch):
    monkeypatch.setenv("UEPS_LONG_HORIZON_GATE_BYPASS_ENABLED", "1")
    q = _reload_gates()
    pick = _ueps_pick(source_system="kimi_riseoftheclaw")
    assert q._ueps_long_horizon_bypass_active(pick) is False
