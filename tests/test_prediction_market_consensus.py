from __future__ import annotations

from alpha_engine import prediction_market_consensus as pmc


def test_aggregate_signals_preserves_wallet_audit_metadata_in_consensus_pick() -> None:
    wallet_picks = [
        {
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "confidence": 0.91,
            "strategy": "copy_pm_wallet_one",
            "source_system": "copy_trader_polymarket",
            "history_wr_bayes": 0.81,
            "history_trades": 12,
            "forward_wr": 0.78,
            "forward_trades": 9,
            "trader_label": "wallet_one",
            "entry_price": 2500.0,
            "take_profit": 2580.0,
            "stop_loss": 2460.0,
        }
    ]
    reverse_picks = [
        {
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "confidence": 0.84,
            "strategy": "polymarket_prediction",
            "source_system": "polymarket_prediction",
            "entry_price": 2500.0,
            "take_profit": 2580.0,
            "stop_loss": 2460.0,
        }
    ]

    picks = pmc.aggregate_signals(wallet_picks, reverse_picks, [])

    assert len(picks) == 1
    pick = picks[0]
    assert pick["strategy"] == "prediction_market_consensus"
    assert pick["type_label"] == "🔮 PM Consensus"
    assert pick["trader_label"] == "wallet_one"
    assert pick["source_count"] == 2
    assert pick["history_wr_bayes"] == 0.81
    assert pick["history_trades"] == 12
    assert pick["forward_wr"] == 0.78
    assert pick["forward_trades"] == 9
    assert pick["source_systems"] == ["copy_trader_polymarket", "polymarket_prediction"]
