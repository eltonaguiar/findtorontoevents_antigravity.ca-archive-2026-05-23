"""Unit tests for the skill-vs-luck statistical filter."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.skill_vs_luck_filter import (  # noqa: E402
    _z_score,
    _p_from_z,
    _deflated_sharpe_ratio,
    score_trader,
    rank_traders,
    summarize,
)


class ZScoreTests(unittest.TestCase):
    def test_positive_drift_positive_z(self):
        returns = [0.5, 1.0, 0.8, 0.3, 0.9]
        self.assertGreater(_z_score(returns), 0)

    def test_zero_mean_zero_z(self):
        returns = [-1.0, 1.0, -1.0, 1.0]
        self.assertAlmostEqual(_z_score(returns), 0, places=5)

    def test_tiny_sample_zero_z(self):
        self.assertEqual(_z_score([1.0]), 0.0)

    def test_p_two_sided(self):
        # z=1.96 -> p ~= 0.05
        self.assertAlmostEqual(_p_from_z(1.96), 0.05, places=2)
        self.assertAlmostEqual(_p_from_z(-1.96), 0.05, places=2)
        self.assertAlmostEqual(_p_from_z(0), 1.0, places=2)


import random as _rand
_rng = _rand.Random(42)
# Unambiguously skilled trader: 100 trades, drift +2.0%, noise 0.5% stdev
# -> Sharpe-per-trade ~= 4.0, z_score sqrt(100)*2.0/0.5 ~= 40 (p ~ 0)
# Strong enough to clearly beat Bonferroni + Deflated Sharpe at n_trials=10.
_SKILLED_RETURNS = [round(_rng.gauss(2.0, 0.5), 4) for _ in range(100)]


class DeflatedSharpeTests(unittest.TestCase):
    def test_strong_positive_drift_high_dsr(self):
        dsr = _deflated_sharpe_ratio(_SKILLED_RETURNS, n_trials=10)
        self.assertGreater(dsr, 0.9)

    def test_zero_drift_low_dsr(self):
        returns = [1.0 if i % 2 == 0 else -1.0 for i in range(50)]
        dsr = _deflated_sharpe_ratio(returns, n_trials=10)
        self.assertLess(dsr, 0.5)

    def test_many_trials_raises_bar(self):
        """DSR with n_trials=1000 should be <= DSR with n_trials=2 (same data)."""
        dsr_few = _deflated_sharpe_ratio(_SKILLED_RETURNS, n_trials=2)
        dsr_many = _deflated_sharpe_ratio(_SKILLED_RETURNS, n_trials=1000)
        self.assertGreaterEqual(dsr_few, dsr_many)


class ScoreTraderTests(unittest.TestCase):
    def test_strong_trader_passes(self):
        r = score_trader("strong", _SKILLED_RETURNS, n_trials=10)
        self.assertTrue(r["skill_verified"])
        self.assertEqual(r["fail_reasons"], [])

    def test_tiny_sample_fails(self):
        r = score_trader("tiny", [1.0, 2.0, -0.5], n_trials=10, min_n=30)
        self.assertFalse(r["skill_verified"])
        self.assertIn("sample_size", r["fail_reasons"])

    def test_lucky_trader_fails_bonferroni(self):
        # 40 trades, mean ~0, high stdev — bonferroni-corrected p shouldn't pass
        returns = [2.0, -2.0, 1.5, -1.5, 0.5, -0.5] * 7
        r = score_trader("lucky", returns, n_trials=200)
        self.assertFalse(r["skill_verified"])

    def test_no_returns_shortcircuits(self):
        r = score_trader("empty", [], n_trials=10)
        self.assertEqual(r["n"], 0)
        self.assertFalse(r["skill_verified"])


class RankAndSummarizeTests(unittest.TestCase):
    def test_rank_puts_skilled_first(self):
        traders = {
            "strong": _SKILLED_RETURNS,
            "weak":   [0.01 * (i % 7 - 3) for i in range(50)],
            "tiny":   [1.0, -0.5],
        }
        ranked = rank_traders(traders, min_n=30)
        self.assertEqual(ranked[0]["trader_id"], "strong")

    def test_summarize_counts(self):
        traders = {
            "strong": _SKILLED_RETURNS,
            "weak":   [0.01 * (i % 7 - 3) for i in range(50)],
        }
        ranked = rank_traders(traders, min_n=30)
        s = summarize(ranked)
        self.assertEqual(s["total_tested"], 2)
        self.assertGreaterEqual(s["skill_verified_n"], 1)
        self.assertIn("strong", s["skill_verified_ids"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
