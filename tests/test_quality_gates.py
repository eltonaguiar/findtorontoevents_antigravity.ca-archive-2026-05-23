from datetime import datetime, timezone

from alpha_engine.smart_picks_engine import score_pick
from audit_trail.quality_gates import (
    calculate_smart_score,
    evaluate_smart_gate_funnel,
    passes_active_gate,
    passes_smart_gate,
    summarize_smart_gate_funnel,
)


def _base_pick(**overrides):
    pick = {
        "id": "pick-1",
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "source_system": "pm_whale_signals",
        "strategy": "pm_whale_0xeee92f",
        "status": "OPEN",
        "direction": "LONG",
        "entry_price": 100.0,
        "take_profit": 110.0,
        "stop_loss": 95.0,
        "score": 65,
        "elite_score": None,
        "trust_score": 6,
        "trust_label": "MODERATE",
        "confidence": 0.88,
        # Fresh timestamp so age/staleness gates stay stable as wall-clock moves
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_tier": "PROVEN",
    }
    pick.update(overrides)
    return pick


def test_active_gate_uses_final_score_not_stale_elite_score() -> None:
    # Copy-trader FOREX is NC score-exempt (bypasses raw-score floor) — use CRYPTO
    # with explicit low dashboard score so the crypto display floor applies (not elite).
    pick = _base_pick(
        source_system="alpha_engine",
        asset_class="CRYPTO",
        strategy="test_strategy_low_score",
        score=22,
        elite_score=80,
        trust_score=6,
        symbol="BTCUSDT",
    )

    assert passes_active_gate(pick) is False


def test_active_gate_blocks_low_trust_non_crypto_rows() -> None:
    pick = _base_pick(
        source_system="copy_trader_myfxbook",
        asset_class="FOREX",
        strategy="myfxbook_fade_short_NZDUSD",
        symbol="NZDUSD",
        trust_score=3,
        trust_label="LOW",
        score=63,
        confidence=0.70,
    )

    assert passes_active_gate(pick) is False


def test_active_gate_blocks_known_low_wr_forex_strategy() -> None:
    pick = _base_pick(
        source_system="rapid_fire",
        asset_class="FOREX",
        strategy="volume_spike_breakout",
        symbol="EURUSD=X",
        trust_score=6,
        trust_label="MODERATE",
        score=63,
        confidence=0.71,
    )

    assert passes_active_gate(pick) is False


def test_active_gate_keeps_verified_prediction_market_pick_tradeable() -> None:
    pick = _base_pick(
        source_system="pm_whale_signals",
        asset_class="CRYPTO",
        strategy="copy_pm_elpolloloco",
        symbol="SOLUSDT",
        trust_score=6,
        trust_label="MODERATE",
        score=61,
        confidence=0.87,
    )

    assert passes_active_gate(pick) is True


def test_smart_gate_rejects_source_less_pick() -> None:
    pick = _base_pick(
        source_system=None,
        source=None,
        asset_class="CRYPTO",
        strategy="ml_enhanced_FETUSDT_1d_B_lightgbm",
        symbol="FETUSDT",
        score=67,
        elite_score=85,
        confidence=0.80,
    )

    assert passes_active_gate(pick) is True
    assert passes_smart_gate(pick) is False


def test_smart_score_prefers_verified_pm_copy_sources() -> None:
    generic = _base_pick(
        source_system="goldmine_stocks",
        strategy="goldmine_3x_consensus",
        asset_class="EQUITY",
        symbol="JPM",
        score=56,
        confidence=0.87,
    )
    verified = _base_pick(
        source_system="pm_whale_signals",
        strategy="copy_pm_elpolloloco",
        asset_class="CRYPTO",
        symbol="SOLUSDT",
        score=56,
        confidence=0.87,
    )

    assert calculate_smart_score(verified) > calculate_smart_score(generic)


def test_smart_score_prioritizes_pm_consensus_above_generic_same_profile() -> None:
    generic = _base_pick(
        source_system="super_signals",
        strategy="super_signal_trend",
        symbol="BTCUSDT",
        score=60,
        confidence=0.72,
    )
    consensus = _base_pick(
        source_system="prediction_market_consensus",
        strategy="prediction_market_consensus",
        symbol="BTCUSDT",
        score=60,
        confidence=0.72,
    )

    assert calculate_smart_score(consensus) > calculate_smart_score(generic)


def test_smart_score_prefers_audited_pm_consensus_over_raw_kalshi_signal() -> None:
    consensus = _base_pick(
        source_system="prediction_market_consensus",
        strategy="prediction_market_consensus",
        symbol="BTCUSDT",
        score=52,
        confidence=0.87,
        history_wr_bayes=0.94,
        history_trades=45,
        source_count=2,
        pm_source_systems=["copy_trader_polymarket", "kalshi"],
    )
    kalshi = _base_pick(
        source_system="pm_kalshi_signals",
        strategy="kalshi_mtf_consensus",
        symbol="BTCUSDT",
        score=52,
        confidence=0.87,
    )

    assert calculate_smart_score(consensus) > calculate_smart_score(kalshi)


def test_audited_pm_consensus_still_respects_crypto_sandbox_block() -> None:
    pick = _base_pick(
        source_system="prediction_market_consensus",
        strategy="prediction_market_consensus",
        symbol="BTCUSDT",
        score=72,
        confidence=0.87,
        history_wr_bayes=0.94,
        history_trades=45,
        research_cohort="verified_alpha",
        source_count=2,
        pm_source_systems=["copy_trader_polymarket", "kalshi"],
    )

    assert passes_active_gate(pick) is True
    assert passes_smart_gate(pick) is False


def test_smart_score_penalizes_concentrated_track_records() -> None:
    generic = _base_pick(
        source_system="super_signals",
        strategy="super_signal_trend",
        symbol="FETUSDT",
        score=62,
        confidence=0.68,
    )
    concentrated = _base_pick(
        source_system="super_signals",
        strategy="super_signal_trend",
        symbol="FETUSDT",
        score=62,
        confidence=0.68,
        strat_concentration_penalty=12,
        strat_top_symbol="FETUSDT",
        strat_top_symbol_pnl_pct=189.6,
    )

    assert calculate_smart_score(concentrated) < calculate_smart_score(generic)


def test_smart_gate_uses_concentration_adjusted_score_floor() -> None:
    pick = _base_pick(
        source_system="super_signals",
        strategy="super_signal_trend",
        symbol="FETUSDT",
        score=58,
        confidence=0.68,
        strat_concentration_penalty=10,
        strat_top_symbol="FETUSDT",
        strat_top_symbol_pnl_pct=112.0,
    )

    assert passes_active_gate(pick) is True
    assert passes_smart_gate(pick) is False


def test_hf_threshold_a_blocks_smart_gate_when_fwd_lags_bt() -> None:
    """HF policy A: fwd WR < BT WR - 15pp with n>=20 excludes Smart Picks."""
    pick = _base_pick(
        score=70,
        confidence=0.76,
        bt_win_rate=70.0,
        strat_fwd_wr=0.54,
        forward_trades=25,
        strat_fwd_trades=25,
        mode="SWING",
    )
    assert passes_active_gate(pick) is True
    assert pick.get("_hf_threshold_a") is True
    assert passes_smart_gate(pick) is False


def test_smart_gate_blocks_highly_concentrated_non_verified_strategy() -> None:
    pick = _base_pick(
        source_system="alpha_engine",
        strategy="ml_enhanced_FETUSDT_1d_B_lightgbm",
        symbol="FETUSDT",
        score=82,
        confidence=0.83,
        strategy_top_symbol_pnl_pct=189.6,
        strategy_concentration_risk="HIGH",
    )

    assert passes_active_gate(pick) is True
    assert passes_smart_gate(pick) is False


def test_smart_picks_engine_emits_canonical_trade_fields() -> None:
    now = datetime.now(timezone.utc)
    pick = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "asset_class": "CRYPTO",
        "source_system": "super_signals",
        "source": "super_signals",
        "strategy": "super_signal_trend",
        "entry_price": 100.0,
        "take_profit": 110.0,
        "stop_loss": 95.0,
        "confidence": 0.75,
        "trust_score": 6,
        "trust_label": "MODERATE",
        "trust_tier": "PROVEN",
        "score": 68,
        "timestamp": now.isoformat(),
        # score_pick requires trusted forward WR >= 0.55 when present (see _trusted_forward_wr)
        "strat_fwd_wr": 0.60,
        "strat_fwd_trades": 20,
    }

    scored = score_pick(pick, live_price=102.0, regime_data={}, now=now, fear_greed=50)

    assert scored is not None
    assert scored["entry"] == 100.0
    assert scored["tp"] == 110.0
    assert scored["sl"] == 95.0
    assert scored["entry_price"] == 100.0
    assert scored["current_price"] == 102.0
    assert scored["take_profit"] == 110.0
    assert scored["stop_loss"] == 95.0
    assert scored["confidence"] == 0.75
    assert scored["trust_score"] == 6
    assert scored["score"] == 68


def test_evaluate_smart_gate_funnel_hf_threshold_a() -> None:
    pick = _base_pick(
        score=70,
        confidence=0.76,
        bt_win_rate=70.0,
        strat_fwd_wr=0.54,
        forward_trades=25,
        strat_fwd_trades=25,
        mode="SWING",
    )
    assert passes_active_gate(pick) is True
    assert pick.get("_hf_threshold_a") is True
    ok, reason = evaluate_smart_gate_funnel(pick)
    assert ok is False
    assert reason == "hf_threshold_a"


def test_evaluate_smart_gate_funnel_agrees_with_passes_smart_gate() -> None:
    pick = _base_pick(
        source_system=None,
        source=None,
        asset_class="CRYPTO",
        strategy="ml_enhanced_FETUSDT_1d_B_lightgbm",
        symbol="FETUSDT",
        score=67,
        elite_score=85,
        confidence=0.80,
    )
    ok, _reason = evaluate_smart_gate_funnel(pick)
    assert ok == passes_smart_gate(pick)


def test_summarize_smart_gate_funnel_shape() -> None:
    pick = _base_pick(
        source_system="pm_whale_signals",
        strategy="copy_pm_elpolloloco",
        symbol="SOLUSDT",
        score=61,
        confidence=0.87,
    )
    out = summarize_smart_gate_funnel([pick])
    assert out["active_count"] == 1
    assert isinstance(out["first_failure_counts"], dict)
    assert out["passed"] >= 0
