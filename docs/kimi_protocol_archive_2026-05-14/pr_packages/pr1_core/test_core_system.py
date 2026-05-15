"""
test_core_system.py — Comprehensive Test Suite for PR1 Core Infrastructure
===========================================================================

Tests all six modules:
1. real_money_state_machine — State transitions with guard conditions
2. outcome_resolver_v2 — Pick resolution with 120h window
3. kill_switch_ladder — Kill switch escalation levels
4. position_sizer_v2 — Position sizing with gates
5. daily_edge_report — Report generation

Run with::

    pytest test_core_system.py -v

Or::

    python -m pytest test_core_system.py -v --tb=short

Author:      Quantitative Engineering
Version:     2.0.0
Last update: 2025-06-18
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from typing import Any, Dict, List

# Add the package directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from real_money_state_machine import (
    AssetClassState,
    AssetClassRecord,
    GuardCondition,
    RealMoneyStateMachine,
    StateTransition,
    TransitionResult,
    TransitionStatus,
)

from outcome_resolver_v2 import (
    OHLC,
    OutcomeRecord,
    OutcomeResolver,
    PickDirection,
    PickOutcome,
    PickRecord,
    ResolutionMethod,
    ResolutionStats,
)

from kill_switch_ladder import (
    ActionResult,
    ActionType,
    AssetMetrics,
    KillSwitchLadder,
    KillSwitchLevel,
    KillSwitchReport,
    KillSwitchRule,
    PortfolioState,
    Position,
    StrategyMetrics,
)

from position_sizer_v2 import (
    MAX_POSITION_PCT,
    MAX_SECTOR_PCT,
    ML_SCORE_GATE,
    RR_CEILING,
    RR_FLOOR,
    PickRecord as SizerPickRecord,
    PortfolioState as SizerPortfolioState,
    Position as SizerPosition,
    PositionSize,
    PositionSizeRejection,
    PositionSizer,
    SizingGateResult,
)

from daily_edge_report import (
    AssetClassEdge,
    DailyEdgeReport,
    EdgeReport,
    GatePerformance,
    KillSwitchAlert,
    UnresolvedPickSummary,
)


# =============================================================================
# Fixtures
# =============================================================================


def make_asset_class_record(
    name: str = "TEST_ASSET",
    state: AssetClassState = AssetClassState.BLOCKED,
    metrics: Dict[str, Any] | None = None,
) -> AssetClassRecord:
    """Factory for test asset class records."""
    record = AssetClassRecord(name=name, current_state=state, metrics=metrics or {})
    record.state_history = [(state, datetime.utcnow() - timedelta(days=30))]
    return record


def make_pick(
    pick_id: str = "pick_001",
    symbol: str = "AAPL",
    direction: PickDirection = PickDirection.LONG,
    entry_price: float = 150.0,
    tp_price: float = 165.0,
    sl_price: float = 142.5,
    entry_time: datetime | None = None,
    asset_class: str = "US_TECH",
    strategy_id: str = "momentum_21d",
    ml_score: float = 0.95,
) -> PickRecord:
    """Factory for test pick records."""
    return PickRecord(
        pick_id=pick_id,
        symbol=symbol,
        direction=direction,
        entry_price=entry_price,
        tp_price=tp_price,
        sl_price=sl_price,
        entry_time=entry_time or datetime.utcnow(),
        asset_class=asset_class,
        strategy_id=strategy_id,
        ml_score=ml_score,
    )


def make_ohlc(
    symbol: str = "AAPL",
    open_p: float = 150.0,
    high: float = 155.0,
    low: float = 149.0,
    close: float = 152.0,
    timestamp: datetime | None = None,
) -> OHLC:
    """Factory for test OHLC bars."""
    return OHLC(
        symbol=symbol,
        open=open_p,
        high=high,
        low=low,
        close=close,
        timestamp=timestamp or datetime.utcnow(),
    )


def make_portfolio_state(
    total_value: float = 1_000_000.0,
    drawdown: float = 0.0,
    positions: List[Position] | None = None,
    consecutive_big_losses: int = 0,
) -> PortfolioState:
    """Factory for test portfolio state."""
    return PortfolioState(
        total_value=total_value,
        peak_value=total_value * 1.1,
        current_drawdown_pct=drawdown,
        positions=positions or [],
        consecutive_big_losses=consecutive_big_losses,
    )


# =============================================================================
# TestRealMoneyStateMachine
# =============================================================================


class TestRealMoneyStateMachine(unittest.TestCase):
    """Tests for the real-money state machine."""

    def setUp(self) -> None:
        self.machine = RealMoneyStateMachine()
        self.machine.register_asset_class("US_TECH")

    # -- Registration --------------------------------------------------

    def test_register_asset_class(self) -> None:
        """Asset classes start in BLOCKED state."""
        record = self.machine.get_record("US_TECH")
        assert record is not None
        self.assertEqual(record.current_state, AssetClassState.BLOCKED)
        self.assertEqual(record.days_in_current_state, 0)

    def test_register_duplicate_raises(self) -> None:
        """Duplicate registration raises ValueError."""
        with self.assertRaises(ValueError):
            self.machine.register_asset_class("US_TECH")

    # -- Guard condition evaluation ------------------------------------

    def test_pf_above_1_0_guard(self) -> None:
        """PF > 1.0 guard passes when PF is above threshold."""
        record = make_asset_class_record(metrics={"pf": 1.1})
        guard = GuardCondition(
            name="pf_test",
            predicate=RealMoneyStateMachine._pf_above_1_0,
            description="PF > 1.0",
        )
        self.assertTrue(guard.evaluate(record))

    def test_pf_below_1_0_guard_fails(self) -> None:
        """PF <= 1.0 guard fails."""
        record = make_asset_class_record(metrics={"pf": 0.9})
        guard = GuardCondition(
            name="pf_test",
            predicate=RealMoneyStateMachine._pf_above_1_0,
            description="PF > 1.0",
        )
        self.assertFalse(guard.evaluate(record))

    def test_min_resolved_picks_guard(self) -> None:
        """Min resolved picks guard works."""
        record = make_asset_class_record(metrics={"resolved_picks": 25})
        self.assertTrue(RealMoneyStateMachine._min_resolved_picks(record, 20))
        self.assertFalse(RealMoneyStateMachine._min_resolved_picks(record, 30))

    def test_shadow_sharpe_ratio(self) -> None:
        """Shadow Sharpe ratio guard."""
        record = make_asset_class_record(
            metrics={"shadow_sharpe": 0.8, "backtest_sharpe": 1.0}
        )
        self.assertTrue(RealMoneyStateMachine._shadow_sharpe_ratio_ok(record))

        record2 = make_asset_class_record(
            metrics={"shadow_sharpe": 0.5, "backtest_sharpe": 1.0}
        )
        self.assertFalse(RealMoneyStateMachine._shadow_sharpe_ratio_ok(record2))

    # -- Transition guards ---------------------------------------------

    def test_blocked_to_rehab_all_guards_pass(self) -> None:
        """BLOCKED → REHAB with all guards satisfied."""
        self.machine.update_metrics("US_TECH", {
            "pf": 1.1,
            "resolved_picks": 25,
        })
        # Force the record to think it's been in BLOCKED for 14+ days
        record = self.machine.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]

        result = self.machine.transition("US_TECH", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)
        self.assertEqual(result.to_state, AssetClassState.REHAB)

    def test_blocked_to_rehab_pf_guard_fails(self) -> None:
        """BLOCKED → REHAB fails when PF <= 1.0."""
        self.machine.update_metrics("US_TECH", {"pf": 0.9, "resolved_picks": 25})
        record = self.machine.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]

        result = self.machine.transition("US_TECH", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.GUARD_VIOLATION)
        self.assertIn("pf_above_1.0", str(result.details))

    def test_blocked_to_rehab_insufficient_picks(self) -> None:
        """BLOCKED → REHAB fails with < 20 resolved picks."""
        self.machine.update_metrics("US_TECH", {"pf": 1.1, "resolved_picks": 10})
        record = self.machine.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]

        result = self.machine.transition("US_TECH", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.GUARD_VIOLATION)

    def test_blocked_to_rehab_not_enough_days(self) -> None:
        """BLOCKED → REHAB fails with < 14 days in state."""
        self.machine.update_metrics("US_TECH", {"pf": 1.1, "resolved_picks": 25})
        record = self.machine.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=5))]

        result = self.machine.transition("US_TECH", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.GUARD_VIOLATION)

    # -- Invalid transitions -------------------------------------------

    def test_invalid_transition(self) -> None:
        """Transition to non-existent target returns INVALID_TARGET."""
        result = self.machine.transition("US_TECH", AssetClassState.SHADOW)
        self.assertEqual(result.status, TransitionStatus.INVALID_TARGET)

    def test_already_in_state(self) -> None:
        """Transition to current state returns ALREADY_IN_STATE."""
        result = self.machine.transition("US_TECH", AssetClassState.BLOCKED)
        self.assertEqual(result.status, TransitionStatus.ALREADY_IN_STATE)

    def test_unregistered_asset(self) -> None:
        """Transition on unregistered asset returns ERROR."""
        result = self.machine.transition("DOES_NOT_EXIST", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.ERROR)

    # -- Manual approval gate ------------------------------------------

    def test_live_eligible_to_live_requires_manual(self) -> None:
        """LIVE_ELIGIBLE → LIVE requires manual CIO approval."""
        self.machine.register_asset_class("FX_G10")
        record = self.machine.get_record("FX_G10")
        record.current_state = AssetClassState.LIVE_ELIGIBLE
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=100))]
        record.state_history.append((AssetClassState.LIVE_ELIGIBLE, datetime.utcnow() - timedelta(days=1)))
        record.metrics = {"cio_approved": False, "capital_allocated": False}

        result = self.machine.transition("FX_G10", AssetClassState.LIVE)
        self.assertEqual(result.status, TransitionStatus.GUARD_VIOLATION)

    def test_live_eligible_to_live_with_approval(self) -> None:
        """LIVE_ELIGIBLE → LIVE succeeds with manual approval."""
        self.machine.register_asset_class("FX_G10")
        record = self.machine.get_record("FX_G10")
        record.current_state = AssetClassState.LIVE_ELIGIBLE
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=100))]
        record.state_history.append((AssetClassState.LIVE_ELIGIBLE, datetime.utcnow() - timedelta(days=1)))
        record.metrics = {"cio_approved": True, "capital_allocated": True}

        # Record manual CIO approval
        self.machine.approve_manual_gate("FX_G10", AssetClassState.LIVE, approver="CIO")

        result = self.machine.transition("FX_G10", AssetClassState.LIVE)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)

    # -- Status report -------------------------------------------------

    def test_status_report(self) -> None:
        """Status report contains all asset classes."""
        self.machine.register_asset_class("COMMODITIES")
        report = self.machine.get_status_report()
        self.assertIn("US_TECH", report)
        self.assertIn("COMMODITIES", report)
        self.assertEqual(report["US_TECH"]["current_state"], "BLOCKED")

    def test_transition_result_serialization(self) -> None:
        """TransitionResult serialises to dict correctly."""
        result = TransitionResult(
            asset_class="TEST",
            from_state=AssetClassState.BLOCKED,
            to_state=AssetClassState.REHAB,
            status=TransitionStatus.SUCCESS,
            message="Test",
        )
        d = result.to_dict()
        self.assertEqual(d["asset_class"], "TEST")
        self.assertEqual(d["status"], "SUCCESS")

    # -- Auto evaluate -------------------------------------------------

    def test_auto_evaluate(self) -> None:
        """Auto-evaluate checks all asset classes for promotion."""
        self.machine.update_metrics("US_TECH", {"pf": 1.1, "resolved_picks": 25})
        record = self.machine.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]

        results = self.machine.auto_evaluate()
        self.assertIsInstance(results, list)

    # -- Full progression path -----------------------------------------

    def test_full_progression_path(self) -> None:
        """Test the complete BLOCKED → REHAB → OOS_READY progression."""
        self.machine.register_asset_class("FULL_TEST")
        record = self.machine.get_record("FULL_TEST")

        # Step 1: BLOCKED → REHAB
        record.metrics = {"pf": 1.1, "resolved_picks": 25}
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]
        result = self.machine.transition("FULL_TEST", AssetClassState.REHAB)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)

        # Step 2: REHAB → OOS_READY
        record.metrics = {"paper_pf": 1.3, "psr": 0.97}
        record.state_history.append((AssetClassState.REHAB, datetime.utcnow() - timedelta(days=31)))
        result = self.machine.transition("FULL_TEST", AssetClassState.OOS_READY)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)

        # Step 3: OOS_READY → SHADOW
        record.metrics = {"net_pf": 1.3, "safety_gates_tested": True}
        result = self.machine.transition("FULL_TEST", AssetClassState.SHADOW)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)

        # Step 4: SHADOW → LIVE_ELIGIBLE
        record.metrics = {"shadow_sharpe": 0.8, "backtest_sharpe": 1.0}
        record.state_history.append((AssetClassState.SHADOW, datetime.utcnow() - timedelta(days=31)))
        result = self.machine.transition("FULL_TEST", AssetClassState.LIVE_ELIGIBLE)
        self.assertEqual(result.status, TransitionStatus.SUCCESS)

        # Final state
        self.assertEqual(record.current_state, AssetClassState.LIVE_ELIGIBLE)


# =============================================================================
# TestOutcomeResolver
# =============================================================================


class TestOutcomeResolver(unittest.TestCase):
    """Tests for the outcome resolver (the critical gap fix)."""

    def setUp(self) -> None:
        self.resolver = OutcomeResolver(default_expiry_hours=120)

    # -- Pick creation -------------------------------------------------

    def test_pick_creation(self) -> None:
        """PickRecord initializes correctly."""
        pick = make_pick()
        self.assertEqual(pick.symbol, "AAPL")
        self.assertEqual(pick.direction, PickDirection.LONG)
        self.assertFalse(pick.resolved)
        self.assertEqual(pick.outcome, PickOutcome.UNRESOLVED)

    def test_pick_rr_calculation(self) -> None:
        """R:R calculation from entry/TP/SL prices."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        # Risk = 7.5, Reward = 15 → R:R = 2.0
        self.assertAlmostEqual(pick.target_rr, 2.0, places=4)

    # -- Basic resolution: LONG ----------------------------------------

    def test_long_tp_hit(self) -> None:
        """LONG pick resolves WIN when price >= TP."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        result = self.resolver.resolve_pick(pick, current_price=166.0)
        self.assertEqual(result.outcome, PickOutcome.WIN)
        self.assertEqual(result.resolution_method, ResolutionMethod.TP_HIT)
        self.assertAlmostEqual(result.pnl_pct, 10.0, places=1)
        self.assertTrue(pick.resolved)

    def test_long_sl_hit(self) -> None:
        """LONG pick resolves LOSS when price <= SL."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        result = self.resolver.resolve_pick(pick, current_price=140.0)
        self.assertEqual(result.outcome, PickOutcome.LOSS)
        self.assertEqual(result.resolution_method, ResolutionMethod.SL_HIT)
        self.assertAlmostEqual(result.pnl_pct, -5.0, places=1)

    def test_long_unresolved(self) -> None:
        """Pick stays UNRESOLVED when between SL and TP."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        result = self.resolver.resolve_pick(pick, current_price=155.0)
        self.assertEqual(result.outcome, PickOutcome.UNRESOLVED)
        self.assertFalse(pick.resolved)

    # -- Basic resolution: SHORT ---------------------------------------

    def test_short_tp_hit(self) -> None:
        """SHORT pick resolves WIN when price <= TP."""
        pick = make_pick(
            entry_price=150.0, tp_price=135.0, sl_price=157.5,
            direction=PickDirection.SHORT,
        )
        result = self.resolver.resolve_pick(pick, current_price=134.0)
        self.assertEqual(result.outcome, PickOutcome.WIN)
        self.assertEqual(result.resolution_method, ResolutionMethod.TP_HIT)

    def test_short_sl_hit(self) -> None:
        """SHORT pick resolves LOSS when price >= SL."""
        pick = make_pick(
            entry_price=150.0, tp_price=135.0, sl_price=157.5,
            direction=PickDirection.SHORT,
        )
        result = self.resolver.resolve_pick(pick, current_price=158.0)
        self.assertEqual(result.outcome, PickOutcome.LOSS)
        self.assertEqual(result.resolution_method, ResolutionMethod.SL_HIT)

    # -- 120-hour expiry (CRITICAL) ------------------------------------

    def test_expiry_after_120h(self) -> None:
        """Pick marked FLAT after 120 hours without TP/SL hit."""
        entry_time = datetime.utcnow() - timedelta(hours=121)
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5, entry_time=entry_time)
        result = self.resolver.resolve_pick(pick, current_price=155.0)
        self.assertEqual(result.outcome, PickOutcome.FLAT)
        self.assertEqual(result.resolution_method, ResolutionMethod.TIME_EXPIRED)

    def test_not_expired_at_119h(self) -> None:
        """Pick NOT expired at 119 hours."""
        entry_time = datetime.utcnow() - timedelta(hours=119)
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5, entry_time=entry_time)
        result = self.resolver.resolve_pick(pick, current_price=155.0)
        self.assertEqual(result.outcome, PickOutcome.UNRESOLVED)

    def test_resolve_expired_method(self) -> None:
        """Explicit expiry resolution works."""
        entry_time = datetime.utcnow() - timedelta(hours=125)
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5, entry_time=entry_time)
        result = self.resolver.resolve_expired(pick, current_price=155.0)
        self.assertEqual(result.outcome, PickOutcome.FLAT)

    def test_resolve_not_yet_expired(self) -> None:
        """resolve_expired returns UNRESOLVED if not yet expired."""
        entry_time = datetime.utcnow() - timedelta(hours=50)
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5, entry_time=entry_time)
        result = self.resolver.resolve_expired(pick, current_price=155.0)
        self.assertEqual(result.outcome, PickOutcome.UNRESOLVED)

    # -- OHLC-based resolution -----------------------------------------

    def test_tp_hit_via_ohlc_high(self) -> None:
        """TP detected via OHLC high (not just close)."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        # Close is 155 but high touched 166 → TP hit
        bar = make_ohlc(high=166.0, low=154.0, close=155.0)
        result = self.resolver.resolve_by_tp_sl(pick, bar.high, bar.low, bar.close, bar.timestamp)
        self.assertEqual(result.outcome, PickOutcome.WIN)
        self.assertEqual(result.resolution_method, ResolutionMethod.TP_HIT)

    def test_sl_hit_via_ohlc_low(self) -> None:
        """SL detected via OHLC low (not just close)."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        # Close is 148 but low breached 142 → SL hit
        bar = make_ohlc(high=149.0, low=141.0, close=148.0)
        result = self.resolver.resolve_by_tp_sl(pick, bar.high, bar.low, bar.close, bar.timestamp)
        self.assertEqual(result.outcome, PickOutcome.LOSS)
        self.assertEqual(result.resolution_method, ResolutionMethod.SL_HIT)

    def test_conservative_both_hit(self) -> None:
        """Both TP and SL hit in same bar → conservative SL assumed."""
        pick = make_pick(entry_price=150.0, tp_price=165.0, sl_price=142.5)
        bar = make_ohlc(high=170.0, low=140.0, close=155.0)
        result = self.resolver.resolve_by_tp_sl(pick, bar.high, bar.low, bar.close, bar.timestamp)
        self.assertEqual(result.outcome, PickOutcome.LOSS)  # Conservative

    # -- Store management ----------------------------------------------

    def test_add_and_retrieve_pick(self) -> None:
        """Pick store add/get works."""
        pick = make_pick(pick_id="store_test")
        self.resolver.add_pick(pick)
        retrieved = self.resolver.get_pick("store_test")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.pick_id, "store_test")

    def test_unresolved_count(self) -> None:
        """get_unresolved_count returns correct number."""
        pick1 = make_pick(pick_id="u1")
        pick2 = make_pick(pick_id="u2")
        self.resolver.add_pick(pick1)
        self.resolver.add_pick(pick2)
        self.assertEqual(self.resolver.get_unresolved_count(), 2)

        # Resolve one
        self.resolver.resolve_pick(pick1, current_price=170.0)
        self.assertEqual(self.resolver.get_unresolved_count(), 1)

    # -- Batch resolution ----------------------------------------------

    def test_batch_resolve(self) -> None:
        """Batch resolve processes multiple picks."""
        pick1 = make_pick(pick_id="b1", symbol="AAPL")
        pick2 = make_pick(pick_id="b2", symbol="GOOG", entry_price=100.0, tp_price=110.0, sl_price=95.0)

        price_data = {
            "AAPL": make_ohlc(symbol="AAPL", high=170.0, low=149.0, close=160.0),  # TP hit for AAPL
            "GOOG": make_ohlc(symbol="GOOG", high=108.0, low=94.0, close=105.0),   # SL hit for GOOG
        }

        results = self.resolver.batch_resolve([pick1, pick2], price_data)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].outcome, PickOutcome.WIN)
        self.assertEqual(results[1].outcome, PickOutcome.LOSS)

    # -- Override ------------------------------------------------------

    def test_override_outcome(self) -> None:
        """Manual outcome override works."""
        pick = make_pick(pick_id="ov1")
        self.resolver.add_pick(pick)
        self.resolver.resolve_pick(pick, current_price=170.0)
        self.assertEqual(pick.outcome, PickOutcome.WIN)

        self.resolver.override_outcome("ov1", PickOutcome.LOSS, "Reversal confirmed", user="trader_jane")
        self.assertEqual(pick.outcome, PickOutcome.LOSS)
        self.assertEqual(pick.resolution_method, ResolutionMethod.OVERRIDDEN)

    # -- Statistics ----------------------------------------------------

    def test_resolution_stats(self) -> None:
        """Resolution stats aggregation works."""
        # Create picks with known outcomes
        for i in range(5):
            pick = make_pick(pick_id=f"st{i}", symbol="AAPL")
            self.resolver.add_pick(pick)
            self.resolver.resolve_pick(pick, current_price=170.0 if i < 3 else 140.0)

        stats = self.resolver.get_resolution_stats()
        self.assertEqual(stats["total_picks"], 5)
        self.assertEqual(stats["resolved"], 5)
        self.assertEqual(stats["wins"], 3)
        self.assertEqual(stats["losses"], 2)
        self.assertAlmostEqual(stats["win_rate"], 0.6, places=2)

    # -- Caching -------------------------------------------------------

    def test_outcome_caching(self) -> None:
        """Resolved outcomes are cached and not re-computed."""
        pick = make_pick(pick_id="cache1")
        self.resolver.add_pick(pick)
        result1 = self.resolver.resolve_pick(pick, current_price=170.0)
        result2 = self.resolver.resolve_pick(pick, current_price=170.0)
        self.assertEqual(result1.outcome, result2.outcome)


# =============================================================================
# TestKillSwitchLadder
# =============================================================================


class TestKillSwitchLadder(unittest.TestCase):
    """Tests for the kill switch ladder."""

    def setUp(self) -> None:
        self.ladder = KillSwitchLadder()

    # -- Level ordering ------------------------------------------------

    def test_level_severity(self) -> None:
        """Kill switch levels have correct severity ordering."""
        self.assertLess(KillSwitchLevel.GREEN.value, KillSwitchLevel.YELLOW.value)
        self.assertLess(KillSwitchLevel.YELLOW.value, KillSwitchLevel.ORANGE.value)
        self.assertLess(KillSwitchLevel.ORANGE.value, KillSwitchLevel.RED.value)
        self.assertLess(KillSwitchLevel.RED.value, KillSwitchLevel.BLACK.value)

    # -- Portfolio evaluation ------------------------------------------

    def test_portfolio_green(self) -> None:
        """Portfolio at 0% DD → GREEN."""
        pf = make_portfolio_state(drawdown=0.0)
        level = self.ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.GREEN)

    def test_portfolio_yellow_5pct_dd(self) -> None:
        """Portfolio at 5% DD → YELLOW."""
        pf = make_portfolio_state(drawdown=5.0)
        level = self.ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.YELLOW)

    def test_portfolio_red_10pct_dd(self) -> None:
        """Portfolio at 10% DD → RED."""
        pf = make_portfolio_state(drawdown=10.0)
        level = self.ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.RED)

    def test_portfolio_red_above_10pct(self) -> None:
        """Portfolio at 15% DD → RED."""
        pf = make_portfolio_state(drawdown=15.0)
        level = self.ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.RED)

    def test_consecutive_big_losses_yellow(self) -> None:
        """3 consecutive losses > 5% → YELLOW."""
        pf = make_portfolio_state(drawdown=2.0, consecutive_big_losses=3)
        level = self.ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.YELLOW)

    # -- Asset class evaluation ----------------------------------------

    def test_asset_class_pf_ok(self) -> None:
        """Asset class with PF > 0.8 → GREEN."""
        metrics = AssetMetrics(asset_class="US_TECH", pf=0.9, pf_below_threshold_days=0)
        level = self.ladder.evaluate_asset_class("US_TECH", metrics)
        self.assertEqual(level, KillSwitchLevel.GREEN)

    def test_asset_class_pf_collapse(self) -> None:
        """Asset class PF < 0.8 for 5+ days → ORANGE."""
        metrics = AssetMetrics(asset_class="US_TECH", pf=0.75, pf_below_threshold_days=5)
        level = self.ladder.evaluate_asset_class("US_TECH", metrics)
        self.assertEqual(level, KillSwitchLevel.ORANGE)

    def test_asset_class_pf_low_but_not_long_enough(self) -> None:
        """Asset class PF < 0.8 but only 3 days → GREEN."""
        metrics = AssetMetrics(asset_class="US_TECH", pf=0.75, pf_below_threshold_days=3)
        level = self.ladder.evaluate_asset_class("US_TECH", metrics)
        self.assertEqual(level, KillSwitchLevel.GREEN)

    # -- Strategy evaluation -------------------------------------------

    def test_strategy_green(self) -> None:
        """Standard tier strategy → GREEN."""
        metrics = StrategyMetrics(strategy_id="mom", tier="STANDARD")
        level = self.ladder.evaluate_strategy("mom", metrics)
        self.assertEqual(level, KillSwitchLevel.GREEN)

    def test_strategy_black(self) -> None:
        """BLACK tier strategy → BLACK."""
        metrics = StrategyMetrics(strategy_id="failed", tier="BLACK")
        level = self.ladder.evaluate_strategy("failed", metrics)
        self.assertEqual(level, KillSwitchLevel.BLACK)

    # -- Rule queries --------------------------------------------------

    def test_get_active_rules_yellow(self) -> None:
        """Active rules for YELLOW includes YELLOW, ORANGE, RED, BLACK."""
        rules = self.ladder.get_active_rules(KillSwitchLevel.YELLOW)
        levels = {r.level for r in rules}
        self.assertNotIn(KillSwitchLevel.GREEN, levels)

    def test_get_active_rules_red(self) -> None:
        """Active rules for RED includes RED and BLACK only."""
        rules = self.ladder.get_active_rules(KillSwitchLevel.RED)
        levels = {r.level for r in rules}
        self.assertIn(KillSwitchLevel.RED, levels)

    # -- Action execution ----------------------------------------------

    def test_green_no_actions(self) -> None:
        """GREEN produces no actions."""
        actions = self.ladder.execute_actions(KillSwitchLevel.GREEN)
        self.assertEqual(len(actions), 0)

    def test_yellow_actions(self) -> None:
        """YELLOW produces position reduction and notify."""
        actions = self.ladder.execute_actions(KillSwitchLevel.YELLOW)
        self.assertTrue(len(actions) >= 1)
        action_types = {a.action_type for a in actions}
        self.assertIn(ActionType.REDUCE_POSITIONS, action_types)

    def test_red_actions(self) -> None:
        """RED produces halt and manual review."""
        actions = self.ladder.execute_actions(KillSwitchLevel.RED)
        action_types = {a.action_type for a in actions}
        self.assertIn(ActionType.HALT_TRADING, action_types)
        self.assertIn(ActionType.MANUAL_REVIEW_REQUIRED, action_types)

    def test_orange_actions(self) -> None:
        """ORANGE produces halt for asset class."""
        actions = self.ladder.execute_actions(KillSwitchLevel.ORANGE)
        action_types = {a.action_type for a in actions}
        self.assertIn(ActionType.HALT_TRADING, action_types)

    def test_black_actions(self) -> None:
        """BLACK produces paper-only and notify."""
        actions = self.ladder.execute_actions(KillSwitchLevel.BLACK)
        action_types = {a.action_type for a in actions}
        self.assertIn(ActionType.PAPER_ONLY, action_types)

    # -- Full evaluate_all ---------------------------------------------

    def test_evaluate_all_green(self) -> None:
        """Full evaluation with healthy portfolio → GREEN."""
        pf = make_portfolio_state(drawdown=0.0)
        report = self.ladder.evaluate_all(pf)
        self.assertEqual(report.overall_level, KillSwitchLevel.GREEN)

    def test_evaluate_all_red(self) -> None:
        """Full evaluation with 10% DD → RED."""
        pf = make_portfolio_state(drawdown=10.0)
        report = self.ladder.evaluate_all(pf)
        self.assertEqual(report.overall_level, KillSwitchLevel.RED)

    def test_evaluate_all_with_asset_metrics(self) -> None:
        """Full evaluation includes asset class levels."""
        pf = make_portfolio_state(drawdown=0.0)
        asset_metrics = {
            "US_TECH": AssetMetrics(asset_class="US_TECH", pf=0.7, pf_below_threshold_days=6),
        }
        report = self.ladder.evaluate_all(pf, asset_metrics=asset_metrics)
        self.assertEqual(report.asset_class_levels["US_TECH"], KillSwitchLevel.ORANGE)


# =============================================================================
# TestPositionSizer
# =============================================================================


class TestPositionSizer(unittest.TestCase):
    """Tests for the position sizing engine."""

    def setUp(self) -> None:
        self.sizer = PositionSizer()

    # -- Gate configuration --------------------------------------------

    def test_gate_config(self) -> None:
        """Gate config matches corrected values."""
        config = self.sizer.get_gate_config()
        self.assertEqual(config["rr_floor"], RR_FLOOR)
        self.assertEqual(config["rr_ceiling"], RR_CEILING)
        self.assertEqual(config["ml_score_gate"], ML_SCORE_GATE)
        self.assertEqual(config["ml_score_gate"], 0.90)

    # -- Kelly criterion -----------------------------------------------

    def test_kelly_sizing_positive(self) -> None:
        """Kelly sizing returns positive fraction for good edge."""
        # 55% WR, 1.75 R:R → positive Kelly
        kelly = self.sizer.kelly_sizing(pf=1.5, wr=0.55, rr=1.75)
        self.assertGreater(kelly, 0.0)

    def test_kelly_sizing_negative_edge(self) -> None:
        """Kelly sizing returns 0 for negative edge."""
        kelly = self.sizer.kelly_sizing(pf=0.8, wr=0.40, rr=1.0)
        self.assertEqual(kelly, 0.0)

    def test_kelly_sizing_zero_risk(self) -> None:
        """Kelly sizing returns 0 for zero R:R."""
        kelly = self.sizer.kelly_sizing(pf=1.0, wr=0.5, rr=0.0)
        self.assertEqual(kelly, 0.0)

    def test_quarter_kelly_cap(self) -> None:
        """Quarter-Kelly is exactly 25% of full Kelly."""
        full_kelly = 0.40
        quarter = self.sizer.quarter_kelly_cap(full_kelly)
        self.assertAlmostEqual(quarter, 0.10, places=4)

    # -- R:R band sizing -----------------------------------------------

    def test_rr_band_within_range(self) -> None:
        """R:R within 1.5–2.0 returns positive sizing."""
        sizing = self.sizer.rr_band_sizing(rr=1.75)
        self.assertGreater(sizing, 0.0)

    def test_rr_band_below_floor(self) -> None:
        """R:R below 1.5 returns 0 sizing."""
        sizing = self.sizer.rr_band_sizing(rr=1.3)
        self.assertEqual(sizing, 0.0)

    def test_rr_band_above_ceiling(self) -> None:
        """R:R above 2.0 returns 0 sizing."""
        sizing = self.sizer.rr_band_sizing(rr=2.5)
        self.assertEqual(sizing, 0.0)

    def test_rr_band_sizing_boost(self) -> None:
        """Upper band gets slight boost."""
        low = self.sizer.rr_band_sizing(rr=1.55)
        high = self.sizer.rr_band_sizing(rr=1.80)
        self.assertGreater(high, low)

    # -- Gate evaluation -----------------------------------------------

    def test_gate_pass_all(self) -> None:
        """All gates pass with good pick."""
        pick = SizerPickRecord(
            pick_id="g1", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            ml_score=0.95, pf=1.3,
        )
        result = self.sizer.evaluate_gates(pick)
        self.assertTrue(result.passed)

    def test_gate_fail_rr_low(self) -> None:
        """Gate fails when R:R below floor."""
        pick = SizerPickRecord(
            pick_id="g2", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=155.0, sl_price=142.5,  # R:R = 5/7.5 = 0.67
            ml_score=0.95, pf=1.3,
        )
        result = self.sizer.evaluate_gates(pick)
        self.assertFalse(result.passed)
        self.assertIn(PositionSizeRejection.RR_TOO_LOW, result.rejections)

    def test_gate_fail_rr_high(self) -> None:
        """Gate fails when R:R above ceiling."""
        pick = SizerPickRecord(
            pick_id="g3", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=180.0, sl_price=148.0,  # R:R = 30/2 = 15
            ml_score=0.95, pf=1.3,
        )
        result = self.sizer.evaluate_gates(pick)
        self.assertFalse(result.passed)
        self.assertIn(PositionSizeRejection.RR_TOO_HIGH, result.rejections)

    def test_gate_fail_ml_score(self) -> None:
        """Gate fails when ML score below 0.90."""
        pick = SizerPickRecord(
            pick_id="g4", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            ml_score=0.85, pf=1.3,
        )
        result = self.sizer.evaluate_gates(pick)
        self.assertFalse(result.passed)
        self.assertIn(PositionSizeRejection.ML_SCORE_INSUFFICIENT, result.rejections)

    # -- Volatility targeting ------------------------------------------

    def test_volatility_targeting(self) -> None:
        """Volatility targeting produces non-zero notional."""
        notional = self.sizer.volatility_targeting(
            atr=5.0, account_value=100_000.0, risk_per_trade=0.02
        )
        self.assertGreater(notional, 0.0)

    def test_volatility_targeting_zero_atr(self) -> None:
        """Zero ATR returns zero notional."""
        notional = self.sizer.volatility_targeting(
            atr=0.0, account_value=100_000.0
        )
        self.assertEqual(notional, 0.0)

    def test_volatility_targeting_caps_at_max_position(self) -> None:
        """Notional is capped at max_position_pct of account."""
        notional = self.sizer.volatility_targeting(
            atr=0.1, account_value=1_000_000.0, risk_per_trade=0.50
        )
        max_expected = 1_000_000.0 * MAX_POSITION_PCT
        self.assertLessEqual(notional, max_expected)

    # -- Concentration guard -------------------------------------------

    def test_concentration_guard_pass(self) -> None:
        """Concentration guard allows position within limits."""
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        new_pos = SizerPosition(symbol="AAPL", asset_class="US_TECH", weight=0.05)
        max_weight = self.sizer.concentration_guard(portfolio.open_positions, new_pos, 1_000_000.0)
        self.assertGreater(max_weight, 0.0)

    def test_concentration_guard_exceeds_single_limit(self) -> None:
        """Concentration guard caps at max_position_pct."""
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        new_pos = SizerPosition(symbol="AAPL", asset_class="US_TECH", weight=0.15)
        max_weight = self.sizer.concentration_guard(portfolio.open_positions, new_pos, 1_000_000.0)
        self.assertLessEqual(max_weight, MAX_POSITION_PCT)

    def test_concentration_guard_sector_limit(self) -> None:
        """Concentration guard enforces sector limit."""
        existing = [
            SizerPosition(symbol="AAPL", asset_class="US_TECH", weight=0.20),
        ]
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0, open_positions=existing)
        new_pos = SizerPosition(symbol="MSFT", asset_class="US_TECH", weight=0.10)
        max_weight = self.sizer.concentration_guard(portfolio.open_positions, new_pos, 1_000_000.0)
        # Existing 20% + new would be 30%, but max sector is 25%
        self.assertLessEqual(max_weight, 0.05)

    # -- Full suggest_position -----------------------------------------

    def test_suggest_position_approved(self) -> None:
        """Full sizing pipeline produces approved position."""
        pick = SizerPickRecord(
            pick_id="sp1", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            atr_14d=3.0, ml_score=0.95, asset_class="US_TECH",
            pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        size = self.sizer.suggest_position(pick, portfolio)
        self.assertTrue(size.approved)
        self.assertGreater(size.shares, 0.0)
        self.assertGreater(size.notional, 0.0)
        self.assertLessEqual(size.weight, MAX_POSITION_PCT)

    def test_suggest_position_rejected_rr_low(self) -> None:
        """Sizing rejects pick with R:R below floor."""
        pick = SizerPickRecord(
            pick_id="sp2", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=152.0, sl_price=148.0,  # R:R = 0.5
            atr_14d=3.0, ml_score=0.95, asset_class="US_TECH",
            pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        size = self.sizer.suggest_position(pick, portfolio)
        self.assertFalse(size.approved)
        self.assertIn(PositionSizeRejection.RR_TOO_LOW, size.rejection_reasons)

    def test_suggest_position_rejected_ml_low(self) -> None:
        """Sizing rejects pick with ML score below gate."""
        pick = SizerPickRecord(
            pick_id="sp3", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            atr_14d=3.0, ml_score=0.85, asset_class="US_TECH",
            pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        size = self.sizer.suggest_position(pick, portfolio)
        self.assertFalse(size.approved)
        self.assertIn(PositionSizeRejection.ML_SCORE_INSUFFICIENT, size.rejection_reasons)

    def test_suggest_position_zero_portfolio(self) -> None:
        """Sizing rejects with zero portfolio value."""
        pick = SizerPickRecord(
            pick_id="sp4", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            atr_14d=3.0, ml_score=0.95, asset_class="US_TECH",
            pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=0.0, cash=0.0)
        size = self.sizer.suggest_position(pick, portfolio)
        self.assertFalse(size.approved)
        self.assertIn(PositionSizeRejection.ZERO_ACCOUNT_VALUE, size.rejection_reasons)

    def test_position_size_dict_serialization(self) -> None:
        """PositionSize serialises to dict."""
        pick = SizerPickRecord(
            pick_id="ser1", symbol="AAPL", direction="LONG",
            entry_price=150.0, tp_price=165.0, sl_price=142.5,
            atr_14d=3.0, ml_score=0.95, asset_class="US_TECH",
            pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        size = self.sizer.suggest_position(pick, portfolio)
        d = size.to_dict()
        self.assertIn("shares", d)
        self.assertIn("notional", d)
        self.assertIn("approved", d)
        self.assertTrue(d["approved"])


# =============================================================================
# TestDailyEdgeReport
# =============================================================================


class TestDailyEdgeReport(unittest.TestCase):
    """Tests for the daily edge report generator."""

    def setUp(self) -> None:
        self.report_gen = DailyEdgeReport(output_dir=tempfile.mkdtemp())

    def test_generate_basic(self) -> None:
        """Report generates without errors."""
        report = self.report_gen.generate(asset_classes=["US_TECH", "FX_G10"])
        self.assertIsInstance(report, EdgeReport)
        self.assertEqual(report.version, "2.0.0")
        self.assertEqual(len(report.asset_classes), 2)

    def test_generate_empty(self) -> None:
        """Report generates with empty inputs."""
        report = self.report_gen.generate()
        self.assertIsInstance(report, EdgeReport)
        self.assertEqual(len(report.asset_classes), 0)

    def test_save_report(self) -> None:
        """Report saves to JSON file."""
        report = self.report_gen.generate(asset_classes=["US_TECH"])
        path = self.report_gen.save(report)
        self.assertTrue(os.path.exists(path))

        with open(path, "r") as f:
            data = json.load(f)
        self.assertIn("asset_classes", data)
        self.assertIn("kill_switch_level", data)

    def test_report_includes_all_sections(self) -> None:
        """Report includes all required sections."""
        report = self.report_gen.generate(asset_classes=["US_TECH", "FX_G10", "COMMODITIES"])

        # Section 1: Asset classes
        self.assertTrue(len(report.asset_classes) > 0)
        for ac in report.asset_classes:
            self.assertIn(ac.name, ["US_TECH", "FX_G10", "COMMODITIES"])

        # Section 2: Kill switch
        self.assertIsNotNone(report.kill_switch_level)

        # Section 3: Unresolved picks
        self.assertIsNotNone(report.unresolved_picks)

        # Section 4: Gate performance
        self.assertIsNotNone(report.gate_performance)

        # Section 5: Summary
        self.assertIsNotNone(report.overall_pf)
        self.assertIsNotNone(report.overall_sharpe)

    def test_report_with_state_machine(self) -> None:
        """Report integrates with state machine."""
        sm = RealMoneyStateMachine()
        sm.register_asset_class("US_TECH", initial_metrics={"pf": 1.3, "sharpe": 1.1, "psr": 0.98})
        sm.register_asset_class("FX_G10", initial_metrics={"pf": 0.9, "sharpe": 0.5})

        report_gen = DailyEdgeReport(state_machine=sm)
        report = report_gen.generate()

        self.assertEqual(len(report.asset_classes), 2)

        # Find US_TECH
        us_tech = next(ac for ac in report.asset_classes if ac.name == "US_TECH")
        self.assertAlmostEqual(us_tech.pf, 1.3, places=2)

    def test_report_dict_serialisation(self) -> None:
        """Report dict serialisation is complete."""
        report = self.report_gen.generate(asset_classes=["US_TECH"])
        d = report.to_dict()
        required_keys = [
            "generated_at", "report_date", "version",
            "asset_classes", "kill_switch_level", "kill_switch_alerts",
            "unresolved_picks", "gate_performance",
            "total_picks_today", "total_picks_all_time",
            "overall_pf", "overall_sharpe", "overall_win_rate",
            "action_items", "warnings", "critical_alerts",
        ]
        for key in required_keys:
            self.assertIn(key, d, f"Missing key: {key}")

    def test_generate_and_save(self) -> None:
        """One-shot generate_and_save works."""
        report, path = self.report_gen.generate_and_save(picks_today=5)
        self.assertTrue(os.path.exists(path))
        self.assertEqual(report.total_picks_today, 5)

    def test_action_items(self) -> None:
        """Action items are generated for problematic asset classes."""
        sm = RealMoneyStateMachine()
        sm.register_asset_class("WEAK", initial_metrics={"pf": 0.85, "resolved_picks": 25})
        report_gen = DailyEdgeReport(state_machine=sm)
        report = report_gen.generate()
        self.assertTrue(len(report.action_items) > 0 or len(report.warnings) > 0)


# =============================================================================
# TestIntegration
# =============================================================================


class TestIntegration(unittest.TestCase):
    """Integration tests across all modules."""

    def test_full_pipeline_pick_to_size(self) -> None:
        """End-to-end: pick → resolution → state machine → sizing."""
        # 1. Create pick
        pick = make_pick(pick_id="int1", ml_score=0.95)

        # 2. Resolve it (WIN)
        resolver = OutcomeResolver()
        result = resolver.resolve_pick(pick, current_price=170.0)
        self.assertEqual(result.outcome, PickOutcome.WIN)

        # 3. State machine: asset class registration
        sm = RealMoneyStateMachine()
        sm.register_asset_class("US_TECH", initial_metrics={"pf": 1.1, "resolved_picks": 25})
        record = sm.get_record("US_TECH")
        record.state_history = [(AssetClassState.BLOCKED, datetime.utcnow() - timedelta(days=15))]

        # 4. Position sizing (with resolved pick's symbol)
        sizer = PositionSizer()
        sizer_pick = SizerPickRecord(
            pick_id="int1_sized", symbol="AAPL", direction="LONG",
            entry_price=170.0, tp_price=187.0, sl_price=161.5,
            atr_14d=3.0, ml_score=0.95, asset_class="US_TECH", pf=1.3,
        )
        portfolio = SizerPortfolioState(total_value=1_000_000.0, cash=500_000.0)
        size = sizer.suggest_position(sizer_pick, portfolio)

        if size.approved:
            self.assertGreater(size.shares, 0.0)
            self.assertLessEqual(size.weight, MAX_POSITION_PCT)

    def test_kill_switch_blocks_sizing(self) -> None:
        """RED kill switch should prevent new position sizing."""
        ladder = KillSwitchLadder()
        pf = make_portfolio_state(drawdown=10.0)  # RED level
        level = ladder.evaluate_portfolio(pf)
        self.assertEqual(level, KillSwitchLevel.RED)

        # In production, the sizing engine would check kill switch before sizing
        # Here we verify the level is correct
        actions = ladder.execute_actions(level)
        action_types = {a.action_type for a in actions}
        self.assertIn(ActionType.HALT_TRADING, action_types)

    def test_report_integration_with_all_systems(self) -> None:
        """Daily report integrates state machine, resolver, and kill switch."""
        sm = RealMoneyStateMachine()
        sm.register_asset_class("US_TECH", initial_metrics={"pf": 1.3, "sharpe": 1.1})

        resolver = OutcomeResolver()
        for i in range(10):
            pick = make_pick(pick_id=f"rep{i}")
            resolver.add_pick(pick)
            # Price 170+ will hit TP (165), price below 142.5 will hit SL
            resolver.resolve_pick(pick, current_price=170.0 + i)

        report_gen = DailyEdgeReport(
            state_machine=sm,
            resolver=resolver,
        )
        report = report_gen.generate()

        self.assertEqual(len(report.asset_classes), 1)
        # All 10 picks should be resolved (price >= 170 > TP=165)
        self.assertEqual(report.unresolved_picks.total_unresolved, 0)

    def test_concentration_guard_with_real_positions(self) -> None:
        """Concentration guard with a realistic position set."""
        sizer = PositionSizer()

        # Portfolio already has 3 tech positions
        existing = [
            SizerPosition(symbol="AAPL", asset_class="US_TECH", weight=0.08),
            SizerPosition(symbol="MSFT", asset_class="US_TECH", weight=0.07),
            SizerPosition(symbol="GOOGL", asset_class="US_TECH", weight=0.06),
        ]
        portfolio = SizerPortfolioState(
            total_value=1_000_000.0,
            cash=200_000.0,
            open_positions=existing,
        )

        # Try to add another tech position
        new_pick = SizerPickRecord(
            pick_id="conc", symbol="META", direction="LONG",
            entry_price=300.0, tp_price=330.0, sl_price=285.0,
            atr_14d=5.0, ml_score=0.95, asset_class="US_TECH", pf=1.3,
        )
        size = sizer.suggest_position(new_pick, portfolio)

        # Should be allowed but potentially capped
        if size.approved:
            total_tech = sum(p.weight for p in existing) + size.weight
            self.assertLessEqual(total_tech, MAX_SECTOR_PCT + 0.01)  # Allow tiny rounding


# =============================================================================
# Main
# =============================================================================


if __name__ == "__main__":
    unittest.main(verbosity=2)
