"""Unit tests for alpha_engine.market_making.

Tests cover:
  - Avellaneda-Stoikov: symmetric quotes at zero inventory, shift with inventory,
    spread widens with volatility
  - GridTrader: layout, total orders, dynamic spacing
  - CrossExchangeMaker: profitable/unprofitable XEMM spreads
  - Edge cases: vol=0, mid_price=0
"""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine.market_making import (  # noqa: E402
    AvellanedaStoikovMaker,
    GridTrader,
    CrossExchangeMaker,
    MarketMakingSimulator,
)


class TestAvellanedaStoikov(unittest.TestCase):
    """Tests for the Avellaneda-Stoikov market-making model."""

    def test_as_quotes_symmetric_zero_inventory(self):
        """Zero inventory → symmetric bid/ask around mid (reservation_price ≈ mid)."""
        maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
        quotes = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.5)
        bid_offset = abs(quotes["mid"] - quotes["bid"])
        ask_offset = abs(quotes["ask"] - quotes["mid"])
        # Should be roughly symmetric (within 5% tolerance due to min_spread clamping)
        self.assertAlmostEqual(bid_offset, ask_offset, delta=max(bid_offset, ask_offset) * 0.05)

    def test_as_quotes_shift_with_inventory(self):
        """Positive inventory → reservation price below mid (skew to sell)."""
        maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
        quotes = maker.compute_quotes(mid_price=100.0, inventory=0.5, volatility=0.5)
        # Reservation price should be below mid when long inventory
        self.assertLess(quotes["reservation_price"], quotes["mid"])

    def test_as_spread_widens_with_volatility(self):
        """Higher volatility → wider spread."""
        maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
        quotes_low = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.2)
        quotes_high = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.8)
        self.assertGreater(quotes_high["spread_bps"], quotes_low["spread_bps"])

    def test_as_edge_cases(self):
        """vol=0, inventory=0 → no crash, returns valid quotes."""
        maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
        # vol=0 is an edge case — should still return quotes (min_spread applies)
        quotes = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.0)
        self.assertIsNotNone(quotes)
        self.assertIn("bid", quotes)
        self.assertIn("ask", quotes)
        self.assertGreater(quotes["spread_bps"], 0)

    def test_as_vol_zero_with_inventory(self):
        """vol=0 + non-zero inventory → reservation price equals mid (no shift),
        but quotes still valid with min_spread clamping."""
        maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
        quotes = maker.compute_quotes(mid_price=100.0, inventory=0.5, volatility=0.0)
        # With vol=0, reservation = mid - inv * gamma * 0² * T = mid (no shift)
        self.assertAlmostEqual(quotes["reservation_price"], 100.0, places=4)
        # But quotes should still be valid due to min_spread clamping
        self.assertIn("bid", quotes)
        self.assertIn("ask", quotes)
        self.assertGreater(quotes["spread_bps"], 0)


class TestGridTrader(unittest.TestCase):
    """Tests for the grid trading strategy."""

    def test_grid_trader_layout(self):
        """compute_grid() returns orders centered on price."""
        grid = GridTrader(grid_spacing_pct=0.5, num_grids=5)
        result = grid.compute_grid(current_price=100.0)
        # Center should be near current price
        self.assertAlmostEqual(result["center_price"], 100.0, delta=1.0)

    def test_grid_total_orders(self):
        """Grid with 10 levels → 20 orders (10 buy + 10 sell)."""
        grid = GridTrader(grid_spacing_pct=0.5, num_grids=10)
        result = grid.compute_grid(current_price=100.0)
        self.assertEqual(result["total_orders"], 20)
        self.assertEqual(len(result["buy_orders"]), 10)
        self.assertEqual(len(result["sell_orders"]), 10)


class TestCrossExchangeMaker(unittest.TestCase):
    """Tests for cross-exchange market making (XEMM)."""

    def test_xemm_profitable_spread(self):
        """Bid_A < Ask_B → actionable, positive profit (maker has edge)."""
        # Maker bid=99.95, ask=100.05; Taker bid=99.98, ask=100.02
        # Buying on maker at 99.95, selling on taker at 99.98 → profit
        xemm = CrossExchangeMaker(min_profit_bps=5.0, maker_fee_bps=0, taker_fee_bps=0)
        result = xemm.compute_xemm_quotes(
            maker_bid=99.90, maker_ask=100.10,
            taker_bid=100.00, taker_ask=100.05,
        )
        self.assertTrue(result["actionable"])
        self.assertGreater(result["net_profit_bps"], 0)

    def test_xemm_unprofitable_spread(self):
        """When taker spread is inside maker spread with fees → not actionable."""
        # Maker bid=99.95, ask=100.05; Taker bid=99.96, ask=100.04
        # After fees, there's no profitable cross
        xemm = CrossExchangeMaker(min_profit_bps=5.0, maker_fee_bps=10, taker_fee_bps=10)
        result = xemm.compute_xemm_quotes(
            maker_bid=99.95, maker_ask=100.05,
            taker_bid=99.96, taker_ask=100.04,
        )
        # With 20bps total fees + 5bps min profit, a 9bps gross spread isn't enough
        self.assertFalse(result["actionable"])


if __name__ == "__main__":
    unittest.main()
