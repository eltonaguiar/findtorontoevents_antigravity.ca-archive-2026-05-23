#!/usr/bin/env python3
"""Tests for tools/hf_stats.py"""
import unittest
import random

from tools.hf_stats import (
    compute_hf_metrics,
    compute_rolling_metrics,
    compute_concept_drift,
    compute_ac_metrics,
    compute_metrics,
    _z_quantile,
    _t_quantile,
    _max_drawdown,
    _ulcer_index,
    _ks_two_sample,
)


class TestQuantileFunctions(unittest.TestCase):
    def test_z_quantile(self):
        z05 = _z_quantile(0.05)
        self.assertAlmostEqual(z05, -1.6449, places=2)
        z10 = _z_quantile(0.10)
        self.assertAlmostEqual(z10, -1.2816, places=2)
        z95 = _z_quantile(0.95)
        self.assertAlmostEqual(z95, 1.6449, places=2)
        z50 = _z_quantile(0.50)
        self.assertAlmostEqual(z50, 0.0, places=3)

    def test_t_quantile(self):
        for df in [4, 5, 10, 30, 100]:
            t_val = _t_quantile(df, 0.05)
            self.assertLess(t_val, -1.5, f"df={df} t(0.05)={t_val} should be < -1.5")
            self.assertGreater(t_val, -3.0, f"df={df} t(0.05)={t_val} should be > -3.0")


class TestMaxDrawdown(unittest.TestCase):
    def test_no_drawdown(self):
        dd, _ = _max_drawdown([1.0, 2.0, 1.5, 3.0])
        self.assertEqual(dd, 0.0)

    def test_trivial_drawdown(self):
        dd, _ = _max_drawdown([1.0, -1.0])
        self.assertAlmostEqual(dd, 1.0, places=4)

    def test_steady_decline(self):
        dd, _ = _max_drawdown([5.0, -3.0, -2.0, -1.0, 1.0])
        self.assertAlmostEqual(dd, 6.0, places=4)

    def test_recovery(self):
        dd, _ = _max_drawdown([5.0, -5.0, -3.0, 8.0, -2.0, -1.0])
        self.assertAlmostEqual(dd, 8.0, places=4)

    def test_empty(self):
        dd, _ = _max_drawdown([])
        self.assertIsNone(dd)

    def test_single(self):
        dd, _ = _max_drawdown([5.0])
        self.assertEqual(dd, 0.0)


class TestUlcerIndex(unittest.TestCase):
    def test_no_drawdown(self):
        ui = _ulcer_index([1.0, 2.0, 3.0, 4.0])
        self.assertEqual(ui, 0.0)

    def test_decline(self):
        ui = _ulcer_index([-2.0, -4.0, -6.0, -3.0])
        self.assertGreater(ui, 0.0)
        self.assertLess(ui, 20.0)

    def test_empty(self):
        ui = _ulcer_index([])
        self.assertIsNone(ui)


class TestComputeHfMetrics(unittest.TestCase):
    def test_empty(self):
        m = compute_hf_metrics([])
        self.assertEqual(m.n, 0)
        self.assertIsNone(m.sharpe)
        self.assertIsNone(m.var_95)

    def test_single_trade(self):
        m = compute_hf_metrics([5.0])
        self.assertEqual(m.n, 1)
        self.assertIsNone(m.sharpe)
        self.assertIsNone(m.var_95)

    def test_win_rate(self):
        m = compute_hf_metrics([5.0, -2.0, 3.0, -1.0])
        self.assertAlmostEqual(m.win_rate, 0.5, places=2)

    def test_profit_factor(self):
        m = compute_hf_metrics([5.0, 3.0, -2.0, -1.0])
        self.assertAlmostEqual(m.profit_factor, 8.0 / 3.0, places=2)

    def test_sharpe_positive(self):
        m = compute_hf_metrics([3.0, 1.0, 2.5, 2.0, 3.5, 2.0, 1.5])
        self.assertIsNotNone(m.sharpe)
        self.assertGreater(m.sharpe, 0, f"Expected positive Sharpe, got {m.sharpe}")

    def test_sharpe_negative(self):
        m = compute_hf_metrics([-3.0, -1.0, -2.5, -2.0])
        self.assertIsNotNone(m.sharpe)
        self.assertLess(m.sharpe, 0, f"Expected negative Sharpe, got {m.sharpe}")

    def test_var95_negative(self):
        m = compute_hf_metrics([-5.0, 2.0, -3.0, 1.0, -1.0, 3.0, -2.0, 2.0])
        self.assertIsNotNone(m.var_95)
        self.assertLess(m.var_95, 0, "VaR should be negative")

    def test_net_sharpe_reduced_by_fee(self):
        m_gross = compute_hf_metrics([2.0, 1.5, 2.0, 1.5, 2.0], fee_bps=0)
        m_fee = compute_hf_metrics([2.0, 1.5, 2.0, 1.5, 2.0], fee_bps=50)
        self.assertGreater(m_gross.net_sharpe or 0, m_fee.net_sharpe or 0)

    def test_pnl_cap(self):
        m = compute_hf_metrics([500.0, -600.0, 3.0, -2.0])
        self.assertIsNotNone(m.max_drawdown_pct)
        self.assertLess(m.max_drawdown_pct, 650.0)

    def test_cvar_95(self):
        pnls = [-10.0, -8.0, -5.0, -3.0, 2.0, 3.0, 1.0, 2.0, -4.0, -2.0]
        m = compute_hf_metrics(pnls)
        self.assertIsNotNone(m.cvar_95)
        self.assertIsNotNone(m.var_95)
        self.assertLessEqual(m.cvar_95, m.var_95)

    def test_psr(self):
        m = compute_hf_metrics([2.0, 1.5, 2.0, 2.5, 1.5, 2.0])
        self.assertIsNotNone(m.psr)
        self.assertGreater(m.psr, 0)


class TestKSTwoSample(unittest.TestCase):
    def test_identical(self):
        d = _ks_two_sample([1.0, 2.0, 3.0, 4.0], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(d, 0.0)

    def test_different(self):
        d = _ks_two_sample([1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0])
        self.assertGreater(d, 0.0)

    def test_shift(self):
        d = _ks_two_sample([0.0, 0.0, 0.0, 0.0], [5.0, 5.0, 5.0, 5.0])
        self.assertEqual(d, 1.0)


class TestConceptDrift(unittest.TestCase):
    def test_no_drift_similar_windows(self):
        random.seed(42)
        rng = [random.gauss(0, 2.0) for _ in range(200)]
        drift = compute_concept_drift([(float(i), rng[i]) for i in range(200)], "half")
        self.assertFalse(drift.distribution_shift)

    def test_drift_detected(self):
        early = [(i, -3.0) for i in range(100)]
        late = [(100 + i, 5.0) for i in range(100)]
        drift = compute_concept_drift(early + late, "half")
        self.assertTrue(drift.distribution_shift)

    def test_insufficient_data(self):
        drift = compute_concept_drift([(i, 1.0) for i in range(5)], "half")
        self.assertEqual(drift.ks_D, 0.0)
        self.assertFalse(drift.drift_alert)


class TestRollingMetrics(unittest.TestCase):
    def test_rolling_window(self):
        ts = 1700000000.0
        dated = [(ts + i * 86400, 2.0) for i in range(50)]
        results = compute_rolling_metrics(dated, window_days=10)
        self.assertGreater(len(results), 0)

    def test_insufficient(self):
        results = compute_rolling_metrics([(1.0, 2.0), (2.0, -1.0)], window_days=30)
        self.assertEqual(len(results), 0)


class TestAcMetrics(unittest.TestCase):
    def test_by_asset_class(self):
        picks = [
            {"pnl_pct": 5.0, "asset_class": "CRYPTO"},
            {"pnl_pct": -3.0, "asset_class": "CRYPTO"},
            {"pnl_pct": 4.0, "asset_class": "CRYPTO"},
            {"pnl_pct": 2.0, "asset_class": "FOREX"},
            {"pnl_pct": -1.0, "asset_class": "FOREX"},
            {"pnl_pct": 3.0, "asset_class": "FOREX"},
        ]
        ac = compute_ac_metrics(picks)
        self.assertIn("CRYPTO", ac)
        self.assertIn("FOREX", ac)
        self.assertEqual(ac["CRYPTO"]["n"], 3)
        self.assertEqual(ac["FOREX"]["n"], 3)

    def test_unknown_excluded(self):
        ac = compute_ac_metrics([{"pnl_pct": 5.0, "asset_class": "UNKNOWN"}])
        self.assertEqual(len(ac), 0)


class TestMasterCompute(unittest.TestCase):
    def test_full_pipeline(self):
        picks = [
            {"pnl_pct": 5.0, "closed_at": "2026-04-22T00:00:00Z", "asset_class": "CRYPTO"},
            {"pnl_pct": -3.0, "closed_at": "2026-04-21T00:00:00Z", "asset_class": "CRYPTO"},
            {"pnl_pct": 2.0, "closed_at": "2026-04-20T00:00:00Z", "asset_class": "FOREX"},
            {"pnl_pct": -1.0, "closed_at": "2026-04-19T00:00:00Z", "asset_class": "FOREX"},
            {"pnl_pct": 3.0, "closed_at": "2026-04-18T00:00:00Z", "asset_class": "EQUITY"},
            {"pnl_pct": 4.0, "closed_at": "2026-04-17T00:00:00Z", "asset_class": "EQUITY"},
        ]
        result = compute_metrics(picks, window_days=7, fee_bps=20)
        self.assertIn("hf_metrics", result)
        self.assertIn("rolling_metrics", result)
        self.assertIn("concept_drift", result)
        self.assertIn("by_asset_class", result)
        self.assertEqual(result["hf_metrics"]["n"], 6)
        self.assertGreater(result["rolling_current"]["n_trades"], 0)


if __name__ == "__main__":
    unittest.main()