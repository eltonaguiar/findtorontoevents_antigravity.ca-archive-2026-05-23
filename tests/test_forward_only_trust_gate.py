"""Tests for the forward-only trust gate (Gate B-alt + A-exception)."""
import pytest
from audit_trail.forward_only_trust_gate import (
    classify_strategy,
    TrustTier,
)


def _stats(trades: int, wr: float, pf: float, dd: float, window_days: int = 45) -> dict:
    return {
        "fwd_trades": trades,
        "fwd_wr": wr,
        "fwd_pf": pf,
        "fwd_max_dd": dd,
        "fwd_window_days": window_days,
    }


def test_unknown_under_5_trades():
    assert classify_strategy(_stats(4, 0.9, 3.0, 0.05)) == TrustTier.UNKNOWN


def test_monitor_at_3_trades_any_wr():
    s = {"fwd_trades": 3, "fwd_wr": 0.0, "fwd_pf": 0.5, "fwd_max_dd": 0.1, "fwd_window_days": 10}
    assert classify_strategy(s) == TrustTier.MONITOR


def test_watch_at_5_trades_wr_45():
    assert classify_strategy(_stats(5, 0.45, 1.1, 0.1)) == TrustTier.WATCH


def test_proven_via_gate_b_alt():
    # 15 trades, 52% wr, 1.3 pf, 15% dd, 30 days — exactly at threshold
    assert classify_strategy(_stats(15, 0.52, 1.3, 0.15, window_days=30)) == TrustTier.PROVEN


def test_proven_via_gate_b_alt_above_threshold():
    assert classify_strategy(_stats(50, 0.6, 1.8, 0.1, window_days=90)) == TrustTier.PROVEN


def test_proven_via_a_exception_forward_only_exceptional():
    # 25 trades, 65% wr, 1.8 pf, 10% dd — A-exception exactly
    assert classify_strategy(_stats(25, 0.65, 1.8, 0.10, window_days=20)) == TrustTier.PROVEN


def test_avoid_at_5_trades_wr_below_35():
    assert classify_strategy(_stats(5, 0.20, 0.5, 0.3)) == TrustTier.AVOID


def test_gate_b_alt_fails_on_short_window():
    # 50 trades but window < 30 days — flash winner, not stable
    assert classify_strategy(_stats(50, 0.6, 1.8, 0.1, window_days=10)) != TrustTier.PROVEN


def test_gate_b_alt_fails_on_high_dd():
    assert classify_strategy(_stats(50, 0.6, 1.8, 0.20, window_days=90)) != TrustTier.PROVEN


def test_a_exception_boundary_fwd_trades_24():
    # 24 trades is below A-exception floor of 25 → falls back to Gate B-alt
    s = _stats(24, 0.65, 1.8, 0.10, window_days=20)
    # 24 trades passes Gate B-alt (15) but window is only 20 (< 30) → not PROVEN
    assert classify_strategy(s) != TrustTier.PROVEN


def test_missing_window_days_treated_as_zero():
    s = {"fwd_trades": 50, "fwd_wr": 0.6, "fwd_pf": 1.8, "fwd_max_dd": 0.1}
    assert classify_strategy(s) != TrustTier.PROVEN  # no window = fail Gate B-alt


def test_pf_sentinel_999_treated_as_proven_eligible():
    # A strategy with zero losses (PF = 999 sentinel) should still pass PF checks
    s = _stats(20, 0.95, 999.0, 0.05, window_days=45)
    assert classify_strategy(s) == TrustTier.PROVEN
