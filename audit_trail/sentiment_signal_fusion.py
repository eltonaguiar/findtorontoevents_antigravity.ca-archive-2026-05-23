"""
Social-Media Sentiment Signal Fusion — Meme Coin & Penny Stock Enhancement.

Mercury Feedback Enhancement:
Meme coins and penny stocks are driven by social momentum, not fundamentals.
Reddit/Twitter sentiment spike = #1 leading indicator for DOGE/SHIB/PEPE.

Key insight: Sentiment should ONLY boost confidence when regime gate is BULLISH.
In bear regimes, sentiment-driven pumps are traps.

Usage:
    from audit_trail.sentiment_signal_fusion import (
        compute_sentiment_score,
        apply_sentiment_boost,
        sentiment_regime_interaction,
    )
"""

from __future__ import annotations
import json
import logging
import os
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

# ── SENTIMENT DATA SOURCES ────────────────────────────────────────────
# Expected data format in sentiment_data.json:
# {
#   "DOGE": {"reddit_mentions_24h": 1500, "twitter_mentions_24h": 3000,
#            "sentiment_score": 0.72, "sentiment_change_24h": 0.15,
#            "whale_accumulation": true, "trending": true},
#   ...
# }

_SENTIMENT_DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "alpha_engine", "data", "sentiment_data.json",
)

_SENTIMENT_CACHE: Dict[str, Any] = {"mtime": 0.0, "data": None}

# ── SENTIMENT PARAMETERS ──────────────────────────────────────────────

# Minimum mentions for sentiment to be considered reliable
MIN_MENTIONS_FOR_SIGNAL = {
    "reddit": 50,
    "twitter": 100,
    "combined": 150,
}

# Sentiment score thresholds
STRONG_POSITIVE = 0.70   # >70% positive = strong bullish signal
MODERATE_POSITIVE = 0.55 # >55% = moderate bullish
NEUTRAL_LOW = 0.45       # 45-55% = neutral
NEUTRAL_HIGH = 0.55
MODERATE_NEGATIVE = 0.45 # <45% = bearish
STRONG_NEGATIVE = 0.30   # <30% = strong bearish

# Maximum confidence boost from sentiment
MAX_SENTIMENT_BOOST = 0.15  # +15% confidence
MAX_SENTIMENT_SCORE_BOOST = 10  # +10 points to score

# Sentiment decay: how fast sentiment signal degrades
SENTIMENT_HALF_LIFE_HOURS = 12  # Signal halves every 12 hours


def _load_sentiment_data() -> Optional[Dict[str, Any]]:
    """Load sentiment data with mtime caching."""
    try:
        st = os.stat(_SENTIMENT_DATA_PATH)
    except OSError:
        return None
    if st.st_mtime == _SENTIMENT_CACHE.get("mtime"):
        return _SENTIMENT_CACHE.get("data")
    try:
        with open(_SENTIMENT_DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        _SENTIMENT_CACHE.update(mtime=st.st_mtime, data=data)
        return data
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Failed to load sentiment data: %s", e)
        return None


def _normalize_symbol(symbol: str) -> str:
    """Normalize symbol for sentiment lookup."""
    s = str(symbol or "").upper().strip()
    # Strip common suffixes
    for suffix in ("USDT", "USDC", "BUSD", "USD", "=X", "=F"):
        if s.endswith(suffix) and len(s) > len(suffix):
            s = s[: -len(suffix)]
            break
    return s


def compute_sentiment_score(
    symbol: str,
    asset_class: str = "CRYPTO",
) -> Dict[str, Any]:
    """Compute sentiment score for a symbol.

    Returns:
        {
            sentiment_score: float (0-1, normalized),
            confidence: float (0-1, based on mention volume),
            signal: str (STRONG_BULLISH/BULLISH/NEUTRAL/BEARISH/STRONG_BEARISH),
            mentions_total: int,
            trending: bool,
            whale_accumulation: bool,
            data_age_hours: float,
        }
    """
    data = _load_sentiment_data()
    sym = _normalize_symbol(symbol)

    if data is None or sym not in data:
        return {
            "sentiment_score": 0.5,
            "confidence": 0.0,
            "signal": "NO_DATA",
            "mentions_total": 0,
            "trending": False,
            "whale_accumulation": False,
            "data_age_hours": None,
        }

    entry = data[sym]
    raw_score = float(entry.get("sentiment_score", 0.5))
    reddit = int(entry.get("reddit_mentions_24h", 0))
    twitter = int(entry.get("twitter_mentions_24h", 0))
    total_mentions = reddit + twitter
    trending = bool(entry.get("trending", False))
    whale = bool(entry.get("whale_accumulation", False))

    # Confidence based on mention volume
    min_req = MIN_MENTIONS_FOR_SIGNAL["combined"]
    volume_confidence = min(1.0, total_mentions / max(1, min_req * 3))

    # Data freshness
    data_ts = entry.get("timestamp") or entry.get("updated_at")
    data_age_hours = None
    if data_ts:
        try:
            dt = datetime.fromisoformat(str(data_ts).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            data_age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
        except (ValueError, TypeError):
            pass

    # Signal classification
    if raw_score >= STRONG_POSITIVE and total_mentions >= min_req:
        signal = "STRONG_BULLISH"
    elif raw_score >= MODERATE_POSITIVE and total_mentions >= min_req:
        signal = "BULLISH"
    elif raw_score <= STRONG_NEGATIVE and total_mentions >= min_req:
        signal = "STRONG_BEARISH"
    elif raw_score <= MODERATE_NEGATIVE and total_mentions >= min_req:
        signal = "BEARISH"
    else:
        signal = "NEUTRAL"

    # Whale accumulation bonus
    if whale:
        raw_score = min(1.0, raw_score + 0.05)
        volume_confidence = min(1.0, volume_confidence + 0.1)

    # Trending bonus
    if trending:
        volume_confidence = min(1.0, volume_confidence + 0.15)

    return {
        "sentiment_score": round(raw_score, 4),
        "confidence": round(volume_confidence, 4),
        "signal": signal,
        "mentions_total": total_mentions,
        "reddit_mentions": reddit,
        "twitter_mentions": twitter,
        "trending": trending,
        "whale_accumulation": whale,
        "data_age_hours": round(data_age_hours, 2) if data_age_hours else None,
    }


def sentiment_regime_interaction(
    sentiment_signal: str,
    regime: str,
) -> Tuple[float, str]:
    """Compute sentiment-regime interaction effect.

    Key insight: Sentiment in BULL regime = momentum amplifier.
    Sentiment in BEAR regime = trap (pump-and-dump risk).

    Returns (confidence_multiplier, reason).
    """
    regime_upper = str(regime or "").upper()
    sig = str(sentiment_signal or "").upper()

    # Bull regime + positive sentiment → strong boost
    if "BULL" in regime_upper:
        if sig == "STRONG_BULLISH":
            return 1.15, "bull_regime_strong_sentiment_aligned"
        elif sig == "BULLISH":
            return 1.10, "bull_regime_sentiment_aligned"
        elif sig in ("BEARISH", "STRONG_BEARISH"):
            return 0.85, "bull_regime_contrarian_sentiment_warning"

    # Bear regime + positive sentiment → TRAP risk
    elif "BEAR" in regime_upper:
        if sig in ("STRONG_BULLISH", "BULLISH"):
            return 0.75, "bear_regime_sentiment_trap_risk"
        elif sig in ("BEARISH", "STRONG_BEARISH"):
            return 0.90, "bear_regime_sentiment_confirms"

    # Neutral regime → sentiment adds moderate info
    else:
        if sig == "STRONG_BULLISH":
            return 1.08, "neutral_regime_strong_sentiment"
        elif sig == "STRONG_BEARISH":
            return 0.88, "neutral_regime_strong_negative_sentiment"

    return 1.0, "no_sentiment_interaction"


def apply_sentiment_boost(
    pick: Dict[str, Any],
    regime: str = "NEUTRAL",
) -> Dict[str, Any]:
    """Apply sentiment-based confidence/score boost to a pick.

    Only applies to meme coins and penny stocks (fundamentals-driven
    assets like BTC/ETH/SPY are not sentiment-dominated).

    Adds fields:
        - _sentiment_score: raw sentiment (0-1)
        - _sentiment_signal: STRONG_BULLISH/BULLISH/NEUTRAL/etc
        - _sentiment_confidence: data confidence
        - _sentiment_boost: applied boost amount
        - _sentiment_regime_interaction: interaction effect
    """
    if not isinstance(pick, dict):
        return pick

    out = dict(pick)
    ac = str(pick.get("asset_class") or "CRYPTO").upper()
    sym = str(pick.get("symbol") or "")

    # Only apply to sentiment-driven assets
    sentiment_classes = {"CRYPTO", "MEMECOIN", "PENNY"}
    is_meme = any(m in sym.upper() for m in (
        "DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "TRUMP",
        "BRETT", "FARTCOIN", "POPCAT", "MEW", "NEIRO", "TURBO",
    ))

    if ac not in sentiment_classes and not is_meme:
        out["_sentiment_score"] = None
        out["_sentiment_signal"] = "N/A"
        out["_sentiment_boost"] = 0
        return out

    sentiment = compute_sentiment_score(sym, ac)
    interaction_mult, interaction_reason = sentiment_regime_interaction(
        sentiment["signal"], regime
    )

    # Compute boost
    base_boost = 0.0
    if sentiment["confidence"] > 0.3:  # Only boost if data is reliable
        if sentiment["signal"] in ("STRONG_BULLISH",):
            base_boost = MAX_SENTIMENT_BOOST
        elif sentiment["signal"] in ("BULLISH",):
            base_boost = MAX_SENTIMENT_BOOST * 0.5
        elif sentiment["signal"] in ("STRONG_BEARISH",):
            base_boost = -MAX_SENTIMENT_BOOST

    # Apply regime interaction
    adjusted_boost = base_boost * interaction_mult

    # Cap
    adjusted_boost = max(-MAX_SENTIMENT_BOOST, min(MAX_SENTIMENT_BOOST, adjusted_boost))

    out["_sentiment_score"] = sentiment["sentiment_score"]
    out["_sentiment_signal"] = sentiment["signal"]
    out["_sentiment_confidence"] = sentiment["confidence"]
    out["_sentiment_boost"] = round(adjusted_boost, 4)
    out["_sentiment_regime_interaction"] = interaction_reason
    out["_sentiment_trending"] = sentiment.get("trending", False)
    out["_sentiment_whale"] = sentiment.get("whale_accumulation", False)

    return out
