from __future__ import annotations

from alpha_engine.strategy_blocklist import (
    is_blocked_pick,
    is_blocked_strategy,
    pick_block_reason,
)


def test_low_edge_strategies_are_retired_blocked():
    assert is_blocked_strategy("volume_spike_breakout")
    assert is_blocked_strategy("ml_enhanced_TRXUSDT_1d_B_lightgbm")
    assert is_blocked_strategy("ml_enhanced_APEUSDT_1d_D_ensemble_stack")


def test_low_edge_pick_block_reason_is_retired():
    pick = {"strategy": "volume_spike_breakout", "source_system": "alpha_engine"}
    assert is_blocked_pick(pick) is True
    assert pick_block_reason(pick) == "retired"
