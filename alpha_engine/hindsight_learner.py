"""
ALPHA_ENGINE -- Hindsight Learner
==================================
Feedback loop that compares our active_picks against actual top Binance gainers.

Every cycle:
  1. Fetch top 20 Binance 1h gainers (by kline price change)
  2. Compute IDEAL entry (open), TP (high), SL (low) for each gainer
  3. Compare against active_picks.json -- did we predict these movers?
  4. Score prediction quality (entry accuracy, hit rate)
  5. For missed gainers, capture pre-move indicators (RSI, volume, price action)
  6. Append results to data/hindsight_log.json with rolling stats

Goal: learn what winning crypto had in common BEFORE they moved.
"""

from __future__ import annotations

import json
import logging
import math
import os
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ── Paths ────────────────────────────────────────────────────────────────
DATA_DIR = Path(__file__).resolve().parent / "data"
ACTIVE_PICKS_PATH = DATA_DIR / "active_picks.json"
HINDSIGHT_LOG_PATH = DATA_DIR / "hindsight_log.json"

# ── API endpoints with 3+ fallback chain (per MEMORY.md rule) ───────────
_BINANCE_SPOT_BASES = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
    "https://data-api.binance.vision",
    "https://api.binance.us",
]

# In CI, prefer non-geo-blocked endpoints first
if os.environ.get("GITHUB_ACTIONS"):
    _preferred = ["https://data-api.binance.vision", "https://api.binance.us"]
    _BINANCE_SPOT_BASES = _preferred + [u for u in _BINANCE_SPOT_BASES if u not in _preferred]

_COINGECKO_BASE = "https://api.coingecko.com/api/v3"
_KUCOIN_BASE = "https://api.kucoin.com"
_CRYPTOCOMPARE_BASE = "https://min-api.cryptocompare.com/data"

# Major USDT pairs to scan (top 60 by volume -- covers most movers)
_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
    "MATICUSDT", "LTCUSDT", "ATOMUSDT", "NEARUSDT", "ARBUSDT",
    "OPUSDT", "APTUSDT", "SUIUSDT", "FETUSDT", "PEPEUSDT",
    "SHIBUSDT", "FILUSDT", "INJUSDT", "TIAUSDT", "SEIUSDT",
    "STXUSDT", "IMXUSDT", "RUNEUSDT", "PENDLEUSDT", "JUPUSDT",
    "WLDUSDT", "RENDERUSDT", "ONDOUSDT", "ARUSDT", "WIFUSDT",
    "JASMYUSDT", "FLOKIUSDT", "GRTUSDT", "FTMUSDT", "ALGOUSDT",
    "SANDUSDT", "MANAUSDT", "AXSUSDT", "AAVEUSDT", "MKRUSDT",
    "SNXUSDT", "COMPUSDT", "LDOUSDT", "RPLETH", "CRVUSDT",
    "DYDXUSDT", "GMXUSDT", "UNIUSDT", "ICPUSDT", "VETUSDT",
    "EGLDUSDT", "HBARUSDT", "THETAUSDT", "EOSUSDT", "XLMUSDT",
]

# CoinGecko ID map for fallback
_CG_ID_MAP = {
    "BTCUSDT": "bitcoin", "ETHUSDT": "ethereum", "BNBUSDT": "binancecoin",
    "SOLUSDT": "solana", "ADAUSDT": "cardano", "DOGEUSDT": "dogecoin",
    "XRPUSDT": "ripple", "AVAXUSDT": "avalanche-2", "DOTUSDT": "polkadot",
    "LINKUSDT": "chainlink", "MATICUSDT": "matic-network", "LTCUSDT": "litecoin",
    "ATOMUSDT": "cosmos", "NEARUSDT": "near", "ARBUSDT": "arbitrum",
    "OPUSDT": "optimism", "APTUSDT": "aptos", "SUIUSDT": "sui",
}


# ── HTTP helpers ─────────────────────────────────────────────────────────

def _fetch_json(url: str, timeout: int = 10) -> Optional[Any]:
    """Fetch JSON with basic error handling."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AlphaHindsightLearner/1.0"})
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        logger.debug("Fetch failed for %s: %s", url, e)
        return None


def _fetch_with_failover(path: str, bases: List[str], timeout: int = 10) -> Optional[Any]:
    """Try multiple base URLs until one works."""
    for base in bases:
        url = f"{base}{path}"
        result = _fetch_json(url, timeout=timeout)
        if result is not None:
            return result
    return None


# ── Data fetching ────────────────────────────────────────────────────────

def fetch_1h_kline(symbol: str) -> Optional[Dict[str, float]]:
    """
    Fetch the last completed 1h kline for a symbol.
    Returns dict with: open, high, low, close, volume, change_pct
    """
    # Binance klines: limit=2 gives [completed_candle, current_candle]
    path = f"/api/v3/klines?symbol={symbol}&interval=1h&limit=2"
    data = _fetch_with_failover(path, _BINANCE_SPOT_BASES)

    if data and isinstance(data, list) and len(data) >= 2:
        # Use the completed candle (index 0)
        k = data[0]
        o, h, l, c, v = float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])
        change_pct = ((c - o) / o * 100) if o > 0 else 0.0
        return {
            "symbol": symbol,
            "open": o, "high": h, "low": l, "close": c,
            "volume": v, "change_pct": change_pct,
            "open_time": int(k[0]),
        }

    # CoinGecko fallback -- 1h OHLC not directly available, use market chart
    cg_id = _CG_ID_MAP.get(symbol)
    if cg_id:
        url = f"{_COINGECKO_BASE}/coins/{cg_id}/ohlc?vs_currency=usd&days=1"
        cg_data = _fetch_json(url)
        if cg_data and isinstance(cg_data, list) and len(cg_data) >= 2:
            # CoinGecko OHLC: [timestamp, open, high, low, close]
            # Last completed candle
            k = cg_data[-2]
            o, h, l, c = float(k[1]), float(k[2]), float(k[3]), float(k[4])
            change_pct = ((c - o) / o * 100) if o > 0 else 0.0
            return {
                "symbol": symbol,
                "open": o, "high": h, "low": l, "close": c,
                "volume": 0.0, "change_pct": change_pct,
                "open_time": int(k[0]),
            }

    # KuCoin fallback
    kc_symbol = symbol.replace("USDT", "-USDT")
    url = f"{_KUCOIN_BASE}/api/v1/market/candles?type=1hour&symbol={kc_symbol}"
    kc_data = _fetch_json(url)
    if kc_data and isinstance(kc_data, dict) and kc_data.get("data"):
        candles = kc_data["data"]
        if len(candles) >= 2:
            # KuCoin: [time, open, close, high, low, volume, turnover] -- most recent first
            k = candles[1]  # second most recent = last completed
            o, c, h, l, v = float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])
            change_pct = ((c - o) / o * 100) if o > 0 else 0.0
            return {
                "symbol": symbol,
                "open": o, "high": h, "low": l, "close": c,
                "volume": v, "change_pct": change_pct,
                "open_time": int(k[0]) * 1000,
            }

    return None


def fetch_pre_move_indicators(symbol: str) -> Dict[str, Any]:
    """
    Fetch indicators from BEFORE the move: RSI(14), volume ratio, price action.
    Uses 1h klines going back ~16 candles to compute RSI pre-move.
    """
    path = f"/api/v3/klines?symbol={symbol}&interval=1h&limit=18"
    data = _fetch_with_failover(path, _BINANCE_SPOT_BASES)

    if not data or not isinstance(data, list) or len(data) < 16:
        return {"rsi_14": None, "volume_ratio": None, "price_action": "unknown"}

    # Parse OHLCV -- exclude last 2 candles (current + the gainer candle)
    closes = [float(k[4]) for k in data[:-2]]
    volumes = [float(k[5]) for k in data[:-2]]
    highs = [float(k[2]) for k in data[:-2]]
    lows = [float(k[3]) for k in data[:-2]]

    # RSI(14) calculation
    rsi = _compute_rsi(closes, period=14)

    # Volume ratio: last pre-move candle volume vs avg of prior 10
    vol_ratio = None
    if len(volumes) >= 11 and sum(volumes[-11:-1]) > 0:
        avg_vol = sum(volumes[-11:-1]) / 10
        vol_ratio = round(volumes[-1] / avg_vol, 2) if avg_vol > 0 else None

    # Price action pattern detection
    pattern = _detect_pattern(closes, highs, lows)

    # Was price near support (recent low)?
    near_support = False
    if len(lows) >= 10:
        recent_low = min(lows[-10:])
        last_close = closes[-1]
        if last_close > 0 and abs(last_close - recent_low) / last_close < 0.02:
            near_support = True

    # Consecutive red candles (accumulation sign)
    red_candles = 0
    for i in range(len(closes) - 1, 0, -1):
        if closes[i] < closes[i - 1]:
            red_candles += 1
        else:
            break

    return {
        "rsi_14": rsi,
        "volume_ratio": vol_ratio,
        "price_action": pattern,
        "near_support": near_support,
        "consecutive_red_before": red_candles,
    }


def _compute_rsi(closes: List[float], period: int = 14) -> Optional[float]:
    """Compute RSI from close prices."""
    if len(closes) < period + 1:
        return None

    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _detect_pattern(closes: List[float], highs: List[float], lows: List[float]) -> str:
    """Detect simple pre-move price action patterns."""
    if len(closes) < 5:
        return "insufficient_data"

    recent = closes[-5:]

    # Compression: range narrowing (Bollinger squeeze-like)
    ranges = [highs[-5 + i] - lows[-5 + i] for i in range(5)]
    if len(ranges) >= 3 and ranges[-1] < ranges[0] * 0.5:
        return "compression"

    # Accumulation: sideways with rising lows
    low_trend = all(lows[-5 + i] <= lows[-5 + i + 1] for i in range(4))
    close_flat = abs(recent[-1] - recent[0]) / recent[0] < 0.01 if recent[0] > 0 else False
    if low_trend and close_flat:
        return "accumulation_rising_lows"

    # Dip recovery: dropped then came back
    mid = min(recent[1:4])
    if recent[0] > 0 and mid < recent[0] * 0.97 and recent[-1] > recent[0] * 0.99:
        return "dip_recovery"

    # Higher lows (uptrend)
    if low_trend:
        return "higher_lows"

    # Downtrend (lower highs + lower lows)
    lower_highs = all(highs[-5 + i] >= highs[-5 + i + 1] for i in range(4))
    lower_lows = all(lows[-5 + i] >= lows[-5 + i + 1] for i in range(4))
    if lower_highs and lower_lows:
        return "downtrend_reversal_candidate"

    return "no_clear_pattern"


# ── Core logic ───────────────────────────────────────────────────────────

def load_active_picks() -> List[Dict[str, Any]]:
    """Load current active picks."""
    try:
        with open(ACTIVE_PICKS_PATH, "r") as f:
            picks = json.load(f)
        return [p for p in picks if p.get("category") == "crypto" and p.get("status") == "OPEN"]
    except Exception as e:
        logger.warning("Could not load active picks: %s", e)
        return []


def load_hindsight_log() -> List[Dict[str, Any]]:
    """Load existing hindsight log."""
    try:
        with open(HINDSIGHT_LOG_PATH, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_hindsight_log(log: List[Dict[str, Any]]) -> None:
    """Save hindsight log, keeping last 720 entries (~30 days at hourly)."""
    log = log[-720:]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(HINDSIGHT_LOG_PATH, "w") as f:
        json.dump(log, f, indent=2)


def find_top_gainers(n: int = 20) -> List[Dict[str, float]]:
    """
    Fetch 1h klines for all tracked symbols and return top N gainers.
    """
    results = []
    for symbol in _SYMBOLS:
        kline = fetch_1h_kline(symbol)
        if kline and kline["change_pct"] > 0:
            results.append(kline)
        # Small delay to avoid rate limiting
        time.sleep(0.05)

    results.sort(key=lambda x: x["change_pct"], reverse=True)
    return results[:n]


def compare_with_picks(
    gainers: List[Dict[str, float]],
    picks: List[Dict[str, Any]],
) -> Tuple[List[Dict], List[Dict]]:
    """
    Compare top gainers against our active picks.
    Returns (hits, misses) where:
      - hits: gainers we had in active_picks (with quality scores)
      - misses: gainers we did NOT have
    """
    # Build lookup: normalize symbol -> pick
    pick_map: Dict[str, Dict] = {}
    for p in picks:
        sym = p.get("symbol", "").upper()
        if sym not in pick_map:
            pick_map[sym] = p

    hits = []
    misses = []

    for g in gainers:
        sym = g["symbol"]
        ideal_entry = g["open"]
        ideal_tp = g["high"]
        ideal_sl = g["low"]

        if sym in pick_map:
            pick = pick_map[sym]
            our_entry = pick.get("entry_price", 0)

            # Entry quality: how close was our entry to the ideal (candle open)?
            entry_quality = abs(our_entry - ideal_entry) / ideal_entry if ideal_entry > 0 else 1.0

            # TP quality: did our TP capture the high?
            our_tp = pick.get("take_profit", 0)
            tp_quality = 0.0
            if our_tp > 0 and ideal_tp > ideal_entry:
                # 1.0 = our TP matched the high exactly; lower = we left money on table or aimed too high
                tp_quality = max(0, 1.0 - abs(our_tp - ideal_tp) / (ideal_tp - ideal_entry))

            # SL quality: was our SL below the low (safe) or above it (would have been stopped)?
            our_sl = pick.get("stop_loss", 0)
            sl_safe = our_sl <= ideal_sl if our_sl > 0 else False

            hits.append({
                "symbol": sym,
                "change_pct": round(g["change_pct"], 4),
                "ideal_entry": ideal_entry,
                "our_entry": our_entry,
                "entry_quality": round(entry_quality, 6),
                "ideal_tp": ideal_tp,
                "our_tp": our_tp,
                "tp_quality": round(tp_quality, 4),
                "ideal_sl": ideal_sl,
                "our_sl": our_sl,
                "sl_safe": sl_safe,
                "strategy": pick.get("strategy", "unknown"),
            })
        else:
            misses.append({
                "symbol": sym,
                "change_pct": round(g["change_pct"], 4),
                "ideal_entry": ideal_entry,
                "ideal_tp": ideal_tp,
                "ideal_sl": ideal_sl,
            })

    return hits, misses


def analyze_missed_patterns(misses: List[Dict]) -> List[Dict]:
    """For each missed gainer, fetch pre-move indicators."""
    enriched = []
    for m in misses[:10]:  # Limit to top 10 misses to avoid rate limits
        indicators = fetch_pre_move_indicators(m["symbol"])
        enriched.append({**m, "pre_move_indicators": indicators})
        time.sleep(0.1)
    return enriched


def compute_rolling_stats(log: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute rolling statistics from the hindsight log.
    Uses last 24 entries (~24 hours) for recent stats and all entries for lifetime.
    """
    if not log:
        return {
            "recent_24h": _empty_stats(),
            "lifetime": _empty_stats(),
            "most_missed_patterns": {},
            "most_missed_symbols": {},
        }

    recent = log[-24:]

    return {
        "recent_24h": _compute_stats_window(recent),
        "lifetime": _compute_stats_window(log),
        "most_missed_patterns": _pattern_frequency(log),
        "most_missed_symbols": _missed_symbol_frequency(log),
    }


def _empty_stats() -> Dict[str, Any]:
    return {"hit_rate": 0.0, "avg_entry_quality": 0.0, "total_cycles": 0, "total_gainers_seen": 0}


def _compute_stats_window(entries: List[Dict]) -> Dict[str, Any]:
    """Compute stats over a window of log entries."""
    total_gainers = 0
    total_hits = 0
    entry_qualities = []

    for entry in entries:
        n_gainers = len(entry.get("hits", [])) + len(entry.get("misses", []))
        n_hits = len(entry.get("hits", []))
        total_gainers += n_gainers
        total_hits += n_hits

        for h in entry.get("hits", []):
            eq = h.get("entry_quality")
            if eq is not None:
                entry_qualities.append(eq)

    hit_rate = (total_hits / total_gainers * 100) if total_gainers > 0 else 0.0
    avg_eq = (sum(entry_qualities) / len(entry_qualities)) if entry_qualities else 0.0

    return {
        "hit_rate": round(hit_rate, 2),
        "avg_entry_quality": round(avg_eq, 6),
        "total_cycles": len(entries),
        "total_gainers_seen": total_gainers,
        "total_hits": total_hits,
    }


def _pattern_frequency(log: List[Dict]) -> Dict[str, int]:
    """Count pre-move patterns across all missed gainers."""
    freq: Dict[str, int] = {}
    for entry in log:
        for m in entry.get("misses_enriched", []):
            pat = m.get("pre_move_indicators", {}).get("price_action", "unknown")
            freq[pat] = freq.get(pat, 0) + 1
    # Sort descending
    return dict(sorted(freq.items(), key=lambda x: -x[1])[:10])


def _missed_symbol_frequency(log: List[Dict]) -> Dict[str, int]:
    """Count how often each symbol appears as a missed gainer."""
    freq: Dict[str, int] = {}
    for entry in log:
        for m in entry.get("misses", []):
            sym = m.get("symbol", "")
            freq[sym] = freq.get(sym, 0) + 1
    return dict(sorted(freq.items(), key=lambda x: -x[1])[:15])


# ── Main cycle ───────────────────────────────────────────────────────────

def run_cycle() -> Dict[str, Any]:
    """
    Run one hindsight learning cycle:
    1. Find top 20 1h gainers
    2. Compare against our active picks
    3. Analyze patterns of missed gainers
    4. Append to log and compute rolling stats
    """
    now = datetime.now(timezone.utc).isoformat()
    logger.info("Hindsight learner cycle starting at %s", now)

    # Step 1: Find top gainers
    gainers = find_top_gainers(n=20)
    if not gainers:
        logger.warning("No gainers found -- API may be down")
        return {"timestamp": now, "error": "no_gainers_found"}

    logger.info("Found %d gainers. Top: %s (+%.2f%%)",
                len(gainers), gainers[0]["symbol"], gainers[0]["change_pct"])

    # Step 2: Load our picks and compare
    picks = load_active_picks()
    hits, misses = compare_with_picks(gainers, picks)

    logger.info("Hits: %d/%d (%.1f%%), Misses: %d",
                len(hits), len(gainers),
                len(hits) / len(gainers) * 100 if gainers else 0,
                len(misses))

    # Step 3: Analyze missed patterns (top 10)
    misses_enriched = analyze_missed_patterns(misses)

    # Build cycle result
    cycle = {
        "timestamp": now,
        "n_gainers": len(gainers),
        "n_hits": len(hits),
        "n_misses": len(misses),
        "hit_rate_pct": round(len(hits) / len(gainers) * 100, 2) if gainers else 0,
        "top_gainer": {
            "symbol": gainers[0]["symbol"],
            "change_pct": round(gainers[0]["change_pct"], 4),
        },
        "hits": hits,
        "misses": misses,
        "misses_enriched": misses_enriched,
    }

    # Step 4: Append to log and compute rolling stats
    log = load_hindsight_log()
    log.append(cycle)
    save_hindsight_log(log)

    rolling = compute_rolling_stats(log)
    cycle["rolling_stats"] = rolling

    logger.info("Rolling 24h hit rate: %.1f%%, Lifetime: %.1f%%",
                rolling["recent_24h"]["hit_rate"],
                rolling["lifetime"]["hit_rate"])

    return cycle


# ── Entry point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    print("=" * 70)
    print("ALPHA ENGINE -- Hindsight Learner")
    print("=" * 70)

    result = run_cycle()

    if "error" in result:
        print(f"\nError: {result['error']}")
    else:
        print(f"\nTimestamp: {result['timestamp']}")
        print(f"Top 1h Gainer: {result['top_gainer']['symbol']} "
              f"(+{result['top_gainer']['change_pct']:.2f}%)")
        print(f"\nGainers analyzed: {result['n_gainers']}")
        print(f"Hits (we predicted): {result['n_hits']}")
        print(f"Misses (we missed):  {result['n_misses']}")
        print(f"Hit rate: {result['hit_rate_pct']:.1f}%")

        if result["hits"]:
            print("\n--- HITS (gainers we had) ---")
            for h in result["hits"]:
                eq_pct = h["entry_quality"] * 100
                print(f"  {h['symbol']:12s} +{h['change_pct']:6.2f}%  "
                      f"entry_err={eq_pct:.2f}%  strategy={h['strategy']}")

        if result.get("misses_enriched"):
            print("\n--- TOP MISSES (pre-move patterns) ---")
            for m in result["misses_enriched"][:10]:
                ind = m.get("pre_move_indicators", {})
                rsi = ind.get("rsi_14", "?")
                vol = ind.get("volume_ratio", "?")
                pat = ind.get("price_action", "?")
                print(f"  {m['symbol']:12s} +{m['change_pct']:6.2f}%  "
                      f"RSI={rsi}  vol_ratio={vol}  pattern={pat}")

        rolling = result.get("rolling_stats", {})
        if rolling:
            r24 = rolling.get("recent_24h", {})
            lt = rolling.get("lifetime", {})
            print(f"\n--- ROLLING STATS ---")
            print(f"  24h hit rate: {r24.get('hit_rate', 0):.1f}%  "
                  f"(avg entry quality: {r24.get('avg_entry_quality', 0):.4f})")
            print(f"  Lifetime hit rate: {lt.get('hit_rate', 0):.1f}%  "
                  f"({lt.get('total_cycles', 0)} cycles, "
                  f"{lt.get('total_gainers_seen', 0)} gainers seen)")

            top_patterns = rolling.get("most_missed_patterns", {})
            if top_patterns:
                print(f"\n  Most common pre-move patterns (missed gainers):")
                for pat, count in list(top_patterns.items())[:5]:
                    print(f"    {pat}: {count}x")

            top_missed = rolling.get("most_missed_symbols", {})
            if top_missed:
                print(f"\n  Most frequently missed symbols:")
                for sym, count in list(top_missed.items())[:5]:
                    print(f"    {sym}: {count}x")

    print("\n" + "=" * 70)
