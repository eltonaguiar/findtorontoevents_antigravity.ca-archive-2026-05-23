#!/usr/bin/env python3
"""
CLAUDE CODE — Crypto Top Gainer ML Training Pipeline v3.0
=========================================================
Trains an ensemble (RandomForest + XGBoost) on Binance 1h kline data
to predict which coins will gain >3% in the next 24 hours.

v3.0 Enhancements over v2.0:
- Binance 1h klines as primary data (with CoinGecko/OKX/Bybit failover)
- 30 features (was 20): added sector, yesterday-gainer momentum,
  multi-day streaks, VWAP proximity, hourly volatility
- Lowered gain threshold from 5% to 3% (more positive samples to learn from)
- Yesterday's top gainer continuation feature (62.5% hit rate from our data)
- Sector rotation detection (privacy > infra > defi > AI cycle)

Usage:
    python train_model.py [--synthetic] [--coins N] [--hours H]
"""

import os
import sys
import json
import time
import math
import random
import hashlib
import argparse
import warnings
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from scipy import stats as scipy_stats

from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, classification_report,
    confusion_matrix, brier_score_loss
)
import joblib

try:
    import xgboost as xgb
    HAS_XGB = True
except ImportError:
    HAS_XGB = False
    print("[WARN] xgboost not installed — will train RF-only ensemble")

try:
    from imblearn.combine import SMOTEENN
    from imblearn.over_sampling import SMOTE
    HAS_IMBLEARN = True
except ImportError:
    HAS_IMBLEARN = False
    print("[WARN] imbalanced-learn not installed — skipping SMOTE-ENN")

# Try to import multi-source data fetcher
try:
    from data_fetcher import (fetch_all, fetch_yesterday_top_gainers,
                              get_sector, get_sector_performance)
    HAS_DATA_FETCHER = True
except ImportError:
    HAS_DATA_FETCHER = False
    print("[WARN] data_fetcher.py not found — using CoinGecko-only mode")

warnings.filterwarnings("ignore", category=FutureWarning)

# ── Paths ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
TRACKER_DIR = BASE_DIR / "tracker"

DATA_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)
TRACKER_DIR.mkdir(parents=True, exist_ok=True)

RAW_CACHE = DATA_DIR / "raw_market_data.json"
FEATURE_CACHE = DATA_DIR / "feature_matrix.csv"
TRAINING_META = MODEL_DIR / "training_meta.json"

# ── CoinGecko endpoints (legacy fallback) ─────────────────────────────
CG_MARKETS = "https://api.coingecko.com/api/v3/coins/markets"
CG_OHLC = "https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc"
CG_MARKET_CHART = "https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
RATE_LIMIT_DELAY = 1.6

# ── Gain threshold ───────────────────────────────────────────────────────
# v1: >10% (1% positive rate). v2: >5% (3-5% positive rate).
# v3: >3% — gives ~8-12% positive rate, enough for ML to learn real patterns.
GAIN_THRESHOLD = 0.03

# ── Feature names (30 features — v3.0 adds 10 new) ──────────────────────
FEATURE_COLS = [
    # === Original 20 features ===
    "vol_mcap_ratio",           # 1  24h volume / market cap
    "vol_change_24h",           # 2  volume today / avg volume 7d
    "vol_change_12h",           # 3  short-window volume change proxy
    "price_momentum_7d",        # 4  7-day price change %
    "price_momentum_3d",        # 5  3-day price change %
    "price_momentum_1d",        # 6  1-day price change %
    "rsi_14",                   # 7  RSI(14) — 0-100 momentum gauge
    "rsi_slope",                # 8  RSI change over 3 bars
    "bb_width",                 # 9  Bollinger Band width (spread)
    "bb_percentb",              # 10 %B (where price sits in band)
    "consolidation_range",      # 11 (high-low)/close over recent bars
    "consecutive_green",        # 12 streak of green candles (up bars)
    "momentum_ignition",        # 13 3+ green w/ rising volume
    "obv_divergence",           # 14 volume vs price disagreement
    "distance_from_ath_pct",    # 15 % below all-time high
    "distance_from_atl_pct",    # 16 % above all-time low
    "mcap_tier",                # 17 log10(mcap) normalized 0-1
    "price_compression",        # 18 narrowing range (coiling spring)
    "relative_volume_spike",    # 19 any bar vol > 3x average
    "fear_greed_proxy",         # 20 composite sentiment proxy
    # === New v3.0 features ===
    "is_yesterday_gainer",      # 21 was this a top gainer yesterday? (62.5% continue)
    "yesterday_gain_pct",       # 22 how much did it gain yesterday?
    "sector_momentum",          # 23 avg 24h change of coins in same sector
    "sector_relative_strength", # 24 coin's change vs its sector average
    "hourly_volatility",        # 25 std dev of hourly returns (last 24h)
    "volume_acceleration",      # 26 last 6h avg vol / prior 6h avg vol
    "high_low_range_24h",       # 27 (24h high - 24h low) / current price
    "green_bar_ratio_24h",      # 28 % of last 24 hourly bars that were green
    "max_hourly_gain_24h",      # 29 biggest single-hour gain in last 24h
    "multi_day_gainer",         # 30 gained >1% each of last 3 days?
]


# ═══════════════════════════════════════════════════════════════════════════
#  DATA COLLECTION (v3.0 — Binance 1h primary, multi-source failover)
# ═══════════════════════════════════════════════════════════════════════════

def collect_real_data(num_coins=200, kline_hours=168):
    """Collect real market data. Binance primary, CoinGecko/OKX/Bybit fallback."""
    print("\n" + "=" * 70)
    print("  PHASE 1: DATA COLLECTION (Binance 1h + failover)")
    print("=" * 70)

    if RAW_CACHE.exists():
        age_hours = (time.time() - RAW_CACHE.stat().st_mtime) / 3600
        if age_hours < 4:
            print(f"  [CACHE] Using cached data ({age_hours:.1f}h old)")
            with open(RAW_CACHE, "r") as f:
                return json.load(f)

    if HAS_DATA_FETCHER:
        data = fetch_all(num_coins=num_coins, kline_bars=kline_hours, enrich_mcap=True)
        if data and len(data) >= 20:
            yesterday_gainers = fetch_yesterday_top_gainers(top_n=30)
            sector_perf = get_sector_performance()

            coins = []
            for pair, coin in data.items():
                sym = coin.get("symbol", pair.replace("USDT", ""))
                coins.append({
                    "pair": pair,
                    "symbol": sym,
                    "name": coin.get("name", sym),
                    "market_cap": coin.get("market_cap", 0),
                    "ath": coin.get("ath", 0),
                    "atl": coin.get("atl", 0),
                    "current_price": coin.get("current_price", 0),
                    "volume_24h": coin.get("volume_24h", 0),
                    "change_24h_pct": coin.get("change_24h_pct", 0),
                    "ohlcv_1h": coin.get("ohlcv_1h", []),
                    "source": coin.get("source", "unknown"),
                    "is_yesterday_gainer": pair in yesterday_gainers,
                    "yesterday_gain_pct": yesterday_gainers.get(pair, {}).get("change_24h_pct", 0),
                    "sector": get_sector(sym),
                    "sector_momentum": sector_perf.get(get_sector(sym), 0),
                })

            cache_data = {
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "num_coins": len(coins),
                "data_format": "v3_binance_1h",
                "coins": coins,
            }
            with open(RAW_CACHE, "w") as f:
                json.dump(cache_data, f)
            print(f"\n  Collected {len(coins)} coins (Binance 1h klines)")
            return cache_data

    # Legacy CoinGecko fallback
    print("  [FALLBACK] Using legacy CoinGecko data collection...")
    return _collect_coingecko_legacy(num_coins)


def _collect_coingecko_legacy(num_coins=200, ohlc_days=90):
    """Legacy CoinGecko data collection (v2.0 path)."""
    pages = max(1, num_coins // 100)
    all_coins = []
    for page in range(1, pages + 1):
        print(f"  [CG] Fetching markets page {page}/{pages}...")
        params = {
            "vs_currency": "usd", "order": "market_cap_desc",
            "per_page": 100, "page": page, "sparkline": "true",
            "price_change_percentage": "1h,24h,7d,14d,30d",
        }
        try:
            r = requests.get(CG_MARKETS, params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(60)
                r = requests.get(CG_MARKETS, params=params, timeout=30)
            r.raise_for_status()
            coins = r.json()
            if isinstance(coins, list):
                all_coins.extend(coins)
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            print(f"  [CG] Error: {e}")
            time.sleep(RATE_LIMIT_DELAY)

    if not all_coins:
        return None

    collected = []
    for i, coin in enumerate(all_coins[:num_coins]):
        coin_id = coin.get("id", "")
        symbol = coin.get("symbol", "").upper()
        print(f"  [{i+1}/{num_coins}] {symbol}...", end=" ", flush=True)

        try:
            r = requests.get(CG_OHLC.format(coin_id=coin_id),
                           params={"vs_currency": "usd", "days": ohlc_days}, timeout=30)
            ohlc = r.json() if r.ok else []
            time.sleep(RATE_LIMIT_DELAY)
        except Exception:
            ohlc = []

        try:
            r = requests.get(CG_MARKET_CHART.format(coin_id=coin_id),
                           params={"vs_currency": "usd", "days": ohlc_days}, timeout=30)
            chart = r.json() if r.ok else {}
            time.sleep(RATE_LIMIT_DELAY)
        except Exception:
            chart = {}

        if ohlc and chart:
            collected.append({
                "pair": f"{symbol}USDT", "symbol": symbol,
                "name": coin.get("name", ""),
                "market_cap": coin.get("market_cap", 0),
                "ath": coin.get("ath", 0), "atl": coin.get("atl", 0),
                "current_price": coin.get("current_price", 0),
                "ohlc": ohlc, "chart": chart,
                "ohlcv_1h": [], "source": "coingecko_legacy",
                "is_yesterday_gainer": False, "yesterday_gain_pct": 0,
                "sector": "other", "sector_momentum": 0,
            })
            print("OK")
        else:
            print("SKIP")

    if not collected:
        return None

    cache_data = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "num_coins": len(collected),
        "data_format": "v2_coingecko",
        "coins": collected,
    }
    with open(RAW_CACHE, "w") as f:
        json.dump(cache_data, f)
    return cache_data


# ═══════════════════════════════════════════════════════════════════════════
#  SYNTHETIC DATA GENERATION (fallback when no API data available)
# ═══════════════════════════════════════════════════════════════════════════

def generate_synthetic_data(num_coins=200, num_days=90):
    """Generate realistic synthetic OHLCV with injected pump patterns."""
    print("\n" + "=" * 70)
    print("  PHASE 1: SYNTHETIC DATA GENERATION (API fallback)")
    print("=" * 70)

    np.random.seed(42)
    random.seed(42)

    tiers = {
        "mega":   {"count": 10,  "mcap_range": (50e9, 800e9), "vol_pct": (0.02, 0.08), "price_range": (100, 70000)},
        "large":  {"count": 30,  "mcap_range": (5e9, 50e9),   "vol_pct": (0.03, 0.12), "price_range": (1, 500)},
        "mid":    {"count": 60,  "mcap_range": (500e6, 5e9),  "vol_pct": (0.05, 0.20), "price_range": (0.1, 50)},
        "small":  {"count": 60,  "mcap_range": (50e6, 500e6), "vol_pct": (0.08, 0.35), "price_range": (0.001, 5)},
        "micro":  {"count": 40,  "mcap_range": (5e6, 50e6),   "vol_pct": (0.10, 0.50), "price_range": (0.0001, 0.5)},
    }

    coins_data = []
    coin_idx = 0

    for tier_name, tier_cfg in tiers.items():
        for j in range(tier_cfg["count"]):
            if coin_idx >= num_coins:
                break

            coin_id = f"synth_{tier_name}_{j:03d}"
            symbol = f"S{tier_name[0].upper()}{j:03d}"
            mcap = np.random.uniform(*tier_cfg["mcap_range"])
            base_price = np.random.uniform(*tier_cfg["price_range"])
            vol_pct_range = tier_cfg["vol_pct"]
            ath_mult = np.random.uniform(2.0, 20.0)
            atl_mult = np.random.uniform(0.01, 0.3)

            prices, volumes, ohlc_list = [], [], []
            price = base_price
            base_volume = mcap * np.random.uniform(*vol_pct_range)

            has_pump = np.random.random() < 0.20
            pump_day = np.random.randint(num_days // 3, num_days - 5) if has_pump else -1
            pump_magnitude = np.random.uniform(0.03, 0.25) if has_pump else 0

            base_ts = int((datetime.now(timezone.utc) - timedelta(days=num_days)).timestamp() * 1000)

            for d in range(num_days):
                ts = base_ts + d * 86400_000
                daily_return = np.random.normal(0.001, 0.04)

                if has_pump and (pump_day - 5) <= d < pump_day:
                    daily_return = np.random.normal(0.0, 0.01)
                    vol_mult = 0.5
                elif has_pump and d == pump_day:
                    daily_return = pump_magnitude
                    vol_mult = np.random.uniform(3.0, 8.0)
                elif has_pump and pump_day < d <= pump_day + 2:
                    daily_return = np.random.uniform(0.02, pump_magnitude * 0.5)
                    vol_mult = np.random.uniform(1.5, 4.0)
                else:
                    vol_mult = np.random.uniform(0.6, 1.8)

                price *= (1 + daily_return)
                price = max(price, base_price * 0.01)

                o = price * (1 + np.random.normal(0, 0.005))
                h = price * (1 + abs(np.random.normal(0, 0.02)))
                l = price * (1 - abs(np.random.normal(0, 0.02)))
                c = price
                v = base_volume * vol_mult * np.random.uniform(0.7, 1.3)

                ohlc_list.append([ts, round(o, 8), round(h, 8), round(l, 8), round(c, 8)])
                prices.append([ts, round(c, 8)])
                volumes.append([ts, round(v, 2)])

            coins_data.append({
                "pair": f"{symbol}USDT", "symbol": symbol,
                "name": f"Synthetic {tier_name.title()} {j}",
                "market_cap": mcap,
                "ath": base_price * ath_mult, "atl": base_price * atl_mult,
                "current_price": price,
                "ohlc": ohlc_list,
                "chart": {"prices": prices, "total_volumes": volumes},
                "ohlcv_1h": [], "source": "synthetic",
                "is_yesterday_gainer": False, "yesterday_gain_pct": 0,
                "sector": "other", "sector_momentum": 0,
            })
            coin_idx += 1

    print(f"  Generated {len(coins_data)} synthetic coins")
    pump_count = sum(1 for c in coins_data if c.get("_has_pump"))
    print(f"  Injected pump patterns: {pump_count} coins")

    cache_data = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "num_coins": len(coins_data),
        "synthetic": True, "data_format": "synthetic",
        "coins": coins_data,
    }
    with open(RAW_CACHE, "w") as f:
        json.dump(cache_data, f)
    return cache_data


# ═══════════════════════════════════════════════════════════════════════════
#  FEATURE ENGINEERING (v3.0 — 30 features)
# ═══════════════════════════════════════════════════════════════════════════

def compute_rsi(closes, period=14):
    """Compute RSI (Relative Strength Index) for a series of closes.
    RSI measures momentum on a 0-100 scale. Below 30 = oversold, above 70 = overbought."""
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
    """Compute Bollinger Band width and %B.
    Bands show volatility — narrow bands = potential breakout coming."""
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
    """Compute On-Balance Volume — tracks if volume flows into or out of an asset."""
    obv = [0.0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i-1]:
            obv.append(obv[-1] + volumes[i])
        elif closes[i] < closes[i-1]:
            obv.append(obv[-1] - volumes[i])
        else:
            obv.append(obv[-1])
    return obv


def build_features_for_coin(coin_data):
    """Build feature matrix rows for a single coin.
    Auto-detects data format: Binance 1h klines (v3) or CoinGecko daily (v2)."""
    ohlcv_1h = coin_data.get("ohlcv_1h", [])
    if len(ohlcv_1h) >= 48:
        return _build_features_1h(coin_data)
    else:
        return _build_features_daily(coin_data)


def _build_features_1h(coin_data):
    """Build 30 features from Binance 1h klines (v3.0 primary path)."""
    bars = sorted(coin_data["ohlcv_1h"], key=lambda x: x[0])
    if len(bars) < 48:
        return []

    opens = [b[1] for b in bars]
    highs = [b[2] for b in bars]
    lows = [b[3] for b in bars]
    closes = [b[4] for b in bars]
    volumes = [b[5] for b in bars]
    timestamps = [b[0] for b in bars]

    n = len(closes)
    mcap = coin_data.get("market_cap", 1e6) or 1e6
    ath = coin_data.get("ath", 0) or (max(highs) * 1.5)
    atl = coin_data.get("atl", 0) or (min(lows) * 0.5 if min(lows) > 0 else 0.01)
    symbol = coin_data.get("symbol", "UNK")
    pair = coin_data.get("pair", f"{symbol}USDT")

    rsi_vals = compute_rsi(closes, 14)
    bb_widths, bb_pctbs = compute_bollinger(closes, 20, 2)
    obv_vals = compute_obv(closes, volumes)

    is_yesterday_gainer = 1 if coin_data.get("is_yesterday_gainer", False) else 0
    yesterday_gain_pct = coin_data.get("yesterday_gain_pct", 0) or 0
    sector_momentum = coin_data.get("sector_momentum", 0) or 0

    rows = []
    lookback = 48
    step = 24  # one prediction per day from hourly data

    for i in range(lookback, n - 24, step):
        c = closes[i]
        if c <= 0:
            continue

        # 1. vol_mcap_ratio
        vol_24h = sum(volumes[i-24:i])
        vol_mcap_ratio = vol_24h / mcap if mcap > 0 else 0

        # 2. vol_change_24h
        lb168 = min(168, i)
        avg_vol_7d = sum(volumes[max(0, i-lb168):i-24]) / max(lb168 - 24, 1) * 24
        vol_change_24h = vol_24h / avg_vol_7d if avg_vol_7d > 0 else 1.0

        # 3. vol_change_12h
        vol_12h_a = sum(volumes[i-12:i])
        vol_12h_b = sum(volumes[i-24:i-12])
        vol_change_12h = vol_12h_a / vol_12h_b if vol_12h_b > 0 else 1.0

        # 4-6. Price momentum
        c_7d = closes[max(0, i-168)]
        c_3d = closes[max(0, i-72)]
        c_1d = closes[max(0, i-24)]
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
        ranges_24 = [(highs[j] - lows[j]) / closes[j] for j in range(max(0, i-24), i+1) if closes[j] > 0]
        consolidation_range = sum(ranges_24) / len(ranges_24) if ranges_24 else 0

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
            vol_rising = all(volumes[i-k] > volumes[i-k-1] for k in range(min(3, i)) if i-k-1 >= 0)
            if vol_rising:
                momentum_ignition = 1

        # 14. OBV divergence
        obv_trend = obv_vals[i] - obv_vals[max(0, i-24)]
        price_trend = closes[i] - closes[max(0, i-24)]
        obv_divergence = 1 if (obv_trend > 0 and price_trend < 0) or (obv_trend < 0 and price_trend > 0) else 0

        # 15-16. ATH/ATL distance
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

        # === New v3.0 features (21-30) ===
        # 24. sector_relative_strength
        sector_rel = pm1d - sector_momentum

        # 25. hourly_volatility
        h_returns = [(closes[j] - closes[j-1]) / closes[j-1] for j in range(max(1, i-23), i+1) if closes[j-1] > 0]
        hourly_vol = np.std(h_returns) if len(h_returns) > 2 else 0

        # 26. volume_acceleration
        v6r = sum(volumes[max(0, i-6):i]) / 6 if i >= 6 else sum(volumes[:i+1]) / max(i+1, 1)
        v6p = sum(volumes[max(0, i-12):max(0, i-6)]) / 6 if i >= 12 else v6r
        vol_accel = v6r / v6p if v6p > 0 else 1.0

        # 27. high_low_range_24h
        h24 = max(highs[max(0, i-24):i+1])
        l24 = min(lows[max(0, i-24):i+1])
        hl_range = (h24 - l24) / c if c > 0 else 0

        # 28. green_bar_ratio_24h
        green_count = sum(1 for j in range(max(0, i-23), i+1) if closes[j] > opens[j])
        green_ratio = green_count / min(24, i+1)

        # 29. max_hourly_gain_24h
        max_hgain = 0
        for j in range(max(1, i-23), i+1):
            if closes[j-1] > 0:
                g = (closes[j] - closes[j-1]) / closes[j-1]
                if g > max_hgain:
                    max_hgain = g

        # 30. multi_day_gainer
        multi_day = 0
        if i >= 72:
            d1 = (closes[i] - closes[i-24]) / closes[i-24] if closes[i-24] > 0 else 0
            d2 = (closes[i-24] - closes[i-48]) / closes[i-48] if closes[i-48] > 0 else 0
            d3 = (closes[i-48] - closes[i-72]) / closes[i-72] if closes[i-72] > 0 else 0
            if d1 > 0.01 and d2 > 0.01 and d3 > 0.01:
                multi_day = 1

        # LABEL: gain >3% in next 24 hours?
        future_close = closes[min(i + 24, n - 1)]
        label = 1 if future_close > c * (1.0 + GAIN_THRESHOLD) else 0

        rows.append({
            "pair": pair, "symbol": symbol,
            "timestamp": timestamps[i], "close": c, "future_close": future_close,
            "vol_mcap_ratio": round(vol_mcap_ratio, 6),
            "vol_change_24h": round(vol_change_24h, 4),
            "vol_change_12h": round(vol_change_12h, 4),
            "price_momentum_7d": round(pm7d, 4),
            "price_momentum_3d": round(pm3d, 4),
            "price_momentum_1d": round(pm1d, 4),
            "rsi_14": round(rsi_14, 2), "rsi_slope": round(rsi_slope, 2),
            "bb_width": round(bb_width, 6), "bb_percentb": round(bb_percentb, 4),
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
            "is_yesterday_gainer": is_yesterday_gainer,
            "yesterday_gain_pct": round(yesterday_gain_pct, 2),
            "sector_momentum": round(sector_momentum, 4),
            "sector_relative_strength": round(sector_rel, 4),
            "hourly_volatility": round(hourly_vol, 6),
            "volume_acceleration": round(vol_accel, 4),
            "high_low_range_24h": round(hl_range, 6),
            "green_bar_ratio_24h": round(green_ratio, 4),
            "max_hourly_gain_24h": round(max_hgain * 100, 4),
            "multi_day_gainer": multi_day,
            "label": label,
        })

    return rows


def _build_features_daily(coin_data):
    """Legacy: build features from CoinGecko daily OHLC (v2.0 compat).
    New v3 features get sensible defaults when hourly data isn't available."""
    ohlc = coin_data.get("ohlc", [])
    chart = coin_data.get("chart", {})
    volumes_raw = chart.get("total_volumes", [])

    if len(ohlc) < 20 or len(volumes_raw) < 20:
        return []

    ohlc_sorted = sorted(ohlc, key=lambda x: x[0])
    vol_sorted = sorted(volumes_raw, key=lambda x: x[0])

    opens = [bar[1] for bar in ohlc_sorted]
    highs = [bar[2] for bar in ohlc_sorted]
    lows = [bar[3] for bar in ohlc_sorted]
    closes = [bar[4] for bar in ohlc_sorted]
    timestamps = [bar[0] for bar in ohlc_sorted]

    vol_dict = {}
    for vt, vv in vol_sorted:
        vol_dict[vt // 86400_000] = vv

    volumes = []
    for ts in timestamps:
        dk = ts // 86400_000
        vol = vol_dict.get(dk, 0)
        if vol == 0:
            for offset in [-1, 1, -2, 2]:
                vol = vol_dict.get(dk + offset, 0)
                if vol > 0:
                    break
        volumes.append(max(vol, 1.0))

    n = len(closes)
    if n < 20:
        return []

    rsi_vals = compute_rsi(closes, 14)
    bb_widths, bb_pctbs = compute_bollinger(closes, 20, 2)
    obv_vals = compute_obv(closes, volumes)

    mcap = coin_data.get("market_cap", 1e6)
    ath = coin_data.get("ath", closes[-1] * 2)
    atl = coin_data.get("atl", closes[-1] * 0.01)
    symbol = coin_data.get("symbol", "UNK")
    pair = coin_data.get("pair", f"{symbol}USDT")

    rows = []
    for i in range(14, n - 1):
        c = closes[i]
        if c <= 0:
            continue

        vol_mcap_ratio = volumes[i] / mcap if mcap > 0 else 0
        avg_vol_7d = sum(volumes[max(0, i-7):i]) / min(7, i) if i > 0 else volumes[i]
        vol_change_24h = volumes[i] / avg_vol_7d if avg_vol_7d > 0 else 1.0
        avg_vol_3d = sum(volumes[max(0, i-3):i]) / min(3, i) if i > 0 else volumes[i]
        vol_change_12h = volumes[i] / avg_vol_3d if avg_vol_3d > 0 else 1.0

        pm7d = (c - closes[i-7]) / closes[i-7] * 100 if closes[i-7] > 0 else 0
        pm3d = (c - closes[i-3]) / closes[i-3] * 100 if closes[i-3] > 0 else 0
        pm1d = (c - closes[i-1]) / closes[i-1] * 100 if closes[i-1] > 0 else 0

        rsi_14 = rsi_vals[i]
        rsi_slope = rsi_vals[i] - rsi_vals[max(0, i-3)]
        bb_width = bb_widths[i]
        bb_percentb = bb_pctbs[i]

        ranges = [(highs[j] - lows[j]) / closes[j] for j in range(max(0, i-4), i+1) if closes[j] > 0]
        consolidation_range = sum(ranges) / len(ranges) if ranges else 0

        consec_green = 0
        for j in range(i, max(i-10, -1), -1):
            if closes[j] > opens[j]:
                consec_green += 1
            else:
                break

        momentum_ignition = 0
        if consec_green >= 3:
            if all(volumes[i-k] > volumes[i-k-1] for k in range(min(3, i)) if i-k-1 >= 0):
                momentum_ignition = 1

        obv_trend = obv_vals[i] - obv_vals[max(0, i-7)]
        price_trend = closes[i] - closes[max(0, i-7)]
        obv_divergence = 1 if (obv_trend > 0 and price_trend < 0) or (obv_trend < 0 and price_trend > 0) else 0

        dist_ath = (ath - c) / ath * 100 if ath > 0 else 0
        dist_atl = (c - atl) / atl * 100 if atl > 0 else 0
        mcap_tier = math.log10(max(mcap, 1)) / 12.0

        price_compression = 0
        if i >= 3:
            dr = [(highs[j] - lows[j]) / closes[j] for j in range(i-2, i+1) if closes[j] > 0]
            if len(dr) >= 3 and all(dr[k] < dr[k-1] for k in range(1, len(dr))):
                price_compression = 1

        relative_volume_spike = 1 if vol_change_24h > 3.0 else 0
        vol_dir = 1 if vol_change_24h > 1.2 else (-1 if vol_change_24h < 0.8 else 0)
        fear_greed_proxy = (rsi_14 / 100.0) * 0.6 + (vol_dir + 1) / 2 * 0.4

        hl_range = (highs[i] - lows[i]) / c if c > 0 else 0
        multi_day = 0
        if i >= 3:
            d1 = (closes[i] - closes[i-1]) / closes[i-1] if closes[i-1] > 0 else 0
            d2 = (closes[i-1] - closes[i-2]) / closes[i-2] if closes[i-2] > 0 else 0
            d3 = (closes[i-2] - closes[i-3]) / closes[i-3] if closes[i-3] > 0 else 0
            if d1 > 0.01 and d2 > 0.01 and d3 > 0.01:
                multi_day = 1

        next_close = closes[i + 1]
        label = 1 if next_close > c * (1.0 + GAIN_THRESHOLD) else 0

        rows.append({
            "pair": pair, "symbol": symbol,
            "timestamp": timestamps[i], "close": c, "future_close": next_close,
            "vol_mcap_ratio": round(vol_mcap_ratio, 6),
            "vol_change_24h": round(vol_change_24h, 4),
            "vol_change_12h": round(vol_change_12h, 4),
            "price_momentum_7d": round(pm7d, 4),
            "price_momentum_3d": round(pm3d, 4),
            "price_momentum_1d": round(pm1d, 4),
            "rsi_14": round(rsi_14, 2), "rsi_slope": round(rsi_slope, 2),
            "bb_width": round(bb_width, 6), "bb_percentb": round(bb_percentb, 4),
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
            # v3 features — reasonable defaults for daily data
            "is_yesterday_gainer": 0,
            "yesterday_gain_pct": 0.0,
            "sector_momentum": 0.0,
            "sector_relative_strength": round(pm1d, 4),
            "hourly_volatility": round(consolidation_range * 0.1, 6),
            "volume_acceleration": round(vol_change_12h, 4),
            "high_low_range_24h": round(hl_range, 6),
            "green_bar_ratio_24h": round(consec_green / 10.0, 4),
            "max_hourly_gain_24h": round(abs(pm1d), 4),
            "multi_day_gainer": multi_day,
            "label": label,
        })

    return rows


def build_feature_matrix(data):
    """Build feature matrix from all coins."""
    print("\n" + "=" * 70)
    print(f"  PHASE 2: FEATURE ENGINEERING ({len(FEATURE_COLS)} features, >{GAIN_THRESHOLD:.0%} gain label)")
    print("=" * 70)

    all_rows = []
    coins = data.get("coins", [])

    for i, coin in enumerate(coins):
        rows = build_features_for_coin(coin)
        all_rows.extend(rows)
        if (i + 1) % 50 == 0:
            print(f"  Processed {i+1}/{len(coins)} coins ({len(all_rows)} samples so far)")

    print(f"\n  Total samples: {len(all_rows)}")

    df = pd.DataFrame(all_rows)
    if len(df) == 0:
        print("  [ERROR] No feature rows generated!")
        return df

    positive = df["label"].sum()
    negative = len(df) - positive
    print(f"  Positive labels (>{GAIN_THRESHOLD:.0%} gain): {positive} ({positive/len(df)*100:.1f}%)")
    print(f"  Negative labels: {negative} ({negative/len(df)*100:.1f}%)")
    print(f"  Imbalance ratio: 1:{negative/max(positive,1):.0f}")

    df.to_csv(FEATURE_CACHE, index=False)
    print(f"  Saved feature matrix to {FEATURE_CACHE}")

    return df


# ═══════════════════════════════════════════════════════════════════════════
#  MODEL TRAINING v3.0
# ═══════════════════════════════════════════════════════════════════════════

def train_models(df):
    """Train RF + XGBoost ensemble with SMOTE-ENN + isotonic calibration."""
    print("\n" + "=" * 70)
    print("  PHASE 3: MODEL TRAINING v3.0 (30 features + 3% threshold)")
    print("=" * 70)

    if len(df) < 50:
        print("  [ERROR] Insufficient data for training (need >= 50 rows)")
        return None, None, None

    df_sorted = df.sort_values("timestamp").reset_index(drop=True)

    X = df_sorted[FEATURE_COLS].values
    y = df_sorted["label"].values

    X = np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6)

    # Purged walk-forward: 75% train, 2% embargo gap, ~23% test
    train_end = int(len(X) * 0.75)
    embargo_size = max(1, int(len(X) * 0.02))
    test_start = train_end + embargo_size

    X_train, X_test = X[:train_end], X[test_start:]
    y_train, y_test = y[:train_end], y[test_start:]

    print(f"  Train set: {len(X_train)} samples ({sum(y_train)} positive, {sum(y_train)/len(y_train)*100:.1f}%)")
    print(f"  Embargo gap: {embargo_size} samples (prevents data leakage)")
    print(f"  Test set:  {len(X_test)} samples ({sum(y_test)} positive)")

    # SMOTE-ENN (Synthetic Minority Oversampling + Edited Nearest Neighbors)
    # This creates synthetic examples of the rare "gainer" class so the model
    # doesn't just predict "no gain" for everything.
    n_pos = int(sum(y_train == 1))
    n_neg = int(sum(y_train == 0))
    imbalance_ratio = n_neg / max(n_pos, 1)

    if HAS_IMBLEARN and imbalance_ratio > 5 and n_pos >= 5:
        target_ratio = max(0.2, n_pos / n_neg)
        print(f"\n  Applying SMOTE-ENN (imbalance {imbalance_ratio:.0f}:1)...")
        try:
            smote_enn = SMOTEENN(
                smote=SMOTE(sampling_strategy=target_ratio, k_neighbors=min(5, n_pos - 1), random_state=42),
                random_state=42,
            )
            X_resampled, y_resampled = smote_enn.fit_resample(X_train, y_train)
            print(f"  Before: {len(X_train)} ({n_pos} pos / {n_neg} neg)")
            print(f"  After:  {len(X_resampled)} ({int(sum(y_resampled==1))} pos / {int(sum(y_resampled==0))} neg)")
            X_train = X_resampled
            y_train = y_resampled
        except Exception as e:
            print(f"  [WARN] SMOTE-ENN failed ({e}), using original data")
    else:
        reason = "not installed" if not HAS_IMBLEARN else f"ratio OK ({imbalance_ratio:.0f}:1)" if imbalance_ratio <= 5 else f"too few positives ({n_pos})"
        print(f"\n  SMOTE-ENN skipped: {reason}")

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # RandomForest
    print("\n  Training RandomForest (max_depth=8, calibrated)...")
    pos_weight = max(1, int(sum(y_train == 0) / max(sum(y_train == 1), 1)))
    sample_weights = np.where(y_train == 1, pos_weight, 1).astype(float)

    rf_raw = RandomForestClassifier(
        n_estimators=300, max_depth=8,
        min_samples_split=10, min_samples_leaf=5,
        max_features="sqrt", class_weight="balanced",
        random_state=42, n_jobs=-1,
    )
    rf_raw.fit(X_train_scaled, y_train, sample_weight=sample_weights)

    try:
        rf = CalibratedClassifierCV(rf_raw, method="isotonic", cv=3, ensemble=True)
        rf.fit(X_train_scaled, y_train, sample_weight=sample_weights)
        print("  Isotonic calibration applied")
    except Exception as e:
        print(f"  [WARN] Calibration failed ({e}), using raw RF")
        rf = rf_raw

    rf_proba = rf.predict_proba(X_test_scaled)[:, 1]
    rf_pred = (rf_proba >= 0.5).astype(int)
    brier = brier_score_loss(y_test, rf_proba) if len(np.unique(y_test)) > 1 else 1.0

    print("  RandomForest Results:")
    print(f"    Accuracy:  {accuracy_score(y_test, rf_pred):.4f}")
    print(f"    Precision: {precision_score(y_test, rf_pred, zero_division=0):.4f}")
    print(f"    Recall:    {recall_score(y_test, rf_pred, zero_division=0):.4f}")
    print(f"    F1:        {f1_score(y_test, rf_pred, zero_division=0):.4f}")
    print(f"    Brier:     {brier:.4f}")
    if len(np.unique(y_test)) > 1:
        print(f"    AUC:       {roc_auc_score(y_test, rf_proba):.4f}")

    # XGBoost
    xgb_model = None
    xgb_proba = np.zeros_like(rf_proba)

    if HAS_XGB:
        print("\n  Training XGBoost (max_depth=5, lr=0.03, calibrated)...")
        scale_pos = max(1, int(sum(y_train == 0) / max(sum(y_train == 1), 1)))

        xgb_raw = xgb.XGBClassifier(
            n_estimators=300, max_depth=5,
            learning_rate=0.03, subsample=0.8,
            colsample_bytree=0.8, scale_pos_weight=scale_pos,
            eval_metric="logloss", random_state=42,
            n_jobs=-1, verbosity=0,
        )
        xgb_raw.fit(X_train_scaled, y_train)

        try:
            xgb_model = CalibratedClassifierCV(xgb_raw, method="isotonic", cv=3, ensemble=True)
            xgb_model.fit(X_train_scaled, y_train)
            print("  Isotonic calibration applied to XGB")
        except Exception as e:
            print(f"  [WARN] XGB calibration failed ({e}), using raw")
            xgb_model = xgb_raw

        xgb_proba = xgb_model.predict_proba(X_test_scaled)[:, 1]
        xgb_pred = (xgb_proba >= 0.5).astype(int)

        print("  XGBoost Results:")
        print(f"    Accuracy:  {accuracy_score(y_test, xgb_pred):.4f}")
        print(f"    Precision: {precision_score(y_test, xgb_pred, zero_division=0):.4f}")
        print(f"    Recall:    {recall_score(y_test, xgb_pred, zero_division=0):.4f}")
        print(f"    F1:        {f1_score(y_test, xgb_pred, zero_division=0):.4f}")
        if len(np.unique(y_test)) > 1:
            print(f"    AUC:       {roc_auc_score(y_test, xgb_proba):.4f}")
    else:
        print("\n  [SKIP] XGBoost not available — using RF-only")

    # Ensemble — weighted average of both models
    print("\n  " + "-" * 50)
    print("  ENSEMBLE RESULTS (weighted average of RF + XGB)")
    print("  " + "-" * 50)

    if HAS_XGB and xgb_model is not None:
        ensemble_proba = 0.45 * rf_proba + 0.55 * xgb_proba
    else:
        ensemble_proba = rf_proba

    ensemble_pred = (ensemble_proba >= 0.5).astype(int)

    acc = accuracy_score(y_test, ensemble_pred)
    prec = precision_score(y_test, ensemble_pred, zero_division=0)
    rec = recall_score(y_test, ensemble_pred, zero_division=0)
    f1 = f1_score(y_test, ensemble_pred, zero_division=0)
    ensemble_brier = brier_score_loss(y_test, ensemble_proba) if len(np.unique(y_test)) > 1 else 1.0

    print(f"    Accuracy:  {acc:.4f}")
    print(f"    Precision: {prec:.4f}")
    print(f"    Recall:    {rec:.4f}")
    print(f"    F1:        {f1:.4f}")
    print(f"    Brier:     {ensemble_brier:.4f}")

    if len(np.unique(y_test)) > 1:
        auc = roc_auc_score(y_test, ensemble_proba)
        print(f"    AUC:       {auc:.4f}")
    else:
        auc = 0.0

    cm = confusion_matrix(y_test, ensemble_pred)
    print(f"\n  Confusion Matrix:")
    print(f"    TN={cm[0][0]}  FP={cm[0][1] if len(cm[0])>1 else 0}")
    print(f"    FN={cm[1][0] if len(cm)>1 else 0}  TP={cm[1][1] if len(cm)>1 and len(cm[1])>1 else 0}")

    # Feature Importance
    print("\n  Feature Importance (RandomForest):")
    raw_rf = rf_raw if hasattr(rf_raw, 'feature_importances_') else rf
    importances = raw_rf.feature_importances_
    importance_pairs = sorted(zip(FEATURE_COLS, importances), key=lambda x: x[1], reverse=True)
    for fname, imp in importance_pairs:
        bar = "#" * int(imp * 200)
        print(f"    {fname:30s} {imp:.4f} {bar}")

    # Save Models
    print("\n  Saving models...")

    rf_path = MODEL_DIR / "claude_rf.joblib"
    scaler_path = MODEL_DIR / "claude_scaler.joblib"
    joblib.dump(rf, rf_path)
    joblib.dump(scaler, scaler_path)
    print(f"    RandomForest  -> {rf_path}")
    print(f"    Scaler        -> {scaler_path}")

    if HAS_XGB and xgb_model is not None:
        xgb_path = MODEL_DIR / "claude_xgb.joblib"
        joblib.dump(xgb_model, xgb_path)
        print(f"    XGBoost       -> {xgb_path}")

    # Training Metadata
    meta = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model_version": "3.0.0",
        "pipeline": "CLAUDE CODE Gainer ML v3.0",
        "gain_threshold": GAIN_THRESHOLD,
        "num_features": len(FEATURE_COLS),
        "feature_names": FEATURE_COLS,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "embargo_gap": embargo_size,
        "positive_rate_train": float(sum(y_train) / len(y_train)),
        "positive_rate_test": float(sum(y_test) / len(y_test)),
        "ensemble_weights": {"rf": 0.45, "xgb": 0.55} if HAS_XGB else {"rf": 1.0},
        "metrics": {
            "type": "BACKTEST (purged walk-forward)",
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "roc_auc": round(auc, 4),
            "brier_score": round(ensemble_brier, 4),
        },
        "enhancements_v3": [
            "Binance 1h klines as primary data source (with multi-exchange failover)",
            "30 features (10 new: sector, yesterday-gainer, volatility, acceleration)",
            "Gain threshold lowered from 5% to 3% (more positive samples)",
            "Yesterday's top gainer continuation feature (62.5% hit rate)",
            "Sector rotation detection",
            "Multi-day momentum streak feature",
        ],
        "feature_importance": {fname: round(float(imp), 4) for fname, imp in importance_pairs},
        "has_xgboost": HAS_XGB,
        "has_imblearn": HAS_IMBLEARN,
        "data_sources": ["binance", "coingecko", "okx", "bybit", "asterdex"],
    }
    with open(TRAINING_META, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"    Metadata      -> {TRAINING_META}")

    return rf, xgb_model, scaler


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="CLAUDE CODE — Crypto Gainer ML Training v3.0")
    parser.add_argument("--synthetic", action="store_true", help="Use synthetic data (skip API)")
    parser.add_argument("--coins", type=int, default=200, help="Number of coins to fetch")
    parser.add_argument("--hours", type=int, default=168, help="Hours of 1h kline history (168 = 7 days)")
    parser.add_argument("--days", type=int, default=180, help="Days of history (legacy CoinGecko mode)")
    args = parser.parse_args()

    print("=" * 70)
    print("  CLAUDE CODE — Crypto Top Gainer ML Pipeline v3.0")
    print("  Binance 1h + 30 Features + 3% Gain Threshold")
    print("=" * 70)
    print(f"  Started: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Mode: {'SYNTHETIC' if args.synthetic else 'LIVE (Binance primary + failover)'}")
    print(f"  Coins: {args.coins} | Hours: {args.hours}")
    print(f"  Features: {len(FEATURE_COLS)} | Gain threshold: >{GAIN_THRESHOLD:.0%}")
    print(f"  XGBoost: {HAS_XGB} | SMOTE-ENN: {HAS_IMBLEARN}")
    print(f"  Data fetcher: {HAS_DATA_FETCHER}")

    t0 = time.time()

    if args.synthetic:
        data = generate_synthetic_data(num_coins=args.coins, num_days=args.days)
    else:
        data = collect_real_data(num_coins=args.coins, kline_hours=args.hours)
        if data is None:
            print("\n  [FALLBACK] All APIs failed — switching to synthetic data")
            data = generate_synthetic_data(num_coins=args.coins, num_days=args.days)

    df = build_feature_matrix(data)
    if len(df) == 0:
        print("\n  [FATAL] No features generated. Aborting.")
        sys.exit(1)

    rf, xgb_model, scaler = train_models(df)
    if rf is None:
        print("\n  [FATAL] Model training failed. Aborting.")
        sys.exit(1)

    elapsed = time.time() - t0
    print("\n" + "=" * 70)
    print(f"  TRAINING COMPLETE in {elapsed:.1f}s")
    print(f"  Models saved to: {MODEL_DIR}")
    print(f"  Ready for live scanning: python live_scanner.py")
    print("=" * 70)


if __name__ == "__main__":
    main()
