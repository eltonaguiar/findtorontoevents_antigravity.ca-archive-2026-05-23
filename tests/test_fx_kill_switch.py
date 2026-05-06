#!/usr/bin/env python3
# unittest-based tests for FX Kill Switch Enforcer
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alpha_engine.fx_kill_switch import (
    is_forex_strategy,
    check_strategy_for_kill,
    _compute_profit_factor,
    _compute_decay,
    _PF_KILL_THRESHOLD,
    _DECAY_KILL_THRESHOLD,
    _MIN_TRADES_FOR_PF_KILL,
    _MIN_TRADES_FOR_ZERO_WR_KILL,
    _KNOWN_TOXIC_FOREX_STRATEGIES,
)


class TestIsForexStrategy(unittest.TestCase):
    def test_detects_forex_in_name(self):
        self.assertTrue(is_forex_strategy('forex_rsi2_mean_reversion'))
        self.assertTrue(is_forex_strategy('fx_momentum_v2'))
        self.assertTrue(is_forex_strategy('currency_hedge'))

    def test_detects_currency_pairs(self):
        self.assertTrue(is_forex_strategy('eur_usd_breakout'))
        self.assertTrue(is_forex_strategy('gbpjpy_scalp'))
        self.assertTrue(is_forex_strategy('usdcad_trend'))
        self.assertTrue(is_forex_strategy('EUR_USD_breakout'))  # uppercase OK

    def test_detects_usd_strategies(self):
        self.assertTrue(is_forex_strategy('usd_index_trend'))
        self.assertTrue(is_forex_strategy('usd_momentum'))
        self.assertTrue(is_forex_strategy('GBPUSD_scalp'))

    def test_rejects_crypto_strategies(self):
        self.assertFalse(is_forex_strategy('btc_momentum'))
        self.assertFalse(is_forex_strategy('eth_usdt_scalp'))  # 'usdt' != 'usd'
        self.assertFalse(is_forex_strategy('sol_momentum'))

    def test_rejects_equity_strategies(self):
        self.assertFalse(is_forex_strategy('sp500_momentum'))
        self.assertFalse(is_forex_strategy('nasdaq_trend'))
        self.assertFalse(is_forex_strategy('spy_scalp'))
        self.assertFalse(is_forex_strategy('aapl_mean_reversion'))
        self.assertFalse(is_forex_strategy('beforex_strategy'))  # 'forex' in 'beforex' shouldn't match

    def test_detects_six_char_pairs(self):
        self.assertTrue(is_forex_strategy('GBPJPY_reversal'))
        self.assertTrue(is_forex_strategy('EURUSD_momentum'))
        self.assertTrue(is_forex_strategy('USDJPY_trend'))


class TestComputeProfitFactor(unittest.TestCase):
    def test_basic_pf_calculation(self):
        trades = [{'pnl_pct': 2.0}, {'pnl_pct': 1.5}, {'pnl_pct': -0.5}, {'pnl_pct': -1.0}]
        pf = _compute_profit_factor(trades)
        self.assertAlmostEqual(pf, 3.5 / 1.5)

    def test_all_winners(self):
        trades = [{'pnl_pct': 1.0}, {'pnl_pct': 2.0}]
        pf = _compute_profit_factor(trades)
        self.assertEqual(pf, float('inf'))


class TestCheckStrategyForKill(unittest.TestCase):
    def test_known_toxic_immediate_kill(self):
        for strategy in _KNOWN_TOXIC_FOREX_STRATEGIES:
            should_kill, reason = check_strategy_for_kill(strategy)
            self.assertTrue(should_kill, f'{strategy} should be killed')

    def test_non_forex_passes(self):
        should_kill, reason = check_strategy_for_kill('btc_momentum')
        self.assertFalse(should_kill)
        self.assertIn('Not a FOREX', reason)

    def test_zero_wr_kill_rule(self):
        stats = {'n_closed': 20, 'win_rate': 0, 'profit_factor': 0, 'decay_pp': 0}
        should_kill, reason = check_strategy_for_kill('some_forex_strategy', stats)
        self.assertTrue(should_kill)
        self.assertIn('Zero WR', reason)

    def test_healthy_strategy_passes(self):
        stats = {'n_closed': 50, 'win_rate': 0.58, 'profit_factor': 1.5, 'decay_pp': 0.05}
        should_kill, reason = check_strategy_for_kill('some_forex_strategy', stats)
        self.assertFalse(should_kill)


class TestKnownToxicStrategies(unittest.TestCase):
    def test_hard_coded_list(self):
        self.assertIn('myfxbook_retail_contrarian', _KNOWN_TOXIC_FOREX_STRATEGIES)
        self.assertIn('forex_rsi2_mean_reversion', _KNOWN_TOXIC_FOREX_STRATEGIES)
        self.assertIn('ema_aggressive_prop', _KNOWN_TOXIC_FOREX_STRATEGIES)
        self.assertGreater(len(_KNOWN_TOXIC_FOREX_STRATEGIES), 5)


if __name__ == '__main__':
    unittest.main()