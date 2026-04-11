"""Unit tests for alpha_engine.stop_hierarchy (QUANT_FORENSIC_REVIEW §5.3/§5.4)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from alpha_engine.stop_hierarchy import (
    STOP_HIERARCHY_CONFIG,
    _normalize_asset_class,
    compute_stop_hierarchy,
    should_time_exit,
    update_trailing_stop,
)


# ---------------------------------------------------------------------------
# compute_stop_hierarchy
# ---------------------------------------------------------------------------


def test_compute_stop_hierarchy_crypto_long():
    res = compute_stop_hierarchy(
        entry_price=100.0, direction="LONG", atr=3.0, asset_class="CRYPTO"
    )
    cfg = STOP_HIERARCHY_CONFIG["CRYPTO"]
    assert res["asset_class"] == "CRYPTO"
    assert res["hard_stop"] == pytest.approx(100.0 - cfg["sl_atr_mult"] * 3.0)
    assert res["take_profit"] == pytest.approx(100.0 + cfg["tp_atr_mult"] * 3.0)
    assert res["max_hold_hours"] == 24
    assert res["trailing_activation_pct"] == pytest.approx(3.0 / 100.0)
    assert res["trailing_distance_pct"] == pytest.approx(1.5 * 3.0 / 100.0)


def test_compute_stop_hierarchy_equity_long_uses_3atr_tp():
    # Per §5.4 EQUITY uses TP=3.0*ATR / SL=2.0*ATR to absorb gaps.
    res = compute_stop_hierarchy(
        entry_price=200.0, direction="LONG", atr=2.0, asset_class="EQUITY"
    )
    assert res["asset_class"] == "EQUITY"
    assert res["take_profit"] == pytest.approx(200.0 + 3.0 * 2.0)
    assert res["hard_stop"] == pytest.approx(200.0 - 2.0 * 2.0)
    assert res["max_hold_hours"] == 168


def test_compute_stop_hierarchy_futures_returns_blocked():
    res = compute_stop_hierarchy(
        entry_price=5000.0, direction="LONG", atr=10.0, asset_class="FUTURES"
    )
    assert res["status"] == "BLOCKED"
    assert "FUTURES" in res["reason"]
    assert "hard_stop" not in res


def test_compute_stop_hierarchy_etf_returns_paused():
    res = compute_stop_hierarchy(
        entry_price=400.0, direction="LONG", atr=5.0, asset_class="ETF"
    )
    assert res["status"] == "PAUSED"
    assert "ETF" in res["reason"]
    assert "take_profit" not in res


# ---------------------------------------------------------------------------
# update_trailing_stop
# ---------------------------------------------------------------------------


def test_update_trailing_stop_no_activation_below_threshold():
    # CRYPTO: activation at 1.0 * ATR favourable. ATR=3, entry=100,
    # so activation requires price >= 103. At 102 we are still unarmed.
    trail = update_trailing_stop(
        current_price=102.0,
        entry_price=100.0,
        direction="LONG",
        atr=3.0,
        current_trail=None,
        asset_class="CRYPTO",
    )
    assert trail is None


def test_update_trailing_stop_activates_at_1atr_profit():
    # At exactly +1 ATR favourable the trail arms.
    # New trail = 103 - 1.5 * 3 = 98.5
    trail = update_trailing_stop(
        current_price=103.0,
        entry_price=100.0,
        direction="LONG",
        atr=3.0,
        current_trail=None,
        asset_class="CRYPTO",
    )
    assert trail == pytest.approx(98.5)


def test_update_trailing_stop_only_moves_favorable():
    # Start with an armed trail at 98.5, then price dips to 103.5 (still
    # above activation). Proposed would be 103.5 - 4.5 = 99.0, but trail
    # should NOT regress if we already had 99.5 locked in.
    armed = update_trailing_stop(
        current_price=106.0,
        entry_price=100.0,
        direction="LONG",
        atr=3.0,
        current_trail=None,
        asset_class="CRYPTO",
    )
    # At 106: proposed = 106 - 4.5 = 101.5
    assert armed == pytest.approx(101.5)

    # Price pulls back to 104; proposed = 104 - 4.5 = 99.5; should NOT
    # regress from 101.5.
    held = update_trailing_stop(
        current_price=104.0,
        entry_price=100.0,
        direction="LONG",
        atr=3.0,
        current_trail=armed,
        asset_class="CRYPTO",
    )
    assert held == pytest.approx(101.5)

    # And a SHORT mirror: the trail only moves DOWN.
    short_armed = update_trailing_stop(
        current_price=94.0,
        entry_price=100.0,
        direction="SHORT",
        atr=3.0,
        current_trail=None,
        asset_class="CRYPTO",
    )
    # proposed = 94 + 4.5 = 98.5
    assert short_armed == pytest.approx(98.5)
    short_held = update_trailing_stop(
        current_price=96.0,
        entry_price=100.0,
        direction="SHORT",
        atr=3.0,
        current_trail=short_armed,
        asset_class="CRYPTO",
    )
    # proposed = 96 + 4.5 = 100.5; worse than 98.5, so held.
    assert short_held == pytest.approx(98.5)


# ---------------------------------------------------------------------------
# should_time_exit
# ---------------------------------------------------------------------------


def test_should_time_exit_crypto_after_24h():
    now = datetime(2026, 4, 11, 12, 0, 0, tzinfo=timezone.utc)
    opened = (now - timedelta(hours=25)).isoformat()
    assert should_time_exit(opened, "CRYPTO", now=now) is True


def test_should_time_exit_crypto_before_24h():
    now = datetime(2026, 4, 11, 12, 0, 0, tzinfo=timezone.utc)
    opened = (now - timedelta(hours=5)).isoformat()
    assert should_time_exit(opened, "CRYPTO", now=now) is False


# ---------------------------------------------------------------------------
# _normalize_asset_class
# ---------------------------------------------------------------------------


def test_normalize_asset_class_forex_scalp_vs_swing():
    assert _normalize_asset_class("forex", "1h") == "FOREX_SCALP"
    assert _normalize_asset_class("forex", "15m") == "FOREX_SCALP"
    assert _normalize_asset_class("forex", None) == "FOREX_SCALP"
    assert _normalize_asset_class("FX", "1d") == "FOREX_SWING"
    assert _normalize_asset_class("forex", "4h") == "FOREX_SWING"
    assert _normalize_asset_class("forex", "1w") == "FOREX_SWING"
    # sanity on the other aliases
    assert _normalize_asset_class("stocks") == "EQUITY"
    assert _normalize_asset_class("micro_futures") == "FUTURES"
