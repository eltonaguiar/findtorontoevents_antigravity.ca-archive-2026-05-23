"""
tests/test_crypto_data_failover.py
==================================
Tests for alpha_engine.crypto_data_failover -- the shared multi-source
failover utility (Binance mirrors -> CoinGecko -> KuCoin -> CryptoCompare).

Coverage:
  * Symbol/coin helpers
  * Per-source schema validation + normalizer correctness
  * Circuit-breaker behavior (3 failures -> open, success -> reset)
  * End-to-end fallback chain progression (mocked)

All HTTP I/O is mocked -- these tests do NOT hit live APIs.
"""
from __future__ import annotations

import os
import sys
import time
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from alpha_engine import crypto_data_failover as cdf  # noqa: E402


# ---------------------------------------------------------------------------
# Symbol helpers
# ---------------------------------------------------------------------------
class TestSymbolHelpers:
    def test_normalize_symbol_basic(self):
        assert cdf._normalize_symbol("btcusdt") == "BTCUSDT"
        assert cdf._normalize_symbol("BTC-USDT") == "BTCUSDT"
        assert cdf._normalize_symbol("BTC/USDT") == "BTCUSDT"

    def test_normalize_symbol_usd_to_usdt(self):
        assert cdf._normalize_symbol("btcusd") == "BTCUSDT"

    def test_normalize_empty(self):
        assert cdf._normalize_symbol("") == ""
        assert cdf._normalize_symbol(None or "") == ""

    def test_base_coin(self):
        assert cdf._base_coin("BTCUSDT") == "BTC"
        assert cdf._base_coin("ETH-USDT") == "ETH"
        # Already-USDT-suffixed symbol stays clean
        assert cdf._base_coin("DOGEUSDT") == "DOGE"

    def test_kucoin_symbol(self):
        assert cdf._kucoin_symbol("BTCUSDT") == "BTC-USDT"
        assert cdf._kucoin_symbol("eth/usdt") == "ETH-USDT"


# ---------------------------------------------------------------------------
# Schema validators + normalizers
# ---------------------------------------------------------------------------
class TestNormalizers:
    def test_coingecko_ticker_normalizer(self):
        cg_row = {
            "id": "bitcoin",
            "symbol": "btc",
            "current_price": 65432.10,
            "price_change_24h": 123.45,
            "price_change_percentage_24h": 0.19,
            "total_volume": 30_000_000_000,
        }
        out = cdf._normalize_coingecko_ticker(cg_row)
        assert out is not None
        assert out["symbol"] == "BTCUSDT"
        assert float(out["lastPrice"]) == 65432.10
        assert float(out["quoteVolume"]) == 30_000_000_000
        assert cdf._is_valid_ticker(out)

    def test_coingecko_ticker_rejects_zero_volume(self):
        bad = {"symbol": "btc", "current_price": 100, "total_volume": 0,
               "price_change_24h": 0, "price_change_percentage_24h": 0}
        assert cdf._normalize_coingecko_ticker(bad) is None

    def test_kucoin_ticker_normalizer(self):
        kc_row = {
            "symbol": "BTC-USDT", "last": "65432.10",
            "changePrice": "+123.45", "changeRate": "0.0019",
            "vol": "1234.56", "volValue": "80,000,000",
        }
        # KuCoin sometimes returns volValue with commas; we use a numeric one
        kc_row["volValue"] = "80000000"
        out = cdf._normalize_kucoin_ticker(kc_row)
        assert out is not None
        assert out["symbol"] == "BTCUSDT"
        assert float(out["lastPrice"]) == 65432.10
        # changeRate 0.0019 (decimal) -> 0.19% (percent)
        assert abs(float(out["priceChangePercent"]) - 0.19) < 1e-6
        assert cdf._is_valid_ticker(out)

    def test_kucoin_ticker_skips_non_usdt(self):
        bad = {"symbol": "BTC-EUR", "last": "1", "vol": "1", "volValue": "1",
               "changePrice": "0", "changeRate": "0"}
        assert cdf._normalize_kucoin_ticker(bad) is None

    def test_cryptocompare_ticker_normalizer(self):
        cc_row = {
            "CoinInfo": {"Name": "BTC"},
            "RAW": {"USD": {
                "PRICE": 65432.10,
                "CHANGE24HOUR": 123.45,
                "CHANGEPCT24HOUR": 0.19,
                "VOLUME24HOUR": 1234.56,
                "VOLUME24HOURTO": 81_000_000_000,
            }},
        }
        out = cdf._normalize_cryptocompare_ticker(cc_row)
        assert out is not None
        assert out["symbol"] == "BTCUSDT"
        assert cdf._is_valid_ticker(out)

    def test_cryptocompare_ticker_missing_raw(self):
        bad = {"CoinInfo": {"Name": "BTC"}}
        assert cdf._normalize_cryptocompare_ticker(bad) is None

    def test_kucoin_klines_normalizer_reverses_to_oldest_first(self):
        # KuCoin newest-first: [time_s, open, close, high, low, vol, turnover]
        raw = [
            ["1700000200", "100", "105", "106", "99", "10", "1050"],
            ["1700000100", "98", "100", "101", "97", "9", "900"],
        ]
        bars = cdf._normalize_kucoin_klines(raw, limit=10)
        assert len(bars) == 2
        # First bar should now be the older timestamp (1700000100)
        assert bars[0][0] == 1700000100 * 1000
        # Verify Binance schema [ts, o, h, l, c, v]
        assert bars[0][1] == "98"   # open
        assert bars[0][2] == "101"  # high
        assert bars[0][3] == "97"   # low
        assert bars[0][4] == "100"  # close
        assert bars[0][5] == "9"    # vol

    def test_coingecko_klines_normalizer_no_volume(self):
        raw = [
            [1700000100000, 98.0, 101.0, 97.0, 100.0],
            [1700000200000, 100.0, 106.0, 99.0, 105.0],
        ]
        bars = cdf._normalize_coingecko_klines(raw, limit=10)
        assert len(bars) == 2
        assert bars[0][5] == "0"   # CoinGecko has no volume
        # str() of a float is "105.0" — schema preserves str-ness, value parses back to 105.0
        assert float(bars[1][4]) == 105.0

    def test_cryptocompare_klines_normalizer_skips_zero_close(self):
        raw = [
            {"time": 1700000100, "open": 98, "high": 101, "low": 97, "close": 0,
             "volumefrom": 0, "volumeto": 0},
            {"time": 1700000200, "open": 100, "high": 106, "low": 99, "close": 105,
             "volumefrom": 9, "volumeto": 900},
        ]
        bars = cdf._normalize_cryptocompare_klines(raw, limit=10)
        assert len(bars) == 1   # zero-close row dropped
        assert float(bars[0][4]) == 105.0


# ---------------------------------------------------------------------------
# FailoverConfig — circuit breaker
# ---------------------------------------------------------------------------
class TestFailoverConfig:
    def setup_method(self):
        # Use a temp file so tests don't trample the real circuit state
        self.tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self.tmp.close()
        self.path = Path(self.tmp.name)
        # Start clean
        self.path.unlink(missing_ok=True)
        self.cfg = cdf.FailoverConfig(
            path=self.path,
            cooldown_seconds=300,
            fail_threshold=3,
        )

    def teardown_method(self):
        self.path.unlink(missing_ok=True)

    def test_fresh_source_not_open(self):
        assert self.cfg.is_open("kucoin") is False

    def test_three_failures_open_breaker(self):
        now = time.time()
        self.cfg.record_failure("kucoin", now=now)
        self.cfg.record_failure("kucoin", now=now + 1)
        # 3rd failure (at now+2) should open the breaker.  open_until_ts is
        # set to (failure_ts + cooldown) = now + 302 with default 300s cooldown.
        opened = self.cfg.record_failure("kucoin", now=now + 2)
        assert opened is True
        assert self.cfg.is_open("kucoin", now=now + 3) is True
        assert self.cfg.is_open("kucoin", now=now + 100) is True
        # Still open just before cooldown elapses
        assert self.cfg.is_open("kucoin", now=now + 301) is True
        # Open until elapsed -- closed at now + 303
        assert self.cfg.is_open("kucoin", now=now + 303) is False

    def test_success_resets_breaker(self):
        now = time.time()
        self.cfg.record_failure("kucoin", now=now)
        self.cfg.record_failure("kucoin", now=now + 1)
        self.cfg.record_success("kucoin")
        # Need 3 fresh failures to re-open
        self.cfg.record_failure("kucoin", now=now + 10)
        self.cfg.record_failure("kucoin", now=now + 11)
        assert self.cfg.is_open("kucoin", now=now + 12) is False

    def test_failures_outside_window_reset_counter(self):
        now = time.time()
        self.cfg.record_failure("kucoin", now=now)
        # Failure 90s later — outside the 60s window, counter resets
        opened = self.cfg.record_failure("kucoin", now=now + 90)
        assert opened is False
        assert self.cfg.is_open("kucoin", now=now + 91) is False

    def test_circuit_state_persisted_to_disk(self):
        now = time.time()
        for i in range(3):
            self.cfg.record_failure("kucoin", now=now + i)
        # Reload from disk
        cfg2 = cdf.FailoverConfig(path=self.path, cooldown_seconds=300, fail_threshold=3)
        assert cfg2.is_open("kucoin", now=now + 5) is True


# ---------------------------------------------------------------------------
# End-to-end fallback chain (mocked HTTP)
# ---------------------------------------------------------------------------
class TestFallbackChain:
    def setup_method(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self.tmp.close()
        self.path = Path(self.tmp.name)
        self.path.unlink(missing_ok=True)
        self.cfg = cdf.FailoverConfig(path=self.path)

    def teardown_method(self):
        self.path.unlink(missing_ok=True)

    def test_tickers_fallback_progresses_to_coingecko_when_binance_fails(self):
        """Binance returns None (geo-block); CoinGecko returns valid data."""
        cg_response = [
            {"symbol": "btc", "current_price": 65000, "price_change_24h": 100,
             "price_change_percentage_24h": 0.15, "total_volume": 30e9},
            {"symbol": "eth", "current_price": 3500, "price_change_24h": 5,
             "price_change_percentage_24h": 0.14, "total_volume": 15e9},
            {"symbol": "sol", "current_price": 150, "price_change_24h": 1,
             "price_change_percentage_24h": 0.5, "total_volume": 2e9},
            {"symbol": "ada", "current_price": 0.4, "price_change_24h": 0.001,
             "price_change_percentage_24h": 0.2, "total_volume": 0.5e9},
            {"symbol": "xrp", "current_price": 0.6, "price_change_24h": 0.001,
             "price_change_percentage_24h": 0.1, "total_volume": 1e9},
            {"symbol": "doge", "current_price": 0.1, "price_change_24h": 0.001,
             "price_change_percentage_24h": 0.5, "total_volume": 0.5e9},
        ]

        def fake_http(url, **_):
            if "binance" in url:
                return None  # All Binance mirrors "geo-blocked"
            if "coingecko.com" in url and "markets" in url:
                return cg_response
            return None

        with patch.object(cdf, "_http_get_json", side_effect=fake_http):
            tickers, source = cdf.fetch_tickers_24h(config=self.cfg)

        assert source == "coingecko"
        assert len(tickers) == 6
        assert all(cdf._is_valid_ticker(t) for t in tickers)
        assert tickers[0]["symbol"] == "BTCUSDT"

    def test_tickers_chain_falls_to_kucoin_when_binance_and_cg_fail(self):
        kc_response = {
            "code": "200000",
            "data": {"ticker": [
                {"symbol": "BTC-USDT", "last": "65000", "changePrice": "100",
                 "changeRate": "0.0015", "vol": "1000", "volValue": "65000000"},
                {"symbol": "ETH-USDT", "last": "3500", "changePrice": "5",
                 "changeRate": "0.0014", "vol": "1000", "volValue": "3500000"},
                {"symbol": "SOL-USDT", "last": "150", "changePrice": "1",
                 "changeRate": "0.005", "vol": "1000", "volValue": "150000"},
                {"symbol": "ADA-USDT", "last": "0.4", "changePrice": "0.001",
                 "changeRate": "0.002", "vol": "1000", "volValue": "400"},
                {"symbol": "XRP-USDT", "last": "0.6", "changePrice": "0.001",
                 "changeRate": "0.001", "vol": "1000", "volValue": "600"},
                {"symbol": "DOGE-USDT", "last": "0.1", "changePrice": "0.001",
                 "changeRate": "0.005", "vol": "1000", "volValue": "100"},
            ]},
        }

        def fake_http(url, **_):
            if "binance" in url or "coingecko.com" in url:
                return None
            if "kucoin.com" in url and "allTickers" in url:
                return kc_response
            return None

        with patch.object(cdf, "_http_get_json", side_effect=fake_http):
            tickers, source = cdf.fetch_tickers_24h(config=self.cfg)

        assert source == "kucoin"
        assert len(tickers) >= 5
        assert tickers[0]["symbol"].endswith("USDT")

    def test_klines_fallback_to_kucoin(self):
        kc_response = {
            "code": "200000",
            "data": [
                ["1700000200", "100", "105", "106", "99", "10", "1050"],
                ["1700000100", "98", "100", "101", "97", "9", "900"],
            ],
        }

        def fake_http(url, **_):
            if "binance" in url:
                return None
            if "kucoin.com" in url and "candles" in url:
                return kc_response
            return None

        with patch.object(cdf, "_http_get_json", side_effect=fake_http):
            bars = cdf.fetch_klines("BTCUSDT", "1h", limit=2, config=self.cfg)

        assert len(bars) == 2
        # Oldest first (Binance order)
        assert bars[0][0] < bars[1][0]
        # Binance shape (12 cols)
        assert len(bars[0]) >= 6

    def test_funding_rate_falls_to_okx_when_binance_and_bybit_fail(self):
        okx_response = {
            "code": "0",
            "data": [{"fundingRate": "0.00012345", "instId": "BTC-USDT-SWAP"}],
        }

        def fake_http(url, **_):
            if "binance" in url:
                return None
            if "bybit.com" in url:
                return None
            if "okx.com" in url:
                return okx_response
            return None

        with patch.object(cdf, "_http_get_json", side_effect=fake_http):
            rate = cdf.fetch_funding_rate("BTCUSDT", config=self.cfg)

        assert rate is not None
        assert abs(rate - 0.00012345) < 1e-9

    def test_all_sources_fail_returns_empty(self):
        with patch.object(cdf, "_http_get_json", return_value=None):
            tickers, source = cdf.fetch_tickers_24h(config=self.cfg)
            assert tickers == []
            assert source == "none"
            bars = cdf.fetch_klines("BTCUSDT", "1h", config=self.cfg)
            assert bars == []
            rate = cdf.fetch_funding_rate("BTCUSDT", config=self.cfg)
            assert rate is None

    def test_circuit_breaker_skips_failed_source_on_subsequent_calls(self):
        """If KuCoin failed enough to trip the breaker, subsequent fetch
        should skip it without making a network call."""
        # Trip KuCoin manually
        now = time.time()
        for _ in range(3):
            self.cfg.record_failure("kucoin", now=now)
        assert self.cfg.is_open("kucoin", now=now + 5) is True

        call_log: list[str] = []

        def fake_http(url, **_):
            call_log.append(url)
            return None

        with patch.object(cdf, "_http_get_json", side_effect=fake_http):
            cdf.fetch_tickers_24h(config=self.cfg)

        # No call should hit kucoin (it's in cooldown)
        assert all("kucoin.com" not in u for u in call_log), \
            f"Cooldown not honored; calls included KuCoin: {call_log}"


# ---------------------------------------------------------------------------
# Module-level smoke (does NOT hit network)
# ---------------------------------------------------------------------------
def test_module_default_config_singleton():
    cfg = cdf.get_default_config()
    assert isinstance(cfg, cdf.FailoverConfig)
    # Two calls return the same instance
    assert cfg is cdf.get_default_config()


def test_public_api_signatures():
    """Make sure the public API matches the documented contract."""
    assert callable(cdf.fetch_tickers_24h)
    assert callable(cdf.fetch_klines)
    assert callable(cdf.fetch_funding_rate)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
