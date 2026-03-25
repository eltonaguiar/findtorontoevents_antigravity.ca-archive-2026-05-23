"""
Polymarket Prediction Market Signals for Crypto Trading

Fetches crypto prediction market data from Polymarket's public API
and converts market probabilities into trading signals.

Polymarket API endpoints (gamma-api):
  - Markets list:   GET https://gamma-api.polymarket.com/markets
  - Market detail:  GET https://gamma-api.polymarket.com/markets/{id}
  - Events:         GET https://gamma-api.polymarket.com/events
  - CLOB prices:    GET https://clob.polymarket.com/prices

Usage:
    python -m alpha_engine.polymarket_signals          # CLI mode
    python alpha_engine/polymarket_signals.py           # direct run
"""

import json
import logging
import os
import re
import sys
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUTPUT_FILE = os.path.join(DATA_DIR, "polymarket_signals.json")

GAMMA_API_BASE = "https://gamma-api.polymarket.com"
CLOB_API_BASE = "https://clob.polymarket.com"

REQUEST_TIMEOUT = 15  # seconds

# Keywords used to identify crypto-related markets
# STRICT: only specific crypto asset names to prevent NBA/sports/politics false positives
CRYPTO_KEYWORDS = [
    "bitcoin", "btc", "ethereum", "eth", "solana", "sol",
    "xrp", "ripple", "cardano", "ada", "dogecoin", "doge",
    "binance", "coinbase", "bnb", "avax", "avalanche",
    "matic", "polygon", "chainlink", "link", "polkadot", "dot",
    "litecoin", "ltc", "shiba", "pepe", "hyperliquid", "hype",
    "cryptocurrency", "crypto market", "defi", "stablecoin",
    "microstrategy", "celsius", "ftx", "blockfi", "tether", "usdc",
]

# Known high-volume Polymarket event slugs for crypto price ladders
# These are directly fetched via events endpoint for guaranteed quality
CRYPTO_EVENT_SLUGS = [
    "what-price-will-bitcoin-hit-in-march-2026",
    "what-price-will-bitcoin-hit-before-2027",
    "what-price-will-ethereum-hit-in-march-2026",
    "what-price-will-solana-hit-in-march-2026",
    "bitcoin-all-time-high-by",
    "will-bitcoin-reach-100k-in-2026",
    "will-bitcoin-reach-150k-in-2026",
    "microstrategy-sell-any-bitcoin-in-2025",
    "what-price-will-bitcoin-hit-in-april-2026",
    "what-price-will-ethereum-hit-in-april-2026",
    "what-price-will-solana-hit-in-april-2026",
]

# BTC/ETH/SOL search terms for targeted Gamma API keyword queries
CRYPTO_SEARCH_TERMS = ["bitcoin", "ethereum", "solana", "btc price", "eth price", "crypto"]

# Probability thresholds for signal generation
BULLISH_THRESHOLD = 0.70   # YES price > 70% -> bullish
BEARISH_THRESHOLD = 0.30   # YES price < 30% -> bearish
MOMENTUM_DELTA = 0.10      # >10% change in 24h -> momentum signal

# Map common asset mentions in market questions to trading symbols
SYMBOL_MAP = {
    "bitcoin": "BTCUSDT",
    "btc": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "eth": "ETHUSDT",
    "solana": "SOLUSDT",
    "sol": "SOLUSDT",
    "xrp": "XRPUSDT",
    "ripple": "XRPUSDT",
    "cardano": "ADAUSDT",
    "ada": "ADAUSDT",
    "dogecoin": "DOGEUSDT",
    "doge": "DOGEUSDT",
    "bnb": "BNBUSDT",
    "avalanche": "AVAXUSDT",
    "avax": "AVAXUSDT",
    "polygon": "MATICUSDT",
    "matic": "MATICUSDT",
    "polkadot": "DOTUSDT",
    "dot": "DOTUSDT",
    "chainlink": "LINKUSDT",
    "link": "LINKUSDT",
}


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _fetch_json(url, params=None):
    """Fetch JSON from a URL using only stdlib. Returns parsed dict/list or None."""
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "User-Agent": "AlphaEngine-PolymarketScanner/1.0",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data = resp.read().decode("utf-8")
            return json.loads(data)
    except urllib.error.HTTPError as e:
        logger.warning("HTTP %s fetching %s: %s", e.code, url, e.reason)
        return None
    except urllib.error.URLError as e:
        logger.warning("URL error fetching %s: %s", url, e.reason)
        return None
    except Exception as e:
        logger.warning("Unexpected error fetching %s: %s", url, e)
        return None


# ---------------------------------------------------------------------------
# 1. Fetch crypto-related prediction markets
# ---------------------------------------------------------------------------

def _extract_items(result):
    """Extract list of market dicts from a Polymarket API response."""
    if result and isinstance(result, list):
        return result
    if result and isinstance(result, dict) and "data" in result:
        return result["data"]
    return []


def _is_crypto_related(market):
    """Return True if a raw market dict mentions crypto keywords."""
    question = (market.get("question") or market.get("title") or "").lower()
    description = (market.get("description") or "").lower()
    text = question + " " + description
    return any(kw in text for kw in CRYPTO_KEYWORDS)


def _parse_end_date(raw_date):
    """Parse an ISO-ish date string into a datetime (UTC). Returns None on failure."""
    if not raw_date:
        return None
    # Strip trailing 'Z' and try common formats
    s = raw_date.replace("Z", "+00:00").strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def _is_market_expired(market):
    """Return True if the market's end/resolution date is in the past."""
    raw = (
        market.get("endDate")
        or market.get("end_date_iso")
        or market.get("resolutionDate")
        or market.get("end_date")
        or ""
    )
    end_dt = _parse_end_date(raw)
    if end_dt is None:
        # No parseable date — keep the market (benefit of the doubt)
        return False
    return end_dt < datetime.now(timezone.utc)


def _fetch_event_markets_by_slug(slug):
    """Fetch all markets within a specific Polymarket event by slug."""
    result = _fetch_json(f"{GAMMA_API_BASE}/events", params={"slug": slug})
    if not result:
        return []
    items = _extract_items(result)
    if not items:
        return []
    # Each event contains a list of markets
    all_markets = []
    for event in items:
        event_markets = event.get("markets") or []
        for m in event_markets:
            m["_event_slug"] = slug  # annotate with event source
            all_markets.append(m)
    return all_markets


def fetch_crypto_markets(limit=200):
    """
    Fetch all active, non-expired crypto-related prediction markets from Polymarket.

    Strategy priority:
      1. Explicit event slugs (high-volume BTC/ETH/SOL price ladders) — best quality
      2. Keyword search via Gamma API markets endpoint
      3. Tag-based fallback

    Returns a list of dicts sorted by volume descending.
    """
    markets = []

    # Strategy 1 (PRIMARY): Fetch known high-quality crypto event slugs directly
    # These are the BTC/ETH/SOL price prediction ladders — highest volume, guaranteed crypto
    logger.info("[Strategy 1] Fetching known crypto event slugs...")
    for slug in CRYPTO_EVENT_SLUGS:
        slug_markets = _fetch_event_markets_by_slug(slug)
        if slug_markets:
            logger.info("  Event '%s': %d markets", slug, len(slug_markets))
        markets.extend(slug_markets)

    # Strategy 2: Keyword search — finds newer crypto markets not in the slug list
    logger.info("[Strategy 2] Keyword search for crypto markets...")
    base_params = {"active": "true", "closed": "false", "limit": "100", "order": "volume", "ascending": "false"}
    for term in CRYPTO_SEARCH_TERMS:
        params = {**base_params, "_q": term}
        result = _fetch_json(f"{GAMMA_API_BASE}/markets", params=params)
        for m in _extract_items(result):
            if _is_crypto_related(m):
                markets.append(m)

    # Strategy 3: Tag-based fallback
    if len(markets) < 10:
        logger.info("[Strategy 3] Tag-based fallback...")
        for tag in ["crypto", "bitcoin", "ethereum"]:
            params = {**base_params, "tag": tag}
            result = _fetch_json(f"{GAMMA_API_BASE}/markets", params=params)
            markets.extend(_extract_items(result))

    # Strategy 4: Events endpoint with tag filter as last resort
    if not markets:
        logger.info("[Strategy 4] Events endpoint fallback...")
        params = {"active": "true", "closed": "false", "limit": "100", "tag": "crypto"}
        result = _fetch_json(f"{GAMMA_API_BASE}/events", params=params)
        for event in _extract_items(result):
            event_markets = event.get("markets") or []
            markets.extend(event_markets)

    # Deduplicate by id
    seen = set()
    unique = []
    for m in markets:
        mid = m.get("id") or m.get("conditionId") or m.get("slug")
        if mid and mid not in seen:
            seen.add(mid)
            unique.append(m)

    # Post-fetch filtering: drop expired markets and non-crypto markets
    filtered = []
    for m in unique:
        if _is_market_expired(m):
            q = (m.get("question") or m.get("title") or "")[:60]
            logger.debug("Dropping expired market: %s", q)
            continue
        # Skip crypto filter for markets fetched from known event slugs (already verified)
        if not m.get("_event_slug") and not _is_crypto_related(m):
            continue
        filtered.append(m)

    logger.info(
        "Post-filter: %d markets kept out of %d fetched (dropped %d expired/irrelevant)",
        len(filtered), len(unique), len(unique) - len(filtered),
    )

    # Normalize into a consistent format
    normalized = []
    for m in filtered:
        question = m.get("question") or m.get("title") or ""
        prob = _extract_probability(m)
        volume = _safe_float(m.get("volume") or m.get("volumeNum") or m.get("volume24hr") or 0)
        end_date = m.get("endDate") or m.get("end_date_iso") or m.get("resolutionDate") or ""
        # Extract CLOB token IDs for momentum detection
        clob_ids = m.get("clobTokenIds") or []
        if isinstance(clob_ids, str):
            try:
                clob_ids = json.loads(clob_ids)
            except (json.JSONDecodeError, ValueError):
                clob_ids = []
        normalized.append({
            "id": str(m.get("id") or m.get("conditionId") or ""),
            "question": question,
            "probability": prob,
            "volume": volume,
            "end_date": end_date,
            "slug": m.get("slug") or "",
            "tag": m.get("tag") or m.get("tags") or "",
            "active": m.get("active", True),
            "clob_token_ids": clob_ids,
            "event_slug": m.get("_event_slug") or "",
        })

    # Sort by volume descending — most liquid markets first
    normalized.sort(key=lambda m: m.get("volume") or 0, reverse=True)

    logger.info("Fetched %d crypto-related prediction markets from Polymarket", len(normalized))
    return normalized


def _extract_probability(market):
    """Extract the YES probability from various Polymarket response formats."""
    # Format 1: outcomePrices as JSON string "[0.75, 0.25]"
    op = market.get("outcomePrices")
    if op:
        try:
            if isinstance(op, str):
                prices = json.loads(op)
            else:
                prices = op
            if isinstance(prices, list) and len(prices) >= 1:
                return _safe_float(prices[0])
        except (json.JSONDecodeError, ValueError):
            pass

    # Format 2: bestAsk / bestBid on YES outcome
    best_ask = market.get("bestAsk")
    if best_ask is not None:
        return _safe_float(best_ask)

    # Format 3: Direct probability field
    for key in ("probability", "lastTradePrice", "price"):
        val = market.get(key)
        if val is not None:
            return _safe_float(val)

    return None


def _safe_float(val):
    """Convert value to float, return None on failure."""
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# CLOB Momentum Detection — the unique edge
# ---------------------------------------------------------------------------

def fetch_clob_price_history(token_id, fidelity=60):
    """
    Fetch price time series for a Polymarket token via the CLOB API.

    Args:
        token_id: Numeric string from clobTokenIds
        fidelity: Minutes per data point (60 = hourly)

    Returns list of {t: unix_ts, p: probability} dicts, or []
    """
    if not token_id:
        return []
    result = _fetch_json(
        f"{CLOB_API_BASE}/prices-history",
        params={"market": str(token_id), "interval": "all", "fidelity": str(fidelity)}
    )
    if not result:
        return []
    return result.get("history") or []


def calculate_clob_momentum(history, lookback_hours=4):
    """
    Calculate probability momentum from CLOB price history.

    Returns dict with:
        momentum_4h: probability change over last 4 hours (-1 to +1)
        momentum_24h: probability change over last 24 hours
        current_prob: most recent probability
        momentum_signal: 'BULLISH', 'BEARISH', or 'NEUTRAL'
        velocity: momentum per hour
    """
    if not history or len(history) < 2:
        return None

    import time
    now_ts = time.time()

    # Sort by time ascending
    sorted_history = sorted(history, key=lambda x: x.get("t", 0))
    current_prob = sorted_history[-1].get("p", 0.5)

    # Find 4h ago and 24h ago probabilities
    cutoff_4h = now_ts - (4 * 3600)
    cutoff_24h = now_ts - (24 * 3600)

    prob_4h_ago = None
    prob_24h_ago = None

    # Walk backwards to find reference points
    for point in reversed(sorted_history):
        ts = point.get("t", 0)
        p = point.get("p", 0)
        if prob_4h_ago is None and ts <= cutoff_4h:
            prob_4h_ago = p
        if prob_24h_ago is None and ts <= cutoff_24h:
            prob_24h_ago = p
        if prob_4h_ago is not None and prob_24h_ago is not None:
            break

    # Fall back to earliest point if history too short
    if prob_4h_ago is None:
        prob_4h_ago = sorted_history[0].get("p", current_prob)
    if prob_24h_ago is None:
        prob_24h_ago = sorted_history[0].get("p", current_prob)

    momentum_4h = round(current_prob - prob_4h_ago, 4)
    momentum_24h = round(current_prob - prob_24h_ago, 4)
    velocity = round(momentum_4h / 4, 5)  # per hour

    # Signal: sharp 4h momentum > 5% is meaningful
    MOMENTUM_THRESHOLD = 0.05
    if momentum_4h >= MOMENTUM_THRESHOLD:
        signal = "BULLISH"  # Probability rising fast = smart money buying YES
    elif momentum_4h <= -MOMENTUM_THRESHOLD:
        signal = "BEARISH"  # Probability falling fast = smart money buying NO
    else:
        signal = "NEUTRAL"

    return {
        "momentum_4h": momentum_4h,
        "momentum_24h": momentum_24h,
        "current_prob": round(current_prob, 4),
        "velocity": velocity,
        "momentum_signal": signal,
        "data_points": len(sorted_history),
    }


def get_clob_momentum_signals(markets, max_markets=20):
    """
    Fetch CLOB price history for top crypto markets and calculate momentum.

    Only fetches momentum for high-volume markets (> $100K) to reduce API calls.
    Returns list of momentum signal dicts.
    """
    momentum_signals = []
    processed = 0

    # Sort by volume, take top markets only
    top_markets = sorted(
        [m for m in markets if (m.get("volume") or 0) > 50_000],
        key=lambda m: m.get("volume") or 0,
        reverse=True
    )[:max_markets]

    for m in top_markets:
        token_ids = m.get("clob_token_ids") or []
        if not token_ids:
            continue

        # Use the first (YES) token ID
        token_id = token_ids[0] if isinstance(token_ids, list) else token_ids
        if not token_id:
            continue

        history = fetch_clob_price_history(str(token_id))
        if not history:
            continue

        momentum = calculate_clob_momentum(history)
        if not momentum or momentum["momentum_signal"] == "NEUTRAL":
            continue

        symbol = _detect_symbol(m.get("question", ""))
        if not symbol:
            continue

        question = m.get("question", "")
        # For price-above markets, momentum in YES prob = bullish for price
        # For price-below markets, momentum in YES prob = bearish for price
        q_lower = question.lower()
        is_price_above = bool(re.search(r"(above|over|reach|hit|exceed|surpass)\s*\$?[\d,]+", q_lower))
        is_price_below = bool(re.search(r"(below|under|fall|drop|crash|dip)\s*\$?[\d,]+", q_lower))

        raw_signal = momentum["momentum_signal"]
        if is_price_above:
            trade_direction = "LONG" if raw_signal == "BULLISH" else "SHORT"
        elif is_price_below:
            trade_direction = "SHORT" if raw_signal == "BULLISH" else "LONG"
        else:
            trade_direction = "LONG" if raw_signal == "BULLISH" else "SHORT"

        # Confidence based on momentum velocity and volume
        vol_factor = min((m.get("volume") or 0) / 500_000, 1.0)
        mom_factor = min(abs(momentum["momentum_4h"]) / 0.20, 1.0)
        confidence = round(0.55 + mom_factor * 0.25 + vol_factor * 0.10, 3)
        confidence = min(confidence, 0.82)  # cap at 0.82 for momentum signals

        momentum_signals.append({
            "market_id": m["id"],
            "question": question,
            "symbol": symbol,
            "direction": trade_direction,
            "signal_type": "MOMENTUM",
            "probability": momentum["current_prob"],
            "confidence": confidence,
            "volume": m.get("volume", 0),
            "momentum_4h": momentum["momentum_4h"],
            "momentum_24h": momentum["momentum_24h"],
            "velocity": momentum["velocity"],
            "reason": (
                f"CLOB Momentum: {question[:60]} | "
                f"4h: {momentum['momentum_4h']:+.1%} | "
                f"24h: {momentum['momentum_24h']:+.1%}"
            ),
        })
        processed += 1

    logger.info("CLOB momentum: processed %d markets, found %d signals", processed, len(momentum_signals))
    return momentum_signals

def get_probability_signals(markets=None):
    """
    Analyze prediction market probabilities and generate trading signals.

    Signal types:
      - BULLISH:  "BTC above $X" has probability > 70%
      - BEARISH:  "BTC above $X" has probability < 30%
      - MOMENTUM: Probability shifted > 10% recently (inferred from volume)

    Returns a list of signal dicts.
    """
    if markets is None:
        markets = fetch_crypto_markets()

    signals = []
    for m in markets:
        prob = m.get("probability")
        if prob is None:
            continue

        question = m["question"]
        symbol = _detect_symbol(question)
        if symbol is None:
            continue  # Not a crypto market — skip (Kilo Code fix)

        direction = _infer_direction(question, prob)
        if direction is None:
            continue  # No clear price/event pattern — skip

        # Confidence: logistic scaling of probability distance + volume factor
        prob_distance = abs(prob - 0.50) * 2  # 0.0 at 50%, 1.0 at 0%/100%
        volume = m.get("volume", 0) or 0
        vol_factor = min(volume / 500_000, 1.0)  # 0-1 based on $500K threshold
        confidence = round(prob_distance * 0.7 + vol_factor * 0.3, 3)
        confidence = max(0.30, min(confidence, 0.85))  # cap at 0.85, not 0.95

        signal_type = "PREDICTION"
        reason = f"Polymarket: \"{question}\" at {prob:.0%}"

        # Classify the signal
        if prob >= BULLISH_THRESHOLD:
            signal_type = "BULLISH"
            reason += f" (>{BULLISH_THRESHOLD:.0%} = bullish)"
        elif prob <= BEARISH_THRESHOLD:
            signal_type = "BEARISH"
            reason += f" (<{BEARISH_THRESHOLD:.0%} = bearish)"

        # High volume on a crypto market can indicate momentum
        volume = m.get("volume", 0) or 0
        if volume > 100_000:
            reason += f" [high volume: ${volume:,.0f}]"

        signals.append({
            "market_id": m["id"],
            "question": question,
            "symbol": symbol,
            "direction": direction,
            "signal_type": signal_type,
            "probability": prob,
            "confidence": confidence,
            "volume": volume,
            "end_date": m.get("end_date", ""),
            "reason": reason,
        })

    logger.info("Generated %d probability signals", len(signals))
    return signals


def _detect_symbol(question):
    """Detect which crypto symbol a market question refers to using word-boundary regex.

    Returns None if no clear crypto symbol is found — prevents NBA/politics
    markets from being mapped to BTCUSDT (Kilo Code fix).
    """
    q_lower = question.lower()
    for keyword, symbol in SYMBOL_MAP.items():
        # Use word boundaries to avoid false matches (e.g., "ethnic" matching "eth")
        if re.search(r'\b' + re.escape(keyword) + r'\b', q_lower):
            return symbol
    # Only use generic crypto fallback if question has price-related phrasing
    if any(kw in q_lower for kw in ("crypto", "cryptocurrency")):
        if re.search(r'(price|above|below|\$[\d,]+|reach|hit)', q_lower):
            return "BTCUSDT"
    return None  # No fallback — discard non-crypto markets


def _infer_direction(question, probability):
    """
    Infer trading direction from market question + probability.

    Handles patterns like:
      "Will BTC be above $100k?" with prob 0.80 -> LONG
      "Will BTC be above $100k?" with prob 0.20 -> SHORT
      "Will crypto regulation pass?" -> depends on if bullish/bearish event
    """
    q_lower = question.lower()

    # Price-above markets: "above $X", "over $X", "reach $X", "hit $X"
    is_price_above = bool(re.search(r"(above|over|reach|hit|exceed|surpass)\s*\$?[\d,]+", q_lower))
    # Price-below markets
    is_price_below = bool(re.search(r"(below|under|fall|drop|crash)\s*\$?[\d,]+", q_lower))
    # Bearish event markets
    is_bearish_event = any(w in q_lower for w in ("ban", "crash", "hack", "collapse", "ponzi", "rug"))
    # Bullish event markets
    is_bullish_event = any(w in q_lower for w in ("etf approv", "adoption", "halving", "all-time high", "ath"))

    if is_price_above:
        return "LONG" if probability >= 0.50 else "SHORT"
    elif is_price_below:
        return "SHORT" if probability >= 0.50 else "LONG"
    elif is_bearish_event:
        return "SHORT" if probability >= 0.50 else "LONG"
    elif is_bullish_event:
        return "LONG" if probability >= 0.50 else "SHORT"
    else:
        # No price/event pattern detected — skip this market (don't guess)
        return None


# ---------------------------------------------------------------------------
# 3. Top predictors (leaderboard)
# ---------------------------------------------------------------------------

def get_top_predictors():
    """
    Attempt to fetch the most profitable Polymarket traders.

    Polymarket positions live on Polygon blockchain (CTFX ERC-1155 tokens).
    The official leaderboard is at https://polymarket.com/leaderboard.

    As of 2026-03, there is no documented public API for the leaderboard.
    This function attempts known/speculative endpoints and returns what it can.

    Future work:
      - Query Polygon blockchain directly for CTFX position holders
      - Scrape the leaderboard page
      - Use Dune Analytics SQL queries on Polygon data
    """
    # Attempt 1: Try a leaderboard endpoint (speculative)
    result = _fetch_json(f"{GAMMA_API_BASE}/leaderboard", params={"limit": "20"})
    if result:
        logger.info("Leaderboard endpoint returned data")
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "data" in result:
            return result["data"]

    # Attempt 2: Try profiles endpoint
    result = _fetch_json(f"{GAMMA_API_BASE}/profiles", params={
        "limit": "20",
        "order": "profit",
        "ascending": "false",
    })
    if result:
        logger.info("Profiles endpoint returned data")
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "data" in result:
            return result["data"]

    logger.info(
        "No public leaderboard API found. "
        "Future: query Polygon blockchain CTFX positions or use Dune Analytics."
    )
    return []


# ---------------------------------------------------------------------------
# 4. Generate picks in alpha_engine standard format
# ---------------------------------------------------------------------------

def generate_polymarket_picks(markets=None):
    """
    Create picks in the alpha_engine standard format from Polymarket signals.

    Combines two signal types:
      1. Probability signals: markets with strong implied directional bias
      2. CLOB Momentum signals: markets with rapid probability shifts (smart money moving)

    Each pick includes symbol, direction, confidence, strategy, source_system,
    and full tooltip data (market question, probability, volume, resolution date).
    """
    if markets is None:
        markets = fetch_crypto_markets()

    # Get both signal types
    prob_signals = get_probability_signals(markets)
    momentum_signals = get_clob_momentum_signals(markets)

    # Deduplicate: merge prob signals with momentum signals, keeping highest confidence per symbol+direction
    all_signals = prob_signals + momentum_signals
    best_by_key = {}
    for sig in all_signals:
        key = f"{sig['symbol']}_{sig['direction']}"
        existing = best_by_key.get(key)
        if existing is None or sig["confidence"] > existing["confidence"]:
            best_by_key[key] = sig
    signals = list(best_by_key.values())

    now = datetime.now(timezone.utc)
    picks = []
    used_ids: set = set()

    for sig in signals:
        symbol = sig["symbol"]
        direction = sig["direction"]
        prob = sig["probability"]
        confidence = sig["confidence"]
        is_momentum = sig.get("signal_type") == "MOMENTUM"

        # Build a unique pick ID
        strategy_tag = "polymarket_momentum" if is_momentum else "polymarket_prediction"
        base_id = f"polymarket_{symbol}_{direction[:1]}_{now.strftime('%Y%m%d%H%M')}"
        pick_id = base_id
        suffix = 0
        while pick_id in used_ids:
            suffix += 1
            pick_id = f"{base_id}_{suffix}"
        used_ids.add(pick_id)

        signal_type = "BUY" if direction == "LONG" else "SELL"

        pick_data = {
            "id": pick_id,
            "strategy": strategy_tag,
            "symbol": symbol,
            "category": "crypto",
            "signal_type": signal_type,
            "entry_price": None,
            "entry_date": now.strftime("%Y-%m-%d"),
            "take_profit": None,
            "stop_loss": None,
            "confidence": confidence,
            "ml_score": None,
            "status": "SIGNAL",
            "source_system": "polymarket",
            "created_at": now.isoformat(),
            "polymarket_data": {
                "market_id": sig["market_id"],
                "question": sig["question"],
                "probability": prob,
                "signal_type": sig["signal_type"],
                "volume": sig["volume"],
                "resolution_date": sig.get("end_date", ""),
                "reason": sig["reason"],
            },
        }
        # Add momentum-specific fields if available
        if is_momentum:
            pick_data["polymarket_data"]["momentum_4h"] = sig.get("momentum_4h")
            pick_data["polymarket_data"]["momentum_24h"] = sig.get("momentum_24h")
            pick_data["polymarket_data"]["velocity"] = sig.get("velocity")

        picks.append(pick_data)

    logger.info(
        "Generated %d polymarket picks (%d probability + %d momentum, %d deduped)",
        len(picks), len(prob_signals), len(momentum_signals), len(prob_signals) + len(momentum_signals) - len(picks)
    )
    return picks


# ---------------------------------------------------------------------------
# 5. Save to JSON
# ---------------------------------------------------------------------------

def save_signals(picks=None):
    """Save picks to data/polymarket_signals.json."""
    if picks is None:
        picks = generate_polymarket_picks()

    os.makedirs(DATA_DIR, exist_ok=True)

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "polymarket",
        "api_base": GAMMA_API_BASE,
        "pick_count": len(picks),
        "picks": picks,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)

    logger.info("Saved %d picks to %s", len(picks), OUTPUT_FILE)
    return OUTPUT_FILE


# ---------------------------------------------------------------------------
# 6. CLI mode
# ---------------------------------------------------------------------------

def main():
    """CLI entry point: fetch and display current crypto prediction signals."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    print("=" * 70)
    print("  Polymarket Crypto Prediction Market Scanner")
    print("=" * 70)
    print()

    # Fetch markets
    print("[1/4] Fetching crypto prediction markets...")
    markets = fetch_crypto_markets()
    print(f"      Found {len(markets)} crypto-related markets")
    print()

    # Show top markets by volume
    if markets:
        sorted_markets = sorted(markets, key=lambda m: m.get("volume") or 0, reverse=True)
        print("  Top markets by volume:")
        for i, m in enumerate(sorted_markets[:10], 1):
            prob = m.get("probability")
            prob_str = f"{prob:.0%}" if prob is not None else "N/A"
            vol = m.get("volume", 0) or 0
            print(f"    {i:2d}. [{prob_str:>4s}] {m['question'][:60]:<60s}  vol=${vol:>12,.0f}")
        print()

    # Generate signals
    print("[2/4] Analyzing probabilities for trading signals...")
    signals = get_probability_signals(markets)
    print(f"      Generated {len(signals)} signals")
    print()

    if signals:
        for sig in signals[:15]:
            arrow = "LONG " if sig["direction"] == "LONG" else "SHORT"
            print(f"  {arrow} {sig['symbol']:<12s} conf={sig['confidence']:.2f}  "
                  f"prob={sig['probability']:.0%}  {sig['signal_type']:<10s}")
            print(f"       {sig['reason'][:80]}")
            print()

    # Top predictors
    print("[3/4] Checking for top predictor leaderboard...")
    predictors = get_top_predictors()
    if predictors:
        print(f"      Found {len(predictors)} top predictors")
        for p in predictors[:5]:
            name = p.get("name") or p.get("username") or p.get("address", "")[:12]
            profit = p.get("profit") or p.get("pnl") or "N/A"
            print(f"    - {name}: profit={profit}")
    else:
        print("      No public leaderboard API available")
        print("      Future: Polygon blockchain queries or Dune Analytics")
    print()

    # Save picks
    print("[4/4] Generating and saving picks...")
    picks = generate_polymarket_picks(markets)
    output_file = save_signals(picks)
    print(f"      Saved {len(picks)} picks to {output_file}")
    print()

    print("=" * 70)
    print(f"  Done. {len(picks)} prediction market signals saved.")
    print("=" * 70)


if __name__ == "__main__":
    main()
