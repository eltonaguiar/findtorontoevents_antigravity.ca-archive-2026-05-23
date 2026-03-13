#!/usr/bin/env python3
"""
CLAUDE CODE — Live Crypto Top Gainer Scanner v3.0
==================================================
Real-time scanner that fetches current market data from Binance (with
multi-exchange failover), computes 30 ML features, runs ensemble prediction,
ranks coins by pump probability, and generates picks with TP/SL levels.

v3.0: Binance primary, 30 features, 3% TP target, yesterday-gainer edge.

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

# ── Shared multi-source fetcher ──────────────────────────────────────────
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from shared.multi_source_fetcher import (
        fetch_klines as _shared_fetch_klines,
        fetch_current_price as _shared_fetch_price,
    )
    _HAS_SHARED_FETCHER = True
except Exception as _e:
    _HAS_SHARED_FETCHER = False
    print(f"[WARN] shared.multi_source_fetcher import failed: {_e}")

# ── Paths ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
TRACKER_DIR = BASE_DIR / "tracker"

TRACKER_DIR.mkdir(parents=True, exist_ok=True)

LIVE_PICKS_FILE = TRACKER_DIR / "claude_live_picks.json"
SCAN_LOG_FILE = TRACKER_DIR / "claude_scan_log.json"
LOCK_FILE = TRACKER_DIR / "refresh_lock.json"

# ── Data fetcher (multi-source) ─────────────────────────────────────────
try:
    from data_fetcher import (fetch_all, fetch_yesterday_top_gainers,
                              get_sector, get_sector_performance)
    HAS_DATA_FETCHER = True
except ImportError:
    HAS_DATA_FETCHER = False
    print("[WARN] data_fetcher.py not found — using legacy CoinGecko mode")

# ── CoinGecko (legacy fallback) ─────────────────────────────────────────
CG_API_KEY = os.environ.get("COINGECKO_API_KEY", "")
if not CG_API_KEY:
    _kimi_env = Path(__file__).resolve().parent.parent / "KIMI_RISEOFTHECLAW" / ".env"
    if _kimi_env.exists():
        for _line in _kimi_env.read_text().splitlines():
            if _line.startswith("COINGECKO_API_KEY="):
                CG_API_KEY = _line.split("=", 1)[1].strip()
                break

_CG_BASE = "https://api.coingecko.com/api/v3"
CG_HEADERS = {"x-cg-demo-api-key": CG_API_KEY} if CG_API_KEY else {}
CG_MARKETS = f"{_CG_BASE}/coins/markets"
CG_OHLC = _CG_BASE + "/coins/{coin_id}/ohlc"
CG_MARKET_CHART = _CG_BASE + "/coins/{coin_id}/market_chart"
RATE_LIMIT_DELAY = 2.5
MAX_RETRIES = 4

# ── Binance (secondary fallback if data_fetcher fails) ──────────────────
BINANCE_BASE = "https://api.binance.com/api/v3"

# ── Discord ──────────────────────────────────────────────────────────────
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
DISCORD_ML_CHANNEL_ID = os.environ.get("DISCORD_ML_CHANNEL_ID", "")
DISCORD_HEADER = "**CLAUDE CODE - REVERSE ENGINEERED DAILY TOP GAINERS STRAT -->**"
DASHBOARD_URL = "https://findtorontoevents.ca/updates/antigravity-ml-gainer.html"


def _fmt_price(val) -> str:
    """Format price without scientific notation."""
    if val is None or val == 0:
        return "$0"
    val = float(val)
    if val >= 1000:
        return f"${val:,.2f}"
    elif val >= 1:
        return f"${val:.4f}"
    elif val >= 0.001:
        return f"${val:.6f}"
    else:
        return f"${val:.10f}"

# ── Adaptive Threshold (v1.5: rebalanced — v1.4 was unreachable, 0 picks for 12 days) ──
DEFAULT_THRESHOLD = 0.25
# v1.5: Reduced boost — model max output ~25%, old 0.55+0.10=0.65 was impossible
BUY_THRESHOLD_BOOST = 0.02   # BUY needs threshold + 0.02 (effective ~0.27)
SELL_THRESHOLD_DISCOUNT = 0.05  # SELL can be threshold - 0.05
MIN_SL_DISTANCE_PCT = 0.008  # v1.4: min 0.8% SL distance
# v1.5: Relative ranking fallback — if nothing passes threshold, pick top N above floor
RELATIVE_RANKING_FLOOR = 0.15  # Minimum probability for relative picks
RELATIVE_RANKING_MAX = 3       # Max picks in relative mode
ADAPTIVE_THRESHOLD_FILE = TRACKER_DIR / "adaptive_threshold.json"

# ── Feature definitions (must match train_model.py v3.0) ─────────────────
FEATURE_COLS = [
    "vol_mcap_ratio", "vol_change_24h", "vol_change_12h",
    "price_momentum_7d", "price_momentum_3d", "price_momentum_1d",
    "rsi_14", "rsi_slope", "bb_width", "bb_percentb",
    "consolidation_range", "consecutive_green", "momentum_ignition",
    "obv_divergence", "distance_from_ath_pct", "distance_from_atl_pct",
    "mcap_tier", "price_compression", "relative_volume_spike",
    "fear_greed_proxy",
    # v3.0 new features
    "is_yesterday_gainer", "yesterday_gain_pct",
    "sector_momentum", "sector_relative_strength",
    "hourly_volatility", "volume_acceleration",
    "high_low_range_24h", "green_bar_ratio_24h",
    "max_hourly_gain_24h", "multi_day_gainer",
]

# ── Regime-Aware Position Sizing ─────────────────────────────────────────
REGIME_SIZING = {
    # TESTING SPRINT: all max_picks set to 999 (were 2-8 per regime)
    "extreme_fear":  {"label": "Extreme Fear (F&G < 20)",  "kelly_mult": 1.5, "max_picks": 999},
    "fear":          {"label": "Fear (F&G 20-40)",         "kelly_mult": 1.2, "max_picks": 999},
    "neutral":       {"label": "Neutral (F&G 40-60)",      "kelly_mult": 1.0, "max_picks": 999},
    "greed":         {"label": "Greed (F&G 60-80)",        "kelly_mult": 0.6, "max_picks": 999},
    "extreme_greed": {"label": "Extreme Greed (F&G > 80)", "kelly_mult": 0.3, "max_picks": 999},
}


def get_regime_from_fg(fear_greed_value):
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
    rf_path = MODEL_DIR / "claude_rf.joblib"
    xgb_path = MODEL_DIR / "claude_xgb.joblib"
    scaler_path = MODEL_DIR / "claude_scaler.joblib"
    meta_path = MODEL_DIR / "training_meta.json"

    if not rf_path.exists() or not scaler_path.exists():
        print("[ERROR] Models not found. Run train_model.py first.")
        sys.exit(1)

    rf = joblib.load(rf_path)
    scaler = joblib.load(scaler_path)
    xgb_model = joblib.load(xgb_path) if xgb_path.exists() else None

    meta = {}
    if meta_path.exists():
        with open(meta_path) as f:
            meta = json.load(f)

    print(f"[MODEL] Loaded RF + {'XGB' if xgb_model else 'RF-only'} ensemble")
    print(f"[MODEL] Version: {meta.get('model_version', 'unknown')} | Features: {meta.get('num_features', '?')}")
    print(f"[MODEL] Trained: {meta.get('trained_at', 'unknown')}")
    if meta.get("metrics"):
        m = meta["metrics"]
        print(f"[MODEL] Test metrics — P:{m.get('precision',0):.3f} R:{m.get('recall',0):.3f} AUC:{m.get('roc_auc',0):.3f}")

    weights = meta.get("ensemble_weights", {"rf": 0.45, "xgb": 0.55})
    return rf, xgb_model, scaler, weights, meta


# ═══════════════════════════════════════════════════════════════════════════
#  FEATURE COMPUTATION (v3.0 — 30 features)
# ═══════════════════════════════════════════════════════════════════════════

def compute_rsi(closes, period=14):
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
        avg_gain = (avg_gain * (period - 1) + max(delta, 0)) / period
        avg_loss = (avg_loss * (period - 1) + abs(min(delta, 0))) / period
        if avg_loss == 0:
            rsi_vals.append(100.0)
        else:
            rsi_vals.append(100.0 - (100.0 / (1.0 + avg_gain / avg_loss)))
    while len(rsi_vals) < len(closes):
        rsi_vals.insert(0, 50.0)
    return rsi_vals


def compute_bollinger(closes, period=20, num_std=2):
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
        widths.append((upper - lower) / sma if sma > 0 else 0)
        pctbs.append(max(0, min(1, (closes[i] - lower) / (upper - lower) if (upper - lower) > 0 else 0.5)))
    return widths, pctbs


def compute_obv(closes, volumes):
    obv = [0.0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i-1]:
            obv.append(obv[-1] + volumes[i])
        elif closes[i] < closes[i-1]:
            obv.append(obv[-1] - volumes[i])
        else:
            obv.append(obv[-1])
    return obv


def compute_features_live(coin_data, yesterday_gainers=None, sector_perf=None):
    """Compute 30 features for a coin from live data.

    v3.0: Works with Binance 1h klines. Falls back to CoinGecko format.
    Returns a dict of feature values or None if insufficient data.
    """
    yesterday_gainers = yesterday_gainers or {}
    sector_perf = sector_perf or {}

    # Determine data source
    ohlcv_1h = coin_data.get("ohlcv_1h", [])
    has_1h = len(ohlcv_1h) >= 24

    if has_1h:
        bars = sorted(ohlcv_1h, key=lambda x: x[0])
        opens = [b[1] for b in bars]
        highs = [b[2] for b in bars]
        lows = [b[3] for b in bars]
        closes = [b[4] for b in bars]
        volumes = [b[5] for b in bars]
    else:
        # Legacy CoinGecko format
        ohlc = coin_data.get("ohlc", [])
        chart = coin_data.get("chart", {})
        volumes_raw = chart.get("total_volumes", [])
        if len(ohlc) < 15 or len(volumes_raw) < 15:
            return None

        ohlc_sorted = sorted(ohlc, key=lambda x: x[0])
        vol_sorted = sorted(volumes_raw, key=lambda x: x[0])
        opens = [bar[1] for bar in ohlc_sorted]
        highs = [bar[2] for bar in ohlc_sorted]
        lows = [bar[3] for bar in ohlc_sorted]
        closes = [bar[4] for bar in ohlc_sorted]

        vol_dict = {vt // 86400_000: vv for vt, vv in vol_sorted}
        volumes = []
        for bar in ohlc_sorted:
            dk = bar[0] // 86400_000
            vol = vol_dict.get(dk, 0)
            if vol == 0:
                for offset in [-1, 1, -2, 2]:
                    vol = vol_dict.get(dk + offset, 0)
                    if vol > 0:
                        break
            volumes.append(max(vol, 1.0))

    n = len(closes)
    i = n - 1
    c = closes[i]
    if c <= 0 or n < 15:
        return None

    mcap = coin_data.get("market_cap", 1e6) or 1e6
    ath = coin_data.get("ath", c * 2) or c * 2
    atl = coin_data.get("atl", c * 0.01) or c * 0.01
    pair = coin_data.get("pair", "")
    symbol = coin_data.get("symbol", pair.replace("USDT", ""))

    rsi_vals = compute_rsi(closes, 14)
    bb_widths, bb_pctbs = compute_bollinger(closes, min(20, n), 2)
    obv_vals = compute_obv(closes, volumes)

    # Use hourly lookback if 1h data, daily otherwise
    lb_24 = 24 if has_1h else 1
    lb_72 = 72 if has_1h else 3
    lb_168 = 168 if has_1h else 7

    # 1. vol_mcap_ratio
    vol_period = sum(volumes[max(0, i-lb_24+1):i+1])
    vol_mcap_ratio = vol_period / mcap if mcap > 0 else 0

    # 2. vol_change_24h
    avg_vol_base = sum(volumes[max(0, i-lb_168):max(0, i-lb_24)]) / max(lb_168 - lb_24, 1) * lb_24
    vol_change_24h = vol_period / avg_vol_base if avg_vol_base > 0 else 1.0

    # 3. vol_change_12h
    lb_12 = 12 if has_1h else 1
    v12a = sum(volumes[max(0, i-lb_12+1):i+1])
    v12b = sum(volumes[max(0, i-lb_24+1):max(0, i-lb_12+1)])
    vol_change_12h = v12a / v12b if v12b > 0 else 1.0

    # 4-6. Momentum
    c_7d = closes[max(0, i-lb_168)]
    c_3d = closes[max(0, i-lb_72)]
    c_1d = closes[max(0, i-lb_24)]
    pm7d = (c - c_7d) / c_7d * 100 if c_7d > 0 else 0
    pm3d = (c - c_3d) / c_3d * 100 if c_3d > 0 else 0
    pm1d = (c - c_1d) / c_1d * 100 if c_1d > 0 else 0

    # 7-8. RSI
    rsi_14 = rsi_vals[i]
    rsi_slope = rsi_vals[i] - rsi_vals[max(0, i-3)]

    # 9-10. Bollinger
    bb_width = bb_widths[i]
    bb_percentb = bb_pctbs[i]

    # 11. Consolidation range
    ranges = [(highs[j] - lows[j]) / closes[j] for j in range(max(0, i-lb_24+1), i+1) if closes[j] > 0]
    consolidation_range = sum(ranges) / len(ranges) if ranges else 0

    # 12. Consecutive green
    consec_green = 0
    for j in range(i, max(i-48, -1), -1):
        if closes[j] > opens[j]:
            consec_green += 1
        else:
            break

    # 13. Momentum ignition
    momentum_ignition = 0
    if consec_green >= 3:
        if all(volumes[i-k] > volumes[i-k-1] for k in range(min(3, i)) if i-k-1 >= 0):
            momentum_ignition = 1

    # 14. OBV divergence
    obv_trend = obv_vals[i] - obv_vals[max(0, i-lb_24)]
    price_trend = closes[i] - closes[max(0, i-lb_24)]
    obv_divergence = 1 if (obv_trend > 0 and price_trend < 0) or (obv_trend < 0 and price_trend > 0) else 0

    # 15-16. ATH/ATL
    dist_ath = (ath - c) / ath * 100 if ath > 0 else 0
    dist_atl = (c - atl) / atl * 100 if atl > 0 else 0

    # 17. Market cap tier
    mcap_tier = math.log10(max(mcap, 1)) / 12.0

    # 18. Price compression
    price_compression = 0
    if i >= 3:
        dr = [(highs[j] - lows[j]) / closes[j] for j in range(i-2, i+1) if closes[j] > 0]
        if len(dr) >= 3 and all(dr[k] < dr[k-1] for k in range(1, len(dr))):
            price_compression = 1

    # 19. Relative volume spike
    relative_volume_spike = 1 if vol_change_24h > 3.0 else 0

    # 20. Fear/greed proxy
    vol_dir = 1 if vol_change_24h > 1.2 else (-1 if vol_change_24h < 0.8 else 0)
    fear_greed_proxy = (rsi_14 / 100.0) * 0.6 + (vol_dir + 1) / 2 * 0.4

    # === New v3.0 features ===

    # 21-22. Yesterday gainer
    is_yg = 1 if pair in yesterday_gainers else 0
    yg_pct = yesterday_gainers.get(pair, {}).get("change_24h_pct", 0)

    # 23-24. Sector
    sector = get_sector(symbol) if HAS_DATA_FETCHER else "other"
    sector_mom = sector_perf.get(sector, 0)
    sector_rel = pm1d - sector_mom

    # 25. Hourly volatility
    hourly_vol = 0
    if has_1h and i >= 24:
        h_returns = [(closes[j] - closes[j-1]) / closes[j-1] for j in range(max(1, i-23), i+1) if closes[j-1] > 0]
        hourly_vol = np.std(h_returns) if len(h_returns) > 2 else 0
    else:
        hourly_vol = consolidation_range * 0.1

    # 26. Volume acceleration
    lb_6 = 6 if has_1h else 1
    v6r = sum(volumes[max(0, i-lb_6+1):i+1]) / lb_6
    v6p = sum(volumes[max(0, i-2*lb_6+1):max(0, i-lb_6+1)]) / lb_6 if i >= 2*lb_6 else v6r
    vol_accel = v6r / v6p if v6p > 0 else 1.0

    # 27. High-low range
    h24 = max(highs[max(0, i-lb_24+1):i+1])
    l24 = min(lows[max(0, i-lb_24+1):i+1])
    hl_range = (h24 - l24) / c if c > 0 else 0

    # 28. Green bar ratio
    green_count = sum(1 for j in range(max(0, i-lb_24+1), i+1) if closes[j] > opens[j])
    green_ratio = green_count / min(lb_24, i+1)

    # 29. Max hourly gain
    max_hgain = 0
    for j in range(max(1, i-lb_24+1), i+1):
        if closes[j-1] > 0:
            g = (closes[j] - closes[j-1]) / closes[j-1]
            if g > max_hgain:
                max_hgain = g

    # 30. Multi-day gainer
    multi_day = 0
    if i >= 3 * lb_24:
        d1 = (closes[i] - closes[i-lb_24]) / closes[i-lb_24] if closes[i-lb_24] > 0 else 0
        d2 = (closes[i-lb_24] - closes[i-2*lb_24]) / closes[i-2*lb_24] if closes[i-2*lb_24] > 0 else 0
        d3 = (closes[i-2*lb_24] - closes[i-3*lb_24]) / closes[i-3*lb_24] if closes[i-3*lb_24] > 0 else 0
        if d1 > 0.01 and d2 > 0.01 and d3 > 0.01:
            multi_day = 1

    return {
        "vol_mcap_ratio": round(vol_mcap_ratio, 6),
        "vol_change_24h": round(vol_change_24h, 4),
        "vol_change_12h": round(vol_change_12h, 4),
        "price_momentum_7d": round(pm7d, 4),
        "price_momentum_3d": round(pm3d, 4),
        "price_momentum_1d": round(pm1d, 4),
        "rsi_14": round(rsi_14, 2),
        "rsi_slope": round(rsi_slope, 2),
        "bb_width": round(bb_width, 6),
        "bb_percentb": round(bb_percentb, 4),
        "consolidation_range": round(consolidation_range, 6),
        "consecutive_green": consec_green,
        "momentum_ignition": momentum_ignition,
        "obv_divergence": obv_divergence,
        "distance_from_ath_pct": round(dist_ath, 2),
        "distance_from_atl_pct": round(min(dist_atl, 100000), 2),
        "mcap_tier": round(mcap_tier, 4),
        "price_compression": price_compression,
        "relative_volume_spike": relative_volume_spike,
        "fear_greed_proxy": round(fear_greed_proxy, 4),
        "is_yesterday_gainer": is_yg,
        "yesterday_gain_pct": round(yg_pct, 2),
        "sector_momentum": round(sector_mom, 4),
        "sector_relative_strength": round(sector_rel, 4),
        "hourly_volatility": round(hourly_vol, 6),
        "volume_acceleration": round(vol_accel, 4),
        "high_low_range_24h": round(hl_range, 6),
        "green_bar_ratio_24h": round(green_ratio, 4),
        "max_hourly_gain_24h": round(max_hgain * 100, 4),
        "multi_day_gainer": multi_day,
    }


# ═══════════════════════════════════════════════════════════════════════════
#  PREDICTION & PICK GENERATION
# ═══════════════════════════════════════════════════════════════════════════

def predict_coins(coins_with_features, rf, xgb_model, scaler, weights, model_meta):
    """Run ensemble prediction on all coins.
    Handles both 20-feature (v2) and 30-feature (v3) models gracefully."""
    results = []
    model_features = model_meta.get("feature_names", FEATURE_COLS)

    for item in coins_with_features:
        features = item["features"]
        # Use feature list from the model, not the scanner — handles version mismatch
        feature_vec = np.array([[features.get(col, 0) for col in model_features]])
        feature_vec = np.nan_to_num(feature_vec, nan=0.0, posinf=1e6, neginf=-1e6)
        feature_scaled = scaler.transform(feature_vec)

        rf_proba = rf.predict_proba(feature_scaled)[0][1]

        if xgb_model is not None:
            xgb_proba = xgb_model.predict_proba(feature_scaled)[0][1]
            ensemble_proba = weights.get("rf", 0.45) * rf_proba + weights.get("xgb", 0.55) * xgb_proba
        else:
            xgb_proba = None
            ensemble_proba = rf_proba

        results.append({
            "coin_id": item.get("coin_id", item.get("pair", "")),
            "pair": item.get("pair", ""),
            "symbol": item["symbol"],
            "name": item.get("name", item["symbol"]),
            "current_price": item["current_price"],
            "market_cap": item.get("market_cap", 0),
            "pump_probability": round(float(ensemble_proba), 4),
            "rf_probability": round(float(rf_proba), 4),
            "xgb_probability": round(float(xgb_proba), 4) if xgb_proba is not None else None,
            "features": features,
            "source": item.get("source", "unknown"),
        })

    results.sort(key=lambda x: x["pump_probability"], reverse=True)
    return results


def _check_btc_trend():
    """v1.4: Check BTC trend using multiple timeframes (4h, 12h, EMA).
    Returns ('bearish', reason) or ('bullish', None).
    Tries Binance first, falls back to OKX."""
    try:
        klines_raw = _fetch_binance_klines("BTCUSDT", "1h", 50)
        if not klines_raw:
            return "unknown", None
        closes = [bar[4] for bar in klines_raw]
        if len(closes) < 50:
            return "unknown", None

        current = closes[-1]
        price_4h_ago = closes[-4] if len(closes) >= 4 else current
        price_12h_ago = closes[-12] if len(closes) >= 12 else current

        # EMA20 and EMA50
        ema20 = sum(closes[-20:]) / 20
        ema50 = sum(closes[-50:]) / 50

        chg_4h = (current - price_4h_ago) / price_4h_ago
        chg_12h = (current - price_12h_ago) / price_12h_ago

        # v1.4: OR logic — any single bearish signal blocks BUY
        if chg_4h < -0.003:  # 0.3% drop in 4h
            return "bearish", f"BTC -4h: {chg_4h:.2%}"
        if chg_12h < -0.005:  # 0.5% drop in 12h
            return "bearish", f"BTC -12h: {chg_12h:.2%}"
        if current < ema20 and current < ema50:
            return "bearish", f"BTC below EMA20({ema20:.0f}) & EMA50({ema50:.0f})"

        return "bullish", None
    except Exception:
        return "unknown", None


def generate_picks(ranked_coins, threshold=0.5, max_picks=10, regime_info=None):
    """Generate TP/SL picks from top-ranked coins.
    v1.4: Asymmetric BUY/SELL thresholds, BTC trend filter, per-symbol dedup,
          min SL distance 0.8%."""
    picks = []
    now = datetime.now(timezone.utc)
    seen_symbols = set()  # v1.4: per-symbol dedup (max 1 position per coin)

    if regime_info:
        max_picks = min(max_picks, regime_info.get("max_picks", max_picks))

    # v1.5: BTC trend check — mild penalty in bearish (was +0.05, now +0.01)
    btc_trend, btc_reason = _check_btc_trend()
    if btc_trend == "bearish":
        print(f"[v1.5] BTC BEARISH ({btc_reason}) — BUY threshold nudged +0.01")

    # v1.5: Asymmetric threshold — BUY needs slightly higher confidence
    buy_threshold = threshold + BUY_THRESHOLD_BOOST
    sell_threshold = max(threshold - SELL_THRESHOLD_DISCOUNT, 0.15)
    if btc_trend == "bearish":
        buy_threshold += 0.01  # v1.5: mild penalty (was 0.05)

    candidates = [c for c in ranked_coins if c["pump_probability"] >= sell_threshold]

    # v1.5: Relative ranking fallback — if nothing passes buy_threshold,
    # pick top RELATIVE_RANKING_MAX coins above RELATIVE_RANKING_FLOOR
    if not candidates:
        fallback = [c for c in ranked_coins if c["pump_probability"] >= RELATIVE_RANKING_FLOOR]
        fallback.sort(key=lambda x: x["pump_probability"], reverse=True)
        candidates = fallback[:RELATIVE_RANKING_MAX]
        if candidates:
            print(f"[v1.5] RELATIVE RANKING: {len(candidates)} picks above floor {RELATIVE_RANKING_FLOOR}")
            buy_threshold = RELATIVE_RANKING_FLOOR  # Use floor as effective threshold
        else:
            return []

    all_probs = [c["pump_probability"] for c in ranked_coins]
    p95 = np.percentile(all_probs, 95) if len(all_probs) > 10 else 0.7
    p80 = np.percentile(all_probs, 80) if len(all_probs) > 10 else 0.6
    p60 = np.percentile(all_probs, 60) if len(all_probs) > 10 else 0.5

    for coin in candidates[:max_picks * 2]:  # Check more candidates to allow filtering
        if len(picks) >= max_picks:
            break

        price = coin["current_price"]
        if price <= 0:
            continue

        prob = coin["pump_probability"]
        symbol = coin["symbol"]

        # v1.4: Per-symbol dedup
        if symbol in seen_symbols:
            continue

        # v1.4: For BUY signals, apply stricter threshold
        # (Note: this scanner generates BUY picks — pump probability)
        if prob < buy_threshold:
            continue

        # v1.4: SL distance min 0.8% — prevent gap-through on volatile assets
        volatility = coin["features"].get("hourly_volatility", 0.02)
        sl_pct = max(0.05, MIN_SL_DISTANCE_PCT * 6, volatility * 3)  # At least 4.8%, or 3x hourly vol
        sl_price = round(price * (1 - sl_pct), 8)

        tp1_price = round(price * 1.03, 8)  # v3: 3% TP1
        tp2_price = round(price * 1.08, 8)  # 8% TP2

        seen_symbols.add(symbol)

        prob = coin["pump_probability"]
        if prob >= p95:
            confidence = "VERY HIGH"
        elif prob >= p80:
            confidence = "HIGH"
        elif prob >= p60:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        signals = []
        f = coin["features"]
        if f.get("momentum_ignition", 0) == 1:
            signals.append("MOMENTUM_IGNITION")
        if f.get("vol_change_24h", 0) > 2.0:
            signals.append(f"VOL_SPIKE ({f['vol_change_24h']:.1f}x)")
        if f.get("price_compression", 0) == 1:
            signals.append("COMPRESSION_BREAKOUT")
        if f.get("obv_divergence", 0) == 1:
            signals.append("OBV_DIVERGENCE")
        if f.get("consecutive_green", 0) >= 3:
            signals.append(f"GREEN_STREAK ({f['consecutive_green']})")
        if f.get("is_yesterday_gainer", 0) == 1:
            signals.append(f"YESTERDAY_GAINER (+{f.get('yesterday_gain_pct', 0):.1f}%)")
        if f.get("multi_day_gainer", 0) == 1:
            signals.append("MULTI_DAY_MOMENTUM")
        if f.get("rsi_14", 50) < 30:
            signals.append("OVERSOLD")
        if f.get("relative_volume_spike", 0) == 1:
            signals.append("EXTREME_VOLUME")

        feature_snapshot = {col: float(coin["features"].get(col, 0)) for col in FEATURE_COLS}

        pick = {
            "pick_id": f"claude_{coin['symbol'].lower()}_{now.strftime('%Y%m%d_%H%M')}",
            "coin_id": coin.get("coin_id", ""),
            "pair": coin.get("pair", f"{coin['symbol']}USDT"),
            "symbol": coin["symbol"],
            "name": coin["name"],
            "entry_price": price,
            "tp1_price": tp1_price, "tp1_pct": 3.0,
            "tp2_price": tp2_price, "tp2_pct": 8.0,
            "sl_price": sl_price, "sl_pct": -5.0,
            "time_exit_bars": 48, "bar_size": "1H",
            "pump_probability": prob,
            "confidence": confidence,
            "signals": signals,
            "features": feature_snapshot,
            "market_cap": coin.get("market_cap", 0),
            "entry_time": now.isoformat(),
            "expiry_time": (now + timedelta(hours=48)).isoformat(),
            "status": "ACTIVE",
            "tp1_hit": False, "tp2_hit": False, "sl_hit": False,
            "exit_price": None, "exit_time": None, "exit_reason": None,
            "pnl_pct": None,
            "metric_type": "FORWARD",
            "source": coin.get("source", "unknown"),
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
    if not DISCORD_WEBHOOK_URL:
        print("[DISCORD] No webhook URL configured — skipping alert")
        return

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    embed_fields = []
    for pick in picks[:8]:
        signals_str = " | ".join(pick["signals"][:3]) if pick["signals"] else "ML Signal"
        embed_fields.append({
            "name": f"{pick['symbol']} — {pick['confidence']} ({pick['pump_probability']:.0%})",
            "value": (
                f"Entry: {_fmt_price(pick['entry_price'])}\n"
                f"TP1: {_fmt_price(pick['tp1_price'])} (+3%)\n"
                f"TP2: {_fmt_price(pick['tp2_price'])} (+8%)\n"
                f"SL: {_fmt_price(pick['sl_price'])} (-5%)\n"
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
            "title": f"Top Gainer Predictions v3.0 — {now}",
            "description": (
                f"Scanned {scan_summary['coins_scanned']} coins | "
                f"{scan_summary['coins_with_features']} analyzed | "
                f"{len(picks)} picks{regime_str}\n"
                f"Data: {scan_summary.get('data_source', 'multi-exchange')}\n\n"
                f"[**View Full Dashboard**]({DASHBOARD_URL})"
            ),
            "color": 0x00ff88,
            "fields": embed_fields,
            "footer": {"text": "CLAUDE CODE ML v3.0 | 30 features | Binance+failover | Not financial advice"},
        }],
    }

    status_file = TRACKER_DIR / "dashboard_status.json"
    try:
        status_data = {
            "status": "idle",
            "message": f"Last scan: {len(picks)} new picks at {now}",
            "eta_seconds": 0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "triggered_by": "live_scanner_v3",
            "active_picks": len(picks),
        }
        with open(status_file, "w") as sf:
            json.dump(status_data, sf, indent=2)
    except Exception:
        pass

    try:
        r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        if r.status_code in (200, 204):
            print(f"[DISCORD] Alert sent ({len(picks)} picks)")
        else:
            print(f"[DISCORD] Alert failed: {r.status_code}")
    except Exception as e:
        print(f"[DISCORD] Error: {e}")


# ═══════════════════════════════════════════════════════════════════════════
#  THRESHOLD
# ═══════════════════════════════════════════════════════════════════════════

def get_adaptive_threshold():
    if ADAPTIVE_THRESHOLD_FILE.exists():
        try:
            with open(ADAPTIVE_THRESHOLD_FILE) as f:
                data = json.load(f)
            t = data.get("threshold", DEFAULT_THRESHOLD)
            print(f"[THRESHOLD] Adaptive: {t:.2f}")
            return t
        except Exception:
            pass
    return DEFAULT_THRESHOLD


def update_adaptive_threshold(resolved_picks):
    """v1.5: Rebalanced adaptive threshold — floor 0.15, ceiling 0.45, gentler steps."""
    if len(resolved_picks) < 5:
        return
    recent = resolved_picks[-30:]
    wins = sum(1 for p in recent if (p.get("pnl_pct") or 0) > 0)
    wr = wins / len(recent) if recent else 0
    current = get_adaptive_threshold()

    # v1.5: Gentler adjustments, realistic floor/ceiling for weak model
    if wr < 0.30 and current < 0.45:
        new_t = min(current + 0.02, 0.45)  # Ceiling 0.45 (was 0.75)
        reason = f"WR {wr:.0%} too low — tightening"
    elif wr > 0.45 and current > 0.15:
        new_t = max(current - 0.02, 0.15)  # Floor 0.15 (was 0.45)
        reason = f"WR {wr:.0%} strong — relaxing"
    else:
        return

    data = {
        "threshold": round(new_t, 3), "previous": round(current, 3),
        "win_rate": round(wr, 3), "sample_size": len(recent),
        "reason": reason, "updated_at": datetime.now(timezone.utc).isoformat(),
        "version": "v1.4",
    }
    with open(ADAPTIVE_THRESHOLD_FILE, "w") as f:
        json.dump(data, f, indent=2)
    print(f"[THRESHOLD] {current:.2f} -> {new_t:.2f} ({reason})")


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN SCAN LOOP
# ═══════════════════════════════════════════════════════════════════════════

def run_scan(top_n=200, threshold=None, max_picks=10, send_alerts=True, kline_bars=168):
    """Execute one full scan cycle."""
    if LOCK_FILE.exists():
        try:
            with open(LOCK_FILE, 'r') as f:
                lock_data = json.load(f)
            if time.time() - lock_data.get('timestamp', 0) < 300:
                print(f"[LOCK] Refresh in progress, skipping scan")
                return []
        except Exception:
            pass

    try:
        with open(LOCK_FILE, 'w') as f:
            json.dump({'timestamp': time.time(), 'triggered_by': 'auto_scan'}, f)
    except Exception:
        pass

    if threshold is None:
        threshold = get_adaptive_threshold()

    print("\n" + "=" * 70)
    print("  CLAUDE CODE — Live Crypto Gainer Scanner v3.1 (v1.4 fixes)")
    print("  Binance primary + 30 features + asymmetric thresholds + BTC filter")
    print("=" * 70)
    print(f"  Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Coins: top {top_n} | Threshold: {threshold:.2f} | Max picks: {max_picks}")
    print(f"  Data fetcher: {'multi-source' if HAS_DATA_FETCHER else 'CoinGecko legacy'}")

    t0 = time.time()

    # Load models
    rf, xgb_model, scaler, weights, model_meta = load_models()

    # Regime detection
    regime_info = None
    fg_val = None
    # F&G failover: alternative.me → CoinGecko BTC proxy
    try:
        fg_resp = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10)
        if fg_resp.ok:
            fg_val = int(fg_resp.json().get("data", [{}])[0].get("value", 50))
    except Exception:
        pass
    if fg_val is None:
        try:
            cg_resp = requests.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={"ids": "bitcoin", "vs_currencies": "usd", "include_24hr_change": "true"},
                timeout=8,
            )
            if cg_resp.ok:
                change = float(cg_resp.json()["bitcoin"]["usd_24h_change"])
                fg_val = int(max(5, min(95, 50 + change * 4)))
                print(f"[REGIME] F&G fallback via CoinGecko BTC proxy: {fg_val}")
        except Exception:
            pass
    if fg_val is None:
        fg_val = 50
        print("[REGIME] F&G all sources failed, using neutral default 50")
    try:
        regime_key = get_regime_from_fg(fg_val)
        regime_data = REGIME_SIZING[regime_key]
        regime_info = {
            "regime": regime_key, "fear_greed": fg_val,
            "kelly_mult": regime_data["kelly_mult"],
            "max_picks": regime_data["max_picks"],
            "label": regime_data["label"],
        }
        print(f"[REGIME] F&G={fg_val} -> {regime_data['label']}")
    except Exception as e:
        print(f"[REGIME] Regime setup failed ({e})")

    # Fetch data (v3: multi-source)
    data_source = "unknown"
    coins_data = {}
    yesterday_gainers = {}
    sector_perf = {}

    if HAS_DATA_FETCHER:
        print("\n[SCAN] Fetching data (Binance primary + failover)...")
        coins_data = fetch_all(num_coins=top_n, kline_bars=kline_bars, enrich_mcap=True)
        yesterday_gainers = fetch_yesterday_top_gainers(top_n=30)
        sector_perf = get_sector_performance()
        if coins_data:
            sample = next(iter(coins_data.values()))
            data_source = sample.get("source", "multi-source")

    if not coins_data or len(coins_data) < 10:
        # Legacy fallback
        print("[SCAN] Falling back to CoinGecko...")
        data_source = "coingecko_legacy"
        coins_data = _fetch_coingecko_legacy(top_n)

    print(f"[SCAN] Got {len(coins_data)} coins from {data_source}")

    # Compute features
    print(f"\n[SCAN] Computing 30 features for {len(coins_data)} coins...")
    coins_with_features = []

    for idx, (pair, coin) in enumerate(coins_data.items()):
        symbol = coin.get("symbol", pair.replace("USDT", ""))

        features = compute_features_live(coin, yesterday_gainers, sector_perf)
        if features:
            coins_with_features.append({
                "pair": pair,
                "coin_id": coin.get("coin_id", pair),
                "symbol": symbol,
                "name": coin.get("name", symbol),
                "current_price": coin.get("current_price", 0),
                "market_cap": coin.get("market_cap", 0),
                "features": features,
                "source": coin.get("source", data_source),
            })

        if (idx + 1) % 50 == 0:
            print(f"  [{idx+1}/{len(coins_data)}] {len(coins_with_features)} with valid features")

    print(f"\n[SCAN] Features computed for {len(coins_with_features)} coins")

    if not coins_with_features:
        print("[ERROR] No coins with valid features")
        _release_lock()
        return []

    # Predict
    print("\n[PREDICT] Running ensemble predictions...")
    ranked = predict_coins(coins_with_features, rf, xgb_model, scaler, weights, model_meta)

    # Print top 20
    print("\n  " + "-" * 75)
    print(f"  {'#':>3} {'Symbol':<8} {'Name':<18} {'Price':>12} {'P(gain)':>8} {'Src':>6} {'Signals'}")
    print("  " + "-" * 75)
    for idx, coin in enumerate(ranked[:20]):
        sig_count = sum([
            coin["features"].get("momentum_ignition", 0),
            1 if coin["features"].get("vol_change_24h", 0) > 2.0 else 0,
            coin["features"].get("price_compression", 0),
            coin["features"].get("is_yesterday_gainer", 0),
            coin["features"].get("multi_day_gainer", 0),
        ])
        marker = " ***" if coin["pump_probability"] >= threshold else ""
        src = coin.get("source", "?")[:6]
        print(f"  {idx+1:>3} {coin['symbol']:<8} {coin['name'][:18]:<18} ${coin['current_price']:>10.6f} {coin['pump_probability']:>7.1%} {src:>6} {sig_count}sig{marker}")

    # Generate picks
    picks = generate_picks(ranked, threshold=threshold, max_picks=max_picks, regime_info=regime_info)

    # Merge with existing
    existing_picks = []
    if LIVE_PICKS_FILE.exists():
        with open(LIVE_PICKS_FILE) as f:
            existing_data = json.load(f)
            existing_picks = existing_data.get("picks", [])

    active_symbols = {p["symbol"] for p in existing_picks if p.get("status") == "ACTIVE"}
    new_picks = [p for p in picks if p["symbol"] not in active_symbols]
    all_picks = existing_picks + new_picks

    picks_data = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "scanner_version": "3.1.0-v1.4",
        "total_active": sum(1 for p in all_picks if p.get("status") == "ACTIVE"),
        "total_resolved": sum(1 for p in all_picks if p.get("status") != "ACTIVE"),
        "picks": all_picks,
    }
    with open(LIVE_PICKS_FILE, "w") as f:
        json.dump(picks_data, f, indent=2)
    print(f"\n[PICKS] {len(new_picks)} new picks ({len(all_picks)} total)")

    _release_lock()

    elapsed = time.time() - t0
    scan_summary = {
        "scan_time": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(elapsed, 1),
        "coins_scanned": len(coins_data),
        "coins_with_features": len(coins_with_features),
        "picks_generated": len(new_picks),
        "threshold": threshold,
        "top_coin": ranked[0]["symbol"] if ranked else None,
        "top_probability": ranked[0]["pump_probability"] if ranked else 0,
        "regime": regime_info.get("regime", "unknown") if regime_info else "unknown",
        "fear_greed": regime_info.get("fear_greed", 50) if regime_info else 50,
        "data_source": data_source,
        "scanner_version": "3.1.0-v1.4",
    }

    scan_log = []
    if SCAN_LOG_FILE.exists():
        with open(SCAN_LOG_FILE) as f:
            scan_log = json.load(f)
    scan_log.append(scan_summary)
    scan_log = scan_log[-200:]
    with open(SCAN_LOG_FILE, "w") as f:
        json.dump(scan_log, f, indent=2)

    if send_alerts and new_picks:
        send_discord_alert(new_picks, scan_summary)

    print(f"\n[DONE] Scan complete in {elapsed:.1f}s")
    for p in new_picks:
        print(f"    {p['symbol']:>8} | {p['confidence']:>10} | P={p['pump_probability']:.1%} | "
              f"Entry=${p['entry_price']:.6f} | TP1=${p['tp1_price']:.6f} | SL=${p['sl_price']:.6f}")

    return new_picks


def _release_lock():
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
    except Exception:
        pass


def _fetch_binance_klines(symbol, interval="1h", limit=168):
    """Fetch klines from Binance, with OKX fallback, then shared multi-source failover."""
    try:
        r = requests.get(
            f"{BINANCE_BASE}/klines",
            params={"symbol": symbol, "interval": interval, "limit": limit},
            timeout=10,
        )
        if r.ok:
            data = r.json()
            return [[int(k[0]), float(k[1]), float(k[2]), float(k[3]),
                      float(k[4]), float(k[5])] for k in data]
        elif r.status_code in (451, 403):
            result = _fetch_okx_klines_raw(symbol, interval, limit)
            if result:
                return result
            # OKX also failed — try shared multi-source failover
            if _HAS_SHARED_FETCHER:
                return _shared_fetch_klines(symbol, interval, limit)
            return []
    except Exception as e:
        if "451" in str(e) or "403" in str(e):
            result = _fetch_okx_klines_raw(symbol, interval, limit)
            if result:
                return result
            if _HAS_SHARED_FETCHER:
                return _shared_fetch_klines(symbol, interval, limit)
            return []
    # Binance failed for non-geo-block reason — try shared failover
    if _HAS_SHARED_FETCHER:
        return _shared_fetch_klines(symbol, interval, limit)
    return []


_OKX_INTERVAL_MAP = {
    "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
    "1h": "1H", "4h": "4H", "1d": "1D",
}


def _fetch_okx_klines_raw(symbol, interval="1h", limit=168):
    """Fetch klines from OKX as fallback when Binance is geo-blocked."""
    if symbol.endswith("USDT"):
        okx_inst = symbol[:-4] + "-USDT"
    else:
        return []
    okx_bar = _OKX_INTERVAL_MAP.get(interval, interval)
    try:
        r = requests.get(
            "https://www.okx.com/api/v5/market/candles",
            params={"instId": okx_inst, "bar": okx_bar, "limit": str(min(limit, 300))},
            timeout=10,
        )
        if r.ok:
            candles = r.json().get("data", [])
            # OKX returns newest first, reverse it
            candles = list(reversed(candles))
            return [[int(c[0]), float(c[1]), float(c[2]), float(c[3]),
                      float(c[4]), float(c[5])] for c in candles]
    except Exception:
        pass
    return []


def _sparkline_to_ohlcv(sparkline_prices, current_price=0, volume_24h=0):
    """Convert CoinGecko sparkline (hourly closes for 7 days) into synthetic OHLCV bars.

    Sparkline gives ~168 hourly close prices. We synthesize O/H/L from adjacent closes
    and distribute volume evenly. This is approximate but sufficient for feature computation.
    """
    if not sparkline_prices or len(sparkline_prices) < 24:
        return []

    bars = []
    avg_vol = max(volume_24h / 24, 1.0)  # rough hourly volume estimate
    now_ms = int(time.time() * 1000)
    n = len(sparkline_prices)

    for i in range(n):
        close = sparkline_prices[i]
        if close is None or close <= 0:
            continue
        # Synthesize OHLC from close prices
        prev_close = sparkline_prices[i - 1] if i > 0 and sparkline_prices[i - 1] else close
        open_price = prev_close
        high = max(open_price, close) * 1.002  # small synthetic wick
        low = min(open_price, close) * 0.998
        ts = now_ms - (n - i) * 3600_000  # approximate timestamp
        bars.append([ts, open_price, high, low, close, avg_vol])

    return bars


def _fetch_coingecko_legacy(num_coins=200):
    """Legacy CoinGecko fallback for when data_fetcher is unavailable.
    Uses CoinGecko for coin list + metadata, then Binance for 1h klines.
    Falls back to CoinGecko sparkline data when exchange klines unavailable.
    """
    all_coins = []
    pages = max(1, num_coins // 100)
    for page in range(1, pages + 1):
        params = {
            "vs_currency": "usd", "order": "market_cap_desc",
            "per_page": 100, "page": page, "sparkline": "true",
            "price_change_percentage": "1h,24h,7d",
        }
        try:
            r = requests.get(CG_MARKETS, params=params, headers=CG_HEADERS, timeout=30)
            if r.ok:
                resp = r.json()
                if isinstance(resp, list):
                    all_coins.extend(resp)
                else:
                    print(f"[WARN] CoinGecko page {page} returned non-list: {type(resp).__name__}")
            else:
                print(f"[WARN] CoinGecko page {page} HTTP {r.status_code}")
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            print(f"[WARN] CoinGecko page {page} error: {e}")
            time.sleep(RATE_LIMIT_DELAY)

    print(f"[SCAN] CoinGecko returned {len(all_coins)} coins")

    # Detect if Binance is geo-blocked by testing one known pair first
    binance_blocked = False
    try:
        test_r = requests.get(
            f"{BINANCE_BASE}/klines",
            params={"symbol": "BTCUSDT", "interval": "1h", "limit": 5},
            timeout=10,
        )
        if test_r.status_code in (451, 403):
            print("[SCAN] Binance geo-blocked (451/403), will use OKX + sparkline fallback")
            binance_blocked = True
        elif not test_r.ok:
            print(f"[SCAN] Binance test returned HTTP {test_r.status_code}")
    except Exception as e:
        print(f"[SCAN] Binance unreachable: {e}")
        binance_blocked = True

    results = {}
    fetched_klines = 0
    sparkline_used = 0
    failed_klines = 0

    for coin in all_coins:
        sym = coin.get("symbol", "").upper()
        pair = f"{sym}USDT"

        # Skip stablecoins — they won't have meaningful price action
        if sym in ("USDT", "USDC", "DAI", "BUSD", "TUSD", "USDP", "FDUSD", "PYUSD"):
            continue

        # Fetch 1h klines from Binance/OKX/shared failover
        ohlcv_1h = []
        if not binance_blocked:
            ohlcv_1h = _fetch_binance_klines(pair, "1h", 168)
        else:
            # Go straight to OKX when Binance is blocked
            ohlcv_1h = _fetch_okx_klines_raw(pair, "1h", 168)
            # OKX failed — try shared multi-source failover (includes Kraken, CryptoCompare, etc.)
            if (not ohlcv_1h or len(ohlcv_1h) < 24) and _HAS_SHARED_FETCHER:
                ohlcv_1h = _shared_fetch_klines(pair, "1h", 168)

        if ohlcv_1h and len(ohlcv_1h) >= 24:
            fetched_klines += 1
        else:
            # Fallback: synthesize OHLCV from CoinGecko sparkline data
            sparkline = coin.get("sparkline_in_7d", {}).get("price", [])
            if sparkline and len(sparkline) >= 24:
                ohlcv_1h = _sparkline_to_ohlcv(
                    sparkline,
                    current_price=coin.get("current_price", 0) or 0,
                    volume_24h=coin.get("total_volume", 0) or 0,
                )
                if ohlcv_1h and len(ohlcv_1h) >= 24:
                    sparkline_used += 1
                else:
                    failed_klines += 1
                    print(f"  [WARN] ALL data sources failed for {pair} (exchange + sparkline insufficient)")
            else:
                failed_klines += 1
                print(f"  [WARN] ALL data sources failed for {pair} (no klines, no sparkline)")

        results[pair] = {
            "pair": pair, "symbol": sym,
            "coin_id": coin.get("id", ""),
            "name": coin.get("name", ""),
            "current_price": coin.get("current_price", 0) or 0,
            "market_cap": coin.get("market_cap", 0) or 0,
            "volume_24h": coin.get("total_volume", 0) or 0,
            "change_24h_pct": coin.get("price_change_percentage_24h", 0) or 0,
            "high_24h": coin.get("high_24h", 0) or 0,
            "low_24h": coin.get("low_24h", 0) or 0,
            "ath": coin.get("ath", 0) or 0,
            "atl": coin.get("atl", 0) or 0,
            "ohlcv_1h": ohlcv_1h,
            "source": "coingecko_legacy+binance" if fetched_klines > 0 else "coingecko_sparkline",
        }

    print(f"[SCAN] Klines: {fetched_klines} exchange, {sparkline_used} sparkline, {failed_klines} failed (of {len(all_coins)} coins)")
    return results


def main():
    parser = argparse.ArgumentParser(description="CLAUDE CODE — Live Crypto Gainer Scanner v3.0")
    parser.add_argument("--top", type=int, default=200, help="Number of coins to scan")
    parser.add_argument("--threshold", type=float, default=None, help="Min probability threshold")
    parser.add_argument("--max-picks", type=int, default=10, help="Max picks per scan")
    parser.add_argument("--no-discord", action="store_true", help="Disable Discord alerts")
    parser.add_argument("--kline-bars", type=int, default=168, help="1h kline bars to fetch (168=7d)")
    parser.add_argument("--loop", action="store_true", help="Run continuously (every 30 min)")
    args = parser.parse_args()

    if args.loop:
        print("[LOOP] Running continuous scan every 30 minutes...")
        while True:
            try:
                run_scan(
                    top_n=args.top, threshold=args.threshold,
                    max_picks=args.max_picks,
                    send_alerts=not args.no_discord,
                    kline_bars=args.kline_bars,
                )
            except Exception as e:
                print(f"[ERROR] Scan failed: {e}")
                _release_lock()
            print("\n[LOOP] Sleeping 30 minutes...")
            time.sleep(1800)
    else:
        run_scan(
            top_n=args.top, threshold=args.threshold,
            max_picks=args.max_picks,
            send_alerts=not args.no_discord,
            kline_bars=args.kline_bars,
        )


if __name__ == "__main__":
    main()
