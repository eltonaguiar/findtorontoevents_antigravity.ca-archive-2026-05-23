from alpha_engine.tiered_tp_executor import (
    build_tiered_tp_plan,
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
