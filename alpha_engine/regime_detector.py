"""Market Regime Detector — classifies current market into regimes.

Regimes:
  TRENDING_UP    — Strong uptrend (20d ROC > 5%, ADX > 25)
  TRENDING_DOWN  — Strong downtrend (20d ROC < -5%, ADX > 25)
  MEAN_REVERTING — Range-bound (ADX < 20, Bollinger %B between 0.2-0.8)
  HIGH_VOLATILITY — Volatile (ATR/price > 2x 60d avg)
  LOW_VOLATILITY  — Compressed (ATR/price < 0.5x 60d avg)
  CRISIS          — Crash mode (drawdown > 15% in 7d, VIX > 30 or F&G < 15)
"""
import json
import os
from datetime import datetime


def detect_regime(btc_prices: list, fear_greed: int = 50) -> dict:
    """Detect current market regime from BTC price series.

    Args:
        btc_prices: List of closing prices (most recent last), minimum 60 values
        fear_greed: Current Fear & Greed index (0-100)

    Returns:
        dict with keys: regime, confidence, sub_regimes, metrics
    """
    if len(btc_prices) < 60:
        return {"regime": "UNKNOWN", "confidence": 0.0, "sub_regimes": [], "metrics": {}}

    prices = btc_prices[-60:]
    current = prices[-1]

    roc_7d = (current - prices[-7]) / prices[-7] if prices[-7] else 0
    roc_20d = (current - prices[-20]) / prices[-20] if prices[-20] else 0

    high_30d = max(prices[-30:])
    drawdown_30d = (current - high_30d) / high_30d

    high_7d = max(prices[-7:])
    drawdown_7d = (current - high_7d) / high_7d

    returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices))]
    recent_vol = _std(returns[-14:]) if len(returns) >= 14 else 0
    longer_vol = _std(returns[-60:]) if len(returns) >= 60 else recent_vol
    vol_ratio = recent_vol / longer_vol if longer_vol > 0 else 1.0

    pos_moves = [max(returns[i], 0) for i in range(-14, 0)]
    neg_moves = [abs(min(returns[i], 0)) for i in range(-14, 0)]
    adx_proxy = abs(sum(pos_moves) - sum(neg_moves)) / (sum(pos_moves) + sum(neg_moves) + 1e-10) * 100

    metrics = {
        "roc_7d": round(roc_7d, 4),
        "roc_20d": round(roc_20d, 4),
        "drawdown_30d": round(drawdown_30d, 4),
        "drawdown_7d": round(drawdown_7d, 4),
        "vol_ratio": round(vol_ratio, 2),
        "adx_proxy": round(adx_proxy, 1),
        "fear_greed": fear_greed,
    }

    sub_regimes = []

    if drawdown_7d < -0.15 or (drawdown_30d < -0.20 and fear_greed < 15):
        sub_regimes.append("CRISIS")

    if vol_ratio > 2.0:
        sub_regimes.append("HIGH_VOLATILITY")
    elif vol_ratio < 0.5:
        sub_regimes.append("LOW_VOLATILITY")

    if roc_20d > 0.05 and adx_proxy > 25:
        sub_regimes.append("TRENDING_UP")
    elif roc_20d < -0.05 and adx_proxy > 25:
        sub_regimes.append("TRENDING_DOWN")
    elif adx_proxy < 20:
        sub_regimes.append("MEAN_REVERTING")

    regime = sub_regimes[0] if sub_regimes else "NEUTRAL"
    confidence = min(adx_proxy / 50, 1.0) if "TRENDING" in regime else 0.5
    if regime == "CRISIS":
        confidence = min(abs(drawdown_7d) * 5, 1.0)

    return {
        "regime": regime,
        "confidence": round(confidence, 2),
        "sub_regimes": sub_regimes,
        "metrics": metrics,
        "timestamp": datetime.utcnow().isoformat(),
    }


STRATEGY_REGIME_COMPATIBILITY = {
    "mean_reversion": ["MEAN_REVERTING", "HIGH_VOLATILITY", "CRISIS"],
    "multi_sigma_reversal": ["MEAN_REVERTING", "HIGH_VOLATILITY", "CRISIS"],
    "fear_greed_extreme_dca": ["CRISIS", "HIGH_VOLATILITY"],
    "volume_profile_value_area": ["MEAN_REVERTING", "LOW_VOLATILITY"],
    "autocorrelation_exploiter": ["MEAN_REVERTING", "LOW_VOLATILITY"],
    "momentum": ["TRENDING_UP", "TRENDING_DOWN"],
    "breakout": ["TRENDING_UP", "LOW_VOLATILITY"],
    "trend_following": ["TRENDING_UP", "TRENDING_DOWN"],
    "arbitrage": ["TRENDING_UP", "TRENDING_DOWN", "MEAN_REVERTING", "HIGH_VOLATILITY", "LOW_VOLATILITY", "CRISIS", "NEUTRAL"],
    "funding_rate": ["TRENDING_UP", "TRENDING_DOWN", "MEAN_REVERTING", "HIGH_VOLATILITY", "LOW_VOLATILITY", "CRISIS", "NEUTRAL"],
    "volatility_selling": ["LOW_VOLATILITY", "MEAN_REVERTING"],
    "volatility_buying": ["HIGH_VOLATILITY", "CRISIS"],
}


def is_strategy_compatible(strategy_name: str, regime: str, compatibility_map: dict = None) -> bool:
    """Check if a strategy should run in the current regime."""
    if compatibility_map is None:
        compatibility_map = STRATEGY_REGIME_COMPATIBILITY

    if strategy_name in compatibility_map:
        return regime in compatibility_map[strategy_name]

    for category, regimes in compatibility_map.items():
        if category in strategy_name:
            return regime in regimes

    return True


def _std(values):
    """Standard deviation without numpy."""
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
    return variance ** 0.5
