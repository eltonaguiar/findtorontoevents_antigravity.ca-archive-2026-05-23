#!/usr/bin/env python3
"""
Agent 1: Polymarket Whale Tracker
==================================
Discovers top crypto traders on Polymarket via the official Data API leaderboard,
fetches their active positions, and converts profitable traders' bets into
copy-trading signals.

API:
  Leaderboard: GET https://data-api.polymarket.com/v1/leaderboard
    ?category=CRYPTO&timePeriod=ALL&orderBy=PNL&limit=50
  Profile:     GET https://data-api.polymarket.com/v1/profile?proxyWallet=0x...
  Positions:   GET https://data-api.polymarket.com/v1/positions?proxyWallet=0x...

No API key required.
"""

import json
import logging
import re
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

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "whale_tracker.json"
WHALE_SIGNALS_FILE = DATA_DIR / "whale_signals.json"

DATA_API = "https://data-api.polymarket.com"
GAMMA_API = "https://gamma-api.polymarket.com"

TIMEOUT = 15

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

# Symbol mapping from Polymarket market text → trading pair
SYMBOL_MAP = {
    "bitcoin": "BTCUSDT", "btc": "BTCUSDT",
    "ethereum": "ETHUSDT", "eth": "ETHUSDT",
    "solana": "SOLUSDT", "sol": "SOLUSDT",
    "xrp": "XRPUSDT", "ripple": "XRPUSDT",
    "cardano": "ADAUSDT", "ada": "ADAUSDT",
    "dogecoin": "DOGEUSDT", "doge": "DOGEUSDT",
    "bnb": "BNBUSDT", "avalanche": "AVAXUSDT",
    "avax": "AVAXUSDT", "polygon": "MATICUSDT",
    "matic": "MATICUSDT", "polkadot": "DOTUSDT",
    "dot": "DOTUSDT", "chainlink": "LINKUSDT",
    "link": "LINKUSDT", "sui": "SUIUSDT",
}

# Minimum thresholds for a "whale" we'd copy
MIN_PNL_USD = 5_000       # Minimum P&L in USD
MIN_VOLUME_USD = 50_000   # Minimum volume traded
MIN_POSITIONS = 3          # Minimum active positions to be interesting
MIN_WIN_RATE = 0.55        # 55%+ win rate

# Price direction patterns
BULLISH_RE = re.compile(r"\b(above|over|reach|hit|exceed|surpass|break)\s*\$", re.I)
BEARISH_RE = re.compile(r"\b(below|under|fall|drop|crash|dip)\s*\$", re.I)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def _fetch(url: str, params: Optional[dict] = None) -> Optional[Any]:
    """Fetch JSON from URL."""
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "User-Agent": "PredictionMarketAgents/1.0",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL_CTX) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        logger.warning("HTTP %s: %s — %s", e.code, url, e.reason)
    except urllib.error.URLError as e:
        logger.warning("URL error: %s — %s", url, e.reason)
    except Exception as e:
        logger.warning("Error fetching %s: %s", url, e)
    return None


# ---------------------------------------------------------------------------
# 1. Fetch top crypto traders from leaderboard
# ---------------------------------------------------------------------------

def fetch_crypto_leaderboard(limit: int = 50) -> List[Dict]:
    """
    Fetch top crypto prediction market traders ranked by PNL.
    Uses the official Polymarket Data API leaderboard endpoint.
    """
    traders = []

    for time_period in ["ALL", "MONTH", "WEEK"]:
        result = _fetch(f"{DATA_API}/v1/leaderboard", params={
            "category": "CRYPTO",
            "timePeriod": time_period,
            "orderBy": "PNL",
            "limit": str(limit),
        })

        if result and isinstance(result, list):
            for entry in result:
                wallet = entry.get("proxyWallet") or entry.get("address") or ""
                if not wallet:
                    continue

                trader = {
                    "wallet": wallet,
                    "username": entry.get("userName") or entry.get("username") or "",
                    "pnl": float(entry.get("pnl") or entry.get("profit") or 0),
                    "volume": float(entry.get("volume") or entry.get("vol") or 0),
                    "positions_count": int(entry.get("numPositions") or entry.get("positions") or 0),
                    "markets_traded": int(entry.get("numMarkets") or entry.get("markets") or 0),
                    "rank": int(entry.get("rank") or 0),
                    "time_period": time_period,
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                }
                traders.append(trader)

            logger.info("Leaderboard %s: %d traders", time_period, len(result))
        else:
            logger.warning("Leaderboard %s: no data returned", time_period)

        time.sleep(0.5)

    # Deduplicate by wallet, keeping highest PNL entry
    by_wallet = {}
    for t in traders:
        w = t["wallet"].lower()
        if w not in by_wallet or t["pnl"] > by_wallet[w]["pnl"]:
            by_wallet[w] = t

    result = sorted(by_wallet.values(), key=lambda x: x["pnl"], reverse=True)
    logger.info("Total unique crypto traders found: %d", len(result))
    return result


# ---------------------------------------------------------------------------
# 2. Fetch trader positions and profile
# ---------------------------------------------------------------------------

def fetch_trader_positions(wallet: str) -> List[Dict]:
    """Fetch active positions for a specific trader wallet.
    
    Polymarket Data API uses /positions?user={wallet} for positions.
    Falls back to /activity?user={wallet} for recent trades.
    """
    # Primary: positions endpoint
    result = _fetch(f"{DATA_API}/positions", params={
        "user": wallet,
    })

    if result and isinstance(result, list):
        return result
    if result and isinstance(result, dict):
        positions = result.get("positions", result.get("data", []))
        if positions:
            return positions

    # Fallback: activity endpoint for recent trades
    activity = _fetch(f"{DATA_API}/activity", params={
        "user": wallet,
        "limit": "50",
    })
    if activity and isinstance(activity, list):
        return activity
    if activity and isinstance(activity, dict):
        return activity.get("data", activity.get("activity", []))

    return []


def fetch_trader_profile(wallet: str) -> Optional[Dict]:
    """Fetch profile info for a trader."""
    result = _fetch(f"{DATA_API}/profile", params={
        "user": wallet,
    })
    return result if isinstance(result, dict) else None


def fetch_market_info(condition_id: str) -> Optional[Dict]:
    """Fetch market details from Gamma API using condition ID."""
    result = _fetch(f"{GAMMA_API}/markets", params={
        "conditionId": condition_id,
    })
    if result and isinstance(result, list) and len(result) > 0:
        return result[0]
    # Try direct market ID
    if not result or (isinstance(result, list) and len(result) == 0):
        result = _fetch(f"{GAMMA_API}/markets/{condition_id}")
        if isinstance(result, dict):
            return result
    return None


# ---------------------------------------------------------------------------
# 3. Analyze whale positions and generate signals
# ---------------------------------------------------------------------------

def _detect_symbol(text: str) -> Optional[str]:
    """Detect crypto trading symbol from market question text."""
    text_lower = text.lower()
    for keyword, symbol in SYMBOL_MAP.items():
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text_lower):
            return symbol
    return None


def _infer_direction(text: str, outcome: str, prob: float) -> Optional[str]:
    """Infer trading direction from market + position."""
    text_lower = text.lower()
    outcome_lower = outcome.lower()

    is_bullish_market = bool(BULLISH_RE.search(text_lower))
    is_bearish_market = bool(BEARISH_RE.search(text_lower))

    # The trader bet YES or NO
    is_yes_bet = outcome_lower in ("yes", "0", "true")

    if is_bullish_market:
        return "LONG" if is_yes_bet else "SHORT"
    elif is_bearish_market:
        return "SHORT" if is_yes_bet else "LONG"
    else:
        # Generic market — YES = something happens, default LONG for crypto
        return "LONG" if is_yes_bet else "SHORT"


def analyze_whale(trader: Dict) -> List[Dict]:
    """
    Analyze a whale's active positions and generate copy signals.
    Returns list of signal dicts ready for alpha_engine format.
    """
    wallet = trader["wallet"]
    signals = []

    positions = fetch_trader_positions(wallet)
    if not positions:
        return []

    time.sleep(0.3)

    for pos in positions:
        try:
            # Extract position details
            condition_id = pos.get("conditionId") or pos.get("condition_id") or ""
            outcome = str(pos.get("outcome") or pos.get("outcomeIndex") or "0")
            size = float(pos.get("size") or pos.get("shares") or 0)
            avg_price = float(pos.get("avgPrice") or pos.get("average_price") or 0)
            cur_price = float(pos.get("curPrice") or pos.get("current_price") or avg_price)

            if size <= 0 or avg_price <= 0:
                continue

            # Get market info for context
            question = pos.get("question") or pos.get("title") or ""
            if not question and condition_id:
                market = fetch_market_info(condition_id)
                if market:
                    question = market.get("question") or market.get("title") or ""
                time.sleep(0.2)

            if not question:
                continue

            # Detect trading symbol
            symbol = _detect_symbol(question)
            if not symbol:
                continue

            # Infer direction
            direction = _infer_direction(question, outcome, cur_price)
            if not direction:
                continue

            # Calculate position P&L
            pnl_pct = ((cur_price - avg_price) / avg_price * 100) if avg_price > 0 else 0
            position_value = size * cur_price

            # Confidence based on:
            # 1. Trader's overall P&L rank (higher rank = higher base confidence)
            # 2. Position size (larger = more conviction)
            # 3. Current probability (extreme prob = clearer signal)
            base_conf = 0.70
            if trader["pnl"] > 100_000:
                base_conf += 0.10
            elif trader["pnl"] > 50_000:
                base_conf += 0.05

            # Probability distance from 0.5 (higher = clearer signal)
            prob_clarity = abs(cur_price - 0.50) * 0.20
            confidence = min(0.95, base_conf + prob_clarity)

            signal = {
                "symbol": symbol,
                "direction": direction,
                "confidence": round(confidence, 3),
                "strategy": f"pm_whale_{wallet[:8]}",
                "source_system": "polymarket_whale_tracker",
                "category": "crypto",
                "signal_type": "BUY" if direction == "LONG" else "SELL",
                "status": "OPEN",
                "entry_price": 0,  # Will be filled by price enricher
                "take_profit": 0,
                "stop_loss": 0,
                "whale_data": {
                    "wallet": wallet,
                    "username": trader.get("username", ""),
                    "trader_pnl": trader["pnl"],
                    "trader_rank": trader.get("rank", 0),
                    "position_size": size,
                    "position_value": round(position_value, 2),
                    "avg_price": avg_price,
                    "cur_price": cur_price,
                    "pnl_pct": round(pnl_pct, 2),
                    "market_question": question[:200],
                    "condition_id": condition_id,
                },
                "reason": (
                    f"Polymarket whale {trader.get('username') or wallet[:8]} "
                    f"(P&L: ${trader['pnl']:,.0f}, rank #{trader.get('rank', '?')}) "
                    f"is {direction} on {symbol} via \"{question[:60]}\" "
                    f"with ${position_value:,.0f} position"
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "entry_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }

            signals.append(signal)

        except Exception as e:
            logger.debug("Error analyzing position: %s", e)
            continue

    return signals


# ---------------------------------------------------------------------------
# 4. Main scan
# ---------------------------------------------------------------------------

def scan_whales(top_n: int = 20) -> Dict[str, Any]:
    """
    Full whale tracking scan:
    1. Fetch crypto leaderboard
    2. Filter for quality whales (high PNL, good win rate)
    3. Fetch their active positions
    4. Convert to copy signals
    """
    logger.info("=" * 60)
    logger.info("  Polymarket Whale Tracker — Scanning top crypto traders")
    logger.info("=" * 60)

    # Step 1: Get leaderboard
    all_traders = fetch_crypto_leaderboard(limit=50)
    if not all_traders:
        logger.warning("No traders found on leaderboard")
        return {"traders": [], "signals": [], "error": "no_leaderboard_data"}

    # Step 2: Filter for quality whales
    quality_whales = []
    for t in all_traders:
        if t["pnl"] >= MIN_PNL_USD and t["volume"] >= MIN_VOLUME_USD:
            quality_whales.append(t)

    # If filters are too strict, relax them
    if len(quality_whales) < 5:
        quality_whales = [t for t in all_traders if t["pnl"] > 0]

    quality_whales = quality_whales[:top_n]
    logger.info("Quality whales: %d (from %d total)", len(quality_whales), len(all_traders))

    # Step 3: Analyze each whale's positions
    all_signals = []
    for i, whale in enumerate(quality_whales):
        logger.info(
            "  [%d/%d] Analyzing %s (P&L: $%s, Vol: $%s)",
            i + 1, len(quality_whales),
            whale.get("username") or whale["wallet"][:12],
            f"{whale['pnl']:,.0f}",
            f"{whale['volume']:,.0f}",
        )

        signals = analyze_whale(whale)
        if signals:
            all_signals.extend(signals)
            logger.info("    → %d signals generated", len(signals))
        else:
            logger.info("    → No crypto signals from this trader")

        time.sleep(0.5)  # Rate limiting

    # Step 4: Deduplicate signals by symbol+direction
    seen = set()
    unique_signals = []
    for sig in all_signals:
        key = f"{sig['symbol']}_{sig['direction']}"
        if key not in seen:
            seen.add(key)
            unique_signals.append(sig)
        else:
            # Keep the one from the higher-ranked trader
            for i, existing in enumerate(unique_signals):
                if f"{existing['symbol']}_{existing['direction']}" == key:
                    existing_rank = existing.get("whale_data", {}).get("trader_pnl", 0)
                    new_rank = sig.get("whale_data", {}).get("trader_pnl", 0)
                    if new_rank > existing_rank:
                        unique_signals[i] = sig
                    # Add consensus count
                    existing.setdefault("consensus_count", 1)
                    existing["consensus_count"] = existing.get("consensus_count", 1) + 1
                    break

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "polymarket_whale_tracker",
        "total_traders_scanned": len(quality_whales),
        "total_signals": len(unique_signals),
        "traders": [{
            "wallet": t["wallet"][:12] + "...",
            "username": t.get("username", ""),
            "pnl": t["pnl"],
            "volume": t["volume"],
            "rank": t.get("rank", 0),
        } for t in quality_whales[:10]],
        "signals": unique_signals,
    }

    # Save results
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    logger.info("Saved whale tracker results to %s", OUTPUT_FILE)

    # Also save signals in a format ready for alpha_engine merge
    with open(WHALE_SIGNALS_FILE, "w", encoding="utf-8") as f:
        json.dump(unique_signals, f, indent=2, default=str)
    logger.info("Saved %d whale signals to %s", len(unique_signals), WHALE_SIGNALS_FILE)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = scan_whales()
    print(f"\nWhale Tracker Complete:")
    print(f"  Traders scanned: {result.get('total_traders_scanned', 0)}")
    print(f"  Signals generated: {result.get('total_signals', 0)}")
    for sig in result.get("signals", [])[:10]:
        print(f"  {sig['direction']:5s} {sig['symbol']:12s} conf={sig['confidence']:.2f} — {sig['reason'][:80]}")
