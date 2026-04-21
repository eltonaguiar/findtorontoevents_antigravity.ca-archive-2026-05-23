"""
ALPHA_ENGINE -- AutoHedge-Inspired Multi-Agent Prediction Pipeline
===================================================================
Implements the core AutoHedge concept: a directed pipeline of specialized
agents with structured handoffs.

Pipeline flow:
    ThesisAgent -> QuantAgent -> SentimentAgent -> RiskAgent -> ExecutionAgent
                    ^                                              |
                    +--------------- EnsembleAgent <----------------+

Each agent consumes the previous agent's structured output and produces
its own typed output.  The final result is a TradeRecommendation ready
for downstream systems (ensemble_gate, meta_ensemble, forward_validator).

Differences from AutoHedge:
  - No LLM calls (deterministic, zero-cost, reproducible)
  - Integrates with existing alpha_engine modules (scanner, ml_ranker, etc.)
  - Uses Pydantic v2 schemas for inter-agent communication
  - SentimentAgent wraps free APIs already used by alpha_engine

Usage:
    from alpha_engine.autohedge_pipeline import AutoHedgePipeline
    pipeline = AutoHedgePipeline()
    rec = pipeline.run(symbol="BTCUSDT", direction="LONG", entry_price=85000)
    print(rec.to_json())
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from alpha_engine.autohedge_schemas import (
    ThesisOutput,
    QuantAnalysisOutput,
    KeyLevels,
    SentimentOutput,
    RiskAssessmentOutput,
    ExecutionOutput,
    TradeRecommendation,
)
from alpha_engine.sentiment_agent import UnifiedSentimentAgent, get_sentiment_signal

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _f(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# 1. THESIS AGENT
# ---------------------------------------------------------------------------

class ThesisAgent:
    """Generates a directional thesis from existing scanner signals."""

    def run(
        self,
        symbol: str,
        direction: str,
        scanner_signals: Optional[List[Dict[str, Any]]] = None,
        regime: str = "unknown",
    ) -> ThesisOutput:
        symbol = symbol.upper().strip()
        direction = direction.upper().strip()

        # Derive conviction from signal count / quality
        conviction = 0.55
        drivers: List[str] = []

        if scanner_signals:
            n = len(scanner_signals)
            if n >= 3:
                conviction = 0.75
                drivers.append(f"{n}_confluent_signals")
            elif n >= 2:
                conviction = 0.65
                drivers.append(f"{n}_agreeing_signals")
            else:
                conviction = 0.55
                drivers.append("single_signal")

            # Boost if any strategy has high score
            max_score = max(
                (_f(s.get("score"), 0) for s in scanner_signals), default=0
            )
            if max_score >= 80:
                conviction = min(0.9, conviction + 0.1)
                drivers.append("high_score_strategy")
        else:
            drivers.append("no_scanner_data")

        # Regime overlay
        macro_bias = "neutral"
        if regime.upper() == "BULL":
            macro_bias = "risk_on" if direction == "LONG" else "risk_off"
            drivers.append("bull_regime")
        elif regime.upper() == "BEAR":
            macro_bias = "risk_off" if direction == "LONG" else "risk_on"
            drivers.append("bear_regime")

        summary = f"{direction} {symbol} | {' + '.join(drivers)} | conviction {conviction:.0%}"

        return ThesisOutput(
            symbol=symbol,
            direction=direction,
            conviction=round(conviction, 3),
            thesis_summary=summary,
            key_drivers=drivers,
            macro_bias=macro_bias,
            regime=regime.upper(),
            timeframe="1d",
        )


# ---------------------------------------------------------------------------
# 2. QUANT AGENT
# ---------------------------------------------------------------------------

class QuantAgent:
    """
    Produces structured quantitative analysis.

    In a full deployment this wraps ml_ranker.py, lstm_price_predictor.py,
    and technical_features.py.  Here we provide a deterministic heuristic
    layer that can be upgraded to call those modules directly.
    """

    def run(
        self,
        thesis: ThesisOutput,
        ml_score: Optional[float] = None,
        technical_features: Optional[Dict[str, float]] = None,
    ) -> QuantAnalysisOutput:
        symbol = thesis.symbol
        tech = technical_features or {}

        # Pull from provided features or default to moderate values
        technical_score = _f(tech.get("technical_score"), 0.55)
        volume_score = _f(tech.get("volume_score"), 0.5)
        trend_strength = _f(tech.get("trend_strength"), 0.5)
        volatility = _f(tech.get("volatility"), 0.5)
        probability_score = _f(tech.get("probability_score"), 0.5)

        # Adjust by thesis conviction
        probability_score = min(1.0, probability_score * (0.8 + 0.4 * thesis.conviction))

        # Key levels (dummy if not provided -- caller should supply real ones)
        support = _f(tech.get("support"), 0.0)
        resistance = _f(tech.get("resistance"), 0.0)
        pivot = _f(tech.get("pivot"), (support + resistance) / 2 if support and resistance else 0.0)

        return QuantAnalysisOutput(
            symbol=symbol,
            technical_score=round(technical_score, 3),
            volume_score=round(volume_score, 3),
            trend_strength=round(trend_strength, 3),
            volatility=round(volatility, 4),
            probability_score=round(probability_score, 3),
            key_levels=KeyLevels(
                support=round(support, 8),
                resistance=round(resistance, 8),
                pivot=round(pivot, 8),
            ),
            ml_composite_score=ml_score,
            sharpe_estimate=None,
        )


# ---------------------------------------------------------------------------
# 3. SENTIMENT AGENT (thin wrapper around UnifiedSentimentAgent)
# ---------------------------------------------------------------------------

class SentimentAgent:
    def __init__(self) -> None:
        self._agent = UnifiedSentimentAgent()

    def run(self, thesis: ThesisOutput) -> SentimentOutput:
        return self._agent.analyze(thesis.symbol)


# ---------------------------------------------------------------------------
# 4. RISK AGENT
# ---------------------------------------------------------------------------

class RiskAgent:
    """
    Sizes risk based on quant + sentiment + thesis.

    Mirrors AutoHedge Risk-Manager responsibilities:
      - Position sizing (Kelly-informed, capped)
      - Max drawdown estimate
      - Overall risk score
    """

    def run(
        self,
        thesis: ThesisOutput,
        quant: QuantAnalysisOutput,
        sentiment: SentimentOutput,
        portfolio_context: Optional[Dict[str, Any]] = None,
    ) -> RiskAssessmentOutput:
        # Base position size on conviction * probability / volatility
        base_size = 0.02  # 2% default
        if quant.probability_score > 0 and quant.volatility > 0:
            # Simplified Kelly fraction approximation
            p = quant.probability_score
            b = 2.0  # assumed avg payoff ratio
            q = 1 - p
            kelly = (b * p - q) / b if b > 0 else 0
            base_size = max(0.005, min(0.05, kelly * 0.25))  # quarter-Kelly, cap 5%

        # Volatility penalty
        vol_penalty = 1.0
        if quant.volatility > 0.8:
            vol_penalty = 0.5
        elif quant.volatility > 0.5:
            vol_penalty = 0.75

        # Sentiment alignment bonus / penalty
        sentiment_alignment = 0.0
        if thesis.direction == "LONG" and sentiment.overall_sentiment_score > 0.6:
            sentiment_alignment = 0.2
        elif thesis.direction == "SHORT" and sentiment.overall_sentiment_score < 0.4:
            sentiment_alignment = 0.2
        elif sentiment.contrarian_signal:
            sentiment_alignment = -0.1

        position_size = base_size * vol_penalty * (1 + sentiment_alignment)
        position_size = max(0.005, min(0.05, position_size))

        # Risk score: higher = riskier
        risk_score = 0.5
        risk_score += (1 - quant.probability_score) * 0.3
        risk_score += quant.volatility * 0.2
        if sentiment.contrarian_signal:
            risk_score += 0.1
        risk_score = min(1.0, max(0.0, risk_score))

        # Max drawdown estimate
        max_dd = quant.volatility * 1.5 * position_size
        max_dd = min(0.15, max_dd)

        # Leverage: inverse to risk_score
        leverage = 1.0
        if risk_score < 0.3:
            leverage = 2.0
        elif risk_score < 0.5:
            leverage = 1.5

        return RiskAssessmentOutput(
            symbol=thesis.symbol,
            recommended_position_size_pct=round(position_size, 4),
            max_drawdown_risk_pct=round(max_dd, 4),
            market_risk_exposure="high" if risk_score > 0.7 else ("low" if risk_score < 0.3 else "medium"),
            overall_risk_score=round(risk_score, 3),
            recommended_leverage=round(leverage, 1),
            var_95_pct=round(quant.volatility * position_size * 1.645, 4),
            correlation_risk=None,
        )


# ---------------------------------------------------------------------------
# 5. EXECUTION AGENT
# ---------------------------------------------------------------------------

class ExecutionAgent:
    """Formats final trade parameters."""

    def run(
        self,
        thesis: ThesisOutput,
        quant: QuantAnalysisOutput,
        risk: RiskAssessmentOutput,
        entry_price: float,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> ExecutionOutput:
        symbol = thesis.symbol
        direction = thesis.direction

        # Derive TP/SL if not provided
        if stop_loss is None or take_profit is None:
            atr = quant.volatility * entry_price * 0.01  # rough ATR proxy
            if atr <= 0:
                atr = entry_price * 0.02
            if direction == "LONG":
                stop_loss = entry_price - atr * 1.5
                take_profit = entry_price + atr * 2.5
            else:
                stop_loss = entry_price + atr * 1.5
                take_profit = entry_price - atr * 2.5

        # Quantity from position size (assume $10k notional for example)
        notional = 10000.0 * risk.recommended_position_size_pct
        quantity = notional / entry_price if entry_price > 0 else 0.0

        return ExecutionOutput(
            symbol=symbol,
            order_type="limit",
            quantity=round(quantity, 8),
            entry_price=round(entry_price, 8),
            stop_loss=round(stop_loss, 8),
            take_profit=round(take_profit, 8),
            time_in_force="GTC",
            max_slippage_pct=0.1,
            notes=f"AutoHedge pipeline | {thesis.thesis_summary}",
        )


# ---------------------------------------------------------------------------
# 6. ENSEMBLE AGENT (thin wrapper)
# ---------------------------------------------------------------------------

class EnsembleAgent:
    """
    Runs the existing ensemble_gate with the new sentiment signal included.
    """

    def run(self, symbol: str, direction: str) -> Dict[str, Any]:
        # Lazy import to avoid circular dependency
        try:
            from alpha_engine.ensemble_gate import check_ensemble
        except ImportError:
            from ensemble_gate import check_ensemble

        return check_ensemble(symbol, direction)


# ---------------------------------------------------------------------------
# 7. MAIN PIPELINE ORCHESTRATOR
# ---------------------------------------------------------------------------

class AutoHedgePipeline:
    """
    End-to-end orchestrator matching AutoHedge's graph:
        Director(Thesis) -> Quant -> Sentiment -> Risk -> Execution -> Ensemble

    All handoffs are typed via Pydantic models.
    """

    def __init__(self):
        self.thesis_agent = ThesisAgent()
        self.quant_agent = QuantAgent()
        self.sentiment_agent = SentimentAgent()
        self.risk_agent = RiskAgent()
        self.execution_agent = ExecutionAgent()
        self.ensemble_agent = EnsembleAgent()

    def run(
        self,
        symbol: str,
        direction: str,
        entry_price: float,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        scanner_signals: Optional[List[Dict[str, Any]]] = None,
        ml_score: Optional[float] = None,
        technical_features: Optional[Dict[str, float]] = None,
        regime: str = "unknown",
    ) -> TradeRecommendation:
        """
        Run the full pipeline and return a TradeRecommendation.
        """
        symbol = symbol.upper().strip()
        direction = direction.upper().strip()

        # 1. Thesis
        thesis = self.thesis_agent.run(symbol, direction, scanner_signals, regime)

        # 2. Quant
        quant = self.quant_agent.run(thesis, ml_score, technical_features)

        # 3. Sentiment
        sentiment = self.sentiment_agent.run(thesis)

        # 4. Risk
        risk = self.risk_agent.run(thesis, quant, sentiment)

        # 5. Execution
        execution = self.execution_agent.run(thesis, quant, risk, entry_price, stop_loss, take_profit)

        # 6. Ensemble gate (includes sentiment as 4th signal)
        ensemble_result = self.ensemble_agent.run(symbol, direction)

        # Compute final confidence
        base_confidence = thesis.conviction * quant.probability_score
        sentiment_boost = 0.0
        if sentiment.agrees_with_direction(direction):
            sentiment_boost = 0.05 * sentiment.confidence

        confidence = min(0.95, base_confidence + sentiment_boost + ensemble_result.get("confidence_boost", 0.0))

        status = "approved" if ensemble_result.get("passes") else "rejected"
        rejection_reason = None
        if status == "rejected":
            rejection_reason = (
                f"Ensemble gate failed: {ensemble_result.get('signals_aligned', 0)}/4 signals aligned"
            )

        rec = TradeRecommendation(
            symbol=symbol,
            direction=direction,
            status=status,
            thesis=thesis,
            quant=quant,
            sentiment=sentiment,
            risk=risk,
            execution=execution,
            ensemble_passed=ensemble_result.get("passes", False),
            signals_aligned=ensemble_result.get("signals_aligned", 0),
            confidence=round(confidence, 3),
            confidence_boost=round(ensemble_result.get("confidence_boost", 0.0), 3),
            gate_details=ensemble_result.get("details", {}),
            generated_at=_now_iso(),
            rejection_reason=rejection_reason,
        )

        logger.info(
            "AutoHedgePipeline: %s %s -> status=%s confidence=%.2f signals=%d/4",
            direction, symbol, status, confidence, rec.signals_aligned,
        )
        return rec

    def run_batch(
        self,
        picks: List[Dict[str, Any]],
    ) -> List[TradeRecommendation]:
        """
        Run pipeline on a batch of picks.
        Each pick dict must have: symbol, direction, entry_price.
        Optional: stop_loss, take_profit, scanner_signals, ml_score, etc.
        """
        results = []
        for pick in picks:
            try:
                rec = self.run(
                    symbol=pick.get("symbol", ""),
                    direction=pick.get("direction", ""),
                    entry_price=_f(pick.get("entry_price"), 0),
                    stop_loss=_f(pick.get("stop_loss")) or None,
                    take_profit=_f(pick.get("take_profit")) or None,
                    scanner_signals=pick.get("scanner_signals"),
                    ml_score=_f(pick.get("ml_score")) or None,
                    technical_features=pick.get("technical_features"),
                    regime=pick.get("regime", "unknown"),
                )
                results.append(rec)
            except Exception as exc:
                logger.error("Pipeline failed for pick %s: %s", pick, exc)
                # Emit a rejected recommendation so the batch isn't silently corrupted
                results.append(
                    TradeRecommendation(
                        symbol=str(pick.get("symbol", "")),
                        direction=str(pick.get("direction", "")),
                        status="rejected",
                        rejection_reason=f"pipeline_exception: {exc}",
                        generated_at=_now_iso(),
                    )
                )
        return results



