from alpha_engine.tiered_tp_executor import (
    attach_stop_hierarchy,
    build_tiered_tp_plan,
    compute_initial_levels,
    expected_pnl_at_each_tier,
)


def test_long_basic_plan():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=98.0, direction="LONG")
    assert plan is not None
    assert plan.risk_per_unit == 2.0
    assert plan.tiers[0].rr_multiple == 1.0
    assert plan.tiers[0].target_price == 102.0  # entry + 1*risk
    assert plan.tiers[1].target_price == 104.0  # entry + 2*risk
    assert plan.tiers[2].target_price == 106.0  # entry + 3*risk
    assert plan.breakeven_stop_after_tier_1 == 100.0


def test_short_basic_plan():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=102.0, direction="SHORT")
    assert plan is not None
    assert plan.tiers[0].target_price == 98.0
    assert plan.tiers[1].target_price == 96.0
    assert plan.tiers[2].target_price == 94.0


def test_long_uses_original_tp_if_further():
    # Original TP at 110 (5*risk away) should override the 3*risk default
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=98.0, take_profit=110.0)
    assert plan.final_take_profit == 110.0
    assert plan.tiers[2].target_price == 106.0  # tier 3 target unchanged


def test_short_uses_original_tp_if_further():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=102.0, take_profit=90.0, direction="SHORT")
    assert plan.final_take_profit == 90.0


def test_long_rejects_sl_above_entry():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=101.0)
    assert plan is None


def test_short_rejects_sl_below_entry():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=99.0, direction="SHORT")
    assert plan is None


def test_invalid_direction_returns_none():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=98.0, direction="HOLD")  # type: ignore
    assert plan is None


def test_zero_entry_returns_none():
    assert build_tiered_tp_plan(entry_price=0, stop_loss=98.0) is None


def test_pnl_per_tier_computation():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=98.0)
    pnl = expected_pnl_at_each_tier(plan, position_size_usdt=1000.0)
    # 1000 USDT / 100 entry = 10 units
    # Tier 1: 33% × 10 = 3.3 units, exit at 102, pnl = 3.3 * 2 = 6.6
    assert abs(pnl["tier_1"]["tier_pnl_usdt"] - 6.6) < 0.001
    # Tier 2: 33% × 10 = 3.3 units, exit at 104, pnl = 3.3 * 4 = 13.2
    assert abs(pnl["tier_2"]["tier_pnl_usdt"] - 13.2) < 0.001
    # Tier 3: 34% × 10 = 3.4 units, exit at 106, pnl = 3.4 * 6 = 20.4
    assert abs(pnl["tier_3"]["tier_pnl_usdt"] - 20.4) < 0.001
    assert abs(pnl["total_if_all_tiers_hit_pnl_usdt"] - 40.2) < 0.001


def test_short_pnl_per_tier_positive_when_price_falls():
    plan = build_tiered_tp_plan(entry_price=100.0, stop_loss=102.0, direction="SHORT")
    pnl = expected_pnl_at_each_tier(plan, position_size_usdt=1000.0)
    # SHORT profits when price falls. tier 1 exits at 98, profit per unit = 2
    assert pnl["tier_1"]["tier_pnl_usdt"] > 0
    assert pnl["tier_2"]["tier_pnl_usdt"] > 0
    assert pnl["tier_3"]["tier_pnl_usdt"] > 0


# ---------------------------------------------------------------------------
# Stop-hierarchy integration tests (QUANT_FORENSIC_REVIEW §5.3)
# ---------------------------------------------------------------------------


def test_compute_initial_levels_crypto_long():
    # CRYPTO config: tp_atr_mult=2.0, sl_atr_mult=1.0, max_hold_hours=24
    pick = {"entry_price": 100.0, "direction": "LONG"}
    levels = compute_initial_levels(pick, asset_class="CRYPTO", atr=2.0)

    # hard_stop = 100 - 1.0*2 = 98
    assert abs(levels["hard_stop"] - 98.0) < 1e-9
    # take_profit distance = 2.0*2 = 4 → tp1/tp2/tp3 at 0.5/1.0/1.5 of that
    assert abs(levels["tp1"] - 102.0) < 1e-9
    assert abs(levels["tp2"] - 104.0) < 1e-9
    assert abs(levels["tp3"] - 106.0) < 1e-9
    # breakeven target = entry + 1.0*ATR = 102
    assert abs(levels["breakeven_target"] - 102.0) < 1e-9
    assert levels["max_hold_hours"] == 24


def test_compute_initial_levels_crypto_short():
    pick = {"entry_price": 100.0, "direction": "SHORT"}
    levels = compute_initial_levels(pick, asset_class="CRYPTO", atr=2.0)

    assert abs(levels["hard_stop"] - 102.0) < 1e-9
    assert abs(levels["tp1"] - 98.0) < 1e-9
    assert abs(levels["tp2"] - 96.0) < 1e-9
    assert abs(levels["tp3"] - 94.0) < 1e-9
    assert abs(levels["breakeven_target"] - 98.0) < 1e-9


def test_compute_initial_levels_futures_returns_blocked():
    pick = {"entry_price": 5000.0, "direction": "LONG"}
    levels = compute_initial_levels(pick, asset_class="FUTURES", atr=25.0)
    assert levels.get("status") == "BLOCKED"
    assert "reason" in levels
    assert "hard_stop" not in levels
    assert "tp1" not in levels


def test_compute_initial_levels_etf_returns_paused():
    pick = {"entry_price": 400.0, "direction": "LONG"}
    levels = compute_initial_levels(pick, asset_class="ETF", atr=5.0)
    assert levels.get("status") == "PAUSED"
    assert "reason" in levels
    assert "hard_stop" not in levels


def test_attach_stop_hierarchy_crypto_long():
    pick = {
        "symbol": "BTCUSDT",
        "entry_price": 100.0,
        "direction": "LONG",
        "asset_class": "CRYPTO",
    }
    enriched = attach_stop_hierarchy(pick, atr=2.0)

    # Original fields preserved
    assert enriched["symbol"] == "BTCUSDT"
    assert enriched["entry_price"] == 100.0
    # New stop_hierarchy_* namespace attached
    assert abs(enriched["stop_hierarchy_hard_stop"] - 98.0) < 1e-9
    assert abs(enriched["stop_hierarchy_tp1"] - 102.0) < 1e-9
    assert abs(enriched["stop_hierarchy_tp2"] - 104.0) < 1e-9
    assert abs(enriched["stop_hierarchy_tp3"] - 106.0) < 1e-9
    assert abs(enriched["stop_hierarchy_take_profit"] - 106.0) < 1e-9
    assert abs(enriched["stop_hierarchy_breakeven_target"] - 102.0) < 1e-9
    assert enriched["stop_hierarchy_max_hold_hours"] == 24
    # Caller's pick is untouched (pure function contract)
    assert "stop_hierarchy_hard_stop" not in pick


def test_attach_stop_hierarchy_futures_sets_status():
    pick = {"entry_price": 5000.0, "direction": "LONG", "asset_class": "FUTURES"}
    enriched = attach_stop_hierarchy(pick, atr=25.0)
    assert enriched["stop_hierarchy_status"] == "BLOCKED"
    assert "stop_hierarchy_hard_stop" not in enriched
