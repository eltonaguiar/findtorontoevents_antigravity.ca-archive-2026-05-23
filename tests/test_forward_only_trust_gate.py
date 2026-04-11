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


def test_a_exception_boundary_fwd_trades_24_with_explicit_low_wilson():
    # 24 trades is below A-exception floor of 25 → falls back to Gate B-alt.
    # Window 20 < 30 fails Gate B-alt. To prove the boundary, explicitly set
    # wilson_lower below the Wilson-exceptional floor so that path also fails.
    s = _stats(24, 0.65, 1.8, 0.10, window_days=20)
    s["fwd_wr_wilson_lower_95"] = 0.55  # explicitly below 0.65 wilson-exceptional floor
    assert classify_strategy(s) != TrustTier.PROVEN


def test_wilson_exceptional_promotes_when_window_unavailable():
    # 2026-04-11 Wilson-exceptional path: a strategy with no window data
    # but Wilson lower 0.72 + n=16 + PF 35 + DD 1.6% (real fingerprint of
    # st_fear_greed_contrarian on the live ledger) MUST graduate to PROVEN.
    # The Wilson floor is the statistical safety net replacing the window check.
    s = {
        "fwd_trades": 16,
        "fwd_wr": 0.938,
        "fwd_wr_wilson_lower_95": 0.717,
        "fwd_pf": 35.17,
        "fwd_max_dd": 0.016,
        "fwd_window_days": 0,  # upstream source bug — all picks share closed_at
        "fwd_halves_stable": True,
    }
    assert classify_strategy(s) == TrustTier.PROVEN


def test_wilson_exceptional_rejects_unstable_halves():
    # Even with strong Wilson, halves drift > 15pp must reject
    s = {
        "fwd_trades": 16,
        "fwd_wr": 0.938,
        "fwd_wr_wilson_lower_95": 0.717,
        "fwd_pf": 35.17,
        "fwd_max_dd": 0.016,
        "fwd_window_days": 0,
        "fwd_halves_stable": False,  # decay flag
    }
    assert classify_strategy(s) != TrustTier.PROVEN


def test_missing_window_days_treated_as_zero_with_low_wilson():
    # No window field AND no Wilson field → wilson floor falls back to raw WR
    # 0.6, which is below the Wilson-exceptional 0.65 floor, so this still fails
    s = {"fwd_trades": 50, "fwd_wr": 0.6, "fwd_pf": 1.8, "fwd_max_dd": 0.1}
    assert classify_strategy(s) != TrustTier.PROVEN  # window AND Wilson both fail


def test_pf_sentinel_999_treated_as_proven_eligible():
    # A strategy with zero losses (PF = 999 sentinel) should still pass PF checks
    s = _stats(20, 0.95, 999.0, 0.05, window_days=45)
    assert classify_strategy(s) == TrustTier.PROVEN
