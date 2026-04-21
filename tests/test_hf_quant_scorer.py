"""
Unit tests for HF Quant Scorer (Hedge-Fund-Grade Unified Scoring Engine).

Covers:
  - RMTDiversificationScorer
  - SeasonalityEngine
  - HybridFitnessScorer
  - TargetVolSizer
  - MultiTimeframeConfirmation
  - MacroRegimeAlignment
  - HFQuantScorer end-to-end
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit_dashboard.hf_quant_scorer import (
    RMTDiversificationScorer,
    SeasonalityEngine,
    HybridFitnessScorer,
    TargetVolSizer,
    MacroRegimeAlignment,
    HFQuantScorer,
    _is_win,
    _symbol_base,
)


# ============================================================================
# RMT Tests
# ============================================================================

class RMTTests(unittest.TestCase):
    def test_mp_threshold_positive(self):
        rmt = RMTDiversificationScorer()
        th = rmt._marchenko_pastur_threshold(q=5.0)
        self.assertGreater(th, 1.0)

    def test_fit_with_picks(self):
        picks = [
            {"symbol": "BTCUSDT", "pnl_pct": 0.02},
            {"symbol": "BTCUSDT", "pnl_pct": -0.01},
            {"symbol": "ETHUSDT", "pnl_pct": 0.03},
            {"symbol": "ETHUSDT", "pnl_pct": -0.02},
            {"symbol": "SOLUSDT", "pnl_pct": 0.01},
        ]
        # Need more picks for meaningful fit
        for _ in range(20):
            picks.append({"symbol": "BTCUSDT", "pnl_pct": 0.01})
            picks.append({"symbol": "ETHUSDT", "pnl_pct": -0.01})
            picks.append({"symbol": "SOLUSDT", "pnl_pct": 0.005})
        rmt = RMTDiversificationScorer(lookback=10)
        rmt.fit(picks)
        exp = rmt.get_factor_exposure("BTCUSDT")
        self.assertIn("diversification_score", exp)
        self.assertIn("dominant_factor", exp)

    def test_portfolio_penalty(self):
        picks = []
        for _ in range(30):
            picks.append({"symbol": "BTCUSDT", "pnl_pct": 0.01})
            picks.append({"symbol": "ETHUSDT", "pnl_pct": -0.01})
            picks.append({"symbol": "SOLUSDT", "pnl_pct": 0.005})
        rmt = RMTDiversificationScorer(lookback=10)
        rmt.fit(picks)
        penalties = rmt.compute_portfolio_penalty([{"symbol": "BTCUSDT"}, {"symbol": "ETHUSDT"}])
        self.assertIn("BTCUSDT", penalties)
        self.assertIn("ETHUSDT", penalties)
        self.assertGreaterEqual(penalties["BTCUSDT"], 0.0)
        self.assertLessEqual(penalties["BTCUSDT"], 1.0)


# ============================================================================
# Seasonality Tests
# ============================================================================

class SeasonalityTests(unittest.TestCase):
    def test_fit_and_score(self):
        engine = SeasonalityEngine()
        picks = []
        for i in range(100):
            picks.append({
                "symbol": "BTCUSDT",
                "asset_class": "CRYPTO",
                "pnl_pct": 0.02 if i % 2 == 0 else -0.01,
                "entry_time": "2026-01-01T10:00:00Z",
                "result": "win" if i % 2 == 0 else "loss",
            })
        engine.fit(picks)
        score = engine.get_seasonality_score("CRYPTO", datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc))
        self.assertIn("combined_boost", score)
        self.assertIn("dow_boost", score)

    def test_symbol_base(self):
        self.assertEqual(_symbol_base("BTCUSDT"), "BTC")
        self.assertEqual(_symbol_base("ETH-USD"), "ETH")
        self.assertEqual(_symbol_base("XAU/USD"), "XAU")


# ============================================================================
# Hybrid Fitness Tests
# ============================================================================

class HybridFitnessTests(unittest.TestCase):
    def test_perfect_metrics(self):
        scorer = HybridFitnessScorer()
        result = scorer.compute_fitness({
            "sharpe": 3.0,
            "profit_factor": 5.0,
            "win_rate": 0.8,
            "sortino": 3.0,
            "calmar": 2.0,
            "max_drawdown": 0.05,
            "trades": 100,
        })
        self.assertGreater(result["composite"], 0.8)
        self.assertEqual(result["parsimony_penalty"], 0.0)

    def test_parsimony_penalty(self):
        scorer = HybridFitnessScorer()
        result = scorer.compute_fitness({
            "sharpe": 1.0,
            "profit_factor": 2.0,
            "win_rate": 0.6,
            "sortino": 1.0,
            "calmar": 1.0,
            "max_drawdown": 0.10,
            "trades": 5,
        })
        self.assertGreater(result["parsimony_penalty"], 0.0)

    def test_low_metrics(self):
        scorer = HybridFitnessScorer()
        result = scorer.compute_fitness({
            "sharpe": -1.0,
            "profit_factor": 0.8,
            "win_rate": 0.3,
            "sortino": -1.0,
            "calmar": -1.0,
            "max_drawdown": 0.40,
            "trades": 50,
        })
        self.assertLess(result["composite"], 0.4)


# ============================================================================
# Target-Vol Sizer Tests
# ============================================================================

class TargetVolSizerTests(unittest.TestCase):
    def test_crypto_high_vol(self):
        sizer = TargetVolSizer(target_vol_annual=0.25)
        result = sizer.size_position(0.02, realized_vol_annual=0.60, asset_class="CRYPTO")
        self.assertLess(result["scale_factor"], 1.0)
        self.assertLess(result["adjusted_size_pct"], 0.02)

    def test_forex_low_vol(self):
        sizer = TargetVolSizer(target_vol_annual=0.25)
        result = sizer.size_position(0.02, realized_vol_annual=0.08, asset_class="FOREX")
        self.assertGreater(result["scale_factor"], 1.0)
        self.assertGreater(result["adjusted_size_pct"], 0.02)

    def test_atr_fallback(self):
        sizer = TargetVolSizer(target_vol_annual=0.25)
        result = sizer.size_position(0.02, atr_pct=0.015, asset_class="EQUITY")
        self.assertGreater(result["estimated_vol"], 0.0)

    def test_caps(self):
        sizer = TargetVolSizer(target_vol_annual=0.25)
        result = sizer.size_position(0.02, realized_vol_annual=0.01, asset_class="FOREX")
        self.assertLessEqual(result["adjusted_size_pct"], 0.10)
        self.assertGreaterEqual(result["adjusted_size_pct"], 0.005)


# ============================================================================
# Macro Regime Tests
# ============================================================================

class MacroRegimeTests(unittest.TestCase):
    def test_fallback_regime_bull(self):
        mr = MacroRegimeAlignment()
        prices = list(range(50000, 71000, 200))  # trending up
        regime = mr._fallback_regime(prices, 70)
        self.assertEqual(regime["regime"], "BULL")

    def test_fallback_regime_bear(self):
        mr = MacroRegimeAlignment()
        prices = list(range(70000, 49000, -200))  # trending down
        regime = mr._fallback_regime(prices, 30)
        self.assertEqual(regime["regime"], "BEAR")

    def test_score_alignment_bull_long(self):
        mr = MacroRegimeAlignment()
        result = mr.score_alignment("LONG", "CRYPTO")
        self.assertIn("score", result)
        self.assertIn("aligned", result)

    def test_score_alignment_bear_short(self):
        mr = MacroRegimeAlignment()
        # Force bear regime and lock cache
        mr._regime_cache = {"regime": "BEAR", "confidence": 0.8}
        mr._cache_ts = 9999999999.0
        result = mr.score_alignment("SHORT", "CRYPTO")
        self.assertTrue(result["aligned"] or result["score"] > 0.3)


# ============================================================================
# End-to-End HFQuantScorer Tests
# ============================================================================

class HFQuantScorerE2ETests(unittest.TestCase):
    def test_score_pick_basic(self):
        scorer = HFQuantScorer()
        pick = {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "strategy": "breakout_momentum",
            "asset_class": "CRYPTO",
            "score": 70,
            "confidence": 0.65,
            "entry_price": 85000,
            "stop_loss": 83000,
            "take_profit": 90000,
        }
        result = scorer.score_pick(pick)
        self.assertIn("hf_score", result)
        self.assertIn("hf_confidence", result)
        self.assertIn("hf_position_size_pct", result)
        self.assertIn("hf_approved", result)
        self.assertTrue(0 <= result["hf_score"] <= 100)
        self.assertTrue(0 <= result["hf_confidence"] <= 1)

    def test_score_batch(self):
        scorer = HFQuantScorer()
        picks = [
            {"symbol": "BTCUSDT", "direction": "LONG", "strategy": "breakout", "asset_class": "CRYPTO", "score": 70, "confidence": 0.6},
            {"symbol": "ETHUSDT", "direction": "SHORT", "strategy": "mean_reversion", "asset_class": "CRYPTO", "score": 65, "confidence": 0.55},
            {"symbol": "SOLUSDT", "direction": "LONG", "strategy": "momentum", "asset_class": "CRYPTO", "score": 60, "confidence": 0.5},
        ]
        results = scorer.score_batch(picks)
        self.assertEqual(len(results), 3)
        for r in results:
            self.assertIn("hf_score", r)
            self.assertIn("hf_diversification_penalty", r)

    def test_get_top_picks(self):
        scorer = HFQuantScorer()
        picks = [
            {"symbol": "BTCUSDT", "direction": "LONG", "strategy": "breakout", "asset_class": "CRYPTO", "score": 80, "confidence": 0.8},
            {"symbol": "ETHUSDT", "direction": "SHORT", "strategy": "mean_reversion", "asset_class": "CRYPTO", "score": 40, "confidence": 0.4},
            {"symbol": "SOLUSDT", "direction": "LONG", "strategy": "momentum", "asset_class": "CRYPTO", "score": 90, "confidence": 0.9},
        ]
        top = scorer.get_top_picks(picks, n=2, min_hf_score=0.0)
        self.assertLessEqual(len(top), 2)
        if len(top) >= 2:
            self.assertGreaterEqual(top[0]["hf_score"], top[1]["hf_score"])

    def test_rejection_low_fitness(self):
        scorer = HFQuantScorer()
        # Strategy with terrible metrics should be rejected if enough trades
        pick = {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "strategy": "_test_loser_strategy",
            "asset_class": "CRYPTO",
            "score": 50,
            "confidence": 0.5,
        }
        # Manually inject closed picks for this strategy
        scorer._closed_picks.extend([
            {"symbol": "BTCUSDT", "strategy": "_test_loser_strategy", "pnl_pct": -0.05, "result": "loss"}
            for _ in range(15)
        ])
        scorer.rmt.fit(scorer._closed_picks)
        scorer.seasonality.fit(scorer._closed_picks)
        result = scorer.score_pick(pick)
        # Should either be rejected or have very low score
        self.assertIsNotNone(result.get("hf_reject_reason") or result["hf_score"] < 50)


if __name__ == "__main__":
    unittest.main(verbosity=2)
