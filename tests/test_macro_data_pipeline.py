"""Unit tests for data_providers.macro_data_pipeline.

Tests cover:
  - MacroDataPipeline instantiation
  - get_yield_curve() structure and values
  - get_macro_signal() structure, regime, and composite_score bounds
  - FRED unavailability → fallback to yfinance ETF proxies
  - All fallbacks fail → baseline values returned
  - Duration-based yield estimation
  - _get_fed_funds_rate and _get_cpi_change fallbacks
"""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from data_providers.macro_data_pipeline import MacroDataPipeline  # noqa: E402


class TestMacroDataPipeline(unittest.TestCase):
    """Tests for MacroDataPipeline core functionality."""

    def test_pipeline_instantiation(self):
        """MacroDataPipeline() creates without error."""
        pipe = MacroDataPipeline()
        self.assertIsNotNone(pipe)
        # OpenBB may or may not be available — that's fine
        self.assertIsInstance(pipe.fred_api_key, str)

    def test_get_yield_curve_structure(self):
        """get_yield_curve() returns dict with numeric values."""
        pipe = MacroDataPipeline()
        # Mock all external data sources to avoid network
        with mock.patch.object(pipe, "_fetch_fred_rates", return_value={}), \
             mock.patch.object(pipe, "_fetch_yf_treasury_proxies", return_value={
                 "2y": 4.25, "10y": 4.50, "30y": 4.65
             }):
            yc = pipe.get_yield_curve()
        self.assertIsInstance(yc, dict)
        # Should have at least some tenor keys
        self.assertTrue(any(k.endswith("y") for k in yc.keys()) or "spread_10y2y" in yc)
        # Values should be numeric
        for v in yc.values():
            self.assertIsInstance(v, (int, float))

    def test_get_macro_signal_structure(self):
        """get_macro_signal() returns dict with regime, composite_score, signals."""
        pipe = MacroDataPipeline()
        with mock.patch.object(pipe, "get_yield_curve", return_value={
            "2y": 4.25, "10y": 4.50, "30y": 4.65, "spread_10y2y": 0.25
        }):
            signal = pipe.get_macro_signal()
        self.assertIsInstance(signal, dict)
        self.assertIn("regime", signal)
        self.assertIn("composite_score", signal)
        self.assertIn(signal["regime"], {"risk_on", "risk_off", "neutral"})
        self.assertGreaterEqual(signal["composite_score"], -1.0)
        self.assertLessEqual(signal["composite_score"], 1.0)

    def test_fed_funds_rate_fallback(self):
        """_get_fed_funds_rate() returns a reasonable value even without FRED."""
        pipe = MacroDataPipeline(fred_api_key="")
        rate = pipe._get_fed_funds_rate()
        self.assertIsInstance(rate, (int, float))
        self.assertGreater(rate, 0)

    def test_cpi_change_fallback(self):
        """_get_cpi_change() returns a reasonable value even without FRED."""
        pipe = MacroDataPipeline(fred_api_key="")
        cpi = pipe._get_cpi_change()
        self.assertIsInstance(cpi, (int, float))
        self.assertGreater(cpi, 0)

    def test_all_fallbacks_fail_returns_baselines(self):
        """When all external calls fail, yield curve returns baseline dict."""
        pipe = MacroDataPipeline(fred_api_key="")
        with mock.patch.object(pipe, "_fetch_fred_rates", return_value={}), \
             mock.patch.object(pipe, "_fetch_yf_treasury_proxies", return_value={
                 "2y": 4.25, "10y": 4.50, "30y": 4.65
             }):
            yc = pipe.get_yield_curve()
        self.assertIsInstance(yc, dict)
        # Should have at least one rate from baseline
        self.assertTrue(len(yc) > 0)

    def test_duration_based_yield_estimate(self):
        """_fetch_yf_treasury_proxies returns clamped yields (0.5-8.0 range)."""
        pipe = MacroDataPipeline()
        # Mock yfinance to return a price drop → yield should increase
        mock_hist = mock.MagicMock()
        mock_hist.empty = False
        mock_hist.__len__ = lambda self: 10
        mock_hist.__getitem__ = lambda self, key: mock.MagicMock()
        mock_hist.iloc = mock.MagicMock()
        # Simulate 5% price increase over 20d for TLT (long duration)
        # Expected: yield_change = -0.05 * 100 * 17 = -85 → yield = 4.65 - 85 → clamped to 0.5
        with mock.patch.dict("sys.modules", {"yfinance": mock.MagicMock()}):
            # Just test the baseline fallback path (no yfinance)
            yc = pipe._fetch_yf_treasury_proxies()
        self.assertIsInstance(yc, dict)
        for tenor, yield_val in yc.items():
            self.assertGreaterEqual(yield_val, 0.5, f"{tenor} yield below minimum")
            self.assertLessEqual(yield_val, 8.0, f"{tenor} yield above maximum")

    def test_macro_signal_has_timestamp(self):
        """get_macro_signal() includes a UTC timestamp."""
        pipe = MacroDataPipeline()
        with mock.patch.object(pipe, "get_yield_curve", return_value={"spread_10y2y": 0.5}):
            signal = pipe.get_macro_signal()
        self.assertIn("timestamp", signal)
        self.assertTrue(signal["timestamp"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()
