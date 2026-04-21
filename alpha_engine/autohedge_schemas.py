"""
ALPHA_ENGINE -- AutoHedge-Inspired Structured Schemas
======================================================
Pydantic v2 models for structured inter-agent communication.

Pattern adapted from The-Swarm-Corporation/AutoHedge:
  - Each agent produces a typed, validated output
  - Handoffs are explicit: Agent A output -> Agent B input
  - Downstream systems consume JSON-serializable TradeRecommendation objects

Schemas mirror AutoHedge's agent outputs:
  Thesis -> QuantAnalysis -> Sentiment -> RiskAssessment -> Execution
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# 1. THESIS AGENT OUTPUT
# ============================================================================

class ThesisOutput(BaseModel):
    """Directional thesis generated from trend, regime, and macro signals."""

    symbol: str = Field(..., description="Trading pair, e.g. BTCUSDT")
    direction: str = Field(..., pattern=r"^(LONG|SHORT)$")
    conviction: float = Field(
        ..., ge=0.0, le=1.0, description="Thesis conviction 0.0-1.0"
    )
    thesis_summary: str = Field(..., description="One-sentence directional thesis")
    key_drivers: List[str] = Field(default_factory=list, description="List of drivers")
    macro_bias: str = Field(
        default="neutral",
        description="Macro overlay: risk_on, risk_off, or neutral",
    )
    regime: str = Field(
        default="unknown",
        description="Detected market regime: BULL, BEAR, CHOPPY, unknown",
    )
    timeframe: str = Field(default="1d", description="Expected holding horizon")

    @field_validator("direction")
    @classmethod
    def _upper_direction(cls, v: str) -> str:
        return v.upper()


# ============================================================================
# 2. QUANT ANALYSIS AGENT OUTPUT
# ============================================================================

class KeyLevels(BaseModel):
    support: float = Field(..., description="Nearest support level")
    resistance: float = Field(..., description="Nearest resistance level")
    pivot: float = Field(..., description="Pivot point")


class QuantAnalysisOutput(BaseModel):
    """Structured quantitative analysis matching AutoHedge Quant-Agent schema."""

    symbol: str = Field(...)
    technical_score: float = Field(..., ge=0.0, le=1.0, description="0-1 composite technical score")
    volume_score: float = Field(..., ge=0.0, le=1.0, description="0-1 volume confirmation score")
    trend_strength: float = Field(..., ge=0.0, le=1.0, description="0-1 trend strength")
    volatility: float = Field(..., ge=0.0, description="Annualized volatility estimate")
    probability_score: float = Field(
        ..., ge=0.0, le=1.0, description="Model-estimated win probability"
    )
    key_levels: KeyLevels = Field(default_factory=lambda: KeyLevels(support=0.0, resistance=0.0, pivot=0.0))
    ml_composite_score: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="ML ranker score if available"
    )
    sharpe_estimate: Optional[float] = Field(
        default=None, description="Estimated Sharpe of this setup"
    )


# ============================================================================
# 3. SENTIMENT AGENT OUTPUT
# ============================================================================

class SentimentBreakdown(BaseModel):
    """Per-channel sentiment scores (0=extremely negative, 1=extremely positive)."""

    news_sentiment: float = Field(default=0.5, ge=0.0, le=1.0)
    social_sentiment: float = Field(default=0.5, ge=0.0, le=1.0)
    institutional_sentiment: float = Field(default=0.5, ge=0.0, le=1.0)
    futures_sentiment: float = Field(default=0.5, ge=0.0, le=1.0)


class SentimentOutput(BaseModel):
    """Unified sentiment analysis output."""

    symbol: str = Field(...)
    overall_sentiment_score: float = Field(
        ..., ge=0.0, le=1.0, description="Aggregate 0-1 sentiment"
    )
    breakdown: SentimentBreakdown = Field(default_factory=SentimentBreakdown)
    key_themes: List[str] = Field(default_factory=list)
    critical_events: List[str] = Field(default_factory=list)
    sentiment_trend: str = Field(
        default="stable",
        description="improving | deteriorating | stable",
    )
    contrarian_signal: bool = Field(
        default=False,
        description="True if extreme sentiment suggests reversal",
    )
    trading_implication: str = Field(
        default="neutral",
        description="bullish | bearish | neutral | contrarian",
    )
    confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="Data quality confidence")

    def agrees_with_direction(self, direction: str) -> bool:
        """Check if sentiment aligns with a trade direction."""
        direction = direction.upper()
        if direction == "LONG" and self.trading_implication in ("bullish", "improving"):
            return True
        if direction == "SHORT" and self.trading_implication in ("bearish", "deteriorating"):
            return True
        if self.contrarian_signal:
            if direction == "SHORT" and self.overall_sentiment_score >= 0.8:
                return True
            if direction == "LONG" and self.overall_sentiment_score <= 0.2:
                return True
        return False


# ============================================================================
# 4. RISK ASSESSMENT AGENT OUTPUT
# ============================================================================

class RiskAssessmentOutput(BaseModel):
    """Structured risk assessment matching AutoHedge Risk-Manager schema."""

    symbol: str = Field(...)
    recommended_position_size_pct: float = Field(
        ..., ge=0.0, le=1.0, description="Portfolio allocation fraction"
    )
    max_drawdown_risk_pct: float = Field(
        ..., ge=0.0, le=1.0, description="Estimated max drawdown for this trade"
    )
    market_risk_exposure: str = Field(
        default="medium",
        description="low | medium | high",
    )
    overall_risk_score: float = Field(
        ..., ge=0.0, le=1.0, description="0=safe, 1=extreme risk"
    )
    recommended_leverage: float = Field(default=1.0, ge=1.0)
    var_95_pct: Optional[float] = Field(
        default=None, description="95% VaR as % of position"
    )
    correlation_risk: Optional[str] = Field(
        default=None, description="Notes on correlated positions"
    )


# ============================================================================
# 5. EXECUTION AGENT OUTPUT
# ============================================================================

class ExecutionOutput(BaseModel):
    """Structured trade execution parameters."""

    symbol: str = Field(...)
    order_type: str = Field(
        default="limit",
        pattern=r"^(market|limit|stop_loss|stop_limit)$",
    )
    quantity: float = Field(..., gt=0.0)
    entry_price: float = Field(..., gt=0.0)
    stop_loss: float = Field(..., gt=0.0)
    take_profit: float = Field(..., gt=0.0)
    time_in_force: str = Field(default="GTC", pattern=r"^(GTC|IOC|FOK|GTD)$")
    max_slippage_pct: float = Field(default=0.1, ge=0.0)
    notes: str = Field(default="")


# ============================================================================
# 6. FINAL TRADE RECOMMENDATION
# ============================================================================

class TradeRecommendation(BaseModel):
    """Final output of the AutoHedge-inspired pipeline."""

    symbol: str = Field(...)
    direction: str = Field(..., pattern=r"^(LONG|SHORT)$")
    status: str = Field(
        default="proposed",
        pattern=r"^(proposed|approved|rejected|expired)$",
    )

    # Agent outputs (structured handoff history)
    thesis: Optional[ThesisOutput] = Field(default=None)
    quant: Optional[QuantAnalysisOutput] = Field(default=None)
    sentiment: Optional[SentimentOutput] = Field(default=None)
    risk: Optional[RiskAssessmentOutput] = Field(default=None)
    execution: Optional[ExecutionOutput] = Field(default=None)

    # Ensemble / gate metadata
    ensemble_passed: bool = Field(default=False)
    signals_aligned: int = Field(default=0, ge=0, le=4)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    confidence_boost: float = Field(default=0.0, ge=0.0)
    gate_details: Dict[str, Any] = Field(default_factory=dict)

    # Audit
    pipeline_version: str = Field(default="1.0.0")
    generated_at: str = Field(default="")
    rejection_reason: Optional[str] = Field(default=None)

    def to_dict(self) -> dict:
        """Serialize to plain dict for JSON storage / downstream APIs."""
        return self.model_dump(mode="json", exclude_none=True)

    def to_json(self) -> str:
        import json
        return json.dumps(self.to_dict(), indent=2)
