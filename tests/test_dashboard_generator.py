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


def test_derive_asset_class_keeps_equity_tickers_out_of_commodity_bucket() -> None:
    assert (
        dashboard_generator._derive_asset_class(
            "COP",
            raw={"ticker": "COP"},
            source_system="goldmine_stocks",
            strategy="goldmine_1x_consensus",
        )
        == "EQUITY"
    )
    assert (
        dashboard_generator._derive_asset_class(
            "HON",
            raw={"ticker": "HON"},
            source_system="goldmine_stocks",
            strategy="goldmine_2x_consensus",
        )
        == "EQUITY"
    )


def test_derive_asset_class_keeps_crypto_pairs_out_of_commodity_bucket() -> None:
    assert (
        dashboard_generator._derive_asset_class(
            "SIGNUSDT",
            raw={},
            source_system="rapid_fire",
            strategy="macd_crossover",
        )
        == "CRYPTO"
    )


def test_derive_asset_class_keeps_explicit_futures_as_commodity() -> None:
    assert (
        dashboard_generator._derive_asset_class(
            "CL=F",
            raw={},
            source_system="multi_asset_copytrader",
            strategy="cftc_cot_commercial_signal",
        )
        == "COMMODITY"
    )


def test_normalize_pick_synthesizes_id_for_kalshi_signal() -> None:
    raw = {
        "symbol": "BTCUSDT",
        "direction": "SHORT",
        "confidence": 0.903,
        "strategy": "kalshi_mtf_consensus",
        "timestamp": "2026-03-26T16:30:35.160360+00:00",
    }

    norm = dashboard_generator._normalize_pick(raw, "pm_kalshi_signals", "OPEN")

    assert norm["id"].startswith("pm_kalshi_signals_BTCUSDT_SHORT_kalshi_mtf_consensus")
