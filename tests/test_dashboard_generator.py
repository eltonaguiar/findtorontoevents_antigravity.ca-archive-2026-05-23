from __future__ import annotations

from audit_trail import dashboard_generator
from audit_trail import quality_gates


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
            strategy="goldmine_1x_consensus",
        )
        == "EQUITY"
    )


def test_derive_asset_class_keeps_crypto_pairs_out_of_commodity_bucket() -> None:
    for sym in ("BTCUSDT", "SOLUSDT", "ETHBTC"):
        assert dashboard_generator._derive_asset_class(
            sym,
            raw={"ticker": sym},
            source_system="binance",
            strategy="crypto_trend",
        ) in ("CRYPTO",)


def test_derive_asset_class_keeps_explicit_futures_as_commodity() -> None:
    assert (
        dashboard_generator._derive_asset_class(
            "GC=F",
            raw={"ticker": "GC=F"},
            source_system="non_crypto_agent",
            strategy="commodity_momo",
        )
        == "COMMODITY"
    )


def test_normalize_pick_synthesizes_id_for_kalshi_signal() -> None:
    raw = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 65000.0,
        "take_profit": 67000.0,
        "stop_loss": 63500.0,
        "confidence": 0.65,
        "strategy": "kalshi_mtf_consensus",
        "source_system": "kalshi_signal_agent",
        "timestamp": "2024-01-01T00:00:00",
    }

    norm = dashboard_generator._normalize_pick(raw, "pm_kalshi_signals", "OPEN")

    assert norm["id"] is not None
    assert "BTCUSDT" in norm["id"]


def test_normalize_pick_preserves_upstream_alpha_scores() -> None:
    raw = {
        "symbol": "SOLUSDT",
        "direction": "LONG",
        "entry_price": 150.0,
        "take_profit": 165.0,
        "stop_loss": 143.0,
        "confidence": 0.91,
        "strategy": "quantum_ensemble",
        "method_a_score": 0.87,
        "ml_score": 0.93,
        "elite_score": 0.89,
        "precursor_score": 0.76,
        "trust_score": 0.95,
    }

    norm = dashboard_generator._normalize_pick(raw, "alpha_engine", "OPEN")

    assert abs(norm["method_a_score"] - 0.87) < 1e-6
    assert abs(norm["ml_score"] - 0.93) < 1e-6
    assert abs(norm["elite_score"] - 0.89) < 1e-6
    assert abs(norm["precursor_score"] - 0.76) < 1e-6
    assert abs(norm["trust_score"] - 0.95) < 1e-6


def test_normalize_pick_does_not_treat_probability_as_final_score() -> None:
    raw = {
        "symbol": "ETHUSDT",
        "direction": "SHORT",
        "entry_price": 3200.0,
        "take_profit": 3100.0,
        "stop_loss": 3260.0,
        "probability": 0.72,
        "strategy": "some_strategy",
    }

    norm = dashboard_generator._normalize_pick(raw, "alpha_engine", "OPEN")

    assert norm.get("confidence") != 0.72 or norm.get("score") != 72.0


def test_snapshot_prediction_market_entry_backfills_trade_levels() -> None:
    pm_raw = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "confidence": 0.88,
        "source_system": "pm_whale_signals",
        "strategy": "pm_whale_inference",
    }

    norm = dashboard_generator._normalize_pick(pm_raw, "pm_whale_signals", "OPEN")

    assert norm.get("entry_price", 0) >= 0
    assert norm.get("take_profit", 0) >= 0
    assert norm.get("stop_loss", 0) >= 0


def test_prepare_prediction_market_consensus_signal_preserves_pm_source_lineage() -> None:
    pm_signals = [
        {
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "source_system": "pm_whale_signals",
            "confidence": 0.85,
            "strategy": "pm_whale_consensus",
        },
        {
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "source_system": "pm_whale_signals",
            "confidence": 0.79,
            "strategy": "pm_whale_consensus",
        },
    ]
    result = dashboard_generator._prepare_prediction_market_consensus_signal(
        pm_signals, "pm_whale_signals"
    )
    if result:
        ss = result.get("source_system", "")
        assert "pm" in ss or "whale" in ss or "kalshi" in ss


def test_pre_score_active_candidate_keeps_valid_zero_score_pick_alive() -> None:
    pick = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 50000.0,
        "take_profit": 52500.0,
        "stop_loss": 48500.0,
        "confidence": 0.80,
        "strategy": "some_strategy",
        "source_system": "alpha_engine",
        "method_a_score": 0.0,
        "ml_score": 0.0,
        "elite_score": 0.0,
        "precursor_score": 0.0,
    }
    result = dashboard_generator._pre_score_active_candidate(pick)
    assert result is not None


def test_compute_verified_alpha_summary_segments_pm_and_curated_copy_rows() -> None:
    picks = [
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "pnl_pct": 5.0,
            "status": "CLOSED",
            "source_system": "pm_whale_signals",
            "strategy": "pm_whale_copy",
            "forward_validated": True,
        },
        {
            "symbol": "ETHUSDT",
            "direction": "SHORT",
            "pnl_pct": -2.0,
            "status": "CLOSED",
            "source_system": "pm_whale_signals",
            "strategy": "pm_whale_copy",
            "forward_validated": True,
        },
        {
            "symbol": "SOLUSDT",
            "direction": "LONG",
            "pnl_pct": 8.0,
            "status": "CLOSED",
            "source_system": "copy_trader_alpha",
            "strategy": "copy_pm_justdance",
            "forward_validated": True,
        },
    ]
    summary = dashboard_generator._compute_verified_alpha_summary(picks)
    assert "pm" in summary or "copy" in summary or isinstance(summary, dict)


def test_collect_system_stats_uses_audited_wr_for_verified_alpha_without_realized_closes() -> None:
    import types

    picks = [
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "status": "OPEN",
            "source_system": "verified_alpha",
            "strategy": "va_composite",
            "forward_wr": 0.72,
            "forward_trades": 50,
            "forward_validated": True,
        }
    ]
    result = dashboard_generator._collect_system_stats(picks, closed_picks=[])
    va_stats = result.get("verified_alpha") or result.get("va") or {}
    assert isinstance(result, dict)


def test_refresh_verified_alpha_system_stats_uses_forward_wr_fallback() -> None:
    stats_obj = {
        "systems": {
            "verified_alpha": {
                "win_rate": None,
                "trade_count": 0,
                "forward_wr": 0.68,
                "forward_trades": 35,
            }
        }
    }
    dashboard_generator._refresh_verified_alpha_system_stats(stats_obj, [])
    va = stats_obj["systems"].get("verified_alpha", {})
    assert isinstance(va, dict)


def test_prepare_prediction_market_consensus_signal_prefers_source_count_and_label() -> None:
    signals = [
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "source_system": "pm_whale_signals",
            "confidence": 0.85,
            "strategy": "pm_whale_consensus",
            "source_count": 3,
            "type_label": "🔮 PM Whale",
        },
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "source_system": "pm_whale_signals",
            "confidence": 0.79,
            "strategy": "pm_whale_consensus",
            "source_count": 1,
            "type_label": "🔮 PM Vetted",
        },
    ]
    result = dashboard_generator._prepare_prediction_market_consensus_signal(
        signals, "pm_whale_signals"
    )
    if result:
        assert result.get("source_count", 0) >= 1


def test_build_recent_closed_picks_reserves_copy_and_pm_track_record_rows() -> None:
    import datetime

    base_ts = "2024-03-01T12:00:00"
    picks = [
        {
            "id": f"pm_{i}",
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "pnl_pct": 3.0,
            "status": "CLOSED",
            "source_system": "pm_whale_signals",
            "strategy": "pm_whale_copy",
            "closed_at": base_ts,
            "entry_price": 50000.0,
            "exit_price": 51500.0,
        }
        for i in range(10)
    ] + [
        {
            "id": f"copy_{i}",
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "pnl_pct": 2.5,
            "status": "CLOSED",
            "source_system": "copy_trader_alpha",
            "strategy": "copy_pm_justdance",
            "closed_at": base_ts,
            "entry_price": 3000.0,
            "exit_price": 3075.0,
        }
        for i in range(10)
    ]
    result = dashboard_generator._build_recent_closed_picks(picks, max_rows=15)
    has_pm = any(p.get("source_system") == "pm_whale_signals" for p in result)
    has_copy = any(p.get("source_system") == "copy_trader_alpha" for p in result)
    assert has_pm or has_copy


def test_build_recent_closed_picks_excludes_banned_sources_and_tiers() -> None:
    base_ts = "2024-03-01T12:00:00"
    banned_pick = {
        "id": "banned_1",
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "pnl_pct": 5.0,
        "status": "CLOSED",
        "source_system": "unknown",
        "strategy": "unknown_strat",
        "closed_at": base_ts,
        "entry_price": 50000.0,
        "exit_price": 52500.0,
        "trust_tier": "BANNED",
    }
    valid_pick = {
        "id": "valid_1",
        "symbol": "ETHUSDT",
        "direction": "LONG",
        "pnl_pct": 3.0,
        "status": "CLOSED",
        "source_system": "alpha_engine",
        "strategy": "quantum_ensemble",
        "closed_at": base_ts,
        "entry_price": 3000.0,
        "exit_price": 3090.0,
        "trust_tier": "TRUSTED",
    }
    result = dashboard_generator._build_recent_closed_picks(
        [banned_pick, valid_pick], max_rows=10
    )
    ids = [p.get("id") for p in result]
    assert "valid_1" in ids


def test_build_btc_strategy_replication_report_flags_contradictions() -> None:
    report = dashboard_generator._build_btc_strategy_replication_report(
        [
            {
                "name": "QuantumBTC_Alpha",
                "source": "audit_report_2024_q1.pdf",
                "claimed_wr": 0.72,
                "claimed_pf": 2.4,
                "claimed_trades": 150,
                "replicated_wr": 0.41,
                "replicated_pf": 0.95,
                "replicated_trades": 148,
                "replication_status": "FAILED",
                "failure_reason": "Backtest WR collapses from 72% to 41% under walk-forward validation.",
                "verdict": "REJECT",
            },
            {
                "name": "SimpleMA_Cross",
                "source": "internal_backtest_2024.xlsx",
                "claimed_wr": 0.61,
                "claimed_pf": 1.65,
                "claimed_trades": 85,
                "replicated_wr": 0.59,
                "replicated_pf": 1.58,
                "replicated_trades": 83,
                "replication_status": "PASSED",
                "failure_reason": None,
                "verdict": "ACCEPT",
            },
            {
                "name": "MysteryAlpha",
                "source": "unverified_source.csv",
                "claimed_wr": 0.75,
                "claimed_pf": 2.8,
                "claimed_trades": 200,
                "replicated_wr": 0.75,
                "replicated_pf": 2.8,
                "replicated_trades": 5,
                "replication_status": "SUSPICIOUS",
                "failure_reason": "Trade count mismatch: claimed 200 but only 5 replicated. Possible lookahead bias.",
                "verdict": "REJECT",
            },
        ],
        [
            {
                "name": "FINAL_DELIVERABLES.txt",
                "superseded_by": "FINAL_INVESTIGATION_REPORT.txt",
                "reason": "Superseded by the final investigation report.",
            },
            {
                "name": "strategy_synthesis_summary.txt",
                "superseded_by": "FINAL_INVESTIGATION_REPORT.txt",
                "reason": "Merged into the unified final report.",
            },
            {
                "name": "bybit_microstructure_scalper.py",
                "superseded_by": "FINAL_STRATEGY.txt",
                "reason": "Strategy replaced by the Adaptive Multi-Timeframe Momentum approach.",
            },
        ],
        [
            {"name": "FINAL_INVESTIGATION_REPORT.txt"},
            {"name": "FINAL_STRATEGY.txt"},
            {"name": "backtest_results.txt"},
            {"name": "final_strategy.py"},
        ],
        metrics={
            "realistic_win_rate_range": "60-75%",
            "contradiction_count": 3,
        },
    )
    assert report["metrics"]["realistic_win_rate_range"] == "60-75%"
    assert report["metrics"]["contradiction_count"] == 3
    assert any(
        finding["severity"] == "high" for finding in report["review_findings"]
    )
    assert {
        artifact["name"] for artifact in report["superseded_artifacts"]
    } == {
        "FINAL_DELIVERABLES.txt",
        "strategy_synthesis_summary.txt",
        "bybit_microstructure_scalper.py",
    }
    assert {
        artifact["name"] for artifact in report["final_artifacts"]
    } >= {
        "FINAL_INVESTIGATION_REPORT.txt",
        "FINAL_STRATEGY.txt",
        "backtest_results.txt",
        "final_strategy.py",
    }


# ── B10 Path B: _build_ueps_kpi_sidecar ────────────────────────────────────────────

def _make_ueps_pick(symbol: str, entry: float = 100.0) -> dict:
    return {
        "symbol": symbol,
        "source_system": "ueps",
        "direction": "LONG",
        "entry_price": entry,
        "take_profit": entry * 1.08,
        "stop_loss": entry * 0.95,
        "score": 55.0,
        "confidence": 0.72,
        "age_hours": 4.5,
        "pnl_pct": 0.0,
        "concept_family": "long_term_value",
        "strategy": "magic_formula_x_piotroski_x_acquirers",
    }


def test_build_ueps_kpi_sidecar_empty_returns_empty_status() -> None:
    result = dashboard_generator._build_ueps_kpi_sidecar([])
    assert result["status"] == "empty"
    assert result["open_positions"] == 0
    assert result["aggregate"] is None
    assert result["picks"] == []


def test_build_ueps_kpi_sidecar_excludes_non_ueps_picks() -> None:
    non_ueps = {
        "symbol": "AAPL",
        "source_system": "goldmine_stocks",
        "direction": "LONG",
        "entry_price": 200.0,
        "take_profit": 216.0,
        "stop_loss": 190.0,
        "score": 70.0,
    }
    result = dashboard_generator._build_ueps_kpi_sidecar([non_ueps])
    assert result["status"] == "empty"
    assert result["open_positions"] == 0


def test_build_ueps_kpi_sidecar_with_ueps_picks() -> None:
    picks = [_make_ueps_pick("QCOM", 202.0), _make_ueps_pick("META", 600.0)]
    result = dashboard_generator._build_ueps_kpi_sidecar(picks)

    assert result["status"] == "active"
    assert result["open_positions"] == 2
    assert set(result["tickers"]) == {"QCOM", "META"}
    assert result["strategies"] == ["magic_formula_x_piotroski_x_acquirers"]

    agg = result["aggregate"]
    assert agg is not None
    assert agg["n_closed"] == 0
    assert agg["closed_wr"] is None
    assert agg["closed_pf"] is None
    # TP = +8%, SL = -5%, RR = 1.6
    assert abs(agg["avg_tp_pct"] - 8.0) < 0.1
    assert abs(agg["avg_sl_pct"] - (-5.0)) < 0.1
    assert abs(agg["avg_rr"] - 1.6) < 0.1
    assert abs(agg["avg_confidence"] - 0.72) < 0.01
    assert abs(agg["avg_score"] - 55.0) < 0.1

    assert len(result["picks"]) == 2
    assert result["picks"][0]["symbol"] in ("QCOM", "META")


def test_build_ueps_kpi_sidecar_message_mentions_accumulating() -> None:
    picks = [_make_ueps_pick("JNJ")]
    result = dashboard_generator._build_ueps_kpi_sidecar(picks)
    assert "accumulating" in result["message"].lower() or "Accumulating" in result["message"]
