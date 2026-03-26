from __future__ import annotations

from audit_trail import dashboard_generator


def test_normalize_pick_backfills_pm_vetted_badge_and_trader_label() -> None:
    raw = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 100000.0,
        "take_profit": 102500.0,
        "stop_loss": 98500.0,
        "confidence": 0.88,
        "strategy": "copy_pm_justdance",
        "signal_origin": "vetted_wallet_copy",
        "trader_name": "justdance",
    }

    norm = dashboard_generator._normalize_pick(raw, "pm_whale_signals", "OPEN")

    assert norm["source_system"] == "pm_whale_signals"
    assert norm["type_label"] == "🔮 PM Vetted"
    assert norm["trader_label"] == "justdance"


def test_normalize_pick_backfills_pm_whale_badge_from_whale_data() -> None:
    raw = {
        "symbol": "ETHUSDT",
        "direction": "SHORT",
        "entry_price": 2500.0,
        "take_profit": 2400.0,
        "stop_loss": 2550.0,
        "confidence": 0.77,
        "strategy": "pm_whale_0xeee92f",
        "signal_origin": "direct_position_inference",
        "whale_data": {
            "username": "ComTruise",
            "wallet": "0x1234567890abcdef1234567890abcdef12345678",
        },
    }

    norm = dashboard_generator._normalize_pick(raw, "pm_whale_signals", "OPEN")

    assert norm["type_label"] == "🔮 PM Whale"
    assert norm["trader_label"] == "ComTruise"


def test_normalize_pick_backfills_pm_kalshi_badge() -> None:
    raw = {
        "symbol": "BTCUSDT",
        "direction": "SHORT",
        "entry_price": 68000.0,
        "take_profit": 66300.0,
        "stop_loss": 69020.0,
        "confidence": 0.72,
        "strategy": "kalshi_mtf_consensus",
        "source_system": "kalshi_signal_agent",
    }

    norm = dashboard_generator._normalize_pick(raw, "pm_kalshi_signals", "OPEN")

    assert norm["type_label"] == "🔮 PM Kalshi"
