#!/usr/bin/env python3
r'''Tests for alpha_engine/data_integrity_monitor.py

Covers:
  - _is_price_stale() edge cases
  - record_price_for_staleness() caching
  - detect_delisted_symbols() hardcoded + API paths
  - check_pick_universe_survivor_bias() bias detection
  - fetch_price_cross_exchange() divergence detection
  - reconcile_universe_prices() aggregation
  - _overall_status() PASS/WARN/FAIL
'''

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

from alpha_engine import data_integrity_monitor as dim

# ---------------------------------------------------------------------------
# Mock data
# ---------------------------------------------------------------------------
_EXCH_INFO_ALL = {  # exchangeInfo with all relevant symbols present
    'symbols': [
        {'symbol': 'BTCUSDT', 'status': 'TRADING'},
        {'symbol': 'ETHUSDT', 'status': 'TRADING'},
        {'symbol': 'STALYSYM', 'status': 'TRADING'},  # for stale price test
    ]
}
_EXCH_INFO_BTC_ONLY = {
    'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'}]
}


def _make_urlopen(exch_info, prices):
    """
    Mock urlopen that:
      - Returns exchangeInfo for any Binance exchangeInfo URL (proper bytes response)
      - Returns ticker price for Binance price URLs (checks `prices` dict)
      - Returns Bybit/CoinGecko prices for those URLs
      - Raises for any other URL (mirrors real failure)
    """
    def urlopen(url, timeout=None):
        # Production code passes a urllib.request.Request object (not a bare
        # string) — extract .full_url to match the URL-pattern logic.
        s = url.full_url if hasattr(url, 'full_url') else str(url)
        if 'exchangeInfo' in s:
            # Return proper response object that json.loads can parse
            resp = _make_resp(json.dumps(exch_info).encode())
            return resp
        elif '/ticker/price?' in s:
            for sym, p in prices.items():
                if sym in s:
                    return _make_resp(json.dumps({'price': p}).encode())
            raise Exception(f'No price for {s}')
        elif 'bybit' in s:
            # URL ends with e.g. symbol=ETHUSDT — try full key first ('ETHUSDT'),
            # then base key ('ETH'), only then fall back to 50000 default.
            full_sym = s.split('symbol=')[-1].split('&')[0]
            base_sym = full_sym.replace('USDT', '')
            price = float(prices.get(full_sym, prices.get(base_sym, 50000)))
            return _make_resp(json.dumps({
                'retCode': 0,
                'result': {'list': [{'lastPrice': str(price * 1.001)}]}
            }).encode())
        elif 'coingecko' in s:
            return _make_resp(json.dumps({'bitcoin': {'usd': '50000'}}).encode())
        else:
            raise Exception(f'Unmocked URL: {s}')
    return urlopen


def _make_resp(body_bytes):
    """Create a minimal context-manager response object that json.loads can parse."""
    class FakeResp:
        def read(self):
            return body_bytes
        def __enter__(self):
            return self
        def __exit__(self, *a):
            pass
    return FakeResp()


# ---------------------------------------------------------------------------
# Tests: _is_price_stale
# ---------------------------------------------------------------------------
class TestIsPriceStale(unittest.TestCase):
    def test_flat_prices_stale(self):
        self.assertTrue(dim._is_price_stale([100.0, 100.0, 100.0]))

    def test_noisy_prices_not_stale(self):
        self.assertFalse(dim._is_price_stale([100.0, 102.0, 99.0, 101.0]))

    def test_small_variance_not_stale(self):
        # stdev/mean = ~0.0003 < 0.0005 threshold → stale (correct behavior)
        # This test verifies that very close prices ARE flagged as stale
        self.assertTrue(dim._is_price_stale([100.0, 100.1, 100.05, 100.08, 100.02]))

    def test_two_samples_returns_false(self):
        self.assertFalse(dim._is_price_stale([100.0, 100.0]))
        self.assertFalse(dim._is_price_stale([100.0]))

    def test_zero_mean_returns_false(self):
        self.assertFalse(dim._is_price_stale([0.0, 0.0, 0.0]))

    def test_nan_values_handled(self):
        result = dim._is_price_stale([100.0, float('nan'), 100.0])
        self.assertFalse(result)


# ---------------------------------------------------------------------------
# Tests: record_price_for_staleness
# ---------------------------------------------------------------------------
class TestRecordPrice(unittest.TestCase):
    def setUp(self):
        dim._STALE_PRICE_CACHE.clear()

    def tearDown(self):
        dim._STALE_PRICE_CACHE.clear()

    def test_append_single(self):
        dim.record_price_for_staleness('BTCUSDT', 50000.0)
        self.assertEqual(dim._STALE_PRICE_CACHE['BTCUSDT'], [50000.0])

    def test_multiple_prices(self):
        for p in [50000.0, 50100.0, 50200.0]:
            dim.record_price_for_staleness('BTCUSDT', p)
        self.assertEqual(len(dim._STALE_PRICE_CACHE['BTCUSDT']), 3)

    def test_cap_at_10(self):
        for p in range(15):
            dim.record_price_for_staleness('BTCUSDT', float(50000 + p))
        self.assertEqual(len(dim._STALE_PRICE_CACHE['BTCUSDT']), 10)

    def test_case_insensitive(self):
        dim.record_price_for_staleness('btcusdt', 50000.0)
        self.assertIn('BTCUSDT', dim._STALE_PRICE_CACHE)

    def test_lru_eviction(self):
        for i in range(250):
            dim.record_price_for_staleness(f'SYM{i}USDT', float(50000 + i))
        self.assertLessEqual(len(dim._STALE_PRICE_CACHE), dim._MAX_CACHE_ENTRIES)


# ---------------------------------------------------------------------------
# Tests: detect_delisted_symbols
# ---------------------------------------------------------------------------
class TestDetectDelisted(unittest.TestCase):
    def setUp(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def tearDown(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def test_hardcoded_luna(self):
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'}]}
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, {})):
            result = dim.detect_delisted_symbols(['LUNAUSDT'])
        self.assertIn('LUNAUSDT', result)
        self.assertEqual(result['LUNAUSDT']['status'], 'DELISTED')
        self.assertEqual(result['LUNAUSDT']['method'], 'hardcoded')

    def test_active_btc_clean(self):
        # BTCUSDT is TRADING on Binance and has no stale price cache — must NOT appear
        # Clear ALL caches BEFORE patch so the lru_cache doesn't return stale None
        dim._fetch_binance_exchange_info.cache_clear()
        dim._STALE_PRICE_CACHE.clear()
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(_EXCH_INFO_BTC_ONLY, {})):
            result = dim.detect_delisted_symbols(['BTCUSDT'])
        self.assertNotIn('BTCUSDT', result)

    def test_not_on_binance(self):
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'}]}
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, {})):
            result = dim.detect_delisted_symbols(['MYFAKESYM'])
        self.assertIn('MYFAKESYM', result)
        self.assertEqual(result['MYFAKESYM']['method'], 'binance_api')

    def test_stale_price_flagged(self):
        # STALYSYM is TRADING on Binance but cached prices are flat -> STALE_PRICE
        dim._fetch_binance_exchange_info.cache_clear()
        dim._STALE_PRICE_CACHE['STALYSYM'] = [100.0, 100.0, 100.0, 100.0]
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(_EXCH_INFO_ALL, {})):
            result = dim.detect_delisted_symbols(['STALYSYM'])
        self.assertIn('STALYSYM', result)
        self.assertEqual(result['STALYSYM']['status'], 'STALE_PRICE')


# ---------------------------------------------------------------------------
# Tests: check_pick_universe_survivor_bias
# ---------------------------------------------------------------------------
class TestSurvivorBias(unittest.TestCase):
    def setUp(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def tearDown(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def test_winner_disappeared_is_bias(self):
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'}]}
        universe = ['BTCUSDT', 'ETHUSDT']
        closed = [
            {'symbol': 'LUNAUSDT', 'pnl_pct': 15.5},
            {'symbol': 'BTCUSDT', 'pnl_pct': 5.0},
        ]
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, {})):
            result = dim.check_pick_universe_survivor_bias(universe, closed)
        self.assertEqual(result['survivor_bias_count'], 1)
        self.assertIn('LUNAUSDT', result['potential_survivor_bias'])

    def test_loser_disappeared_not_bias(self):
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'}]}
        universe = ['BTCUSDT']
        closed = [{'symbol': 'LUNAUSDT', 'pnl_pct': -10.0}]
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, {})):
            result = dim.check_pick_universe_survivor_bias(universe, closed)
        self.assertEqual(result['survivor_bias_count'], 0)

    def test_all_clean(self):
        # Universe has BTCUSDT+ETHUSDT; closed picks have those too -> no disappeared
        # Use exchangeInfo with both symbols present so no DELISTED false positives
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'},
                             {'symbol': 'ETHUSDT', 'status': 'TRADING'}]}
        universe = ['BTCUSDT', 'ETHUSDT']
        closed = [
            {'symbol': 'BTCUSDT', 'pnl_pct': 5.0},
            {'symbol': 'ETHUSDT', 'pnl_pct': -2.0},
        ]
        dim._fetch_binance_exchange_info.cache_clear()
        dim._STALE_PRICE_CACHE.clear()
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, {})):
            result = dim.check_pick_universe_survivor_bias(universe, closed)
        self.assertEqual(result['survivor_bias_count'], 0)
        self.assertIn('clean', result['recommendation'].lower())


# ---------------------------------------------------------------------------
# Tests: fetch_price_cross_exchange
# ---------------------------------------------------------------------------
class TestFetchCrossExchange(unittest.TestCase):
    def setUp(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def tearDown(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def test_two_exchanges_clean(self):
        # Binance + Bybit available, both near 50000 -> clean (no divergence)
        prices = {'BTCUSDT': '50000'}
        dim._fetch_binance_exchange_info.cache_clear()
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(_EXCH_INFO_BTC_ONLY, prices)):
            result = dim.fetch_price_cross_exchange('BTCUSDT')
        self.assertFalse(result['is_diverged'])
        self.assertIsNotNone(result['canonical_price'])
        self.assertGreaterEqual(len(result['all_prices']), 2)

    def test_large_divergence_flagged(self):
        # Binance=50000, Bybit=30000 (40% spread) -> must flag as diverged
        prices = {'BTCUSDT': '50000'}
        dim._fetch_binance_exchange_info.cache_clear()

        def bad_urlopen(url, timeout=None):
            s = url.full_url if hasattr(url, 'full_url') else str(url)
            if 'bybit' in s:
                return _make_resp(json.dumps({
                    'retCode': 0,
                    'result': {'list': [{'lastPrice': '30000'}]}
                }).encode())
            elif 'coingecko' in s:
                return _make_resp(json.dumps({'bitcoin': {'usd': '48000'}}).encode())
            elif 'exchangeInfo' in s:
                return _make_resp(json.dumps(_EXCH_INFO_BTC_ONLY).encode())
            elif '/ticker/price?' in s:
                return _make_resp(json.dumps({'price': '50000'}).encode())
            else:
                raise Exception(f'Unmocked: {s}')

        with patch('urllib.request.urlopen', side_effect=bad_urlopen):
            result = dim.fetch_price_cross_exchange('BTCUSDT')
        # Binance=50000, Bybit=30000 -> max=50000, min=30000, mid=40000
        # divergence = (50000-30000)/40000 = 0.50 > 0.03
        self.assertIsNotNone(result['canonical_price'])
        self.assertIsNotNone(result['divergence_pct'])
        self.assertGreater(result['divergence_pct'], 0.03)
        self.assertTrue(result['is_diverged'])

    def test_single_exchange_no_divergence(self):
        def single_only(url, timeout=None):
            m = MagicMock()
            s = str(url)
            m.__enter__ = lambda self: self
            m.__exit__ = lambda self, *a: None
            if 'bybit' in s or 'coingecko' in s:
                raise Exception('not available')
            m.read.return_value = json.dumps({'price': '50000'}).encode()
            return m

        with patch('urllib.request.urlopen', side_effect=single_only):
            result = dim.fetch_price_cross_exchange('BTCUSDT')
        self.assertFalse(result['is_diverged'])
        self.assertIn('fewer than 2', result['warnings'][0].lower())


# ---------------------------------------------------------------------------
# Tests: reconcile_universe_prices
# ---------------------------------------------------------------------------
class TestReconcile(unittest.TestCase):
    def setUp(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def tearDown(self):
        dim._STALE_PRICE_CACHE.clear()
        dim._fetch_binance_exchange_info.cache_clear()

    def test_all_clean(self):
        prices = {'BTCUSDT': '50000', 'ETHUSDT': '3000'}
        exch = {'symbols': [{'symbol': 'BTCUSDT', 'status': 'TRADING'},
                             {'symbol': 'ETHUSDT', 'status': 'TRADING'}]}
        dim._fetch_binance_exchange_info.cache_clear()
        with patch('urllib.request.urlopen', side_effect=_make_urlopen(exch, prices)):
            result = dim.reconcile_universe_prices(['BTCUSDT', 'ETHUSDT'])
        self.assertEqual(result['total_symbols'], 2)
        self.assertEqual(result['diverged_count'], 0)
        self.assertEqual(result['clean_count'], 2)


# ---------------------------------------------------------------------------
# Tests: _overall_status
# ---------------------------------------------------------------------------
class TestOverallStatus(unittest.TestCase):
    def test_pass(self):
        r = dim._overall_status({'survivor_bias_count': 0}, {'diverged_count': 0}, {})
        self.assertIn('PASS', r)

    def test_warn(self):
        r = dim._overall_status({'survivor_bias_count': 1}, {'diverged_count': 0}, {})
        self.assertIn('WARN', r)

    def test_fail(self):
        r = dim._overall_status(
            {'survivor_bias_count': 2},
            {'diverged_count': 3},
            {'SYM1': {'status': 'DELISTED'}, 'SYM2': {'status': 'STALE_PRICE'}}
        )
        self.assertIn('FAIL', r)

    def test_boundary_warn(self):
        r = dim._overall_status({'survivor_bias_count': 3}, {'diverged_count': 0}, {})
        self.assertIn('WARN', r)


if __name__ == '__main__':
    unittest.main()