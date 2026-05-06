#!/usr/bin/env python3
"""
agent_specialist.py - Role-Specific Trading Agents + Consensus Orchestrator

Part of TradingAgents integration.

Five specialist agents:
1. market_analyst     - Technical patterns, indicators, momentum
2. fundamental_analyst - Earnings, financials, macro catalysts
3. sentiment_analyst  - Social/news sentiment, X/Reddit flows
4. trader             - Signal generation, entry/exit timing
5. risk_manager       - Position sizing, stop placement, max drawdown

Each agent returns a structured vote. AgentOrchestrator aggregates via majority + weighted confidence.
"""

import os
import json
import logging
import random
from dataclasses import dataclass
from typing import Literal, Dict, Any, List
from alpha_engine.model_failover import ModelChain

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent_specialist")


@dataclass
class AgentVote:
    agent_type: str
    direction: Literal["LONG", "SHORT", "HOLD"]
    confidence: float
    rationale: str
    model_used: str


class SpecialistAgent:
    """Base class for role-specific agents."""

    def __init__(self, role: str, system_prompt: str, model_preference: str = None):
        self.role = role
        self.system_prompt = system_prompt
        self.model_preference = model_preference

    def analyze(self, symbol: str, asset_class: str, context: Dict[str, Any], chain: ModelChain) -> AgentVote:
        prompt = self._build_prompt(symbol, asset_class, context)
        result = chain.call_with_failover(prompt, self.system_prompt)

        direction = result.get("direction", "HOLD")
        confidence = float(result.get("confidence", 0.5))
        rationale = result.get("rationale", f"{self.role} analysis inconclusive")

        return AgentVote(
            agent_type=self.role,
            direction=direction,
            confidence=min(max(confidence, 0.0), 1.0),
            rationale=rationale[:280],
            model_used=result.get("model_used", "unknown"),
        )

    def _build_prompt(self, symbol: str, asset_class: str, context: Dict[str, Any]) -> str:
        return f"""Analyze {symbol} ({asset_class}).
Current price: {context.get('price', 'N/A')}
Recent performance: {context.get('performance', 'N/A')}
Additional context: {json.dumps(context.get('extra', {}))}

Return ONLY valid JSON:
{{
  "direction": "LONG" | "SHORT" | "HOLD",
  "confidence": 0.0-1.0,
  "rationale": "one-sentence justification",
  "timeframe": "15m" | "1H" | "4H" | "1D" | "1W"
}}"""


# Role-specific system prompts
MARKET_PROMPT = """You are a senior technical analyst. Focus on chart patterns, volume, RSI, MACD, support/resistance, and momentum. Be decisive but acknowledge uncertainty."""

FUNDAMENTAL_PROMPT = """You are a fundamental equity/crypto analyst. Focus on earnings, revenue growth, macro catalysts, regulatory news, and balance sheet health. Ignore short-term noise."""

SENTIMENT_PROMPT = """You are a sentiment and flow analyst. Focus on social media (X/Twitter, Reddit), news tone, whale activity, and retail positioning. Detect narrative shifts early."""

TRADER_PROMPT = """You are an execution-focused trader. Convert analysis into actionable entry signals. Consider current price action, liquidity, and optimal timeframe for the trade."""

RISK_PROMPT = """You are a risk manager. Evaluate position sizing, stop loss placement, maximum drawdown risk, and correlation with existing book. Override if risk/reward is poor."""


class AgentOrchestrator:
    """Coordinates the five specialists and produces final consensus."""

    def __init__(self):
        self.chain = ModelChain()
        self.agents = {
            "market_analyst": SpecialistAgent("market_analyst", MARKET_PROMPT, "deepseek/deepseek-chat:free"),
            "fundamental_analyst": SpecialistAgent("fundamental_analyst", FUNDAMENTAL_PROMPT, "qwen/qwen-2.5-72b-instruct:free"),
            "sentiment_analyst": SpecialistAgent("sentiment_analyst", SENTIMENT_PROMPT, "nousresearch/hermes-3-llama-3.1-405b:free"),
            "trader": SpecialistAgent("trader", TRADER_PROMPT, "deepseek/deepseek-chat:free"),
            "risk_manager": SpecialistAgent("risk_manager", RISK_PROMPT, "qwen/qwen-2.5-72b-instruct:free"),
        }

    def gather_consensus(
        self, symbol: str, asset_class: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Run all five agents and compute weighted consensus."""
        votes: List[AgentVote] = []

        for name, agent in self.agents.items():
            try:
                vote = agent.analyze(symbol, asset_class, context, self.chain)
                votes.append(vote)
                logger.info(f"{name}: {vote.direction} ({vote.confidence:.0%}) via {vote.model_used}")
            except Exception as e:
                logger.error(f"{name} failed: {e}")

        if not votes:
            return self._fallback_consensus(symbol)

        # Weighted majority vote
        long_score = sum(v.confidence for v in votes if v.direction == "LONG")
        short_score = sum(v.confidence for v in votes if v.direction == "SHORT")
        hold_score = sum(v.confidence for v in votes if v.direction == "HOLD")

        total = long_score + short_score + hold_score or 1.0
        long_pct = long_score / total
        short_pct = short_score / total

        if long_pct >= 0.55:
            direction = "LONG"
            confidence = long_pct * 0.9 + 0.1  # boost for strong consensus
        elif short_pct >= 0.55:
            direction = "SHORT"
            confidence = short_pct * 0.9 + 0.1
        else:
            direction = "HOLD"
            confidence = max(long_pct, short_pct) * 0.6

        # Aggregate rationale
        rationale = " | ".join([f"{v.agent_type}:{v.direction}" for v in votes])

        return {
            "symbol": symbol,
            "direction": direction,
            "confidence": round(min(confidence, 0.95), 4),
            "consensus": f"{sum(1 for v in votes if v.direction == 'LONG')}/{sum(1 for v in votes if v.direction == 'SHORT')}/{sum(1 for v in votes if v.direction == 'HOLD')}",
            "rationale": rationale,
            "votes": [v.__dict__ for v in votes],
            "model_chain_health": self.chain.get_health_report(),
        }

    def _fallback_consensus(self, symbol: str) -> Dict[str, Any]:
        """Safe fallback when all agents fail."""
        return {
            "symbol": symbol,
            "direction": "HOLD",
            "confidence": 0.1,
            "consensus": "0/0/5",
            "rationale": "All specialist agents failed - defaulting to HOLD",
            "votes": [],
            "model_chain_health": self.chain.get_health_report(),
        }


if __name__ == "__main__":
    orchestrator = AgentOrchestrator()
    result = orchestrator.gather_consensus(
        "AAPL",
        "EQUITY",
        {"price": 175.5, "performance": "+2.3% today", "extra": {"volume": "above average"}},
    )
    print(json.dumps(result, indent=2))