"""Tests for audit_trail.closed_picks_hygiene."""
from __future__ import annotations

import pytest

from audit_trail.closed_picks_hygiene import (
    dedupe_picks_by_fingerprint,
    drop_fixed_exit_strategies,
    is_maticusdt_ghost,
    normalize_pnl_units,
)


def _pick(**kwargs):
    base = {
        "symbol": "BTCUSDT",
        "entry_price": 100.0,
        "exit_price": 102.0,
        "pnl_pct": 0.02,
        "exit_reason": "tp",
    }
    base.update(kwargs)
    return base


def test_dedup_keeps_unique_picks():
    picks = [
        _pick(symbol="BTCUSDT"),
        _pick(symbol="ETHUSDT"),
        _pick(symbol="SOLUSDT"),
    ]
    out, dropped = dedupe_picks_by_fingerprint(picks)
    assert len(out) == 3
    assert dropped == 0


def test_dedup_drops_exact_duplicates():
    picks = [_pick(symbol="BTCUSDT") for _ in range(10)]
    out, dropped = dedupe_picks_by_fingerprint(picks)
    assert len(out) == 1
    assert dropped == 9


def test_dedup_catches_maticusdt_pattern():
    ghost = _pick(symbol="MATICUSDT", entry_price=0.3794, exit_price=0.3794,
                  pnl_pct=-0.15, exit_reason="TIME_EXIT")
    picks = [ghost] * 635 + [_pick(symbol="RENDERUSDT")]
    out, dropped = dedupe_picks_by_fingerprint(picks)
    assert len(out) == 2
    assert dropped == 634


def test_dedup_catches_fetusdt_winner_ghost():
    # The +58% TP-hit duplicate pattern
    ghost = _pick(symbol="FETUSDT", entry_price=0.1586, exit_price=0.2508,
                  pnl_pct=0.5813, exit_reason="tp_hit")
    picks = [ghost] * 10
    out, dropped = dedupe_picks_by_fingerprint(picks)
    assert len(out) == 1
    assert dropped == 9


def test_dedup_distinguishes_different_entry_prices():
    # Two BTC entries at different prices should BOTH survive even if they
    # share the same exit and pnl.
    a = _pick(entry_price=65000.0, exit_price=66000.0, pnl_pct=0.015)
    b = _pick(entry_price=65500.0, exit_price=66000.0, pnl_pct=0.015)
    out, dropped = dedupe_picks_by_fingerprint([a, b])
    assert len(out) == 2
    assert dropped == 0


def test_dedup_ignores_missing_fingerprint_fields():
    # Row with unparseable fields is kept as-is
    bad = {"symbol": "X", "entry_price": "not-a-number", "exit_price": 1, "pnl_pct": 0}
    good = _pick(symbol="BTCUSDT")
    out, dropped = dedupe_picks_by_fingerprint([bad, good])
    assert len(out) == 2
    assert dropped == 0


def test_maticusdt_ghost_exact_match():
    ghost = {
        "symbol": "MATICUSDT",
        "entry_price": 0.3794,
        "exit_price": 0.3794,
        "pnl_pct": -0.15,
        "exit_reason": "TIME_EXIT",
        "direction": "BUY",
    }
    assert is_maticusdt_ghost(ghost) is True


def test_maticusdt_ghost_wrong_pnl():
    not_ghost = {
        "symbol": "MATICUSDT",
        "entry_price": 0.3794,
        "exit_price": 0.3794,
        "pnl_pct": -0.10,  # different
        "exit_reason": "TIME_EXIT",
    }
    assert is_maticusdt_ghost(not_ghost) is False


def test_maticusdt_ghost_wrong_reason():
    not_ghost = {
        "symbol": "MATICUSDT",
        "entry_price": 0.3794,
        "exit_price": 0.3794,
        "pnl_pct": -0.15,
        "exit_reason": "sl_hit",
    }
    assert is_maticusdt_ghost(not_ghost) is False


def test_drop_fixed_exit_catches_trxusdt_pattern():
    """15 TRX picks with varying entries but identical exit=0.06697."""
    picks = []
    for i in range(15):
        picks.append({
            "strategy": "ml_enhanced_TRXUSDT_1d_B_lightgbm",
            "symbol": "TRXUSDT",
            "entry_price": 0.31 + i * 0.0001,
            "exit_price": 0.06697,
            "pnl_pct": -0.787,
            "exit_reason": "SL_HIT",
        })
    # Add one clean pick
    picks.append({
        "strategy": "clean_strategy",
        "symbol": "BTCUSDT",
        "entry_price": 65000.0,
        "exit_price": 66000.0,
        "pnl_pct": 0.015,
        "exit_reason": "tp",
    })
    out, dropped = drop_fixed_exit_strategies(picks)
    assert dropped == 15
    assert len(out) == 1
    assert out[0]["strategy"] == "clean_strategy"


def test_drop_fixed_exit_ignores_small_groups():
    """A 5-pick group with identical exits is not dropped (below threshold)."""
    picks = [
        {"strategy": "s", "symbol": "X", "entry_price": 1.0 + i * 0.01,
         "exit_price": 0.5, "pnl_pct": -0.5}
        for i in range(5)
    ]
    out, dropped = drop_fixed_exit_strategies(picks, min_group_size=10)
    assert dropped == 0
    assert len(out) == 5


def test_drop_fixed_exit_ignores_varied_exits():
    """A 15-pick group with varied exits is kept."""
    picks = [
        {"strategy": "s", "symbol": "X", "entry_price": 1.0 + i * 0.01,
         "exit_price": 1.0 + i * 0.005, "pnl_pct": 0.005}
        for i in range(15)
    ]
    out, dropped = drop_fixed_exit_strategies(picks)
    assert dropped == 0
    assert len(out) == 15


def test_normalize_pnl_percent_form_to_fraction():
    """|stored| > 1.0 means percent form — divide by 100."""
    picks = [{"symbol": "BTC", "pnl_pct": 10.0}]
    out, n = normalize_pnl_units(picks)
    assert n == 1
    assert out[0]["pnl_pct"] == 0.1
    assert out[0]["pnl_pct_raw"] == 10.0


def test_normalize_pnl_leaves_fraction_form_alone():
    """|stored| <= 1.0 means fraction form (possibly including fees) — untouched."""
    picks = [{"symbol": "BTC", "pnl_pct": 0.1}]
    out, n = normalize_pnl_units(picks)
    assert n == 0
    assert out[0]["pnl_pct"] == 0.1


def test_normalize_pnl_handles_negative_percent():
    picks = [{"symbol": "BTC", "pnl_pct": -2.5}]  # −250% fraction = impossible, so percent form
    out, n = normalize_pnl_units(picks)
    assert n == 1
    assert out[0]["pnl_pct"] == -0.025


def test_normalize_pnl_boundary_exactly_one():
    """|stored| == 1.0 is ambiguous — treat as fraction (100% gain/loss)."""
    picks = [{"symbol": "BTC", "pnl_pct": 1.0}]
    out, n = normalize_pnl_units(picks)
    assert n == 0
    assert out[0]["pnl_pct"] == 1.0


def test_normalize_pnl_zero_unchanged():
    picks = [{"symbol": "BTC", "pnl_pct": 0.0}]
    out, n = normalize_pnl_units(picks)
    assert n == 0
