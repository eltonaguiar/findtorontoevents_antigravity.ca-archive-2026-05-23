#!/usr/bin/env python3
"""
CLAUDE CODE — Live Crypto Top Gainer Scanner v2.0
==================================================
Real-time scanner that fetches current market data from CoinGecko,
computes 20 ML features, runs ensemble prediction, ranks coins by
pump probability, and generates picks with TP/SL levels.

v2.0: Percentile-based confidence, regime-aware sizing, 5% TP target.

Usage:
    python live_scanner.py [--top N] [--threshold 0.6] [--no-discord]
"""

import os
import sys
import json
import time
import math
import argparse
import warnings
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import requests
import joblib

warnings.filterwarnings("ignore", category=FutureWarning)

# ── Paths ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
TRACKER_DIR = BASE_DIR / "tracker"

TRACKER_DIR.mkdir(parents=True, exist_ok=True)

LIVE_PICKS_FILE = TRACKER_DIR / "claude_live_picks.json"
SCAN_LOG_FILE = TRACKER_DIR / "claude_scan_log.json"
LOCK_FILE = TRACKER_DIR / "refresh_lock.json"

# ── CoinGecko ────────────────────────────────────────────────────────────
# Try to load API key from env or KIMI .env file
CG_API_KEY = os.environ.get("COINGECKO_API_KEY", "")
if not CG_API_KEY:
    _kimi_env = Path(__file__).resolve().parent.parent / "KIMI_RISEOFTHECLAW" / ".env"
    if _kimi_env.exists():
        for _line in _kimi_env.read_text().splitlines():
            if _line.startswith("COINGECKO_API_KEY="):
                CG_API_KEY = _line.split("=", 1)[1].strip()
                break

# Use demo API base if key available (higher rate limits)
if CG_API_KEY:
    _CG_BASE = "https://api.coingecko.com/api/v3"
    CG_HEADERS = {"x-cg-demo-api-key": CG_API_KEY}
else:
    _CG_BASE = "https://api.coingecko.com/api/v3"
    CG_HEADERS = {}

CG_MARKETS = f"{_CG_BASE}/coins/markets"
CG_OHLC = _CG_BASE + "/coins/{coin_id}/ohlc"
CG_MARKET_CHART = _CG_BASE + "/coins/{coin_id}/market_chart"
RATE_LIMIT_DELAY = 2.5  # safer delay between requests
MAX_RETRIES = 4  # retry up to 4 times on rate limit

# ── AsterDex API (Binance-compatible fallback) ────────────────────────────
ASTERDEX_API_KEY = os.environ.get("ASTERDEX_API_KEY", "")
ASTERDEX_API_SECRET = os.environ.get("ASTERDEX_API_SECRET", "")
ASTERDEX_BASE = "https://fapi.asterdex.com"

# ── Binance free API (secondary fallback) ─────────────────────────────────
BINANCE_BASE = "https://api.binance.com/api/v3"

# ── Discord ──────────────────────────────────────────────────────────────
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
DISCORD_ML_CHANNEL_ID = os.environ.get("DISCORD_ML_CHANNEL_ID", "")
DISCORD_HEADER = "**CLAUDE CODE - REVERSE ENGINEERED DAILY TOP GAINERS STRAT -->**"
DASHBOARD_URL = "https://findtorontoevents.ca/updates/antigravity-ml-gainer.html"

# ── Adaptive Threshold ────────────────────────────────────────────────────
DEFAULT_THRESHOLD = 0.30  # v2: lowered from 0.35 to allow more picks through
ADAPTIVE_THRESHOLD_FILE = TRACKER_DIR / "adaptive_threshold.json"

# ── Feature definitions (must match train_model.py) ──────────────────────
FEATURE_COLS = [
    "vol_mcap_ratio", "vol_change_24h", "vol_change_12h",
    "price_momentum_7d", "price_momentum_3d", "price_momentum_1d",
    "rsi_14", "rsi_slope", "bb_width", "bb_percentb",
    "consolidation_range", "consecutive_green", "momentum_ignition",
    "obv_divergence", "distance_from_ath_pct", "distance_from_atl_pct",
    "mcap_tier", "price_compression", "relative_volume_spike",
    "fear_greed_proxy",
]

# ── Regime-Aware Position Sizing ─────────────────────────────────────────
REGIME_SIZING = {
    "extreme_fear":  {"label": "Extreme Fear (F&G < 20)",  "kelly_mult": 1.5, "max_picks": 8},
    "fear":          {"label": "Fear (F&G 20-40)",         "kelly_mult": 1.2, "max_picks": 6},
    "neutral":       {"label": "Neutral (F&G 40-60)",      "kelly_mult": 1.0, "max_picks": 5},
    "greed":         {"label": "Greed (F&G 60-80)",        "kelly_mult": 0.6, "max_picks": 3},
    "extreme_greed": {"label": "Extreme Greed (F&G > 80)", "kelly_mult": 0.3, "max_picks": 2},
}


def get_regime_from_fg(fear_greed_value):
    """Determine market regime from Fear & Greed index value."""
    if fear_greed_value < 20:
        return "extreme_fear"
    elif fear_greed_value < 40:
        return "fear"
    elif fear_greed_value < 60:
        return "neutral"
    elif fear_greed_value < 80:
        return "greed"
    else:
        return "extreme_greed"


# ═══════════════════════════════════════════════════════════════════════════
#  MODEL LOADING
# ═══════════════════════════════════════════════════════════════════════════

def load_models():
    """Load trained models and scaler."""
    rf_path = MODEL_DIR / "claude_rf.joblib"
    xgb_path = MODEL_DIR / "claude_xgb.joblib"
    scaler_path = MODEL_DIR / "claude_scaler.joblib"
    meta_path = MODEL_DIR / "training_meta.json"

    if not rf_path.exists() or not scaler_path.exists():
        print("[ERROR] Models not found. Run train_model.py first.")
        sys.exit(1)

    rf = joblib.load(rf_path)
    scaler = joblib.load(scaler_path)

    xgb_model = None
    if xgb_path.exists():
        xgb_model = joblib.load(xgb_path)

    meta = {}
    if meta_path.exists():
        with open(meta_path) as f:
            meta = json.load(f)

    print(f"[MODEL] Loaded RF + {'XGB' if xgb_model else 'RF-only'} ensemble")
    print(f"[MODEL] Version: {meta.get('model_version', 'unknown')}")
    print(f"[MODEL] Trained: {meta.get('trained_at', 'unknown')}")
    print(f"[MODEL] Gain threshold: >{meta.get('gain_threshold', 0.10):.0%}")
    if meta.get("metrics"):
        m = meta["metrics"]
        print(f"[MODEL] Test metrics — P:{m.get('precision',0):.3f} R:{m.get('recall',0):.3f} F1:{m.get('f1',0):.3f} AUC:{m.get('roc_auc',0):.3f}")

    weights = meta.get("ensemble_weights", {"rf": 0.45, "xgb": 0.55})
    return rf, xgb_model, scaler, weights


# ═══════════════════════════════════════════════════════════════════════════
#  DATA FETCHING
# ═══════════════════════════════════════════════════════════════════════════

def _cg_get(url, params, label=""):
    """CoinGecko GET with exponential backoff retry."""
    for attempt in range(MAX_RETRIES):
        try:
            r = requests.get(url, params=params, headers=CG_HEADERS, timeout=30)
            if r.status_code == 429:
                wait = min(30 * (2 ** attempt), 120)
                print(f"  [CG] Rate limited (attempt {attempt+1}/{MAX_RETRIES}) — waiting {wait}s...")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except requests.exceptions.HTTPError as e:
            if "429" in str(e):
                wait = min(30 * (2 ** attempt), 120)
                print(f"  [CG] Rate limited (attempt {attempt+1}/{MAX_RETRIES}) — waiting {wait}s...")
                time.sleep(wait)
                continue
            print(f"  [CG] HTTP error {label}: {e}")
            return None
        except Exception as e:
            print(f"  [CG] Error {label}: {e}")
            return None
    print(f"  [CG] Exhausted retries for {label}")
    return None


def _binance_get_prices(symbols):
    """Fallback: fetch prices from Binance free API."""
    try:
        r = requests.get(f"{BINANCE_BASE}/ticker/24hr", timeout=15)
        r.raise_for_status()
        data = r.json()
        prices = {}
        for t in data:
            s = t.get("symbol", "")
            if s.endswith("USDT"):
                coin = s.replace("USDT", "")
                prices[coin] = {
                    "price": float(t.get("lastPrice", 0)),
                    "volume": float(t.get("quoteVolume", 0)),
                    "change_24h": float(t.get("priceChangePercent", 0)),
                    "high_24h": float(t.get("highPrice", 0)),
                    "low_24h": float(t.get("lowPrice", 0)),
                }
        return prices
    except Exception as e:
        print(f"  [BINANCE] Fallback error: {e}")
        return {}


def _asterdex_get_prices():
    """Fallback: fetch prices from AsterDex API (Binance-compatible)."""
    if not ASTERDEX_API_KEY:
        return {}
    try:
        headers = {"X-MBX-APIKEY": ASTERDEX_API_KEY}
        r = requests.get(f"{ASTERDEX_BASE}/fapi/v1/ticker/24hr", headers=headers, timeout=15)
        r.raise_for_status()
        data = r.json()
        prices = {}
        for t in data:
            s = t.get("symbol", "")
            if s.endswith("USDT"):
                coin = s.replace("USDT", "")
                prices[coin] = {
                    "price": float(t.get("lastPrice", 0)),
                    "volume": float(t.get("quoteVolume", 0)),
                    "change_24h": float(t.get("priceChangePercent", 0)),
                }
        return prices
    except Exception as e:
        print(f"  [ASTERDEX] Fallback error: {e}")
        return {}


def get_adaptive_threshold():
    """Load adaptive threshold or return default."""
    if ADAPTIVE_THRESHOLD_FILE.exists():
        try:
            with open(ADAPTIVE_THRESHOLD_FILE) as f:
                data = json.load(f)
            t = data.get("threshold", DEFAULT_THRESHOLD)
            print(f"[THRESHOLD] Adaptive: {t:.2f} (adjusted {data.get('reason', 'N/A')})")
            return t
        except Exception:
            pass
    return DEFAULT_THRESHOLD


def update_adaptive_threshold(resolved_picks):
    """Auto-adjust threshold based on pick performance."""
    if len(resolved_picks) < 5:
        return  # Need at least 5 resolved picks

    recent = resolved_picks[-20:]  # Last 20
    wins = sum(1 for p in recent if (p.get("pnl_pct") or 0) > 0)
    wr = wins / len(recent) if recent else 0

    current = get_adaptive_threshold()
    reason = ""

    if wr < 0.20 and current < 0.50:
        # Too many losses — raise threshold
        new_t = min(current + 0.05, 0.60)
        reason = f"WR {wr:.0%} too low, raising"
    elif wr > 0.50 and current > 0.20:
        # Good performance — can lower threshold for more picks
        new_t = max(current - 0.03, 0.20)
        reason = f"WR {wr:.0%} strong, lowering"
    else:
        new_t = current
        reason = f"WR {wr:.0%}, no change"

    if new_t != current:
        data = {
            "threshold": round(new_t, 3),
            "previous": round(current, 3),
            "win_rate": round(wr, 3),
            "sample_size": len(recent),
            "reason": reason,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(ADAPTIVE_THRESHOLD_FILE, "w") as f:
            json.dump(data, f, indent=2)
        print(f"[THRESHOLD] Adjusted: {current:.2f} -> {new_t:.2f} ({reason})")


def fetch_market_data(num_coins=200):
    """Fetch current market data from CoinGecko."""
    all_coins = []
    pages = max(1, num_coins // 100)

    if CG_API_KEY:
        print(f"  [CG] Using Demo API key (higher rate limits)")

    for page in range(1, pages + 1):
        print(f"  [CG] Fetching markets page {page}/{pages}...")
        params = {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": 100,
            "page": page,
            "sparkline": "true",
            "price_change_percentage": "1h,24h,7d,14d,30d",
        }
        data = _cg_get(CG_MARKETS, params, label=f"markets p{page}")
        if isinstance(data, list):
            all_coins.extend(data)
        time.sleep(RATE_LIMIT_DELAY)

    return all_coins


def fetch_coin_history(coin_id, days=30):
    """Fetch OHLC + volume history for a single coin."""
    ohlc_url = CG_OHLC.format(coin_id=coin_id)
    chart_url = CG_MARKET_CHART.format(coin_id=coin_id)

    ohlc_data = _cg_get(ohlc_url, {"vs_currency": "usd", "days": days}, label=f"OHLC {coin_id}")
    time.sleep(RATE_LIMIT_DELAY)
    chart_data = _cg_get(chart_url, {"vs_currency": "usd", "days": days}, label=f"chart {coin_id}")
    time.sleep(RATE_LIMIT_DELAY)

    return ohlc_data if isinstance(ohlc_data, list) else [], chart_data if isinstance(chart_data, dict) else {}


# ═══════════════════════════════════════════════════════════════════════════
#  FEATURE COMPUTATION (mirrors train_model.py)
# ═══════════════════════════════════════════════════════════════════════════

def compute_rsi(closes, period=14):
    """Compute RSI for a series of closes."""
    if len(closes) < period + 1:
        return [50.0] * len(closes)

    rsi_vals = [50.0] * period
    deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]

    gains = [max(d, 0) for d in deltas[:period]]
    losses = [abs(min(d, 0)) for d in deltas[:period]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    for i in range(period, len(deltas)):
        delta = deltas[i]
        gain = max(delta, 0)
        loss = abs(min(delta, 0))
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period

        if avg_loss == 0:
            rsi_vals.append(100.0)
        else:
            rs = avg_gain / avg_loss
            rsi_vals.append(100.0 - (100.0 / (1.0 + rs)))

    while len(rsi_vals) < len(closes):
        rsi_vals.insert(0, 50.0)
    return rsi_vals


def compute_bollinger(closes, period=20, num_std=2):
    """Compute Bollinger Band width and %B."""
    widths, pctbs = [], []
    for i in range(len(closes)):
        if i < period - 1:
            widths.append(0.0)
            pctbs.append(0.5)
            continue
        window = closes[i - period + 1: i + 1]
        sma = sum(window) / period
        std = (sum((x - sma) ** 2 for x in window) / period) ** 0.5
        upper = sma + num_std * std
        lower = sma - num_std * std
        width = (upper - lower) / sma if sma > 0 else 0
        pctb = (closes[i] - lower) / (upper - lower) if (upper - lower) > 0 else 0.5
        widths.append(width)
        pctbs.append(max(0, min(1, pctb)))
    return widths, pctbs


def compute_obv(closes, volumes):
    """On-Balance Volume."""
    obv = [0.0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i-1]:
            obv.append(obv[-1] + volumes[i])
        elif closes[i] < closes[i-1]:
            obv.append(obv[-1] - volumes[i])
        else:
            obv.append(obv[-1])
    return obv


def compute_features_live(coin_market, ohlc, chart):
    """Compute 20 features for a coin from live data.

    Returns a dict of feature values or None if insufficient data.
    """
    volumes_raw = chart.get("total_volumes", [])
    if len(ohlc) < 15 or len(volumes_raw) < 15:
        return None

    ohlc_sorted = sorted(ohlc, key=lambda x: x[0])
    vol_sorted = sorted(volumes_raw, key=lambda x: x[0])

    opens = [bar[1] for bar in ohlc_sorted]
    highs = [bar[2] for bar in ohlc_sorted]
    lows = [bar[3] for bar in ohlc_sorted]
    closes = [bar[4] for bar in ohlc_sorted]

    vol_dict = {}
    for vt, vv in vol_sorted:
        day_key = vt // 86400_000
        vol_dict[day_key] = vv

    volumes = []
    for bar in ohlc_sorted:
        day_key = bar[0] // 86400_000
        vol = vol_dict.get(day_key, 0)
        if vol == 0:
            for offset in [-1, 1, -2, 2]:
                vol = vol_dict.get(day_key + offset, 0)
                if vol > 0:
                    break
        volumes.append(max(vol, 1.0))

    n = len(closes)
    i = n - 1  # latest bar
    c = closes[i]
    if c <= 0:
        return None

    mcap = coin_market.get("market_cap", 1e6) or 1e6
    ath = coin_market.get("ath", c * 2) or c * 2
    atl = coin_market.get("atl", c * 0.01) or c * 0.01

    rsi_vals = compute_rsi(closes, 14)
    bb_widths, bb_pctbs = compute_bollinger(closes, min(20, n), 2)
    obv_vals = compute_obv(closes, volumes)

    # 1. vol_mcap_ratio
    vol_mcap_ratio = volumes[i] / mcap if mcap > 0 else 0

    # 2. vol_change_24h
    avg_vol_7d = sum(volumes[max(0, i-7):i]) / min(7, i) if i > 0 else volumes[i]
    vol_change_24h = volumes[i] / avg_vol_7d if avg_vol_7d > 0 else 1.0

    # 3. vol_change_12h
    avg_vol_3d = sum(volumes[max(0, i-3):i]) / min(3, i) if i > 0 else volumes[i]
    vol_change_12h = volumes[i] / avg_vol_3d if avg_vol_3d > 0 else 1.0

    # 4-6. Momentum
    pm7 = (c - closes[max(0, i-7)]) / closes[max(0, i-7)] * 100 if closes[max(0, i-7)] > 0 else 0
    pm3 = (c - closes[max(0, i-3)]) / closes[max(0, i-3)] * 100 if closes[max(0, i-3)] > 0 else 0
    pm1 = (c - closes[max(0, i-1)]) / closes[max(0, i-1)] * 100 if closes[max(0, i-1)] > 0 else 0

    # 7-8. RSI
    rsi_14 = rsi_vals[i]
    rsi_slope = rsi_vals[i] - rsi_vals[max(0, i-3)]

    # 9-10. Bollinger
    bb_width = bb_widths[i]
    bb_percentb = bb_pctbs[i]

    # 11. Consolidation range
    ranges = [(highs[j] - lows[j]) / closes[j] for j in range(max(0, i-4), i+1) if closes[j] > 0]
    consolidation_range = sum(ranges) / len(ranges) if ranges else 0

    # 12. Consecutive green
    consec_green = 0
    for j in range(i, max(i-10, -1), -1):
        if closes[j] > opens[j]:
            consec_green += 1
        else:
            break

    # 13. Momentum ignition
    momentum_ignition = 0
    if consec_green >= 3:
        vol_rising = all(
            volumes[i-k] > volumes[i-k-1]
            for k in range(min(3, i))
            if i-k-1 >= 0
        )
        if vol_rising:
            momentum_ignition = 1

    # 14. OBV divergence
    obv_trend = obv_vals[i] - obv_vals[max(0, i-7)]
    price_trend = closes[i] - closes[max(0, i-7)]
    obv_divergence = 1 if (obv_trend > 0 and price_trend < 0) or (obv_trend < 0 and price_trend > 0) else 0

    # 15-16. ATH/ATL distance
    distance_from_ath_pct = (ath - c) / ath * 100 if ath > 0 else 0
    distance_from_atl_pct = (c - atl) / atl * 100 if atl > 0 else 0

    # 17. Market cap tier
    mcap_tier = math.log10(max(mcap, 1)) / 12.0

    # 18. Price compression
    price_compression = 0
    if i >= 3:
        daily_ranges = [(highs[j] - lows[j]) / closes[j] for j in range(i-2, i+1) if closes[j] > 0]
        if len(daily_ranges) >= 3 and all(daily_ranges[k] < daily_ranges[k-1] for k in range(1, len(daily_ranges))):
            price_compression = 1

    # 19. Relative volume spike
    relative_volume_spike = 1 if vol_change_24h > 3.0 else 0

    # 20. Fear/greed proxy
    vol_dir = 1 if vol_change_24h > 1.2 else (-1 if vol_change_24h < 0.8 else 0)
    fear_greed_proxy = (rsi_14 / 100.0) * 0.6 + (vol_dir + 1) / 2 * 0.4

    return {
        "vol_mcap_ratio": round(vol_mcap_ratio, 6),
        "vol_change_24h": round(vol_change_24h, 4),
        "vol_change_12h": round(vol_change_12h, 4),
        "price_momentum_7d": round(pm7, 4),
        "price_momentum_3d": round(pm3, 4),
        "price_momentum_1d": round(pm1, 4),
        "rsi_14": round(rsi_14, 2),
        "rsi_slope": round(rsi_slope, 2),
        "bb_width": round(bb_width, 6),
        "bb_percentb": round(bb_percentb, 4),
        "consolidation_range": round(consolidation_range, 6),
        "consecutive_green": consec_green,
        "momentum_ignition": momentum_ignition,
        "obv_divergence": obv_divergence,
        "distance_from_ath_pct": round(distance_from_ath_pct, 2),
        "distance_from_atl_pct": round(min(distance_from_atl_pct, 100000), 2),
        "mcap_tier": round(mcap_tier, 4),
        "price_compression": price_compression,
        "relative_volume_spike": relative_volume_spike,
        "fear_greed_proxy": round(fear_greed_proxy, 4),
    }


# ═══════════════════════════════════════════════════════════════════════════
#  PREDICTION & PICK GENERATION
# ═══════════════════════════════════════════════════════════════════════════

def predict_coins(coins_with_features, rf, xgb_model, scaler, weights):
    """Run ensemble prediction on all coins."""
    results = []

    for item in coins_with_features:
        features = item["features"]
        feature_vec = np.array([[features[col] for col in FEATURE_COLS]])
        feature_vec = np.nan_to_num(feature_vec, nan=0.0, posinf=1e6, neginf=-1e6)
        feature_scaled = scaler.transform(feature_vec)

        rf_proba = rf.predict_proba(feature_scaled)[0][1]

        if xgb_model is not None:
            xgb_proba = xgb_model.predict_proba(feature_scaled)[0][1]
            ensemble_proba = weights.get("rf", 0.45) * rf_proba + weights.get("xgb", 0.55) * xgb_proba
        else:
            ensemble_proba = rf_proba

        results.append({
            "coin_id": item["coin_id"],
            "symbol": item["symbol"],
            "name": item["name"],
            "current_price": item["current_price"],
            "market_cap": item["market_cap"],
            "pump_probability": round(float(ensemble_proba), 4),
            "rf_probability": round(float(rf_proba), 4),
            "xgb_probability": round(float(xgb_proba), 4) if xgb_model else None,
            "features": features,
        })

    # Sort by pump probability descending
    results.sort(key=lambda x: x["pump_probability"], reverse=True)
    return results


def generate_picks(ranked_coins, threshold=0.5, max_picks=10, regime_info=None):
    """Generate TP/SL picks from top-ranked coins.

    v2.0 changes:
    - Percentile-based confidence (relative to current scan, not absolute)
    - TP1=+5%, TP2=+10%, SL=-5% (realistic for 5% gain model)
    - Regime-aware max_picks cap
    """
    picks = []
    now = datetime.now(timezone.utc)

    # Cap max_picks by regime if available
    if regime_info:
        regime_max = regime_info.get("max_picks", max_picks)
        max_picks = min(max_picks, regime_max)

    # Collect coins above threshold
    candidates = [c for c in ranked_coins if c["pump_probability"] >= threshold]
    if not candidates:
        return []

    # Percentile-based confidence tiers (relative to THIS scan's distribution)
    # This ensures we always have a mix of confidence levels
    all_probs = [c["pump_probability"] for c in ranked_coins]
    p95 = np.percentile(all_probs, 95) if len(all_probs) > 10 else 0.6
    p80 = np.percentile(all_probs, 80) if len(all_probs) > 10 else 0.5
    p60 = np.percentile(all_probs, 60) if len(all_probs) > 10 else 0.4

    for coin in candidates[:max_picks]:
        price = coin["current_price"]
        if price <= 0:
            continue

        # v2: Realistic TP/SL matching 5% gain model
        tp1_price = round(price * 1.05, 8)
        tp2_price = round(price * 1.10, 8)
        sl_price = round(price * 0.95, 8)

        # Percentile-based confidence
        prob = coin["pump_probability"]
        if prob >= p95:
            confidence = "VERY HIGH"
        elif prob >= p80:
            confidence = "HIGH"
        elif prob >= p60:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        # Key feature signals
        signals = []
        f = coin["features"]
        if f.get("momentum_ignition", 0) == 1:
            signals.append("MOMENTUM_IGNITION (7.9x lift)")
        if f.get("vol_change_24h", 0) > 2.0:
            signals.append(f"VOL_SPIKE ({f['vol_change_24h']:.1f}x)")
        if f.get("price_compression", 0) == 1:
            signals.append("COMPRESSION_BREAKOUT")
        if f.get("obv_divergence", 0) == 1:
            signals.append("OBV_DIVERGENCE")
        if f.get("consecutive_green", 0) >= 3:
            signals.append(f"GREEN_STREAK ({f['consecutive_green']})")
        if f.get("rsi_14", 50) < 30:
            signals.append("OVERSOLD")
        if f.get("relative_volume_spike", 0) == 1:
            signals.append("EXTREME_VOLUME")

        # Store full feature vector for ML feedback loop retraining
        feature_snapshot = {col: float(coin["features"].get(col, 0)) for col in FEATURE_COLS}

        pick = {
            "pick_id": f"claude_{coin['symbol'].lower()}_{now.strftime('%Y%m%d_%H%M')}",
            "coin_id": coin["coin_id"],
            "symbol": coin["symbol"],
            "name": coin["name"],
            "entry_price": price,
            "tp1_price": tp1_price,
            "tp1_pct": 5.0,
            "tp2_price": tp2_price,
            "tp2_pct": 10.0,
            "sl_price": sl_price,
            "sl_pct": -5.0,
            "time_exit_bars": 48,
            "bar_size": "4H",
            "pump_probability": prob,
            "confidence": confidence,
            "signals": signals,
            "features": feature_snapshot,  # Full features for ML feedback
            "market_cap": coin["market_cap"],
            "entry_time": now.isoformat(),
            "expiry_time": (now + timedelta(hours=48 * 4)).isoformat(),
            "status": "ACTIVE",
            "tp1_hit": False,
            "tp2_hit": False,
            "sl_hit": False,
            "exit_price": None,
            "exit_time": None,
            "exit_reason": None,
            "pnl_pct": None,
            "metric_type": "FORWARD",
            "regime": regime_info.get("regime", "unknown") if regime_info else "unknown",
            "fear_greed": regime_info.get("fear_greed", 50) if regime_info else 50,
            "kelly_mult": regime_info.get("kelly_mult", 1.0) if regime_info else 1.0,
        }
        picks.append(pick)

    return picks


# ═══════════════════════════════════════════════════════════════════════════
#  DISCORD ALERTS
# ═══════════════════════════════════════════════════════════════════════════

def send_discord_alert(picks, scan_summary):
    """Send enhanced Discord webhook with picks + dashboard link."""
    if not DISCORD_WEBHOOK_URL:
        print("[DISCORD] No webhook URL configured — skipping alert")
        return

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    embed_fields = []
    for pick in picks[:8]:  # Top 8 picks max
        signals_str = " | ".join(pick["signals"][:3]) if pick["signals"] else "ML Signal"
        embed_fields.append({
            "name": f"{pick['symbol']} — {pick['confidence']} ({pick['pump_probability']:.0%})",
            "value": (
                f"Entry: ${pick['entry_price']:.6f}\n"
                f"TP1: ${pick['tp1_price']:.6f} (+5%)\n"
                f"TP2: ${pick['tp2_price']:.6f} (+10%)\n"
                f"SL: ${pick['sl_price']:.6f} (-5%)\n"
                f"Signals: {signals_str}"
            ),
            "inline": False,
        })

    regime_str = ""
    if picks and picks[0].get("regime", "unknown") != "unknown":
        regime_str = f" | Regime: {picks[0]['regime']} (F&G={picks[0].get('fear_greed', '?')})"

    payload = {
        "content": f"Captain Hook: {DISCORD_HEADER}",
        "embeds": [{
            "title": f"Top Gainer Predictions — {now}",
            "description": (
                f"Scanned {scan_summary['coins_scanned']} coins | "
                f"{scan_summary['coins_with_features']} analyzed | "
                f"{len(picks)} picks{regime_str}\n\n"
                f"🔗 [**View Full Dashboard**]({DASHBOARD_URL})\n"
                f"💬 `!refresh` for on-demand scan | `!dashboard` for link | `/fc-crypto` for picks"
            ),
            "color": 0x00ff88,
            "fields": embed_fields,
            "footer": {"text": "CLAUDE CODE ML v2.0 | TP1=+5% TP2=+10% SL=-5% | Not financial advice"},
        }],
    }

    # Also update dashboard status file
    status_file = TRACKER_DIR / "dashboard_status.json"
    try:
        import json as _json
        status_data = {
            "status": "idle",
            "message": f"Last scan: {len(picks)} new picks at {now}",
            "eta_seconds": 0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "triggered_by": "live_scanner",
            "active_picks": len(picks),
        }
        with open(status_file, "w") as sf:
            _json.dump(status_data, sf, indent=2)
    except Exception:
        pass

    try:
        r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        if r.status_code in (200, 204):
            print(f"[DISCORD] Alert sent successfully ({len(picks)} picks)")
        else:
            print(f"[DISCORD] Alert failed: {r.status_code} {r.text[:200]}")
    except Exception as e:
        print(f"[DISCORD] Error: {e}")


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN SCAN LOOP
# ═══════════════════════════════════════════════════════════════════════════

def run_scan(top_n=200, threshold=None, max_picks=10, send_alerts=True, history_days=30):
    """Execute one full scan cycle."""
    # Check refresh lock
    if LOCK_FILE.exists():
        try:
            with open(LOCK_FILE, 'r') as f:
                lock_data = json.load(f)
            if time.time() - lock_data.get('timestamp', 0) < 300:  # 5 minutes
                print(f"[LOCK] Refresh in progress (started {datetime.fromtimestamp(lock_data['timestamp']).strftime('%H:%M UTC')}), skipping scan")
                return []
        except Exception as e:
            print(f"[LOCK] Invalid lock file, ignoring: {e}")

    # Create lock
    lock_data = {'timestamp': time.time(), 'triggered_by': 'auto_scan'}
    try:
        with open(LOCK_FILE, 'w') as f:
            json.dump(lock_data, f)
    except Exception as e:
        print(f"[LOCK] Failed to create lock: {e}")

    # Use adaptive threshold if not explicitly set
    if threshold is None:
        threshold = get_adaptive_threshold()

    print("\n" + "=" * 70)
    print("  CLAUDE CODE — Live Crypto Gainer Scanner v2.0")
    print("=" * 70)
    print(f"  Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Coins: top {top_n} | Threshold: {threshold:.2f} | Max picks: {max_picks}")

    t0 = time.time()

    # Load models
    rf, xgb_model, scaler, weights = load_models()

    # Fetch Fear & Greed for regime-aware sizing
    regime_info = None
    try:
        fg_resp = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10)
        if fg_resp.ok:
            fg_val = int(fg_resp.json().get("data", [{}])[0].get("value", 50))
            regime_key = get_regime_from_fg(fg_val)
            regime_data = REGIME_SIZING[regime_key]
            regime_info = {
                "regime": regime_key,
                "fear_greed": fg_val,
                "kelly_mult": regime_data["kelly_mult"],
                "max_picks": regime_data["max_picks"],
                "label": regime_data["label"],
            }
            print(f"[REGIME] F&G={fg_val} -> {regime_data['label']} (kelly={regime_data['kelly_mult']}x, max={regime_data['max_picks']} picks)")
    except Exception as e:
        print(f"[REGIME] F&G fetch failed ({e}), using defaults")

    # Fetch market data
    print("\n[SCAN] Fetching market data...")
    market_data = fetch_market_data(num_coins=top_n)
    if not market_data:
        print("[ERROR] No market data fetched")
        return []

    if not market_data:
        # Fallback: try Binance free API for top coins
        print("[SCAN] CoinGecko failed — trying Binance fallback...")
        binance_prices = _binance_get_prices([])
        if binance_prices:
            # Convert Binance data to CoinGecko format
            for sym, data in list(binance_prices.items())[:top_n]:
                market_data.append({
                    "id": sym.lower(),
                    "symbol": sym.lower(),
                    "name": sym,
                    "current_price": data["price"],
                    "market_cap": 0,
                    "total_volume": data["volume"],
                    "price_change_percentage_24h_in_currency": data["change_24h"],
                    "high_24h": data.get("high_24h", 0),
                    "low_24h": data.get("low_24h", 0),
                })
            print(f"[SCAN] Got {len(market_data)} coins from Binance fallback")

    print(f"[SCAN] Got {len(market_data)} coins")

    # Compute features for each coin
    print(f"\n[SCAN] Computing features for {len(market_data)} coins...")
    print(f"  (Fetching {history_days}d history for each — est. {len(market_data) * RATE_LIMIT_DELAY * 2 / 60:.0f} min)")

    coins_with_features = []
    for idx, coin in enumerate(market_data):
        coin_id = coin.get("id", "")
        symbol = coin.get("symbol", "").upper()

        print(f"  [{idx+1}/{len(market_data)}] {symbol}...", end=" ", flush=True)

        ohlc, chart = fetch_coin_history(coin_id, days=history_days)
        features = compute_features_live(coin, ohlc, chart)

        if features:
            coins_with_features.append({
                "coin_id": coin_id,
                "symbol": symbol,
                "name": coin.get("name", ""),
                "current_price": coin.get("current_price", 0),
                "market_cap": coin.get("market_cap", 0),
                "features": features,
            })
            print("OK")
        else:
            print("SKIP")

    print(f"\n[SCAN] Features computed for {len(coins_with_features)} coins")

    if not coins_with_features:
        print("[ERROR] No coins with valid features")
        return []

    # Run predictions
    print("\n[PREDICT] Running ensemble predictions...")
    ranked = predict_coins(coins_with_features, rf, xgb_model, scaler, weights)

    # Print top 20
    print("\n  " + "-" * 65)
    print(f"  {'#':>3} {'Symbol':<8} {'Name':<20} {'Price':>12} {'P(pump)':>8} {'Signals'}")
    print("  " + "-" * 65)
    for idx, coin in enumerate(ranked[:20]):
        sig_count = sum([
            coin["features"].get("momentum_ignition", 0),
            1 if coin["features"].get("vol_change_24h", 0) > 2.0 else 0,
            coin["features"].get("price_compression", 0),
            coin["features"].get("obv_divergence", 0),
            coin["features"].get("relative_volume_spike", 0),
        ])
        marker = " ***" if coin["pump_probability"] >= threshold else ""
        print(f"  {idx+1:>3} {coin['symbol']:<8} {coin['name'][:20]:<20} ${coin['current_price']:>10.6f} {coin['pump_probability']:>7.1%} {sig_count} sigs{marker}")

    # Generate picks (regime-aware)
    picks = generate_picks(ranked, threshold=threshold, max_picks=max_picks, regime_info=regime_info)

    # Load existing active picks and merge
    existing_picks = []
    if LIVE_PICKS_FILE.exists():
        with open(LIVE_PICKS_FILE) as f:
            existing_data = json.load(f)
            existing_picks = existing_data.get("picks", [])

    # Don't duplicate: skip coins already in active picks
    active_symbols = {p["symbol"] for p in existing_picks if p.get("status") == "ACTIVE"}
    new_picks = [p for p in picks if p["symbol"] not in active_symbols]

    all_picks = existing_picks + new_picks

    # Save picks
    picks_data = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_active": sum(1 for p in all_picks if p.get("status") == "ACTIVE"),
        "total_resolved": sum(1 for p in all_picks if p.get("status") != "ACTIVE"),
        "picks": all_picks,
    }
    with open(LIVE_PICKS_FILE, "w") as f:
        json.dump(picks_data, f, indent=2)
    print(f"\n[PICKS] Saved {len(new_picks)} new picks ({len(all_picks)} total) to {LIVE_PICKS_FILE}")

    # Release lock
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
            print("[LOCK] Released")
    except:
        pass

    # Scan summary
    elapsed = time.time() - t0
    scan_summary = {
        "scan_time": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(elapsed, 1),
        "coins_scanned": len(market_data),
        "coins_with_features": len(coins_with_features),
        "picks_generated": len(new_picks),
        "threshold": threshold,
        "top_coin": ranked[0]["symbol"] if ranked else None,
        "top_probability": ranked[0]["pump_probability"] if ranked else 0,
        "regime": regime_info.get("regime", "unknown") if regime_info else "unknown",
        "fear_greed": regime_info.get("fear_greed", 50) if regime_info else 50,
    }

    # Append to scan log
    scan_log = []
    if SCAN_LOG_FILE.exists():
        with open(SCAN_LOG_FILE) as f:
            scan_log = json.load(f)
    scan_log.append(scan_summary)
    # Keep last 200 entries
    scan_log = scan_log[-200:]
    with open(SCAN_LOG_FILE, "w") as f:
        json.dump(scan_log, f, indent=2)

    # Discord alert
    if send_alerts and new_picks:
        send_discord_alert(new_picks, scan_summary)

    print(f"\n[DONE] Scan complete in {elapsed:.1f}s")
    print(f"  New picks: {len(new_picks)}")
    for p in new_picks:
        print(f"    {p['symbol']:>8} | {p['confidence']:>10} | P={p['pump_probability']:.1%} | "
              f"Entry=${p['entry_price']:.6f} | TP1=${p['tp1_price']:.6f} | SL=${p['sl_price']:.6f}")

    return new_picks


def main():
    parser = argparse.ArgumentParser(description="CLAUDE CODE — Live Crypto Gainer Scanner v2.0")
    parser.add_argument("--top", type=int, default=200, help="Number of coins to scan")
    parser.add_argument("--threshold", type=float, default=None, help="Minimum probability threshold (default: adaptive or 0.30)")
    parser.add_argument("--max-picks", type=int, default=10, help="Max picks per scan")
    parser.add_argument("--no-discord", action="store_true", help="Disable Discord alerts")
    parser.add_argument("--history-days", type=int, default=30, help="Days of history to fetch per coin")
    parser.add_argument("--loop", action="store_true", help="Run continuously (every 30 min)")
    args = parser.parse_args()

    if args.loop:
        print("[LOOP] Running continuous scan every 30 minutes...")
        while True:
            try:
                run_scan(
                    top_n=args.top,
                    threshold=args.threshold,
                    max_picks=args.max_picks,
                    send_alerts=not args.no_discord,
                    history_days=args.history_days,
                )
            except Exception as e:
                print(f"[ERROR] Scan failed: {e}")
            print("\n[LOOP] Sleeping 30 minutes...")
            time.sleep(1800)
    else:
        run_scan(
            top_n=args.top,
            threshold=args.threshold,
            max_picks=args.max_picks,
            send_alerts=not args.no_discord,
            history_days=args.history_days,
        )


if __name__ == "__main__":
    main()
