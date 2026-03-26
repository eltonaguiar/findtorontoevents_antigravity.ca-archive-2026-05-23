from __future__ import annotations

from audit_trail import universal_pick_resolver


def test_snapshot_prediction_market_entry_populates_long_levels() -> None:
    pick = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 0.0,
        "take_profit": 0.0,
        "stop_loss": 0.0,
        "strategy": "pm_momentum_detector",
        "source_system": "pm_momentum_signals",
    }

    snapped = universal_pick_resolver._snapshot_prediction_market_entry(pick, 68000.0)

    assert snapped is True
    assert pick["entry_price"] == 68000.0
    assert pick["take_profit"] == 69700.0
    assert pick["stop_loss"] == 66980.0


def test_is_prediction_market_pick_detects_kalshi_rows() -> None:
    pick = {
        "strategy": "kalshi_mtf_consensus",
        "source_system": "pm_kalshi_signals",
    }

    assert universal_pick_resolver._is_prediction_market_pick("pm_kalshi_signals", pick) is True
