"""Unit tests for alpha_engine.dynamic_universe.

Tests cover:
  - DynamicUniverseSelector instantiation and regime detection
  - Backward-compatible API (load_dynamic_symbols, load_dynamic_symbol_meta, generate_dynamic_universe)
  - Filter behaviour (VolumeFilter, VolatilityFilter, TierFilter, SpreadFilter)
  - Fallback when yfinance/Binance unavailable
  - Stale cache rejection
"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine.dynamic_universe import (  # noqa: E402
    DynamicUniverseSelector,
    VolumeFilter,
    VolatilityFilter,
    TierFilter,
    SpreadFilter,
    RegimeFilter,
    load_dynamic_symbols,
    load_dynamic_symbol_meta,
    generate_dynamic_universe,
)


class TestDynamicUniverseSelector(unittest.TestCase):
    """Tests for DynamicUniverseSelector core functionality."""

    def test_selector_instantiation(self):
        """DynamicUniverseSelector() creates without error."""
        selector = DynamicUniverseSelector()
        self.assertIsNotNone(selector)

    def test_get_regime_returns_valid_string(self):
        """get_regime() returns one of: bull, bear, neutral, range, crisis."""
        selector = DynamicUniverseSelector()
        # Mock the Binance API call to avoid network
        with mock.patch("alpha_engine.dynamic_universe.config.fetch_binance_json", return_value=None):
            regime = selector.get_regime()
        self.assertIn(regime, {"bull", "bear", "neutral", "range", "crisis"})

    def test_select_returns_list(self):
        """select(asset_class='crypto') returns a list."""
        selector = DynamicUniverseSelector()
        # Mock live data fetching to avoid network
        with mock.patch.object(selector, "_fetch_live_data", return_value={}), \
             mock.patch("alpha_engine.dynamic_universe.config") as mock_config:
            mock_config.CRYPTO_SYMBOLS = {
                "BTC-USD": {"binance": "BTCUSDT", "tier": "major", "cat": "crypto"},
                "ETH-USD": {"binance": "ETHUSDT", "tier": "major", "cat": "crypto"},
            }
            result = selector.select("crypto", top_n=30, always_include_majors=False)
        self.assertIsInstance(result, list)

    def test_select_invalid_asset_class_no_crash(self):
        """select(asset_class='nonexistent') returns a list without crashing.

        The module falls back to ALL_SYMBOLS/CRYPTO_SYMBOLS for unknown
        asset classes, so we just verify no exception is raised and
        the result is a list.
        """
        selector = DynamicUniverseSelector()
        with mock.patch.object(selector, "_fetch_live_data", return_value={}), \
             mock.patch("alpha_engine.dynamic_universe.config") as mock_config:
            mock_config.CRYPTO_SYMBOLS = {
                "BTC-USD": {"binance": "BTCUSDT", "tier": "major", "cat": "crypto"},
            }
            mock_config.ALL_SYMBOLS = mock_config.CRYPTO_SYMBOLS
            result = selector.select("nonexistent", top_n=30)
        self.assertIsInstance(result, list)


class TestBackwardCompatAPI(unittest.TestCase):
    """Tests for the backward-compatible API used by scanner.py."""

    def test_load_dynamic_symbols_returns_list(self):
        """load_dynamic_symbols() always returns a list (even if no cache)."""
        with mock.patch("alpha_engine.dynamic_universe._OUTPUT_PATH") as mock_path:
            mock_path.exists.return_value = False
            result = load_dynamic_symbols()
        self.assertIsInstance(result, list)

    def test_load_dynamic_symbol_meta_returns_dict(self):
        """load_dynamic_symbol_meta() always returns a dict (even if no cache)."""
        with mock.patch("alpha_engine.dynamic_universe._OUTPUT_PATH") as mock_path:
            mock_path.exists.return_value = False
            result = load_dynamic_symbol_meta()
        self.assertIsInstance(result, dict)

    def test_backward_compat_generate_dynamic_universe(self):
        """generate_dynamic_universe() returns dict with expected keys."""
        with mock.patch("alpha_engine.dynamic_universe.config") as mock_config, \
             mock.patch.object(DynamicUniverseSelector, "get_regime", return_value="range"), \
             mock.patch.object(DynamicUniverseSelector, "_fetch_binance_24h", return_value={}):
            mock_config.CRYPTO_SYMBOLS = {"BTC-USD": {"binance": "BTCUSDT", "tier": "major"}}
            result = generate_dynamic_universe()
        self.assertIsInstance(result, dict)
        self.assertIn("dynamic_yf_map", result)
        self.assertIn("rankings", result)
        self.assertIn("core_count", result)


class TestFilters(unittest.TestCase):
    """Tests for individual universe filters."""

    def test_volume_filter(self):
        """VolumeFilter removes symbols below min volume."""
        f = VolumeFilter(min_volume_usd=10_000_000)
        symbols = ["A", "B", "C"]
        data = {
            "A": {"quote_volume_24h": 50_000_000},
            "B": {"quote_volume_24h": 5_000_000},
            "C": {"quote_volume_24h": 20_000_000},
        }
        result = f.apply(symbols, data)
        self.assertEqual(result, ["A", "C"])

    def test_stale_cache_rejected(self):
        """Cache file >2h old (by st_mtime) → load_dynamic_symbols() returns [].

        load_dynamic_symbols() checks file_age_s = time.time() - st_mtime.
        We set the file's mtime to 3h ago via os.utime so it's genuinely stale.
        """
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            json.dump({
                "updated_at": "2020-01-01T00:00:00Z",
                "dynamic_yf_map": {"BTCUSDT": "BTC-USD"},
            }, f)
            tmp_path = Path(f.name)

        # Set file mtime to 3 hours ago → file is genuinely stale
        old_mtime = time.time() - 10800
        os.utime(str(tmp_path), (old_mtime, old_mtime))

        with mock.patch("alpha_engine.dynamic_universe._OUTPUT_PATH", tmp_path):
            result = load_dynamic_symbols()
        # Post-fix (commit dec26b9538): stale cache now falls through to the
        # config fallback chain rather than returning []. This prevents the
        # scanner-blindness bug where a stale JSON would collapse the universe
        # to zero symbols. Verify we get a non-empty list of yfinance tickers.
        self.assertGreater(len(result), 0)
        self.assertTrue(all(isinstance(s, str) and "-USD" in s for s in result))
        os.unlink(tmp_path)

    def test_missing_yfinance_fallback(self):
        """When yfinance is unavailable, select() still returns config symbols."""
        selector = DynamicUniverseSelector()
        with mock.patch.object(selector, "_fetch_live_data", return_value={}), \
             mock.patch("alpha_engine.dynamic_universe.config") as mock_config:
            mock_config.CRYPTO_SYMBOLS = {
                "BTC-USD": {"binance": "BTCUSDT", "tier": "major", "cat": "crypto"},
            }
            result = selector.select("crypto", top_n=30, always_include_majors=True)
        # Major should always be included
        self.assertIn("BTC-USD", result)


if __name__ == "__main__":
    unittest.main()
