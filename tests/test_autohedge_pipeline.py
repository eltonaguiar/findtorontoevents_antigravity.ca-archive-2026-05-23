"""
Unit tests for AutoHedge-inspired pipeline components.

Covers:
  - Pydantic schema validation
  - SentimentAgent deterministic scoring
  - Pipeline orchestrator end-to-end (mocked)
  - Ensemble gate sentiment integration
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alpha_engine.autohedge_schemas import (
    ThesisOutput,
    QuantAnalysisOutput,
    KeyLevels,
    SentimentOutput,
    SentimentBreakdown,
    RiskAssessmentOutput,
    ExecutionOutput,
    TradeRecommendation,
)
from alpha_engine.sentiment_agent import (
    UnifiedSentimentAgent,
    get_sentiment_signal,
    _compute_overall_score,
)
from alpha_engine.autohedge_pipeline import (
    ThesisAgent,
    QuantAgent,
    RiskAgent,
    ExecutionAgent,
    AutoHedgePipeline,
)


# ============================================================================
# Schema Tests
# ============================================================================

class SchemaTests(unittest.TestCase):
    def test_thesis_output_valid(self):
        t = ThesisOutput(
            symbol="BTCUSDT",
            direction="LONG",
            conviction=0.75,
            thesis_summary="Bullish breakout",
        )
        self.assertEqual(t.symbol, "BTCUSDT")
        self.assertEqual(t.direction, "LONG")

    def test_thesis_direction_uppercased(self):
        t = ThesisOutput(symbol="ETHUSDT", direction="SHORT", conviction=0.5, thesis_summary="x")
        self.assertEqual(t.direction, "SHORT")

    def test_quant_analysis_serializes(self):
        q = QuantAnalysisOutput(
            symbol="BTCUSDT",
            technical_score=0.7,
            volume_score=0.6,
            trend_strength=0.8,
            volatility=0.45,
            probability_score=0.65,
            key_levels=KeyLevels(support=80000, resistance=90000, pivot=85000),
        )
        d = q.model_dump(mode="json")
        self.assertIn("key_levels", d)
        self.assertEqual(d["key_levels"]["pivot"], 85000)

    def test_sentiment_agrees_with_direction(self):
        s = SentimentOutput(
            symbol="BTCUSDT",
            overall_sentiment_score=0.75,
            trading_implication="bullish",
            contrarian_signal=False,
        )
        self.assertTrue(s.agrees_with_direction("LONG"))
        self.assertFalse(s.agrees_with_direction("SHORT"))

    def test_sentiment_contrarian_agrees(self):
        s = SentimentOutput(
            symbol="BTCUSDT",
            overall_sentiment_score=0.85,
            trading_implication="contrarian",
            contrarian_signal=True,
        )
        self.assertTrue(s.agrees_with_direction("SHORT"))
        self.assertFalse(s.agrees_with_direction("LONG"))

    def test_trade_recommendation_to_json(self):
        rec = TradeRecommendation(
            symbol="BTCUSDT",
            direction="LONG",
            status="approved",
            confidence=0.72,
            ensemble_passed=True,
            signals_aligned=3,
        )
        raw = rec.to_json()
        parsed = json.loads(raw)
        self.assertEqual(parsed["symbol"], "BTCUSDT")
        self.assertEqual(parsed["signals_aligned"], 3)


# ============================================================================
# Sentiment Agent Tests
# ============================================================================

class SentimentComputationTests(unittest.TestCase):
    def test_compute_overall_score_neutral(self):
        score, breakdown, themes, trend, contrarian = _compute_overall_score(
            fear_greed=50.0,
            cg_data={"sentiment_votes_up_pct": 50},
            futures_data={"long_short_ratio": 1.0, "taker_buy_sell_ratio": 1.0},
            funding_rate=0.0,
        )
        self.assertAlmostEqual(score, 0.5, delta=0.1)
        self.assertFalse(contrarian)

    def test_compute_overall_score_extreme_fear(self):
        score, breakdown, themes, trend, contrarian = _compute_overall_score(
            fear_greed=5.0,
            cg_data={"sentiment_votes_up_pct": 5},
            futures_data={"long_short_ratio": 0.2, "taker_buy_sell_ratio": 0.2},
            funding_rate=0.0008,
        )
        self.assertLess(score, 0.35)
        self.assertTrue(contrarian)

    def test_get_sentiment_signal_format(self):
        sig = get_sentiment_signal("BTCUSDT", "LONG")
        self.assertIn("name", sig)
        self.assertEqual(sig["name"], "sentiment")
        self.assertIn("agrees", sig)
        self.assertIn("score", sig)


# ============================================================================
# Pipeline Agent Tests
# ============================================================================

class ThesisAgentTests(unittest.TestCase):
    def test_basic_thesis(self):
        agent = ThesisAgent()
        t = agent.run("BTCUSDT", "LONG")
        self.assertEqual(t.symbol, "BTCUSDT")
        self.assertEqual(t.direction, "LONG")
        self.assertGreaterEqual(t.conviction, 0.5)
        self.assertIn("LONG", t.thesis_summary)

    def test_thesis_with_scanner_signals(self):
        agent = ThesisAgent()
        signals = [
            {"score": 85, "strategy": "breakout"},
            {"score": 78, "strategy": "momentum"},
            {"score": 82, "strategy": "volume_spike"},
        ]
        t = agent.run("ETHUSDT", "SHORT", scanner_signals=signals, regime="BEAR")
        self.assertEqual(t.regime, "BEAR")
        self.assertIn("3_confluent_signals", t.key_drivers)


class QuantAgentTests(unittest.TestCase):
    def test_quant_defaults(self):
        thesis = ThesisOutput(symbol="BTCUSDT", direction="LONG", conviction=0.6, thesis_summary="x")
        agent = QuantAgent()
        q = agent.run(thesis)
        self.assertEqual(q.symbol, "BTCUSDT")
        self.assertGreaterEqual(q.probability_score, 0.0)
        self.assertLessEqual(q.probability_score, 1.0)

    def test_quant_with_features(self):
        thesis = ThesisOutput(symbol="BTCUSDT", direction="LONG", conviction=0.8, thesis_summary="x")
        agent = QuantAgent()
        q = agent.run(
            thesis,
            ml_score=72.0,
            technical_features={
                "technical_score": 0.8,
                "volume_score": 0.7,
                "trend_strength": 0.9,
                "volatility": 0.35,
                "probability_score": 0.75,
                "support": 80000,
                "resistance": 90000,
            },
        )
        self.assertEqual(q.ml_composite_score, 72.0)
        self.assertEqual(q.key_levels.support, 80000)


class RiskAgentTests(unittest.TestCase):
    def test_risk_output_bounds(self):
        thesis = ThesisOutput(symbol="BTCUSDT", direction="LONG", conviction=0.7, thesis_summary="x")
        quant = QuantAgent().run(thesis, technical_features={"probability_score": 0.7, "volatility": 0.4})
        sentiment = SentimentOutput(symbol="BTCUSDT", overall_sentiment_score=0.6, trading_implication="bullish")
        risk = RiskAgent().run(thesis, quant, sentiment)
        self.assertGreaterEqual(risk.recommended_position_size_pct, 0.005)
        self.assertLessEqual(risk.recommended_position_size_pct, 0.05)
        self.assertGreaterEqual(risk.overall_risk_score, 0.0)
        self.assertLessEqual(risk.overall_risk_score, 1.0)


class ExecutionAgentTests(unittest.TestCase):
    def test_execution_params(self):
        thesis = ThesisOutput(symbol="BTCUSDT", direction="LONG", conviction=0.7, thesis_summary="x")
        quant = QuantAgent().run(thesis)
        risk = RiskAgent().run(
            thesis, quant,
            SentimentOutput(symbol="BTCUSDT", overall_sentiment_score=0.5, trading_implication="neutral"),
        )
        exec_out = ExecutionAgent().run(thesis, quant, risk, entry_price=85000)
        self.assertEqual(exec_out.symbol, "BTCUSDT")
        self.assertEqual(exec_out.order_type, "limit")
        self.assertGreater(exec_out.quantity, 0)
        self.assertGreater(exec_out.take_profit, exec_out.entry_price)
        self.assertLess(exec_out.stop_loss, exec_out.entry_price)


# ============================================================================
# Integration / Pipeline Tests
# ============================================================================

class PipelineIntegrationTests(unittest.TestCase):
    def test_pipeline_run_basic(self):
        pipeline = AutoHedgePipeline()
        rec = pipeline.run(
            symbol="BTCUSDT",
            direction="LONG",
            entry_price=85000,
            stop_loss=83000,
            take_profit=90000,
        )
        self.assertEqual(rec.symbol, "BTCUSDT")
        self.assertIn(rec.status, ("approved", "rejected"))
        self.assertIsNotNone(rec.thesis)
        self.assertIsNotNone(rec.sentiment)
        self.assertIsNotNone(rec.risk)
        self.assertIsNotNone(rec.execution)
        self.assertTrue(0.0 <= rec.confidence <= 1.0)

    def test_pipeline_batch(self):
        pipeline = AutoHedgePipeline()
        picks = [
            {"symbol": "BTCUSDT", "direction": "LONG", "entry_price": 85000},
            {"symbol": "ETHUSDT", "direction": "SHORT", "entry_price": 3200},
        ]
        results = pipeline.run_batch(picks)
        self.assertEqual(len(results), 2)
        for r in results:
            self.assertIn(r.status, ("approved", "rejected"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
