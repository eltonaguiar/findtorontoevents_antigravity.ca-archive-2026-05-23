"""
ALPHA_ENGINE -- Unified Sentiment Agent (AutoHedge-Inspired)
=============================================================
Aggregates ALL existing sentiment modules into a single structured output
matching AutoHedge's Sentiment-Agent schema.

Sources integrated:
  1. Binance Futures sentiment (long/short ratio, taker volume)
  2. Fear & Greed Index (alternative.me)
  3. CoinGecko social buzz (trending, watchlist, sentiment votes)
  4. Funding rate as contrarian sentiment proxy

Output: SentimentOutput (Pydantic) with 0-1 scores, themes, and trading
implications.

Usage:
    from sentiment_agent import UnifiedSentimentAgent
    agent = UnifiedSentimentAgent()
    result = agent.analyze("BTCUSDT")
    print(result.overall_sentiment_score)
"""

from __future__ import annotations

import json
import logging
import math
import time
import urllib.request
import urllib.error
from typing import Any, Dict, List, Optional

from alpha_engine.autohedge_schemas import SentimentOutput, SentimentBreakdown

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
_CACHE_TTL = 300  # 5 minutes
_cache: Dict[str, tuple[float, SentimentOutput]] = {}

_FEAR_GREED_URL = "https://api.alternative.me/fng/?limit=1"
_CG_BASE = "https://api.coingecko.com/api/v3"

# Minimal symbol -> CoinGecko id mapping for top coins
_CG_IDS: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "BNB": "binancecoin",
    "XRP": "ripple",
    "ADA": "cardano",
    "AVAX": "avalanche-2",
    "LINK": "chainlink",
    "DOGE": "dogecoin",
    "DOT": "polkadot",
    "TRX": "tron",
    "SHIB": "shiba-inu",
    "INJ": "injective-protocol",
    "SUI": "sui",
    "ARB": "arbitrum",
    "OP": "optimism",
    "FET": "fetch-ai",
    "TIA": "celestia",
    "SEI": "sei-network",
    "DYDX": "dydx",
    "WLD": "worldcoin-wld",
    "STRK": "starknet",
    "JTO": "jito-governance-token",
    "W": "wormhole",
    "JUP": "jupiter-exchange-solana",
    "BONK": "bonk",
    "PEPE": "pepe",
    "WIF": "dogwifcoin",
    "RENDER": "render-token",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fetch_json(url: str, timeout: int = 10) -> Optional[dict | list]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        logger.debug("Fetch failed %s: %s", url, exc)
        return None


def _symbol_to_cg_id(symbol: str) -> Optional[str]:
    base = symbol.upper().replace("USDT", "").replace("USD", "").replace("-", "")
    return _CG_IDS.get(base)


# ---------------------------------------------------------------------------
# Source 1: Fear & Greed Index
# ---------------------------------------------------------------------------

def _get_fear_greed() -> Optional[float]:
    """Returns 0-100 Fear & Greed value, or None."""
    data = _fetch_json(_FEAR_GREED_URL)
    if not data or not isinstance(data, dict):
        return None
    try:
        return float(data["data"][0]["value"])
    except (KeyError, IndexError, TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Source 2: CoinGecko Social / Market Data
# ---------------------------------------------------------------------------

def _get_coingecko_sentiment(symbol: str) -> Dict[str, Any]:
    """Fetch CoinGecko market data for sentiment proxies."""
    cg_id = _symbol_to_cg_id(symbol)
    if not cg_id:
        return {}
    url = f"{_CG_BASE}/coins/{cg_id}?localization=false&tickers=false&market_data=true&community_data=true&developer_data=false"
    data = _fetch_json(url, timeout=12)
    if not data or not isinstance(data, dict):
        return {}

    result: Dict[str, Any] = {}
    md = data.get("market_data", {}) or {}
    cd = data.get("community_data", {}) or {}

    # Sentiment votes
    try:
        up = int(md.get("sentiment_votes_up_percentage", 50))
        result["sentiment_votes_up_pct"] = up
    except (TypeError, ValueError):
        result["sentiment_votes_up_pct"] = 50

    # Watchlist / community
    try:
        wl = int(cd.get("twitter_followers", 0) or 0)
        result["twitter_followers"] = wl
    except (TypeError, ValueError):
        result["twitter_followers"] = 0

    # Price change 24h as momentum proxy
    try:
        change_24h = float(md.get("price_change_percentage_24h", 0) or 0)
        result["price_change_24h"] = change_24h
    except (TypeError, ValueError):
        result["price_change_24h"] = 0.0

    return result


# ---------------------------------------------------------------------------
# Source 3: Binance Futures Sentiment (public, no auth)
# ---------------------------------------------------------------------------

def _get_binance_futures_sentiment(symbol: str) -> Dict[str, Any]:
    """Fetch top-trader long/short ratio and taker volume ratio."""
    base = symbol.upper().replace("-", "").replace("/", "")
    result: Dict[str, Any] = {}

    # Top trader long/short account ratio
    ls_url = f"https://fapi.binance.com/futures/data/topLongShortAccountRatio?symbol={base}&period=5m&limit=1"
    ls_data = _fetch_json(ls_url, timeout=8)
    if isinstance(ls_data, list) and ls_data:
        try:
            result["long_short_ratio"] = float(ls_data[0].get("longShortRatio", 1.0))
            result["long_account_pct"] = float(ls_data[0].get("longAccount", 0.5))
        except (TypeError, ValueError):
            pass

    # Taker buy/sell volume ratio
    taker_url = f"https://fapi.binance.com/futures/data/takerlongshortRatio?symbol={base}&period=5m&limit=1"
    taker_data = _fetch_json(taker_url, timeout=8)
    if isinstance(taker_data, list) and taker_data:
        try:
            result["taker_buy_sell_ratio"] = float(taker_data[0].get("buySellRatio", 1.0))
        except (TypeError, ValueError):
            pass

    return result


# ---------------------------------------------------------------------------
# Source 4: Funding Rate as Contrarian Proxy
# ---------------------------------------------------------------------------

def _get_funding_rate(symbol: str) -> Optional[float]:
    """Fetch latest funding rate. Positive = shorts get paid (longs overleveraged)."""
    base = symbol.upper().replace("-", "").replace("/", "")
    url = f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={base}"
    data = _fetch_json(url, timeout=8)
    if not data or not isinstance(data, dict):
        return None
    try:
        return float(data.get("lastFundingRate", 0))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Unified Scoring
# ---------------------------------------------------------------------------

def _compute_overall_score(
    fear_greed: Optional[float],
    cg_data: Dict[str, Any],
    futures_data: Dict[str, Any],
    funding_rate: Optional[float],
) -> tuple[float, SentimentBreakdown, List[str], str, bool]:
    """
    Compute overall sentiment score (0-1) and breakdown.

    Returns:
        overall_score, breakdown, themes, trend, contrarian_signal
    """
    scores: Dict[str, float] = {}
    themes: List[str] = []

    # --- News / Macro sentiment from Fear & Greed ---
    if fear_greed is not None:
        # Normalize 0-100 -> 0-1
        scores["news"] = fear_greed / 100.0
        if fear_greed <= 20:
            themes.append("extreme_fear")
        elif fear_greed >= 80:
            themes.append("extreme_greed")
        elif fear_greed >= 60:
            themes.append("greedy_market")
        elif fear_greed <= 40:
            themes.append("fearful_market")
    else:
        scores["news"] = 0.5

    # --- Social sentiment from CoinGecko + futures ---
    social_score = 0.5
    cg_up = cg_data.get("sentiment_votes_up_pct")
    if cg_up is not None:
        social_score = cg_up / 100.0

    # Adjust social with taker volume
    taker_ratio = futures_data.get("taker_buy_sell_ratio")
    if taker_ratio is not None:
        # taker_ratio > 1 means more buy volume
        taker_score = min(1.0, max(0.0, taker_ratio / 2.0))
        social_score = 0.6 * social_score + 0.4 * taker_score

    scores["social"] = social_score

    # --- Institutional / futures positioning ---
    inst_score = 0.5
    ls_ratio = futures_data.get("long_short_ratio")
    if ls_ratio is not None:
        # ls_ratio > 1 means more longs; treat as bullish but with contrarian risk
        inst_score = min(1.0, max(0.0, ls_ratio / 2.0))
    scores["institutional"] = inst_score

    # --- Futures sentiment from funding rate ---
    futures_score = 0.5
    if funding_rate is not None:
        # Negative funding = longs get paid = bullish underlying demand
        # Positive funding = shorts get paid = overheated longs
        # Map -0.001 .. +0.001 -> 0 .. 1 (centered at 0.5)
        futures_score = min(1.0, max(0.0, 0.5 - (funding_rate / 0.002)))
        if funding_rate > 0.0005:
            themes.append("overheated_longs")
        elif funding_rate < -0.0005:
            themes.append("overheated_shorts")
    scores["futures"] = futures_score

    # --- Overall: weighted average ---
    weights = {"news": 0.25, "social": 0.25, "institutional": 0.25, "futures": 0.25}
    overall = sum(scores.get(k, 0.5) * w for k, w in weights.items())

    # --- Trend detection ---
    prev_components = [scores.get(k, 0.5) for k in ("news", "social", "institutional")]
    # Simple heuristic: if sum is rising vs static baseline -> improving
    baseline = 1.5
    current = sum(prev_components)
    if current > baseline + 0.15:
        trend = "improving"
    elif current < baseline - 0.15:
        trend = "deteriorating"
    else:
        trend = "stable"

    # --- Contrarian signal ---
    contrarian = False
    if overall >= 0.85 or overall <= 0.15:
        contrarian = True
        themes.append("extreme_sentiment_contrarian")

    breakdown = SentimentBreakdown(
        news_sentiment=round(scores.get("news", 0.5), 3),
        social_sentiment=round(scores.get("social", 0.5), 3),
        institutional_sentiment=round(scores.get("institutional", 0.5), 3),
        futures_sentiment=round(scores.get("futures", 0.5), 3),
    )

    return round(overall, 3), breakdown, themes, trend, contrarian


def _trading_implication(overall: float, contrarian: bool, direction_hint: str = "") -> str:
    if contrarian:
        return "contrarian"
    if overall >= 0.6:
        return "bullish"
    if overall <= 0.4:
        return "bearish"
    return "neutral"


# ---------------------------------------------------------------------------
# Main Agent Class
# ---------------------------------------------------------------------------

class UnifiedSentimentAgent:
    """
    AutoHedge-style Sentiment Agent adapted for Alpha Engine.

    Produces structured SentimentOutput from multiple free data sources.
    No API keys required. 5-minute internal cache per symbol.
    """

    def __init__(self, cache_ttl: int = _CACHE_TTL):
        self.cache_ttl = cache_ttl

    def analyze(self, symbol: str) -> SentimentOutput:
        """Run full sentiment analysis for a symbol."""
        symbol = symbol.upper().strip()

        # Cache check
        now = time.time()
        cached = _cache.get(symbol)
        if cached and (now - cached[0]) < self.cache_ttl:
            return cached[1]

        # Fetch all sources
        fear_greed = _get_fear_greed()
        cg_data = _get_coingecko_sentiment(symbol)
        futures_data = _get_binance_futures_sentiment(symbol)
        funding_rate = _get_funding_rate(symbol)

        # Compute scores
        overall, breakdown, themes, trend, contrarian = _compute_overall_score(
            fear_greed, cg_data, futures_data, funding_rate
        )

        # Confidence: higher if more sources returned data
        sources_available = sum(
            1
            for x in (fear_greed is not None, bool(cg_data), bool(futures_data), funding_rate is not None)
            if x
        )
        confidence = min(1.0, sources_available / 4.0)

        implication = _trading_implication(overall, contrarian)

        result = SentimentOutput(
            symbol=symbol,
            overall_sentiment_score=overall,
            breakdown=breakdown,
            key_themes=themes,
            critical_events=[],
            sentiment_trend=trend,
            contrarian_signal=contrarian,
            trading_implication=implication,
            confidence=round(confidence, 2),
        )

        _cache[symbol] = (now, result)
        return result

    def batch_analyze(self, symbols: List[str]) -> Dict[str, SentimentOutput]:
        """Analyze multiple symbols."""
        return {sym: self.analyze(sym) for sym in symbols}


# ---------------------------------------------------------------------------
# Convenience function (drop-in for ensemble_gate.py)
# ---------------------------------------------------------------------------

def get_sentiment_signal(symbol: str, direction: str) -> Dict[str, Any]:
    """
    Return a dict compatible with ensemble_gate signal format.

    Returns {"agrees": bool, "score": float, "reason": str, ...}
    """
    agent = UnifiedSentimentAgent()
    sentiment = agent.analyze(symbol)

    direction_up = direction.upper()
    implication = sentiment.trading_implication

    # Sentiment agrees if implication matches direction, OR if contrarian
    # and direction is opposite the extreme
    agrees = False
    if direction_up == "LONG" and implication in ("bullish", "improving"):
        agrees = True
    elif direction_up == "SHORT" and implication in ("bearish", "deteriorating"):
        agrees = True
    elif sentiment.contrarian_signal:
        # Contrarian: extreme bullish -> SHORT agrees, extreme bearish -> LONG agrees
        if direction_up == "SHORT" and sentiment.overall_sentiment_score >= 0.8:
            agrees = True
        elif direction_up == "LONG" and sentiment.overall_sentiment_score <= 0.2:
            agrees = True

    reason_parts = [
        f"sentiment={sentiment.overall_sentiment_score:.2f}",
        f"implication={implication}",
        f"trend={sentiment.sentiment_trend}",
    ]
    if sentiment.contrarian_signal:
        reason_parts.append("contrarian_extreme")

    return {
        "name": "sentiment",
        "agrees": agrees,
        "score": sentiment.overall_sentiment_score,
        "confidence": sentiment.confidence,
        "reason": "; ".join(reason_parts),
        "breakdown": sentiment.breakdown.model_dump(mode="json"),
        "themes": sentiment.key_themes,
    }
