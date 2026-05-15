"""
test_pr4_package.py — Comprehensive tests for PR4 commodity, futures, options, and CEF.

This test suite validates:
    1. TripleScreenCommodity — momentum, term structure, volatility screens
    2. FuturesAccumulator — Donchian breakout, COT, roll yield
    3. DefinedRiskOptions — credit spreads, iron condors, safety checks
    4. CEFNavStrategy — NAV discount mean reversion

Run with: pytest test_pr4_package.py -v
or:       python test_pr4_package.py
"""

from __future__ import annotations

import logging
import sys
import unittest
from datetime import datetime
from typing import Any, Dict, List, Optional

# Add parent to path for imports
sys.path.insert(0, str(__file__).rsplit("/", 1)[0])

import numpy as np

# Module imports
from commodity_triple_screen import (
    COMMODITY_SYMBOLS,
    CONFIDENCE_THRESHOLD,
    MOMENTUM_WEIGHT,
    TERM_STRUCTURE_WEIGHT,
    VOLATILITY_WEIGHT,
    CommodityPick,
    ScreenScores,
    TripleScreenCommodity,
)
from futures_accumulation import (
    DONCHIAN_PERIOD,
    GATE_FWD_WR_PCT,
    GATE_SCORE_FLOOR,
    PRIORITY_MARKETS,
    CFTCCOTAnalyzer,
    DonchianBreakout,
    FuturesAccumulator,
    GateConfig,
    RollYieldOverlay,
)
from options_defined_risk import (
    CREDIT_MIN_PCT,
    DTE_MAXIMUM,
    DTE_MINIMUM,
    IV_RANK_MINIMUM,
    MAX_PORTFOLIO_ALLOCATION,
    DefinedRiskOptions,
    OptionsGateConfig,
    OptionsPick,
    OptionsStrategy,
    SpreadType,
)
from cef_nav_strategy import (
    CEFNavStrategy,
    CEFNavFetcher,
    CEFPick,
    MAX_ALLOCATION_PCT,
    MIN_DISCOUNT_PCT,
    MIN_HOLD_DAYS,
    NAVData,
)

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_mock_commodity_pick(confidence: float = 0.75, symbol: str = "CL=F") -> CommodityPick:
    """Create a mock CommodityPick for testing."""
    return CommodityPick(
        symbol=symbol,
        direction="LONG",
        confidence=confidence,
        screen_scores=ScreenScores(
            momentum=0.70,
            term_structure=0.65,
            volatility=0.80,
            seasonality=0.05,
        ),
        composite_formula="0.40*0.70 + 0.35*0.65 + 0.25*0.80 + 0.05 = 0.75",
        seasonality_applied=True,
        metadata={"composite_score": confidence},
    )


def make_mock_options_pick(strategy: OptionsStrategy = OptionsStrategy.CREDIT_SPREAD) -> OptionsPick:
    """Create a mock OptionsPick for testing."""
    return OptionsPick(
        underlying="SPY",
        strategy=strategy,
        spread_type=SpreadType.BULL_PUT if strategy == OptionsStrategy.CREDIT_SPREAD else None,
        direction="LONG",
        short_strike=420.0,
        long_strike=415.0,
        spread_width=5.0,
        credit_received=1.50,
        risk_reward_ratio=0.43,
        max_profit=1.50,
        max_loss=3.50,
        dte=35,
        iv_rank=55.0,
        delta=-0.10,
        theta=0.05,
        vega=-0.02,
        gamma=0.01,
        confidence=0.72,
        timestamp=datetime.now(),
    )


def make_mock_nav_data(ticker: str = "PDI", discount: float = 12.0) -> NAVData:
    """Create mock NAV data for testing."""
    return NAVData(
        ticker=ticker,
        nav=25.00,
        market_price=25.00 * (1 - discount / 100),
        discount_pct=discount,
        discount_vs_52w_avg=2.5,
        distribution_rate=8.5,
        leverage_ratio=0.28,
        total_assets=2_500_000_000,
        expense_ratio=1.45,
        timestamp=datetime.now(),
        source="test",
    )


# ---------------------------------------------------------------------------
# TripleScreenCommodity Tests
# ---------------------------------------------------------------------------

class TestTripleScreenCommodity(unittest.TestCase):
    """Test the triple-screen commodity momentum system."""

    def test_init_default_weights(self):
        """Screen weights must sum to 1.0."""
        screen = TripleScreenCommodity()
        weights = screen.weights
        total = sum(weights.values())
        self.assertAlmostEqual(total, 1.0, places=5)

    def test_init_custom_weights(self):
        """Custom weights are accepted when valid."""
        screen = TripleScreenCommodity(
            momentum_weight=0.50,
            term_weight=0.30,
            vol_weight=0.20,
        )
        self.assertEqual(screen.weights["momentum"], 0.50)

    def test_init_invalid_weights(self):
        """Invalid weights (not summing to 1.0) raise ValueError."""
        with self.assertRaises(ValueError):
            TripleScreenCommodity(
                momentum_weight=0.50,
                term_weight=0.50,
                vol_weight=0.50,  # sums to 1.5
            )

    def test_symbols_list(self):
        """Symbols list should not be empty."""
        screen = TripleScreenCommodity()
        self.assertGreater(len(screen.symbols), 0)

    def test_momentum_screen_returns_scalar(self):
        """Momentum screen returns a float in [0, 1]."""
        screen = TripleScreenCommodity()
        score = screen.momentum_screen("CL=F")
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_term_structure_screen_returns_scalar(self):
        """Term structure screen returns a float in [0, 1]."""
        screen = TripleScreenCommodity()
        score = screen.term_structure_screen("CL=F")
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_volatility_screen_returns_scalar(self):
        """Volatility screen returns a float in [0, 1]."""
        screen = TripleScreenCommodity()
        score = screen.volatility_screen("CL=F")
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_seasonality_filter_range(self):
        """Seasonality bias is in [-0.2, 0.2]."""
        screen = TripleScreenCommodity()
        for month in range(1, 13):
            bias = screen.seasonality_filter("CL=F", month=month)
            self.assertGreaterEqual(bias, -0.2)
            self.assertLessEqual(bias, 0.2)

    def test_composite_signal_structure(self):
        """Composite signal returns valid CommodityPick or None."""
        screen = TripleScreenCommodity()
        pick = screen.composite_signal("CL=F")
        # May return None if data insufficient, but if it returns, it must be valid
        if pick is not None:
            self.assertIn(pick.direction, ["LONG", "SHORT"])
            self.assertGreaterEqual(pick.confidence, 0.0)
            self.assertLessEqual(pick.confidence, 1.0)
            self.assertIsNotNone(pick.screen_scores)

    def test_confidence_threshold_critical(self):
        """CRITICAL: Confidence >= 0.70 is the lifeline.

        PF 1.34 above threshold vs 0.20-0.43 below.
        """
        screen = TripleScreenCommodity(confidence_threshold=0.70)
        self.assertEqual(screen._conf_thresh, 0.70)

    def test_to_pick_record(self):
        """Conversion to PickRecord works correctly."""
        screen = TripleScreenCommodity()
        mock = make_mock_commodity_pick(confidence=0.75)
        record = screen.to_pick_record(mock)
        self.assertEqual(record.symbol, "CL=F")
        self.assertEqual(record.direction, "LONG")
        self.assertEqual(record.strategy, "triple_screen_commodity")

    def test_screen_report_structure(self):
        """Screen report has expected structure."""
        screen = TripleScreenCommodity()
        report = screen.get_screen_report()
        self.assertIn("timestamp", report)
        self.assertIn("threshold", report)
        self.assertIn("weights", report)
        self.assertIn("signals", report)


# ---------------------------------------------------------------------------
# FuturesAccumulator Tests
# ---------------------------------------------------------------------------

class TestFuturesAccumulator(unittest.TestCase):
    """Test the futures accumulation mode."""

    def test_init_default_markets(self):
        """Default priority markets are set."""
        acc = FuturesAccumulator()
        self.assertEqual(len(acc.priority_markets), len(PRIORITY_MARKETS))

    def test_init_custom_markets(self):
        """Custom markets are accepted."""
        custom = ["ES=F", "CL=F"]
        acc = FuturesAccumulator(markets=custom)
        self.assertEqual(acc.priority_markets, custom)

    def test_gate_config(self):
        """Gate config has expected values."""
        acc = FuturesAccumulator()
        gate = acc.gate_config
        self.assertEqual(gate.score_floor, GATE_SCORE_FLOOR)
        self.assertEqual(gate.fwd_wr_pct, GATE_FWD_WR_PCT)

    def test_accumulation_mode_gate(self):
        """Gate returns GateConfig instance."""
        acc = FuturesAccumulator()
        gate = acc.accumulation_mode_gate()
        self.assertIsInstance(gate, GateConfig)

    def test_donchian_breakout(self):
        """Donchian breakout returns PickRecord or None."""
        acc = FuturesAccumulator()
        signal = acc.donchian_breakout("ES=F")
        # May be None in flat markets
        if signal is not None:
            self.assertIn(signal.direction, ["LONG", "SHORT"])
            self.assertGreater(signal.confidence, 0)

    def test_donchian_breakout_custom_period(self):
        """Donchian breakout works with custom period."""
        acc = FuturesAccumulator()
        signal = acc.donchian_breakout("ES=F", period=10)
        if signal is not None:
            self.assertIn(signal.direction, ["LONG", "SHORT"])

    def test_roll_yield_overlay(self):
        """Roll yield overlay returns RollYieldInfo or None."""
        acc = FuturesAccumulator()
        roll = acc.roll_yield_overlay("CL=F")
        if roll is not None:
            self.assertIsInstance(roll.roll_yield_annual, float)

    def test_cot_positioning(self):
        """COT positioning returns COTPositioning or None."""
        acc = FuturesAccumulator()
        cot = acc.cot_positioning("ES=F")
        if cot is not None:
            self.assertIn(cot.signal, ["LONG", "SHORT", "NEUTRAL"])
            self.assertGreaterEqual(cot.cot_index, 0)
            self.assertLessEqual(cot.cot_index, 100)

    def test_composite_signal_structure(self):
        """Composite signal has expected structure."""
        acc = FuturesAccumulator()
        signal = acc.composite_signal("ES=F")
        if signal is not None:
            self.assertIn(signal.direction, ["LONG", "SHORT"])
            self.assertIn("scores", signal.metadata)

    def test_shadow_mode(self):
        """Shadow mode flag is respected."""
        acc = FuturesAccumulator(shadow_mode=True)
        self.assertTrue(acc.is_shadow_mode)

    def test_report_structure(self):
        """Accumulation report has expected fields."""
        acc = FuturesAccumulator()
        report = acc.get_accumulation_report()
        self.assertIn("shadow_mode", report)
        self.assertIn("gate_config", report)
        self.assertIn("priority_markets", report)


# ---------------------------------------------------------------------------
# DefinedRiskOptions Tests
# ---------------------------------------------------------------------------

class TestDefinedRiskOptions(unittest.TestCase):
    """Test defined-risk options strategies."""

    def test_init_default_config(self):
        """Default config is used when not provided."""
        opts = DefinedRiskOptions()
        self.assertEqual(opts._config.iv_rank_min, IV_RANK_MINIMUM)

    def test_init_custom_config(self):
        """Custom config is respected."""
        cfg = OptionsGateConfig(iv_rank_min=40.0)
        opts = DefinedRiskOptions(config=cfg)
        self.assertEqual(opts._config.iv_rank_min, 40.0)

    def test_dte_filter_accept(self):
        """DTE in 30-45 range is accepted."""
        opts = DefinedRiskOptions()
        self.assertTrue(opts.dte_filter(35))
        self.assertTrue(opts.dte_filter(30))
        self.assertTrue(opts.dte_filter(45))

    def test_dte_filter_reject_low(self):
        """DTE below 30 is rejected."""
        opts = DefinedRiskOptions()
        self.assertFalse(opts.dte_filter(29))
        self.assertFalse(opts.dte_filter(15))

    def test_dte_filter_reject_high(self):
        """DTE above 45 is rejected."""
        opts = DefinedRiskOptions()
        self.assertFalse(opts.dte_filter(46))
        self.assertFalse(opts.dte_filter(90))

    def test_iv_rank_calculation(self):
        """IV rank calculation is correct."""
        opts = DefinedRiskOptions()
        rank = opts.iv_rank("SPY", iv_30d=0.20, iv_1yr_high=0.30, iv_1yr_low=0.10)
        self.assertAlmostEqual(rank, 50.0, places=1)

    def test_iv_rank_low(self):
        """IV rank = 0 when at 52w low."""
        opts = DefinedRiskOptions()
        rank = opts.iv_rank("SPY", iv_30d=0.10, iv_1yr_high=0.30, iv_1yr_low=0.10)
        self.assertAlmostEqual(rank, 0.0, places=1)

    def test_iv_rank_high(self):
        """IV rank = 100 when at 52w high."""
        opts = DefinedRiskOptions()
        rank = opts.iv_rank("SPY", iv_30d=0.30, iv_1yr_high=0.30, iv_1yr_low=0.10)
        self.assertAlmostEqual(rank, 100.0, places=1)

    def test_iv_rank_clipped(self):
        """IV rank is clipped to [0, 100]."""
        opts = DefinedRiskOptions()
        rank = opts.iv_rank("SPY", iv_30d=0.50, iv_1yr_high=0.30, iv_1yr_low=0.10)
        self.assertEqual(rank, 100.0)

    def test_greeks_check_pass(self):
        """Positive theta, small delta passes."""
        opts = DefinedRiskOptions()
        self.assertTrue(opts.greeks_check(delta=0.05, theta=0.03, vega=-0.01))

    def test_greeks_check_fail_negative_theta(self):
        """Negative theta fails."""
        opts = DefinedRiskOptions()
        self.assertFalse(opts.greeks_check(delta=0.05, theta=-0.01, vega=-0.01))

    def test_greeks_check_fail_large_delta(self):
        """Large delta fails."""
        opts = DefinedRiskOptions()
        self.assertFalse(opts.greeks_check(delta=0.20, theta=0.03, vega=-0.01))

    def test_greeks_check_fail_large_vega(self):
        """Large vega fails."""
        opts = DefinedRiskOptions()
        self.assertFalse(opts.greeks_check(delta=0.05, theta=0.03, vega=0.10))

    def test_calculate_rr(self):
        """Risk:reward calculation is correct."""
        opts = DefinedRiskOptions()
        rr = opts.calculate_rr_spread(short_strike=420, long_strike=415, credit=1.50)
        self.assertAlmostEqual(rr, 1.50 / 3.50, places=4)

    def test_calculate_rr_infinite(self):
        """Risk:reward is inf when risk is zero."""
        opts = DefinedRiskOptions()
        rr = opts.calculate_rr_spread(short_strike=420, long_strike=415, credit=5.0)
        self.assertTrue(np.isinf(rr) or rr > 100)

    def test_safety_check_pass(self):
        """Valid options pick passes all safety checks."""
        opts = DefinedRiskOptions()
        pick = make_mock_options_pick()
        self.assertTrue(opts.safety_check(pick))

    def test_safety_check_fail_iv_rank(self):
        """Pick with IV rank below minimum is rejected."""
        opts = DefinedRiskOptions()
        pick = make_mock_options_pick()
        # Override IV rank to below threshold
        pick = OptionsPick(
            underlying="SPY",
            strategy=OptionsStrategy.CREDIT_SPREAD,
            spread_type=SpreadType.BULL_PUT,
            direction="LONG",
            short_strike=420.0,
            long_strike=415.0,
            spread_width=5.0,
            credit_received=1.50,
            risk_reward_ratio=0.43,
            max_profit=1.50,
            max_loss=3.50,
            dte=35,
            iv_rank=15.0,  # below 30 threshold
            delta=-0.10,
            theta=0.05,
            vega=-0.02,
            gamma=0.01,
            confidence=0.72,
            timestamp=datetime.now(),
        )
        self.assertFalse(opts.safety_check(pick))

    def test_safety_check_fail_dte(self):
        """Pick with invalid DTE is rejected."""
        opts = DefinedRiskOptions()
        pick = OptionsPick(
            underlying="SPY",
            strategy=OptionsStrategy.CREDIT_SPREAD,
            spread_type=SpreadType.BULL_PUT,
            direction="LONG",
            short_strike=420.0,
            long_strike=415.0,
            spread_width=5.0,
            credit_received=1.50,
            risk_reward_ratio=0.43,
            max_profit=1.50,
            max_loss=3.50,
            dte=20,  # below 30 minimum
            iv_rank=55.0,
            delta=-0.10,
            theta=0.05,
            vega=-0.02,
            gamma=0.01,
            confidence=0.72,
            timestamp=datetime.now(),
        )
        self.assertFalse(opts.safety_check(pick))

    def test_safety_check_fail_credit_ratio(self):
        """Pick with credit ratio below 15% is rejected."""
        opts = DefinedRiskOptions()
        pick = OptionsPick(
            underlying="SPY",
            strategy=OptionsStrategy.CREDIT_SPREAD,
            spread_type=SpreadType.BULL_PUT,
            direction="LONG",
            short_strike=420.0,
            long_strike=415.0,
            spread_width=5.0,
            credit_received=0.50,  # only 10% of spread width
            risk_reward_ratio=0.11,
            max_profit=0.50,
            max_loss=4.50,
            dte=35,
            iv_rank=55.0,
            delta=-0.10,
            theta=0.05,
            vega=-0.02,
            gamma=0.01,
            confidence=0.72,
            timestamp=datetime.now(),
        )
        self.assertFalse(opts.safety_check(pick))

    def test_credit_spread_signal_returns_dict_or_none(self):
        """Credit spread signal returns dict or None."""
        opts = DefinedRiskOptions()
        signal = opts.credit_spread_signal("SPY")
        if signal is not None:
            self.assertIn("strategy", signal)
            self.assertIn("credit_received", signal)
            self.assertIn("iv_rank", signal)

    def test_iron_condor_signal_returns_dict_or_none(self):
        """Iron condor signal returns dict or None."""
        opts = DefinedRiskOptions()
        signal = opts.iron_condor_signal("SPY")
        if signal is not None:
            self.assertEqual(signal["strategy"], OptionsStrategy.IRON_CONDOR)
            self.assertIn("credit_received", signal)

    def test_to_options_pick(self):
        """Conversion to OptionsPick works."""
        opts = DefinedRiskOptions()
        mock_signal = {
            "underlying": "SPY",
            "strategy": OptionsStrategy.CREDIT_SPREAD,
            "spread_type": SpreadType.BULL_PUT,
            "direction": "LONG",
            "short_strike": 420.0,
            "long_strike": 415.0,
            "spread_width": 5.0,
            "credit_received": 1.50,
            "risk_reward_ratio": 0.43,
            "max_profit": 1.50,
            "max_loss": 3.50,
            "dte": 35,
            "iv_rank": 55.0,
            "delta": -0.25,
            "theta": 0.05,
            "vega": -0.02,
            "gamma": 0.01,
            "confidence": 0.72,
        }
        pick = DefinedRiskOptions.to_options_pick(mock_signal)
        self.assertIsInstance(pick, OptionsPick)
        self.assertEqual(pick.underlying, "SPY")

    def test_paper_trade_stats_empty(self):
        """Paper trade stats with no trades."""
        opts = DefinedRiskOptions()
        stats = opts.get_paper_trade_stats()
        self.assertEqual(stats["trades"], 0)
        self.assertFalse(stats["ready_for_live"])

    def test_paper_trade_start(self):
        """Starting a paper trade adds to tracking."""
        opts = DefinedRiskOptions()
        pick = make_mock_options_pick()
        record = opts.start_paper_trade(pick)
        self.assertEqual(record.status, "OPEN")
        self.assertEqual(len(opts._paper_trades), 1)

    def test_scan_universe(self):
        """Scan universe returns list of OptionsPick."""
        opts = DefinedRiskOptions()
        picks = opts.scan_universe(["SPY"])
        self.assertIsInstance(picks, list)

    def test_allocation_cap(self):
        """Max portfolio allocation is 5%."""
        self.assertEqual(MAX_PORTFOLIO_ALLOCATION, 0.05)


# ---------------------------------------------------------------------------
# CEFNavStrategy Tests
# ---------------------------------------------------------------------------

class TestCEFNavStrategy(unittest.TestCase):
    """Test CEF NAV discount mean reversion strategy."""

    def test_init_default_watchlist(self):
        """Default watchlist is loaded."""
        strat = CEFNavStrategy()
        self.assertGreater(len(strat.watchlist), 0)

    def test_init_custom_watchlist(self):
        """Custom watchlist is accepted."""
        custom = ["PDI", "PTY"]
        strat = CEFNavStrategy(watchlist=custom)
        self.assertEqual(strat.watchlist, custom)

    def test_allocation_cap(self):
        """Allocation cap returns expected value."""
        self.assertEqual(CEFNavStrategy.allocation_cap(), MAX_ALLOCATION_PCT)

    def test_minimum_hold_days(self):
        """Minimum hold days is 30."""
        self.assertEqual(CEFNavStrategy.minimum_hold_days(), MIN_HOLD_DAYS)

    def test_discount_signal_with_mock(self):
        """Discount signal logic with known values."""
        strat = CEFNavStrategy(watchlist=["TEST"])

        # Patch the fetcher
        nav_data = make_mock_nav_data(ticker="TEST", discount=12.0)

        class MockFetcher:
            def fetch_nav_data(self, ticker: str):
                return nav_data

        strat._fetcher = MockFetcher()
        pick = strat.discount_signal("TEST")

        self.assertIsNotNone(pick)
        self.assertEqual(pick.direction, "LONG")
        self.assertGreater(pick.confidence, 0)
        self.assertEqual(pick.nav_data.discount_pct, 12.0)

    def test_discount_signal_reject_low_discount(self):
        """Signal rejected when discount is below minimum."""
        strat = CEFNavStrategy(watchlist=["TEST"], min_discount=15.0)

        nav_data = make_mock_nav_data(ticker="TEST", discount=8.0)

        class MockFetcher:
            def fetch_nav_data(self, ticker: str):
                return nav_data

        strat._fetcher = MockFetcher()
        pick = strat.discount_signal("TEST")
        self.assertIsNone(pick)

    def test_discount_signal_reject_high_discount(self):
        """Signal rejected when discount exceeds sanity cap."""
        strat = CEFNavStrategy(watchlist=["TEST"], max_discount=15.0)

        nav_data = make_mock_nav_data(ticker="TEST", discount=35.0)

        class MockFetcher:
            def fetch_nav_data(self, ticker: str):
                return nav_data

        strat._fetcher = MockFetcher()
        pick = strat.discount_signal("TEST")
        self.assertIsNone(pick)

    def test_to_pick_record(self):
        """Conversion to PickRecord works."""
        strat = CEFNavStrategy()
        nav_data = make_mock_nav_data(ticker="PDI", discount=12.0)
        pick = CEFPick(
            ticker="PDI",
            nav_data=nav_data,
            direction="LONG",
            expected_discount_close=9.0,
            annual_return_estimate=15.0,
            confidence=0.72,
            hold_days=30,
            allocation_pct=0.08,
        )
        record = strat.to_pick_record(pick)
        self.assertEqual(record.symbol, "PDI")
        self.assertEqual(record.direction, "LONG")
        self.assertEqual(record.strategy, "cef_nav_discount")

    def test_report_structure(self):
        """Portfolio report has expected structure."""
        strat = CEFNavStrategy(watchlist=["PDI"])
        report = strat.get_portfolio_report()
        self.assertIn("timestamp", report)
        self.assertIn("picks", report)
        self.assertIn("avg_discount", report)
        self.assertIn("rebalance_frequency", report)
        self.assertEqual(report["min_hold_days"], MIN_HOLD_DAYS)


# ---------------------------------------------------------------------------
# Integration Tests
# ---------------------------------------------------------------------------

class TestIntegration(unittest.TestCase):
    """Cross-module integration tests."""

    def test_pr4_end_to_end(self):
        """End-to-end: scan all four modules and verify outputs."""
        results: Dict[str, Any] = {}

        # 1. Commodity
        screen = TripleScreenCommodity()
        commodity_picks = screen.scan_all()
        results["commodity"] = len(commodity_picks)
        self.assertIsInstance(commodity_picks, list)

        # 2. Futures
        acc = FuturesAccumulator()
        futures_picks = acc.scan_all()
        results["futures"] = len(futures_picks)
        self.assertIsInstance(futures_picks, list)

        # 3. Options
        opts = DefinedRiskOptions()
        options_picks = opts.scan_universe(["SPY"])
        results["options"] = len(options_picks)
        self.assertIsInstance(options_picks, list)

        # 4. CEF
        strat = CEFNavStrategy()
        cef_picks = strat.scan_watchlist()
        results["cef"] = len(cef_picks)
        self.assertIsInstance(cef_picks, list)

        logger.info(f"PR4 E2E results: {results}")

    def test_confidence_critical_threshold(self):
        """All modules respect their critical confidence thresholds."""
        # Commodity: >= 0.70
        screen = TripleScreenCommodity(confidence_threshold=0.70)
        self.assertEqual(screen._conf_thresh, 0.70)

        # Options: safety enforces checks
        opts = DefinedRiskOptions()
        self.assertEqual(opts._config.iv_rank_min, 30.0)

    def test_pick_record_compatibility(self):
        """All modules produce compatible pick records."""
        from commodity_triple_screen import PickRecord as CR
        from futures_accumulation import PickRecord as FR
        from cef_nav_strategy import PickRecord as CefR

        # Verify all PickRecord classes have required fields
        for PRClass in [CR, FR, CefR]:
            pr = PRClass(
                symbol="TEST",
                direction="LONG",
                confidence=0.72,
                strategy="test",
                timestamp=datetime.now(),
            )
            self.assertEqual(pr.symbol, "TEST")
            self.assertEqual(pr.confidence, 0.72)


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Run with verbose output
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    suite.addTests(loader.loadTestsFromTestCase(TestTripleScreenCommodity))
    suite.addTests(loader.loadTestsFromTestCase(TestFuturesAccumulator))
    suite.addTests(loader.loadTestsFromTestCase(TestDefinedRiskOptions))
    suite.addTests(loader.loadTestsFromTestCase(TestCEFNavStrategy))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Print summary
    print("\n" + "=" * 60)
    print("PR4 TEST SUITE SUMMARY")
    print("=" * 60)
    print(f"Tests run:    {result.testsRun}")
    print(f"Failures:     {len(result.failures)}")
    print(f"Errors:       {len(result.errors)}")
    print(f"Skipped:      {len(result.skipped)}")
    print(f"Success:      {'PASS' if result.wasSuccessful() else 'FAIL'}")
    print("=" * 60)

    sys.exit(0 if result.wasSuccessful() else 1)
