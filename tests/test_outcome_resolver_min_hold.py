"""Tests for min_hold_protect gate in alpha_engine.outcome_resolver.

Case study (2026-04-13 cross-account paper-trading audit):
  - BINANCE:LINKUSDT LONG fill 8.82 -> +6.24% at 9.37 (held) vs early-close losses
  - NYMEX:MCL1!     LONG fill 95.92 -> +6.33% at 101.99 (held) vs early-close loss

The gate must:
  * HOLD when the position is in profit and inside MIN_HOLD_HOURS
  * RELEASE when the position is in loss (do NOT trap losers)
  * RELEASE when the position is past MIN_HOLD_HOURS (let normal logic fire)
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

# Ensure repo root is importable.
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from alpha_engine.outcome_resolver import MIN_HOLD_HOURS, min_hold_protect


def _pick(hours_ago: float) -> dict:
    """Build a minimal pick whose entry_time is `hours_ago` hours in the past."""
    entry_dt = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return {
        "symbol": "BINANCE:LINKUSDT",
        "direction": "LONG",
        "entry_price": 8.82,
        "entry_time": entry_dt.isoformat(),
    }


def test_min_hold_constant_is_eight_hours():
    assert MIN_HOLD_HOURS == 8


def test_in_profit_and_young_holds():
    """+6.24% LINK at 2h since entry -> hold (mirrors the held LINK account)."""
    pick = _pick(hours_ago=2.0)
    assert min_hold_protect(pick, {"pnl_pct": 0.0624}) is True


def test_in_profit_but_old_releases():
    """+6.24% at 12h since entry -> release; old enough for normal close path."""
    pick = _pick(hours_ago=12.0)
    assert min_hold_protect(pick, {"pnl_pct": 0.0624}) is False


def test_in_loss_and_young_releases():
    """-1.7% at 2h since entry -> release; do NOT trap losers."""
    pick = _pick(hours_ago=2.0)
    assert min_hold_protect(pick, {"pnl_pct": -0.017}) is False


def test_first_4h_not_green_releases():
    """Even in profit + young, if first 4h candle was decidedly red -> release."""
    pick = _pick(hours_ago=2.0)
    assert (
        min_hold_protect(pick, {"pnl_pct": 0.0624, "first_4h_green": False})
        is False
    )


def test_missing_entry_timestamp_releases():
    """No entry timestamp -> we cannot reason about age -> release (no orphans)."""
    pick = {
        "symbol": "BINANCE:LINKUSDT",
        "direction": "LONG",
        "entry_price": 8.82,
    }
    assert min_hold_protect(pick, {"pnl_pct": 0.0624}) is False


if __name__ == "__main__":
    test_min_hold_constant_is_eight_hours()
    test_in_profit_and_young_holds()
    test_in_profit_but_old_releases()
    test_in_loss_and_young_releases()
    test_first_4h_not_green_releases()
    test_missing_entry_timestamp_releases()
    print("ALL TESTS PASSED")
