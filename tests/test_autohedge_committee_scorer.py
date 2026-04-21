"""Unit tests for the AutoHedge-style committee scorer.

Covers each agent's pass/fail semantics and the aggregate backtest shape.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.autohedge_committee_scorer import (  # noqa: E402
    AGENTS,
    backtest_committee,
    score_pick,
)


def _base_pick(**overrides):
    """Pick that passes all four agents — override to probe one dimension."""
    p = dict(
        symbol="BTCUSDT",
        strategy="rsi_bounce",
        asset_class="CRYPTO",
        direction="LONG",
        score=85.0,
        ml_composite_score=70.0,
        antigravity_score=60.0,
        elite_grade="A",
        risk_reward=2.5,
        rr_ratio=2.5,
        entry_price=50000.0,
        stop_loss=49000.0,       # 2% stop
        take_profit=52500.0,
        confidence=0.8,
        is_fresh=True,
        _cross_feed_dup=False,
        _direction_conflict=False,
        has_conflict=False,
        _degraded="OK",
        hf_conviction_tier="A",
        rsi_at_entry=55.0,
        regime="NEUTRAL",
    )
    p.update(overrides)
    return p


class QuantAgentTests(unittest.TestCase):
    def test_strong_pick_passes(self):
        self.assertTrue(AGENTS["quant"](_base_pick())["passed"])

    def test_low_score_blocks(self):
        r = AGENTS["quant"](_base_pick(score=30.0))
        self.assertFalse(r["passed"])
        self.assertTrue(any("low_score" in s for s in r["reasons"]))

    def test_weak_grade_flagged(self):
        r = AGENTS["quant"](_base_pick(elite_grade="D"))
        self.assertTrue(any("weak_elite_grade" in s for s in r["reasons"]))


class RiskAgentTests(unittest.TestCase):
    def test_strong_pick_passes(self):
        self.assertTrue(AGENTS["risk"](_base_pick())["passed"])

    def test_rr_below_crypto_floor_blocks(self):
        r = AGENTS["risk"](_base_pick(risk_reward=1.5, rr_ratio=1.5))
        self.assertFalse(r["passed"])
        self.assertTrue(any("rr_below_floor" in s for s in r["reasons"]))

    def test_stop_too_tight_blocks(self):
        # stop 0.05% = 0.01% of entry
        r = AGENTS["risk"](_base_pick(entry_price=50000.0, stop_loss=49995.0))
        self.assertFalse(r["passed"])
        self.assertTrue(any("stop_too_tight" in s for s in r["reasons"]))

    def test_stop_too_wide_blocks(self):
        # stop 15% away
        r = AGENTS["risk"](_base_pick(entry_price=50000.0, stop_loss=42500.0))
        self.assertFalse(r["passed"])
        self.assertTrue(any("stop_too_wide" in s for s in r["reasons"]))

    def test_forex_lower_rr_floor(self):
        r = AGENTS["risk"](_base_pick(asset_class="FOREX", risk_reward=1.5, rr_ratio=1.5))
        self.assertTrue(r["passed"])


class SentimentAgentTests(unittest.TestCase):
    def test_clean_pick_passes(self):
        self.assertTrue(AGENTS["sentiment"](_base_pick())["passed"])

    def test_crypto_long_rsi_extreme_blocks(self):
        r = AGENTS["sentiment"](_base_pick(rsi_at_entry=90.0))
        self.assertFalse(r["passed"])
        self.assertTrue(any("crypto_long_rsi_extreme" in s for s in r["reasons"]))

    def test_crypto_short_rsi_extreme_blocks(self):
        r = AGENTS["sentiment"](_base_pick(direction="SHORT", rsi_at_entry=10.0))
        self.assertFalse(r["passed"])
        self.assertTrue(any("crypto_short_rsi_extreme" in s for s in r["reasons"]))

    def test_direction_conflict_penalty(self):
        r = AGENTS["sentiment"](_base_pick(_direction_conflict=True))
        self.assertTrue(any("direction_conflict" in s for s in r["reasons"]))

    def test_bear_regime_blocks_long(self):
        r = AGENTS["sentiment"](_base_pick(regime="BEAR_TREND"))
        self.assertTrue(any("regime_bear_but_long" in s for s in r["reasons"]))


class ExecutionAgentTests(unittest.TestCase):
    def test_fresh_pick_passes(self):
        self.assertTrue(AGENTS["execution"](_base_pick())["passed"])

    def test_stale_blocks(self):
        r = AGENTS["execution"](_base_pick(is_fresh=False))
        self.assertFalse(r["passed"])
        self.assertTrue(any("stale_pick" in s for s in r["reasons"]))

    def test_degraded_penalty(self):
        r = AGENTS["execution"](_base_pick(_degraded="PARTIAL"))
        self.assertTrue(any("degraded" in s for s in r["reasons"]))


class CommitteeAggregateTests(unittest.TestCase):
    def test_all_pass_returns_overall_pass(self):
        v = score_pick(_base_pick())
        self.assertTrue(v["overall_pass"])
        self.assertEqual(v["failed_agents"], [])

    def test_single_agent_fail_blocks_overall(self):
        # Tight stop => risk fails; everything else passes
        v = score_pick(_base_pick(entry_price=50000.0, stop_loss=49995.0))
        self.assertFalse(v["overall_pass"])
        self.assertIn("risk", v["failed_agents"])

    def test_multi_agent_fail(self):
        v = score_pick(_base_pick(score=20.0, risk_reward=0.5, rr_ratio=0.5))
        self.assertFalse(v["overall_pass"])
        self.assertIn("quant", v["failed_agents"])
        self.assertIn("risk", v["failed_agents"])


class BacktestShapeTests(unittest.TestCase):
    def test_backtest_returns_expected_shape(self):
        closed = [
            {**_base_pick(), "pnl_pct": 2.0},
            {**_base_pick(score=20.0), "pnl_pct": -1.0},  # quant-fail
            {**_base_pick(asset_class="FOREX", symbol="EURUSD=X"), "pnl_pct": 0.5},
            {**_base_pick(is_fresh=False), "pnl_pct": -0.5},  # exec-fail
        ]
        out = backtest_committee(closed)
        self.assertIn("aggregate", out)
        self.assertIn("baseline", out["aggregate"])
        self.assertIn("committee_approved", out["aggregate"])
        self.assertIn("per_asset_class", out)
        # 2 of 4 passed (1st + 3rd)
        self.assertEqual(out["aggregate"]["baseline"]["n"], 4)
        self.assertEqual(out["aggregate"]["committee_approved"]["n"], 2)

    def test_empty_closed_list(self):
        out = backtest_committee([])
        self.assertEqual(out["aggregate"]["baseline"]["n"], 0)
        self.assertIsNone(out["aggregate"]["baseline"]["wr_pct"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
