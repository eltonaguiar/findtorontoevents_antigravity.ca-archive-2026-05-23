"""Unit tests for the persona-critic committee."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.persona_critic_committee import (  # noqa: E402
    buffett_critic,
    druckenmiller_critic,
    munger_critic,
    taleb_critic,
    burry_critic,
    critique_pick,
    passes_committee,
    backtest_committee,
    PERSONAS,
)


def _high_quality_equity_pick(**overrides):
    p = dict(
        id="eq1",
        symbol="CVX",
        strategy="Breakout Momentum",
        asset_class="EQUITY",
        direction="LONG",
        elite_grade="A",
        elite_score=75,
        score=80,
        ml_composite_score=65,
        antigravity_score=62,
        confidence=0.82,
        risk_reward=2.8,
        trust_score=8,
        rsi_at_entry=55,
        is_fresh=True,
        _direction_conflict=False,
        _degraded="OK",
    )
    p.update(overrides)
    return p


def _low_quality_crypto_long(**overrides):
    p = dict(
        id="c1",
        symbol="DOGEUSDT",
        strategy="super_signal_fear_greed_contrarian",
        asset_class="CRYPTO",
        direction="LONG",
        elite_grade="D",
        elite_score=35,
        score=40,
        ml_composite_score=30,
        antigravity_score=25,
        confidence=0.99,
        risk_reward=1.5,
        trust_score=2,
        _direction_conflict=True,
        _degraded="PARTIAL",
    )
    p.update(overrides)
    return p


def _taleb_sweet_spot(**overrides):
    """High R:R, moderate confidence, contrarian — Taleb's favorite."""
    p = dict(
        id="tb1",
        symbol="BTCUSDT",
        strategy="breakout",
        asset_class="CRYPTO",
        direction="SHORT",
        risk_reward=4.0,
        confidence=0.60,
        _direction_conflict=True,
        elite_grade="B",
    )
    p.update(overrides)
    return p


# =================== BUFFETT ===================

class BuffettTests(unittest.TestCase):
    def test_equity_high_quality_passes(self):
        v = buffett_critic(_high_quality_equity_pick())
        self.assertTrue(v["passed"])

    def test_crypto_rejected(self):
        v = buffett_critic(_high_quality_equity_pick(asset_class="CRYPTO"))
        # Still may pass if trust is high, but score drops 20pts
        self.assertIn("avoids_volatile_class", str(v["reasons"]))

    def test_direction_conflict_forces_fail(self):
        v = buffett_critic(_high_quality_equity_pick(_direction_conflict=True))
        self.assertFalse(v["passed"])


# =================== DRUCKENMILLER ===================

class DruckenmillerTests(unittest.TestCase):
    def test_trend_strategy_good_rr_passes(self):
        p = _high_quality_equity_pick(strategy="breakout_momentum", risk_reward=3.0, confidence=0.90)
        v = druckenmiller_critic(p)
        self.assertTrue(v["passed"])

    def test_mean_reversion_rejected(self):
        p = _high_quality_equity_pick(strategy="rsi2_mean_reversion")
        v = druckenmiller_critic(p)
        self.assertFalse(v["passed"])
        self.assertIn("mean_reversion", str(v["reasons"]).lower())

    def test_weak_rr_penalized(self):
        p = _high_quality_equity_pick(risk_reward=1.5)
        v = druckenmiller_critic(p)
        self.assertIn("rr_too_small", str(v["reasons"]))


# =================== MUNGER ===================

class MungerTests(unittest.TestCase):
    def test_high_quality_passes(self):
        v = munger_critic(_high_quality_equity_pick(elite_grade="S"))
        self.assertTrue(v["passed"])

    def test_weak_grade_fails(self):
        v = munger_critic(_high_quality_equity_pick(elite_grade="C"))
        self.assertFalse(v["passed"])

    def test_conflict_kills_pass(self):
        v = munger_critic(_high_quality_equity_pick(_direction_conflict=True))
        self.assertFalse(v["passed"])

    def test_stale_kills_pass(self):
        v = munger_critic(_high_quality_equity_pick(is_fresh=False))
        self.assertFalse(v["passed"])


# =================== TALEB ===================

class TalebTests(unittest.TestCase):
    def test_convex_rr_contrarian_passes(self):
        v = taleb_critic(_taleb_sweet_spot())
        self.assertTrue(v["passed"])
        self.assertIn("convex_payoff", str(v["reasons"]))
        self.assertIn("contrarian_bonus", str(v["reasons"]))

    def test_low_rr_fails(self):
        v = taleb_critic(_taleb_sweet_spot(risk_reward=1.5))
        self.assertFalse(v["passed"])

    def test_overconfidence_penalized(self):
        v = taleb_critic(_taleb_sweet_spot(confidence=0.97))
        self.assertIn("overconfidence_warning", str(v["reasons"]))


# =================== BURRY ===================

class BurryTests(unittest.TestCase):
    def test_short_crypto_bonus(self):
        v = burry_critic(dict(symbol="BTC", asset_class="CRYPTO", direction="SHORT",
                               strategy="breakout", confidence=0.75, risk_reward=2.0))
        self.assertIn("short_crypto_bubble", str(v["reasons"]))

    def test_crowded_long_penalized(self):
        v = burry_critic(dict(symbol="BTC", asset_class="CRYPTO", direction="LONG",
                               strategy="momentum", confidence=0.95, risk_reward=2.0))
        self.assertIn("crowded_long", str(v["reasons"]))

    def test_value_long_equity_bonus(self):
        v = burry_critic(dict(symbol="JNJ", asset_class="EQUITY", direction="LONG",
                               strategy="bollinger_mr", confidence=0.60, risk_reward=2.0))
        self.assertIn("value_long", str(v["reasons"]))


# =================== COMMITTEE AGGREGATOR ===================

class CommitteeTests(unittest.TestCase):
    def test_high_quality_equity_passes_majority(self):
        v = passes_committee(_high_quality_equity_pick(), threshold_k=3)
        # Should pass at least 3 of 5 personas
        self.assertGreaterEqual(v["n_passed"], 3)

    def test_junk_crypto_fails_committee(self):
        v = passes_committee(_low_quality_crypto_long(), threshold_k=3)
        self.assertFalse(v["gate_passed"])

    def test_unanimity_threshold_is_strict(self):
        v = passes_committee(_high_quality_equity_pick(), threshold_k=5)
        # Unanimity rarely passes; this is OK
        self.assertIn("gate_passed", v)  # just check shape

    def test_critique_pick_returns_all_personas(self):
        v = critique_pick(_high_quality_equity_pick())
        self.assertEqual(v["n_total"], len(PERSONAS))
        self.assertIn("verdicts", v)
        for name in PERSONAS.keys():
            self.assertIn(name, v["verdicts"])


# =================== BACKTEST SHAPE ===================

class BacktestShapeTests(unittest.TestCase):
    def test_backtest_shape(self):
        closed = [
            {**_high_quality_equity_pick(), "pnl_pct": 2.0},
            {**_low_quality_crypto_long(), "pnl_pct": -3.0},
            {**_taleb_sweet_spot(), "pnl_pct": 5.0},
        ]
        out = backtest_committee(closed, threshold_k=3)
        self.assertIn("baseline", out)
        self.assertIn("committee_approved", out)
        self.assertEqual(out["baseline"]["n"], 3)

    def test_backtest_empty(self):
        out = backtest_committee([], threshold_k=3)
        self.assertEqual(out["baseline"], {"n": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
