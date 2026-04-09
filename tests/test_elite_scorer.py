from alpha_engine.elite_scorer import compute_elite_score


def test_compute_elite_score_handles_multi_asset_copy_pick_without_name_error() -> None:
    pick = {
        "id": "multi_asset_futures_momentum::SI=F::2026-04-08_2321",
        "strategy": "futures_momentum",
        "symbol": "SI=F",
        "category": "commodity",
        "direction": "SHORT",
        "entry_price": 73.754997,
        "take_profit": 70.067247,
        "stop_loss": 75.967647,
        "confidence": 0.75,
        "ml_score": 0.75,
        "risk_reward": 1.67,
        "status": "OPEN",
        "source_system": "multi_asset_copytrader",
        "forward_test_only": True,
        "asset_class": "FUTURES",
        "forward_trades": 0,
        "forward_wr": 0.0,
    }

    result = compute_elite_score(pick, monte_carlo_results={}, strategy_perf={}, copy_trader_scorebook={})

    assert "elite_score" in result
    assert isinstance(result["elite_breakdown"], dict)
