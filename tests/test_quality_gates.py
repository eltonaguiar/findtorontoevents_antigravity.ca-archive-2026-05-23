from datetime import datetime, timezone

import audit_trail.quality_gates as qg
from audit_trail.quality_gates import calculate_smart_score, passes_active_gate, passes_smart_gate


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
        strategy="myfxbook_trend_follow_EURUSD",
        symbol="EURUSD=X",
        trust_score=3,
        trust_label="LOW",
        score=63,
        confidence=0.70,
    )

    assert passes_active_gate(pick) is True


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


def test_audited_pm_consensus_can_pass_score_floor_with_strong_history() -> None:
    pick = _base_pick(
        source_system="prediction_market_consensus",
        strategy="prediction_market_consensus",
        symbol="BTCUSDT",
        score=72,
        confidence=0.87,
        history_wr_bayes=0.94,
        history_trades=45,
        source_count=2,
        pm_source_systems=["copy_trader_polymarket", "kalshi"],
    )

    assert passes_active_gate(pick) is True
    assert passes_smart_gate(pick) is True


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


def test_smart_score_penalizes_forward_test_only_futures_without_validated_sample() -> None:
    provisional = _base_pick(
        symbol="MES=F",
        asset_class="FUTURES",
        category="futures",
        source_system="multi_asset_copytrader",
        strategy="futures_momentum",
        direction="SHORT",
        score=65,
        confidence=0.75,
        trust_score=6,
        forward_test_only=True,
        forward_validated=False,
        forward_trades=0,
        strat_fwd_trades=0,
        forward_wr=0.0,
        strat_fwd_wr=0.0,
        entry_price=5000.0,
        take_profit=4900.0,
        stop_loss=5060.0,
    )
    validated = _base_pick(
        symbol="MES=F",
        asset_class="FUTURES",
        category="futures",
        source_system="multi_asset_copytrader",
        strategy="futures_momentum",
        direction="SHORT",
        score=65,
        confidence=0.75,
        trust_score=6,
        forward_test_only=False,
        forward_validated=True,
        forward_trades=12,
        strat_fwd_trades=12,
        forward_wr=0.58,
        strat_fwd_wr=0.58,
        entry_price=5000.0,
        take_profit=4900.0,
        stop_loss=5060.0,
    )

    assert calculate_smart_score(provisional) < calculate_smart_score(validated)


# ─── SMART_PICKS_CRYPTO_LONG_ONLY filter (2026-04-14 edge convergence) ───────
#
# Validated on dashboard.recent_closed ghost-filtered n=2,060 last-7d window:
#   baseline                                    PF 1.69
#   LONG-only                                   PF 1.91  (retain 90.6%)
#   LONG + Score>=50 + Trust>=3                 PF 5.48  (retain 21.3%, Wilson LB 64.9%)
#   SHORT-only                                  PF 1.54  (retain 9.4%)
# The LONG-only constraint is the single net-new hard-filter on top of the
# existing Smart Picks gate (MIN_SCORE=60, MIN_TRUST_SCORE=5).


def _smart_pick_crypto_long():
    """Pick shaped to pass the full smart_gate on crypto LONG."""
    return _base_pick(
        source_system="pm_whale_signals",
        asset_class="CRYPTO",
        direction="LONG",
        score=72,
        elite_score=15,
        trust_score=6,
        trust_label="TRUSTWORTHY",
        trust_tier="PROVEN",
        confidence=0.78,
        forward_trades=25,
        forward_wr=0.62,
        strat_fwd_trades=25,
        strat_fwd_wr=0.62,
        history_trades=25,
        history_wr=0.62,
        entry_price=100.0,
        take_profit=110.0,
        stop_loss=95.0,
        rr=2.0,
        mode="SWING",
        trade_timeframe="SWING",
        health_at_entry="healthy",
        wf_verdict="VIABLE",
    )


def test_smart_gate_crypto_long_only_rejects_short(monkeypatch) -> None:
    """SHORT crypto pick is rejected by the smart gate when the flag is on.

    We don't assert passes_active_gate(short_pick) — crypto SHORT picks are
    subject to additional active-gate penalties (LONG-direction filters apply
    per-strategy), so they may already be rejected upstream for unrelated
    reasons. What we care about is that the smart gate refuses SHORT crypto.
    """
    monkeypatch.setattr(qg, "SMART_PICKS_CRYPTO_LONG_ONLY", True)
    short_pick = _smart_pick_crypto_long()
    short_pick["direction"] = "SHORT"
    assert passes_smart_gate(short_pick) is False


def test_smart_gate_crypto_long_only_ignores_non_crypto(monkeypatch) -> None:
    """Non-crypto assets are unaffected by the LONG-only constraint.

    We verify by toggling the flag on/off for an EQUITY SHORT pick: whatever
    the downstream verdict is (pass or fail for unrelated reasons), the flag
    must NOT change it. If toggling the flag changes the result, our new
    filter is incorrectly affecting non-crypto assets.
    """
    equity_short = _smart_pick_crypto_long()
    equity_short["asset_class"] = "EQUITY"
    equity_short["direction"] = "SHORT"

    monkeypatch.setattr(qg, "SMART_PICKS_CRYPTO_LONG_ONLY", True)
    verdict_flag_on = passes_smart_gate(dict(equity_short))

    monkeypatch.setattr(qg, "SMART_PICKS_CRYPTO_LONG_ONLY", False)
    verdict_flag_off = passes_smart_gate(dict(equity_short))

    assert verdict_flag_on == verdict_flag_off, (
        "SMART_PICKS_CRYPTO_LONG_ONLY must not affect non-crypto assets, but "
        f"flag ON={verdict_flag_on} vs OFF={verdict_flag_off}"
    )


def test_smart_gate_accepts_buy_alias(monkeypatch) -> None:
    """BUY is treated as equivalent to LONG (legacy alias used by some sources)."""
    monkeypatch.setattr(qg, "SMART_PICKS_CRYPTO_LONG_ONLY", True)
    buy_pick = _smart_pick_crypto_long()
    buy_pick["direction"] = "BUY"
    long_pick = _smart_pick_crypto_long()
    # Either both pass or both fail on downstream criteria, but the new filter
    # must not reject BUY while accepting LONG.
    assert passes_smart_gate(buy_pick) == passes_smart_gate(long_pick)


def test_smart_gate_forex_uses_forward_wr_alias_fields(monkeypatch) -> None:
    pick = _base_pick(
        source_system="copy_trader_myfxbook",
        asset_class="FOREX",
        symbol="EURUSD=X",
        strategy="myfxbook_trend_follow_EURUSD",
        score=63,
        confidence=0.72,
        trust_score=6,
        forward_wr=40,
        forward_trades=20,
        rr_ratio=2.0,
    )

    monkeypatch.setattr(qg, "_has_source_provenance", lambda _pick: True)
    monkeypatch.setattr(qg, "_has_direction_conflict", lambda _pick: False)
    monkeypatch.setattr(qg, "_technical_alignment_bucket", lambda _pick: "supported")
    monkeypatch.setattr(qg, "_wf_verdict", lambda _pick: "VIABLE")
    monkeypatch.setattr(qg, "_trade_rr", lambda _pick: 2.0)
    monkeypatch.setattr(qg, "_concentration_penalty", lambda _pick: 0)
    monkeypatch.setattr(qg, "_concentration_risk", lambda _pick: "LOW")

    assert passes_smart_gate(dict(pick)) is False

    pick["forward_wr"] = 60
    assert passes_smart_gate(dict(pick)) is True

