#!/usr/bin/env python3
"""
Agent 2: Polymarket Momentum Detector
=======================================
Tracks probability changes over time on crypto prediction markets using
the CLOB API price history. Generates MOMENTUM signals when probabilities
shift rapidly — a leading indicator that precedes spot price moves.

CLOB API:
  Price History: GET https://clob.polymarket.com/prices-history
    ?market={token_id}&interval=all&fidelity=60

Gamma API:
  Events: GET https://gamma-api.polymarket.com/events
    ?slug={event_slug}

No API key required.
"""

import json
import logging
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "momentum_signals.json"
HISTORY_FILE = DATA_DIR / "probability_history.json"

GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API = "https://clob.polymarket.com"
TIMEOUT = 15

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

# Key crypto event slugs to track — these contain price ladder markets
# Updated dynamically but seeded with known patterns
CRYPTO_EVENT_PATTERNS = [
    "what-price-will-bitcoin-hit-in-{month}-{year}",
    "what-price-will-ethereum-hit-in-{month}-{year}",
    "what-price-will-solana-hit-in-{month}-{year}",
    "what-price-will-bitcoin-hit-before-{year_plus1}",
    "bitcoin-all-time-high-by",
]

MONTH_NAMES = [
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
]

# Momentum thresholds
MOMENTUM_4H_THRESHOLD = 0.05    # 5% probability shift in 4 hours = momentum
MOMENTUM_24H_THRESHOLD = 0.10   # 10% probability shift in 24 hours = strong momentum
VELOCITY_THRESHOLD = 0.02       # 2% per hour = acceleration signal

SYMBOL_FROM_SLUG = {
    "bitcoin": "BTCUSDT", "btc": "BTCUSDT",
    "ethereum": "ETHUSDT", "eth": "ETHUSDT",
    "solana": "SOLUSDT", "sol": "SOLUSDT",
    "xrp": "XRPUSDT", "dogecoin": "DOGEUSDT",
}


def _fetch(url: str, params: Optional[dict] = None) -> Optional[Any]:
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "User-Agent": "PredictionMarketAgents/1.0",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL_CTX) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        logger.debug("Fetch error %s: %s", url[:80], e)
        return None


def _generate_event_slugs() -> List[str]:
    """Generate current and near-future event slugs."""
    now = datetime.now(timezone.utc)
    slugs = []

    for month_offset in range(0, 3):  # Current month + next 2
        month_idx = (now.month - 1 + month_offset) % 12
        year = now.year + ((now.month - 1 + month_offset) // 12)
        month_name = MONTH_NAMES[month_idx]

        for pattern in CRYPTO_EVENT_PATTERNS:
            slug = pattern.format(
                month=month_name,
                year=year,
                year_plus1=year + 1,
            )
            slugs.append(slug)

    # Add static slugs
    slugs.extend([
        "bitcoin-all-time-high-by",
        f"what-price-will-bitcoin-hit-before-{now.year + 1}",
    ])

    return list(set(slugs))


def fetch_event_markets(slug: str) -> List[Dict]:
    """Fetch all markets for a specific event by slug."""
    result = _fetch(f"{GAMMA_API}/events", params={"slug": slug})
    if not result:
        return []

    events = result if isinstance(result, list) else [result]
    markets = []
    for event in events:
        if isinstance(event, dict):
            event_markets = event.get("markets", [])
            for m in event_markets:
                m["_event_title"] = event.get("title", "")
                m["_event_slug"] = slug
            markets.extend(event_markets)

    return markets


def fetch_price_history(token_id: str) -> List[Dict]:
    """Fetch CLOB price history for a market token."""
    result = _fetch(f"{CLOB_API}/prices-history", params={
        "market": token_id,
        "interval": "all",
        "fidelity": "60",  # 1-hour intervals
    })
    if result and isinstance(result, dict):
        return result.get("history", [])
    if result and isinstance(result, list):
        return result
    return []


def calculate_momentum(history: List[Dict]) -> Dict[str, float]:
    """
    Calculate momentum metrics from price history.

    Returns:
        delta_1h: Price change in last 1 hour
        delta_4h: Price change in last 4 hours
        delta_24h: Price change in last 24 hours
        velocity: Rate of change (per hour) over last 4 hours
        acceleration: Change in velocity (2nd derivative)
        current: Current price/probability
        trend: "accelerating_up", "accelerating_down", "steady", etc.
    """
    if len(history) < 5:
        return {}

    # Sort by timestamp
    sorted_h = sorted(history, key=lambda x: x.get("t", 0))

    current = float(sorted_h[-1].get("p", 0))
    now_ts = sorted_h[-1].get("t", 0)

    def price_at_offset(hours_ago):
        target_ts = now_ts - (hours_ago * 3600)
        closest = min(sorted_h, key=lambda x: abs(x.get("t", 0) - target_ts))
        return float(closest.get("p", 0))

    p_1h = price_at_offset(1)
    p_4h = price_at_offset(4)
    p_24h = price_at_offset(24)
    p_48h = price_at_offset(48) if len(sorted_h) > 48 else p_24h

    delta_1h = current - p_1h
    delta_4h = current - p_4h
    delta_24h = current - p_24h

    # Velocity: change per hour over last 4h
    velocity = delta_4h / 4.0 if delta_4h else 0

    # Acceleration: change in velocity
    prev_velocity = (p_4h - price_at_offset(8)) / 4.0 if len(sorted_h) > 8 else 0
    acceleration = velocity - prev_velocity

    # Trend classification
    if abs(delta_4h) >= MOMENTUM_4H_THRESHOLD:
        if acceleration > 0.005:
            trend = "accelerating_up" if delta_4h > 0 else "decelerating_down"
        elif acceleration < -0.005:
            trend = "decelerating_up" if delta_4h > 0 else "accelerating_down"
        else:
            trend = "momentum_up" if delta_4h > 0 else "momentum_down"
    else:
        trend = "steady"

    return {
        "current": round(current, 4),
        "delta_1h": round(delta_1h, 4),
        "delta_4h": round(delta_4h, 4),
        "delta_24h": round(delta_24h, 4),
        "velocity": round(velocity, 5),
        "acceleration": round(acceleration, 5),
        "trend": trend,
        "history_points": len(sorted_h),
    }


def _detect_symbol_from_slug(slug: str) -> str:
    slug_lower = slug.lower()
    for keyword, symbol in SYMBOL_FROM_SLUG.items():
        if keyword in slug_lower:
            return symbol
    return "BTCUSDT"


def scan_momentum() -> Dict[str, Any]:
    """
    Full momentum scan:
    1. Fetch crypto price ladder events
    2. Get CLOB price history for each market
    3. Calculate momentum metrics
    4. Generate MOMENTUM signals for rapid probability shifts
    """
    logger.info("=" * 60)
    logger.info("  Polymarket Momentum Detector — Scanning probability shifts")
    logger.info("=" * 60)

    now = datetime.now(timezone.utc)
    event_slugs = _generate_event_slugs()
    all_markets = []
    momentum_signals = []

    # Step 1: Fetch event markets
    for slug in event_slugs:
        markets = fetch_event_markets(slug)
        if markets:
            logger.info("  Event '%s': %d markets", slug[:50], len(markets))
            all_markets.extend(markets)
        time.sleep(0.3)

    # Also fetch top crypto markets by volume
    broad_result = _fetch(f"{GAMMA_API}/markets", params={
        "active": "true",
        "closed": "false",
        "order": "volume",
        "ascending": "false",
        "limit": "100",
    })
    if broad_result and isinstance(broad_result, list):
        crypto_keywords = {"bitcoin", "btc", "ethereum", "eth", "solana", "sol",
                          "crypto", "xrp", "dogecoin", "doge"}
        for m in broad_result:
            q = (m.get("question", "") + " " + m.get("description", "")).lower()
            if any(kw in q for kw in crypto_keywords):
                all_markets.append(m)

    # Deduplicate
    seen_ids = set()
    unique_markets = []
    for m in all_markets:
        mid = m.get("id") or m.get("conditionId")
        if mid and mid not in seen_ids:
            seen_ids.add(mid)
            unique_markets.append(m)

    logger.info("Total unique crypto markets to analyze: %d", len(unique_markets))

    # Step 2: Analyze momentum for each market
    for m in unique_markets[:50]:  # Limit to top 50 to avoid rate limits
        try:
            # Get token ID for CLOB API
            clob_ids = m.get("clobTokenIds")
            if isinstance(clob_ids, str):
                try:
                    clob_ids = json.loads(clob_ids)
                except Exception:
                    clob_ids = None

            if not clob_ids or not isinstance(clob_ids, list) or len(clob_ids) < 1:
                continue

            token_id = clob_ids[0]  # YES token
            history = fetch_price_history(token_id)
            if not history or len(history) < 5:
                continue

            momentum = calculate_momentum(history)
            if not momentum:
                continue

            question = m.get("question", "")
            volume = float(m.get("volumeNum") or m.get("volume") or 0)

            # Only generate signal if significant momentum detected
            is_momentum = (
                abs(momentum["delta_4h"]) >= MOMENTUM_4H_THRESHOLD
                or abs(momentum["delta_24h"]) >= MOMENTUM_24H_THRESHOLD
                or abs(momentum["velocity"]) >= VELOCITY_THRESHOLD
            )

            if not is_momentum:
                continue

            # Determine symbol and direction
            event_slug = m.get("_event_slug", "")
            symbol = _detect_symbol_from_slug(event_slug or question)

            # Direction: if probability of "BTC above $X" is surging → LONG
            import re
            is_upside_market = bool(re.search(r"(above|over|reach|hit|exceed)", question.lower()))
            is_downside_market = bool(re.search(r"(below|under|fall|drop|dip)", question.lower()))

            if momentum["delta_4h"] > 0:
                direction = "LONG" if is_upside_market else "SHORT" if is_downside_market else "LONG"
            else:
                direction = "SHORT" if is_upside_market else "LONG" if is_downside_market else "SHORT"

            # Confidence based on momentum strength + volume
            conf_base = 0.65
            if abs(momentum["delta_4h"]) > 0.15:
                conf_base += 0.15
            elif abs(momentum["delta_4h"]) > 0.10:
                conf_base += 0.10
            elif abs(momentum["delta_4h"]) > 0.05:
                conf_base += 0.05
            if volume > 1_000_000:
                conf_base += 0.05
            confidence = min(0.95, conf_base)

            signal = {
                "symbol": symbol,
                "direction": direction,
                "confidence": round(confidence, 3),
                "strategy": "pm_momentum_detector",
                "source_system": "polymarket_momentum",
                "category": "crypto",
                "signal_type": "BUY" if direction == "LONG" else "SELL",
                "status": "OPEN",
                "entry_price": 0,
                "take_profit": 0,
                "stop_loss": 0,
                "momentum_data": {
                    "question": question[:200],
                    "current_prob": momentum["current"],
                    "delta_1h": momentum["delta_1h"],
                    "delta_4h": momentum["delta_4h"],
                    "delta_24h": momentum["delta_24h"],
                    "velocity": momentum["velocity"],
                    "acceleration": momentum["acceleration"],
                    "trend": momentum["trend"],
                    "volume_usd": round(volume, 2),
                    "history_points": momentum["history_points"],
                },
                "reason": (
                    f"Polymarket momentum: \"{question[:50]}\" "
                    f"prob shifted {momentum['delta_4h']:+.1%} in 4h "
                    f"(velocity: {momentum['velocity']:+.4f}/h, "
                    f"trend: {momentum['trend']})"
                ),
                "timestamp": now.isoformat(),
                "entry_date": now.strftime("%Y-%m-%d"),
            }

            momentum_signals.append(signal)
            logger.info(
                "  MOMENTUM: %s %s %s (Δ4h=%+.1%%, trend=%s)",
                symbol, direction, question[:40],
                momentum["delta_4h"] * 100, momentum["trend"],
            )

        except Exception as e:
            logger.debug("Error analyzing market: %s", e)
            continue

        time.sleep(0.3)

    # Deduplicate by symbol+direction
    seen = set()
    unique_signals = []
    for sig in momentum_signals:
        key = f"{sig['symbol']}_{sig['direction']}"
        if key not in seen:
            seen.add(key)
            unique_signals.append(sig)

    result = {
        "generated_at": now.isoformat(),
        "source": "polymarket_momentum_detector",
        "markets_analyzed": len(unique_markets),
        "momentum_signals": len(unique_signals),
        "signals": unique_signals,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    logger.info("Saved %d momentum signals to %s", len(unique_signals), OUTPUT_FILE)

    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = scan_momentum()
    print(f"\nMomentum Detector Complete:")
    print(f"  Markets analyzed: {result.get('markets_analyzed', 0)}")
    print(f"  Momentum signals: {result.get('momentum_signals', 0)}")
    for sig in result.get("signals", [])[:10]:
        md = sig.get("momentum_data", {})
        print(f"  {sig['direction']:5s} {sig['symbol']:12s} Δ4h={md.get('delta_4h', 0):+.2%} trend={md.get('trend', '?')}")
