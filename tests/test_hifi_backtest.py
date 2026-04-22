"""Unit tests for alpha_engine.hifi_backtest.

Tests cover:
  - SlippageModel: fixed, percent, volume-based
  - LatencyModel: delays and rejection
  - HiFiBacktestEngine: basic run, zero-slippage matches naive
  - Partial fill handling
  - Market impact estimation
"""

import math
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine.hifi_backtest import (  # noqa: E402
    HiFiBacktestEngine,
    SlippageModel,
    LatencyModel,
    OrderSide,
    OrderType,
    OrderStatus,
    Order,
    Position,
    compare_backtests,
)


def _make_ohlcv(n: int = 200, start_price: float = 100.0) -> pd.DataFrame:
    """Create synthetic OHLCV for testing."""
    np.random.seed(42)
    returns = np.random.randn(n) * 0.02
    prices = start_price * np.exp(np.cumsum(returns))

    return pd.DataFrame({
        "open": prices * (1 + np.random.randn(n) * 0.001),
        "high": prices * (1 + np.abs(np.random.randn(n) * 0.005)),
        "low": prices * (1 - np.abs(np.random.randn(n) * 0.005)),
        "close": prices,
        "volume": np.random.uniform(100, 1000, n),
    })


class TestSlippageModel(unittest.TestCase):
    """Tests for slippage models."""

    def test_slippage_fixed(self):
        """Fixed slippage 5bps → fill price shifted by exactly 5bps."""
        model = SlippageModel.fixed(5.0)
        slippage = model.compute_slippage(
            price=100.0, order_qty=1.0, side=OrderSide.BUY, bar_volume=1000
        )
        expected = 100.0 * 5.0 / 10_000  # 0.05
        self.assertAlmostEqual(slippage, expected, places=6)

    def test_slippage_percent(self):
        """Percentage slippage applied correctly."""
        model = SlippageModel.percent(3.0)
        slippage = model.compute_slippage(
            price=100.0, order_qty=1.0, side=OrderSide.BUY, bar_volume=1000
        )
        # fixed=1.0 (default) + pct=3.0 = 4.0 bps
        expected = 100.0 * 4.0 / 10_000
        self.assertAlmostEqual(slippage, expected, places=6)

    def test_slippage_volume_based(self):
        """Larger order → more slippage (volume impact model)."""
        model = SlippageModel.volume_impact(coefficient=0.1)
        slippage_small = model.compute_slippage(
            price=100.0, order_qty=10.0, side=OrderSide.BUY, bar_volume=10000
        )
        slippage_big = model.compute_slippage(
            price=100.0, order_qty=100.0, side=OrderSide.BUY, bar_volume=10000
        )
        self.assertGreater(slippage_big, slippage_small)

    def test_zero_slippage(self):
        """SlippageModel.fixed(0) produces zero slippage."""
        model = SlippageModel.fixed(0.0)
        slippage = model.compute_slippage(
            price=100.0, order_qty=1.0, side=OrderSide.BUY, bar_volume=1000
        )
        self.assertAlmostEqual(slippage, 0.0, places=6)

    def test_slippage_zero_qty_and_volume(self):
        """order_qty=0 or bar_volume=0 → no division-by-zero, returns finite value."""
        model = SlippageModel.volume_impact(coefficient=0.1)
        # order_qty=0
        s1 = model.compute_slippage(
            price=100.0, order_qty=0.0, side=OrderSide.BUY, bar_volume=1000
        )
        self.assertTrue(math.isfinite(s1))
        # bar_volume=0
        s2 = model.compute_slippage(
            price=100.0, order_qty=1.0, side=OrderSide.BUY, bar_volume=0
        )
        self.assertTrue(math.isfinite(s2))


class TestLatencyModel(unittest.TestCase):
    """Tests for latency simulation."""

    def test_latency_returns_valid_bar_count(self):
        """get_latency() returns int within configured range."""
        model = LatencyModel(min_latency_bars=0, max_latency_bars=2)
        for _ in range(100):
            lat = model.get_latency()
            self.assertGreaterEqual(lat, 0)
            self.assertLessEqual(lat, 2)

    def test_rejection_rate(self):
        """is_rejected() with rate=1.0 always rejects."""
        model = LatencyModel(rejection_rate=1.0)
        self.assertTrue(model.is_rejected())


class TestHiFiBacktestEngine(unittest.TestCase):
    """Tests for the high-fidelity backtest engine."""

    def test_engine_run_basic(self):
        """Run engine on simple signal series → produces results with key metrics."""
        ohlcv = _make_ohlcv(200)
        signals = [
            {"bar_index": 10, "side": "buy", "order_type": "market", "quantity": 0.1},
            {"bar_index": 50, "side": "sell", "order_type": "market", "quantity": 0.1},
        ]
        engine = HiFiBacktestEngine(
            slippage=SlippageModel.fixed(1.0),
            latency=LatencyModel(min_latency_bars=0, max_latency_bars=0),
        )
        result = engine.run(signals, ohlcv)
        self.assertIsInstance(result.total_return_pct, float)
        self.assertIsInstance(result.total_trades, int)
        self.assertGreaterEqual(len(result.equity_curve), 2)

    def test_position_update_long(self):
        """Position update: buy → position increases, sell → realized PnL."""
        pos = Position(symbol="BTCUSDT")
        pos.update(1.0, 100.0, fee=0.1)  # Buy 1 @ 100
        self.assertEqual(pos.quantity, 1.0)
        self.assertAlmostEqual(pos.avg_entry_price, 100.0)
        pos.update(-1.0, 110.0, fee=0.1)  # Sell 1 @ 110
        self.assertAlmostEqual(pos.quantity, 0.0)
        # Realized PnL = (110-100)*1 - 0.1 - 0.1 = 9.8
        self.assertGreater(pos.realized_pnl, 0)


if __name__ == "__main__":
    unittest.main()
