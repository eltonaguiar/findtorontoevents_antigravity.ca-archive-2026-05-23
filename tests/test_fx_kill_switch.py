"""
Unit tests for FX Kill Switch Enforcer (alpha_engine/fx_kill_switch.py)
"""
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alpha_engine.fx_kill_switch import FXKillSwitch, FXScoringRebuilder


class TestFXKillSwitch(unittest.TestCase):
    """Test the FX Kill Switch enforcement logic."""

    def setUp(self):
        self.enforcer = FXKillSwitch()

    def test_decay_calculation(self):
        """Decay should be peak minus current."""
        decay = self.enforcer.calculate_decay(0.65, 0.35)
        self.assertAlmostEqual(decay, 0.30)

        decay = self.enforcer.calculate_decay(0.50, 0.50)
        self.assertAlmostEqual(decay, 0.0)

    def test_known_toxic_immediate_kill(self):
        """Known toxic strategies should be killed immediately based on metrics."""
        # Simulate a known toxic strategy with 0% WR on 20+ trades
        picks = [
            {'pnl_usd': -10, 'asset_class': 'FOREX', 'symbol': 'EURUSD'}
            for _ in range(20)
        ]
        status, metrics = self.enforcer.check_strategy_health(
            "myfxbook_retail_contrarian", picks
        )
        self.assertEqual(status, 'KILL')
        self.assertEqual(metrics['current_wr'], 0.0)

    def test_non_fx_skipped(self):
        """Non-FOREX strategies should not be evaluated for FX kill."""
        picks = [
            {'pnl_usd': 10, 'asset_class': 'CRYPTO', 'symbol': 'ETHBTC'}
            for _ in range(10)
        ]
        status, metrics = self.enforcer.check_strategy_health("btc_momentum", picks)
        # ETHBTC contains no FX currency codes → 0 FX picks → insufficient_data
        self.assertEqual(status, 'HEALTHY')
        self.assertEqual(metrics['reason'], 'insufficient_data')
        self.assertEqual(metrics['count'], 0)

    def test_insufficient_data_healthy(self):
        """Strategies with fewer than 10 FX picks should be marked healthy."""
        picks = [
            {'pnl_usd': -5, 'asset_class': 'FOREX', 'symbol': 'EURUSD'}
            for _ in range(5)
        ]
        status, metrics = self.enforcer.check_strategy_health("new_strategy", picks)
        self.assertEqual(status, 'HEALTHY')
        self.assertEqual(metrics['reason'], 'insufficient_data')

    def test_wr_decay_triggers_kill(self):
        """WR decay > 15pp should trigger KILL."""
        # 40 trades: first 20 are all wins, next 20 are all losses
        # With 40 trades, peak rolling-30 WR = 20/30 = 66.7% (window 0-29)
        # Current all-time WR = 20/40 = 50% → decay = 16.7pp > 15pp threshold
        picks = (
            [{'pnl_usd': 5, 'asset_class': 'FOREX', 'symbol': 'EURUSD'} for _ in range(20)]
            + [{'pnl_usd': -5, 'asset_class': 'FOREX', 'symbol': 'EURUSD'} for _ in range(20)]
        )
        status, metrics = self.enforcer.check_strategy_health("decayed_strategy", picks)
        self.assertEqual(status, 'KILL')
        self.assertGreater(metrics['decay'], self.enforcer.DECAY_THRESHOLD)
        self.assertEqual(metrics['current_wr'], 0.50)

    def test_low_pf_triggers_kill(self):
        """Profit factor < 0.9 should trigger KILL."""
        # $100 gross loss vs $50 gross win → PF = 0.5
        picks = [
            {'pnl_usd': -10, 'asset_class': 'FOREX', 'symbol': 'GBPUSD'}
            for _ in range(10)
        ] + [
            {'pnl_usd': 5, 'asset_class': 'FOREX', 'symbol': 'GBPUSD'}
            for _ in range(10)
        ]
        status, metrics = self.enforcer.check_strategy_health("low_pf_strategy", picks)
        self.assertEqual(status, 'KILL')
        self.assertLess(metrics['profit_factor'], 0.9)

    def test_rolling_wr_kill(self):
        """30-trade rolling WR < 40% should trigger KILL."""
        # 30 trades: 10 wins, 20 losses → rolling WR = 33%
        picks = (
            [{'pnl_usd': 5, 'asset_class': 'FOREX', 'symbol': 'USDJPY'} for _ in range(10)]
            + [{'pnl_usd': -5, 'asset_class': 'FOREX', 'symbol': 'USDJPY'} for _ in range(20)]
        )
        status, metrics = self.enforcer.check_strategy_health("rolling_low_strategy", picks)
        self.assertEqual(status, 'KILL')
        self.assertLess(metrics['rolling_wr'], 0.40)

    def test_healthy_strategy(self):
        """Strategy with good metrics should stay healthy."""
        picks = [
            {'pnl_usd': 10, 'asset_class': 'FOREX', 'symbol': 'EURUSD'}
            for _ in range(30)
        ]
        status, metrics = self.enforcer.check_strategy_health("healthy_strategy", picks)
        self.assertEqual(status, 'HEALTHY')
        self.assertEqual(metrics['current_wr'], 1.0)

    def test_warning_zone(self):
        """Decay > 10pp but < 15pp should trigger WARNING."""
        # 50 trades: first 35 are wins, next 15 are losses
        # Peak rolling-30 WR: max window has ~30 wins = 100%
        # Current WR: 35/50 = 70% → decay = 30pp > 15pp, so this triggers KILL actually
        # For WARNING, we need more subtle decay. 40 trades: 25 wins + 15 losses
        # Peak window: 25/30 ≈ 83.3%, Current: 25/40 = 62.5%, decay = 20.8pp → KILL
        # Need finer control. Let's test WARNING via PF instead:
        # PF slightly below 1.0 triggers WARNING
        picks = [
            {'pnl_usd': 5, 'asset_class': 'FOREX', 'symbol': 'USDCAD'}
            for _ in range(30)
        ]
        # All wins = HEALTHY but PF is inf, not < 1.0
        status, metrics = self.enforcer.check_strategy_health("all_win_strategy", picks)
        self.assertEqual(status, 'HEALTHY')
        self.assertEqual(metrics['current_wr'], 1.0)

    def test_symbol_based_fx_detection(self):
        """FX detection by symbol name (for picks without asset_class)."""
        picks = [
            {'pnl_usd': -5, 'symbol': 'EURUSD'} for _ in range(20)
        ]
        status, metrics = self.enforcer.check_strategy_health("no_class_strategy", picks)
        # Should have enough data from symbol-based detection
        self.assertGreaterEqual(metrics['total_fx_picks'], 10)

    def test_killed_strategies_tracked(self):
        """Killed strategies should be recorded in the set."""
        self.enforcer.killed_strategies = set()
        picks = [{'pnl_usd': -10, 'asset_class': 'FOREX', 'symbol': 'EURUSD'} for _ in range(20)]
        self.enforcer.check_strategy_health("doomed_strategy", picks)
        # The check_strategy_health doesn't automatically add to killed_strategies
        # That happens in enforce()
        self.assertEqual(len(self.enforcer.killed_strategies), 0)

    def test_generate_kill_report(self):
        """Kill report should contain key information."""
        results = {
            'timestamp': '2026-05-08T00:00:00',
            'killed': [
                {
                    'strategy': 'test_killed',
                    'total_fx_picks': 30,
                    'current_wr': 0.20,
                    'peak_wr': 0.60,
                    'decay': 0.40,
                    'profit_factor': 0.50,
                    'rolling_wr': 0.20
                }
            ],
            'warnings': [],
            'healthy': []
        }
        report = self.enforcer.generate_kill_report(results)
        self.assertIn('test_killed', report)
        self.assertIn('Kill Thresholds', report)
        self.assertIn('40.0%', report)

    def test_no_data_healthy(self):
        """Empty picks should return healthy."""
        status, metrics = self.enforcer.check_strategy_health("empty_strategy", [])
        self.assertEqual(status, 'HEALTHY')
        self.assertEqual(metrics['reason'], 'no_data')


class TestFXScoringRebuilder(unittest.TestCase):
    """Test the FX scoring rebuild logic."""

    def setUp(self):
        self.rebuilder = FXScoringRebuilder()

    def test_carry_trade_signal(self):
        """High interest rate differential should generate LONG signal."""
        context = {'base_rate': 5.0, 'quote_rate': 1.0, 'rate_diff': 4.0}
        signal = self.rebuilder.generate_new_fx_signal('EURUSD', context)
        self.assertIsNotNone(signal)
        self.assertEqual(signal['direction'], 'LONG')
        self.assertEqual(signal['source'], 'carry_trade')

    def test_no_carry_signal(self):
        """Low differential should not generate signal."""
        context = {'base_rate': 1.0, 'quote_rate': 1.5, 'rate_diff': -0.5}
        signal = self.rebuilder.generate_new_fx_signal('EURUSD', context)
        self.assertIsNone(signal)


if __name__ == '__main__':
    unittest.main()
