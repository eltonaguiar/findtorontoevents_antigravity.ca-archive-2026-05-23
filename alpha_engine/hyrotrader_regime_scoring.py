#!/usr/bin/env python3
"""
Hyrotrader Enhanced Technical Scoring v3
=========================================
Enhanced scoring for hyrotrader picks that incorporates:
- Multi-timeframe regime detection (1h, 4h, 1D) for robust trend confirmation
- 20+ Technical indicators including Supertrend, Parabolic SAR, Pivot Points
- Advanced signal strength scoring with weighted indicator ensemble
- Cross-asset confluence with volume confirmation
- Asset-class-aware TP/SL with volatility-adjusted position sizing
- Improved direction bias based on regime alignment

Usage:
    python alpha_engine/hyrotrader_regime_scoring.py
    
    from alpha_engine.hyrotrader_regime_scoring import EnhancedTechnicalScorer
    scorer = EnhancedTechnicalScorer()
    enhanced = scorer.score_picks(picks)
"""

from __future__ import annotations
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import requests

# Project paths
_REPO = Path(__file__).resolve().parents[1]
_PICKS_PATH = _REPO / "audit_dashboard" / "data" / "hyrotrader_picks.json"
_OUTPUT_PATH = _REPO / "audit_dashboard" / "data" / "hyrotrader_regime_picks.json"

# Import asset classification
import sys
sys.path.insert(0, str(_REPO))
from audit_trail.asset_classification import classify_asset, get_asset_config, AssetClass

logger = logging.getLogger(__name__)

# Binance API mirrors
BINANCE_MIRRORS = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
]

# Risk engineering — widened after 2026-04-10 simulation showed 0/3 WR due to tight stops
# LINK/DOGE stopped out on bar-4 -2.5% dip then recovered; needed ~2x ATR room
SL_ATR_MULT = 2.2  # was implicit 1.5
TP_ATR_MULT = 3.0
PARTIAL_TP_ATR_MULT = 1.1  # 0.5R partial at ~1R — lock profit before mean reversion

# Parameters
REGIME_SMA_PERIOD = 50
REGIME_ATR_PERIOD = 14
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
STOCH_PERIOD = 14
BB_PERIOD = 20
BB_STD = 2
ADX_PERIOD = 14
CCI_PERIOD = 20
WILLIAMS_PERIOD = 14
MFI_PERIOD = 14
OBV_PERIOD = 20

# New indicators parameters
SUPERTREND_PERIOD = 10
SUPERTREND_MULTIPLIER = 3
PARABOLIC_AF_START = 0.02
PARABOLIC_AF_MAX = 0.2
DONCHIAN_PERIOD = 20
PIVOT_PERIOD = "D"
KC_PERIOD = 20
KC_MULTIPLIER = 2


class MarketRegime:
    """Market regime classifications."""
    BULL = "BULL"
    BEAR = "BEAR"
    SIDEWAYS = "SIDEWAYS"
    VOLATILE = "VOLATILE"
    UNKNOWN = "UNKNOWN"


class TrendDirection:
    """Trend direction classifications."""
    STRONG_UP = "STRONG_UPTREND"
    UP = "UPTREND"
    SIDEWAYS = "SIDEWAYS"
    DOWN = "DOWNTREND"
    STRONG_DOWN = "STRONG_DOWNTREND"
    UNKNOWN = "UNKNOWN"


def fetch_klines(symbol: str, interval: str = "4h", limit: int = 200) -> Optional[list]:
    """Fetch klines from Binance with mirror failover."""
    for mirror in BINANCE_MIRRORS:
        try:
            url = f"{mirror}/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                return [
                    {
                        "timestamp": k[0],
                        "open": float(k[1]),
                        "high": float(k[2]),
                        "low": float(k[3]),
                        "close": float(k[4]),
                        "volume": float(k[5]),
                    }
                    for k in data
                ]
        except Exception:
            continue
    return None


def compute_all_indicators(klines: list, timeframe: str = "4h", direction: str = "LONG") -> dict:
    """
    Compute all technical indicators for a symbol.
    Now includes 20+ indicators: Supertrend, Parabolic SAR, Keltner Channels, Donchian, Pivot Points
    
    Args:
        klines: List of OHLCV data
        timeframe: Timeframe string (1h, 4h, 1D)
        direction: Trading direction ("LONG" or "SHORT") for composite score calculation
    """
    if not klines or len(klines) < 50:
        return {}
    
    df = pd.DataFrame(klines)
    closes = df["close"]
    highs = df["high"]
    lows = df["low"]
    volumes = df["volume"]
    
    current_price = closes.iloc[-1]
    direction = direction.upper() if direction else "LONG"
    
    # === RSI ===
    delta = closes.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta.where(delta < 0, 0.0))
    avg_gain = gain.ewm(alpha=1.0/RSI_PERIOD, min_periods=RSI_PERIOD, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0/RSI_PERIOD, min_periods=RSI_PERIOD, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi_val = float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else 50.0
    
    # === MACD ===
    ema_fast = closes.ewm(span=MACD_FAST, adjust=False).mean()
    ema_slow = closes.ewm(span=MACD_SLOW, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=MACD_SIGNAL, adjust=False).mean()
    histogram = macd_line - signal_line
    
    macd_val = float(macd_line.iloc[-1]) if not pd.isna(macd_line.iloc[-1]) else 0
    signal_val = float(signal_line.iloc[-1]) if not pd.isna(signal_line.iloc[-1]) else 0
    hist_val = float(histogram.iloc[-1]) if not pd.isna(histogram.iloc[-1]) else 0
    
    # MACD direction
    if macd_val > signal_val and hist_val > 0:
        macd_direction = "bullish"
    elif macd_val < signal_val and hist_val < 0:
        macd_direction = "bearish"
    else:
        macd_direction = "neutral"
    
    # === Stochastic ===
    stoch_k = 100 * (closes - lows.rolling(STOCH_PERIOD).min()) / (highs.rolling(STOCH_PERIOD).max() - lows.rolling(STOCH_PERIOD).min())
    stoch_d = stoch_k.rolling(3).mean()
    stoch_k_val = float(stoch_k.iloc[-1]) if not pd.isna(stoch_k.iloc[-1]) else 50
    stoch_d_val = float(stoch_d.iloc[-1]) if not pd.isna(stoch_d.iloc[-1]) else 50
    
    # === Bollinger Bands ===
    bb_middle = closes.rolling(BB_PERIOD).mean()
    bb_std = closes.rolling(BB_PERIOD).std()
    bb_upper = bb_middle + BB_STD * bb_std
    bb_lower = bb_middle - BB_STD * bb_std
    
    bb_upper_val = float(bb_upper.iloc[-1]) if not pd.isna(bb_upper.iloc[-1]) else current_price
    bb_middle_val = float(bb_middle.iloc[-1]) if not pd.isna(bb_middle.iloc[-1]) else current_price
    bb_lower_val = float(bb_lower.iloc[-1]) if not pd.isna(bb_lower.iloc[-1]) else current_price
    
    # %B (position within bands)
    pct_b = (current_price - bb_lower_val) / (bb_upper_val - bb_lower_val) if bb_upper_val != bb_lower_val else 0.5
    
    # Bandwidth (volatility)
    bandwidth = (bb_upper_val - bb_lower_val) / bb_middle_val if bb_middle_val > 0 else 0
    avg_bandwidth = ((bb_upper - bb_lower) / bb_middle).iloc[-20:].mean() if len(closes) >= 20 else 0.1
    squeeze = bandwidth < (avg_bandwidth * 0.7) if avg_bandwidth > 0 else False
    
    # === ATR ===
    tr1 = highs - lows
    tr2 = (highs - closes.shift(1)).abs()
    tr3 = (lows - closes.shift(1)).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = true_range.ewm(alpha=1.0/REGIME_ATR_PERIOD, min_periods=REGIME_ATR_PERIOD, adjust=False).mean()
    atr_pct = (float(atr.iloc[-1]) / current_price * 100) if current_price > 0 else 0
    
    # === ADX (Average Directional Index) ===
    plus_dm = highs.diff()
    minus_dm = -lows.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0)
    
    plus_di = 100 * plus_dm.ewm(alpha=1.0/ADX_PERIOD, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1.0/ADX_PERIOD, adjust=False).mean() / atr
    
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = dx.ewm(alpha=1.0/ADX_PERIOD, adjust=False).mean()
    
    adx_val = float(adx.iloc[-1]) if not pd.isna(adx.iloc[-1]) else 0
    plus_di_val = float(plus_di.iloc[-1]) if not pd.isna(plus_di.iloc[-1]) else 0
    minus_di_val = float(minus_di.iloc[-1]) if not pd.isna(minus_di.iloc[-1]) else 0
    
    # === CCI (Commodity Channel Index) ===
    typical_price = (highs + lows + closes) / 3
    sma_tp = typical_price.rolling(CCI_PERIOD).mean()
    cci = (typical_price - sma_tp) / (0.015 * typical_price.rolling(CCI_PERIOD).std())
    cci_val = float(cci.iloc[-1]) if not pd.isna(cci.iloc[-1]) else 0
    
    # === Williams %R ===
    williams_r = -100 * (highs.rolling(WILLIAMS_PERIOD).max() - closes) / (highs.rolling(WILLIAMS_PERIOD).max() - lows.rolling(WILLIAMS_PERIOD).min())
    williams_val = float(williams_r.iloc[-1]) if not pd.isna(williams_r.iloc[-1]) else -50
    
    # === MFI (Money Flow Index) ===
    typical_price_mfi = (highs + lows + closes) / 3
    money_flow = typical_price_mfi * volumes
    positive_flow = money_flow.where(closes > closes.shift(1), 0).rolling(MFI_PERIOD).sum()
    negative_flow = money_flow.where(closes < closes.shift(1), 0).rolling(MFI_PERIOD).sum()
    mfi = 100 - (100 / (1 + positive_flow / negative_flow.replace(0, np.nan)))
    mfi_val = float(mfi.iloc[-1]) if not pd.isna(mfi.iloc[-1]) else 50
    
    # === OBV (On-Balance Volume) ===
    obv = (np.sign(closes.diff()) * volumes).cumsum()
    obv_ma = obv.rolling(OBV_PERIOD).mean()
    obv_slope = float((obv.iloc[-1] - obv.iloc[-10]) / max(abs(obv.iloc[-10]), 1)) if len(obv) >= 10 else 0
    
    # === VWAP ===
    typical_price_vwap = (highs + lows + closes) / 3
    vwap = (typical_price_vwap * volumes).cumsum() / volumes.cumsum()
    vwap_val = float(vwap.iloc[-1]) if not pd.isna(vwap.iloc[-1]) else current_price
    vwap_distance = ((current_price - vwap_val) / vwap_val * 100) if vwap_val > 0 else 0
    
    # === Ichimoku Cloud (simplified) ===
    tenkan_sen = (highs.rolling(9).max() + lows.rolling(9).min()) / 2
    kijun_sen = (highs.rolling(26).max() + lows.rolling(26).min()) / 2
    senkou_span_a = ((tenkan_sen + kijun_sen) / 2).shift(26)
    senkou_span_b = ((highs.rolling(52).max() + lows.rolling(52).min()) / 2).shift(26)
    
    tenkan_val = float(tenkan_sen.iloc[-1]) if not pd.isna(tenkan_sen.iloc[-1]) else current_price
    kijun_val = float(kijun_sen.iloc[-1]) if not pd.isna(kijun_sen.iloc[-1]) else current_price
    cloud_top = max(float(senkou_span_a.iloc[-1]) if not pd.isna(senkou_span_a.iloc[-1]) else current_price,
                    float(senkou_span_b.iloc[-1]) if not pd.isna(senkou_span_b.iloc[-1]) else current_price)
    cloud_bottom = min(float(senkou_span_a.iloc[-1]) if not pd.isna(senkou_span_a.iloc[-1]) else current_price,
                       float(senkou_span_b.iloc[-1]) if not pd.isna(senkou_span_b.iloc[-1]) else current_price)
    
    # Ichimoku trend
    if current_price > cloud_top:
        ichimoku_trend = "bullish"
    elif current_price < cloud_bottom:
        ichimoku_trend = "bearish"
    else:
        ichimoku_trend = "neutral"
    
    # === Volume Analysis ===
    vol_ma = volumes.rolling(20).mean()
    vol_ratio = float(volumes.iloc[-1] / vol_ma.iloc[-1]) if vol_ma.iloc[-1] > 0 else 1.0
    
    # Volume trend
    if obv_slope > 0.01:
        vol_trend = "accumulation"
    elif obv_slope < -0.01:
        vol_trend = "distribution"
    else:
        vol_trend = "neutral"
    
    # === Supertrend Indicator ===
    hl_avg = (highs + lows) / 2
    atr_super = true_range.ewm(alpha=1.0/SUPERTREND_PERIOD, adjust=False).mean()
    upper_band = hl_avg + SUPERTREND_MULTIPLIER * atr_super
    lower_band = hl_avg - SUPERTREND_MULTIPLIER * atr_super
    
    supertrend = pd.Series(index=closes.index, dtype=float)
    supertrend.iloc[0] = upper_band.iloc[0]
    
    for i in range(1, len(closes)):
        if closes.iloc[i] > supertrend.iloc[i-1]:
            supertrend.iloc[i] = lower_band.iloc[i]
        else:
            supertrend.iloc[i] = upper_band.iloc[i]
    
    supertrend_val = float(supertrend.iloc[-1]) if not pd.isna(supertrend.iloc[-1]) else current_price
    supertrend_direction = "bullish" if current_price > supertrend_val else "bearish"
    
    # === Parabolic SAR ===
    psar = pd.Series(index=closes.index, dtype=float)
    trend_psar = 1  # 1 = up, -1 = down
    psar.iloc[0] = lows.iloc[0]
    af = PARABOLIC_AF_START
    ep = highs.iloc[0]
    
    for i in range(1, len(closes)):
        psar.iloc[i] = psar.iloc[i-1] + af * (ep - psar.iloc[i-1])
        
        if trend_psar == 1:
            if lows.iloc[i] < psar.iloc[i]:
                trend_psar = -1
                psar.iloc[i] = ep
                ep = lows.iloc[i]
                af = PARABOLIC_AF_START
            else:
                if highs.iloc[i] > ep:
                    ep = highs.iloc[i]
                    af = min(af + 0.02, PARABOLIC_AF_MAX)
        else:
            if highs.iloc[i] > psar.iloc[i]:
                trend_psar = 1
                psar.iloc[i] = ep
                ep = highs.iloc[i]
                af = PARABOLIC_AF_START
            else:
                if lows.iloc[i] < ep:
                    ep = lows.iloc[i]
                    af = min(af + 0.02, PARABOLIC_AF_MAX)
    
    psar_val = float(psar.iloc[-1]) if not pd.isna(psar.iloc[-1]) else current_price
    psar_direction = "bullish" if psar_val < current_price else "bearish"
    
    # === Keltner Channels ===
    kc_middle = closes.ewm(KC_PERIOD).mean()
    kc_atr = true_range.ewm(alpha=1.0/KC_PERIOD, adjust=False).mean()
    kc_upper = kc_middle + KC_MULTIPLIER * kc_atr
    kc_lower = kc_middle - KC_MULTIPLIER * kc_atr
    
    kc_upper_val = float(kc_upper.iloc[-1]) if not pd.isna(kc_upper.iloc[-1]) else current_price
    kc_middle_val = float(kc_middle.iloc[-1]) if not pd.isna(kc_middle.iloc[-1]) else current_price
    kc_lower_val = float(kc_lower.iloc[-1]) if not pd.isna(kc_lower.iloc[-1]) else current_price
    
    kc_position = (current_price - kc_lower_val) / (kc_upper_val - kc_lower_val) if kc_upper_val != kc_lower_val else 0.5
    kc_squeeze = abs(kc_upper_val - kc_lower_val) < abs(bb_upper_val - bb_lower_val)
    
    # === Donchian Channels ===
    donchian_high = highs.rolling(DONCHIAN_PERIOD).max()
    donchian_low = lows.rolling(DONCHIAN_PERIOD).min()
    donchian_mid = (donchian_high + donchian_low) / 2
    
    donchian_high_val = float(donchian_high.iloc[-1]) if not pd.isna(donchian_high.iloc[-1]) else current_price
    donchian_low_val = float(donchian_low.iloc[-1]) if not pd.isna(donchian_low.iloc[-1]) else current_price
    donchian_mid_val = float(donchian_mid.iloc[-1]) if not pd.isna(donchian_mid.iloc[-1]) else current_price
    
    # Donchian breakout
    if current_price > donchian_high_val:
        donchian_signal = "bullish_breakout"
    elif current_price < donchian_low_val:
        donchian_signal = "bearish_breakout"
    else:
        donchian_signal = "neutral"
    
    # === Pivot Points (Daily) ===
    # Use last complete day for pivot calculation
    pivot = (highs.iloc[-1] + lows.iloc[-1] + closes.iloc[-1]) / 3
    r1 = 2 * pivot - lows.iloc[-1]
    s1 = 2 * pivot - highs.iloc[-1]
    r2 = pivot + (highs.iloc[-1] - lows.iloc[-1])
    s2 = pivot - (highs.iloc[-1] - lows.iloc[-1])
    r3 = highs.iloc[-1] + 2 * (pivot - lows.iloc[-1])
    s3 = lows.iloc[-1] - 2 * (highs.iloc[-1] - pivot)
    
    if current_price > r2:
        pivot_zone = "bullish_resistance"
    elif current_price > r1:
        pivot_zone = "bullish"
    elif current_price > s1:
        pivot_zone = "neutral"
    elif current_price > s2:
        pivot_zone = "bearish"
    else:
        pivot_zone = "bearish_support"
    
    # === Trend Detection (Multiple SMAs) ===
    sma_20 = float(closes.rolling(20).mean().iloc[-1]) if len(closes) >= 20 else current_price
    sma_50 = float(closes.rolling(50).mean().iloc[-1]) if len(closes) >= 50 else sma_20
    sma_200 = float(closes.rolling(200).mean().iloc[-1]) if len(closes) >= 200 else sma_50
    
    if current_price > sma_20 > sma_50 > sma_200:
        trend = TrendDirection.STRONG_UP
    elif current_price > sma_20 > sma_50:
        trend = TrendDirection.UP
    elif current_price < sma_20 < sma_50 < sma_200:
        trend = TrendDirection.STRONG_DOWN
    elif current_price < sma_20 < sma_50:
        trend = TrendDirection.DOWN
    elif abs(current_price - sma_20) / sma_20 < 0.02:
        trend = TrendDirection.SIDEWAYS
    else:
        trend = TrendDirection.UNKNOWN
    
    # === Price Momentum ===
    momentum_5 = (closes.iloc[-1] - closes.iloc[-5]) / closes.iloc[-5] * 100 if len(closes) >= 5 else 0
    momentum_20 = (closes.iloc[-1] - closes.iloc[-20]) / closes.iloc[-20] * 100 if len(closes) >= 20 else 0
    
    return {
        # Core price data
        "current_price": round(current_price, 4),
        "trend": trend.value if isinstance(trend, TrendDirection) else trend,
        "sma_20": round(sma_20, 2),
        "sma_50": round(sma_50, 2),
        "sma_200": round(sma_200, 2) if len(closes) >= 200 else None,
        
        # RSI
        "rsi": round(rsi_val, 2),
        
        # MACD
        "macd": round(macd_val, 4),
        "macd_signal": round(signal_val, 4),
        "macd_histogram": round(hist_val, 4),
        "macd_direction": macd_direction,
        
        # Stochastic
        "stoch_k": round(stoch_k_val, 2),
        "stoch_d": round(stoch_d_val, 2),
        
        # Bollinger Bands
        "bb_upper": round(bb_upper_val, 2),
        "bb_middle": round(bb_middle_val, 2),
        "bb_lower": round(bb_lower_val, 2),
        "bb_pct_b": round(pct_b, 3),
        "bb_squeeze": squeeze,
        
        # ATR & Volatility
        "atr_pct": round(atr_pct, 2),
        "atr_value": round(float(atr.iloc[-1]), 4) if not pd.isna(atr.iloc[-1]) else 0,
        
        # ADX
        "adx": round(adx_val, 2),
        "plus_di": round(plus_di_val, 2),
        "minus_di": round(minus_di_val, 2),
        
        # CCI
        "cci": round(cci_val, 2),
        
        # Williams %R
        "williams_r": round(williams_val, 2),
        
        # MFI
        "mfi": round(mfi_val, 2),
        
        # OBV
        "obv_slope": round(obv_slope, 4),
        "obv_trend": vol_trend,
        
        # VWAP
        "vwap": round(vwap_val, 4),
        "vwap_distance_pct": round(vwap_distance, 2),
        
        # Ichimoku
        "tenkan_sen": round(tenkan_val, 2),
        "kijun_sen": round(kijun_val, 2),
        "ichimoku_trend": ichimoku_trend,
        
        # Volume
        "volume_ratio": round(vol_ratio, 2),
        "volume_expansion": vol_ratio > 1.5,
        
        # Momentum
        "momentum_5d_pct": round(momentum_5, 2),
        "momentum_20d_pct": round(momentum_20, 2),
        
        # === NEW INDICATORS v3 ===
        # Supertrend
        "supertrend": round(supertrend_val, 4),
        "supertrend_direction": supertrend_direction,
        
        # Parabolic SAR
        "psar": round(psar_val, 4),
        "psar_direction": psar_direction,
        
        # Keltner Channels
        "kc_upper": round(kc_upper_val, 4),
        "kc_middle": round(kc_middle_val, 4),
        "kc_lower": round(kc_lower_val, 4),
        "kc_position": round(kc_position, 3),
        "kc_squeeze": kc_squeeze,
        
        # Donchian Channels
        "donchian_high": round(donchian_high_val, 4),
        "donchian_mid": round(donchian_mid_val, 4),
        "donchian_low": round(donchian_low_val, 4),
        "donchian_signal": donchian_signal,
        
        # Pivot Points
        "pivot": round(pivot, 4),
        "pivot_r1": round(r1, 4),
        "pivot_r2": round(r2, 4),
        "pivot_r3": round(r3, 4),
        "pivot_s1": round(s1, 4),
        "pivot_s2": round(s2, 4),
        "pivot_s3": round(s3, 4),
        "pivot_zone": pivot_zone,
        
        # Composite signal score
        "composite_bullish_score": sum([
            rsi < 40, macd_dir == "bullish", stoch_k < 30, pct_b < 0.3,
            adx > 25 and direction == "LONG", cci < -50, williams_val < -70,
            mfi < 30, vwap_dist < -0.5, ichimoku_trend == "bullish",
            vol_trend == "accumulation", supertrend_direction == "bullish",
            psar_direction == "bullish", donchian_signal == "bullish_breakout",
            "UP" in trend
        ]),
        "composite_bearish_score": sum([
            rsi > 60, macd_dir == "bearish", stoch_k > 70, pct_b > 0.7,
            adx > 25 and direction == "SHORT", cci > 50, williams_val > -30,
            mfi > 70, vwap_dist > 0.5, ichimoku_trend == "bearish",
            vol_trend == "distribution", supertrend_direction == "bearish",
            psar_direction == "bearish", donchian_signal == "bearish_breakout",
            "DOWN" in trend
        ]),
    }


def fetch_multi_timeframe(symbol: str) -> dict:
    """
    Fetch data from multiple timeframes (1h, 4h, 1D) for robust regime detection.
    Returns dict with indicators for each timeframe.
    """
    timeframes = {"1h": 100, "4h": 200, "1D": 100}
    results = {}
    
    for tf, limit in timeframes.items():
        klines = fetch_klines(symbol, tf, limit)
        if klines and len(klines) >= 50:
            results[tf] = compute_all_indicators(klines, tf)
        else:
            results[tf] = {}
    
    return results


def compute_multi_timeframe_regime(symbol: str, direction: str = "LONG") -> dict:
    """
    Compute regime using multiple timeframes for robust detection.
    Returns consensus regime with confidence based on alignment across timeframes.
    
    Args:
        symbol: Trading symbol (e.g., "BTCUSDT")
        direction: Trading direction ("LONG" or "SHORT")
    """
    multi_tf = fetch_multi_timeframe(symbol)
    
    if not multi_tf or all(not v for v in multi_tf.values()):
        return {
            "regime": MarketRegime.UNKNOWN,
            "confidence": 0,
            "timeframe_alignment": 0,
            "details": {}
        }
    
    regime_votes = {MarketRegime.BULL: 0, MarketRegime.BEAR: 0, 
                   MarketRegime.SIDEWAYS: 0, MarketRegime.VOLATILE: 0}
    total_confidence = 0
    valid_count = 0
    regime_details = {}
    
    for tf, indicators in multi_tf.items():
        if not indicators:
            continue
        
        # Compute regime for each timeframe (use cached indicators, don't re-fetch)
        regime_data = compute_regime(None, indicators)
        
        regime = regime_data.get("regime", MarketRegime.UNKNOWN)
        conf = regime_data.get("confidence", 0)
        
        if regime in regime_votes:
            regime_votes[regime] += 1
            total_confidence += conf
            valid_count += 1
            regime_details[tf] = regime.value
    
    if valid_count == 0:
        return {
            "regime": MarketRegime.UNKNOWN,
            "confidence": 0,
            "timeframe_alignment": 0,
            "details": {}
        }
    
    # Determine consensus regime
    consensus_regime = max(regime_votes, key=regime_votes.get)
    votes = regime_votes[consensus_regime]
    
    # Alignment: how many timeframes agree (1.0 = all agree)
    alignment = votes / valid_count if valid_count > 0 else 0
    
    # Confidence based on alignment and individual timeframe confidence
    base_confidence = total_confidence / valid_count if valid_count > 0 else 0
    final_confidence = base_confidence * (0.5 + alignment * 0.5)  # Boost for alignment
    
    return {
        "regime": consensus_regime,
        "confidence": round(final_confidence, 2),
        "timeframe_alignment": round(alignment, 2),
        "regime_votes": {k.value: v for k, v in regime_votes.items()},
        "valid_timeframes": valid_count,
        "details": regime_details
    }


def compute_regime(klines: list, indicators: dict) -> dict:
    """Detect market regime with enhanced multi-indicator approach."""
    if not klines or len(klines) < 60:
        return {"regime": MarketRegime.UNKNOWN, "confidence": 0, "indicators": {}}
    
    df = pd.DataFrame(klines)
    closes = df["close"]
    current_price = closes.iloc[-1]
    
    # Get key values from indicators
    adx = indicators.get("adx", 0)
    atr_pct = indicators.get("atr_pct", 0)
    trend = indicators.get("trend", TrendDirection.UNKNOWN)
    momentum_20 = indicators.get("momentum_20d_pct", 0)
    rsi = indicators.get("rsi", 50)
    adx_strong = adx > 25  # Strong trend
    adx_weak = adx < 20  # Weak/no trend
    
    # Additional indicators for regime detection
    supertrend_dir = indicators.get("supertrend_direction", "neutral")
    psar_dir = indicators.get("psar_direction", "neutral")
    composite_bull = indicators.get("composite_bullish_score", 0)
    composite_bear = indicators.get("composite_bearish_score", 0)
    
    # Price vs SMA
    sma_50 = closes.rolling(50).mean().iloc[-1]
    price_vs_sma = (current_price - sma_50) / sma_50 if sma_50 > 0 else 0
    
    # Determine regime based on multiple factors including new indicators
    bullish_alignment = sum([adx_strong, momentum_20 > 5, price_vs_sma > 0.05, 
                            supertrend_dir == "bullish", psar_dir == "bullish", composite_bull > 8])
    bearish_alignment = sum([adx_strong, momentum_20 < -5, price_vs_sma < -0.05,
                            supertrend_dir == "bearish", psar_dir == "bearish", composite_bear > 8])
    
    if bullish_alignment >= 4:
        regime = MarketRegime.BULL
        confidence = min(0.9, 0.6 + abs(momentum_20) * 0.03 + composite_bull * 0.02)
    elif bearish_alignment >= 4:
        regime = MarketRegime.BEAR
        confidence = min(0.9, 0.6 + abs(momentum_20) * 0.03 + composite_bear * 0.02)
    elif adx_weak and abs(price_vs_sma) < 0.03 and abs(momentum_20) < 3:
        regime = MarketRegime.SIDEWAYS
        confidence = min(0.85, 0.5 + (0.03 - abs(price_vs_sma)) * 5)
    elif atr_pct > 5 or adx < 15:
        regime = MarketRegime.VOLATILE
        confidence = 0.5
    else:
        # Mixed signals - determine based on composite scores
        net_composite = composite_bull - composite_bear
        if net_composite > 3:
            regime = MarketRegime.BULL
            confidence = 0.4
        elif net_composite < -3:
            regime = MarketRegime.BEAR
            confidence = 0.4
        else:
            regime = MarketRegime.SIDEWAYS
            confidence = 0.4
    
    # Additional regime details
    volatility_level = "EXTREME" if atr_pct > 6 else "HIGH" if atr_pct > 4 else "NORMAL" if atr_pct > 2 else "LOW"
    
    return {
        "regime": regime,
        "confidence": round(confidence, 2),
        "indicators": {
            "price_vs_sma_pct": round(price_vs_sma * 100, 2),
            "momentum_20d_pct": round(momentum_20, 2),
            "adx": round(adx, 2),
            "atr_pct": round(atr_pct, 2),
            "volatility_level": volatility_level,
            "trend_direction": trend,
            "supertrend_direction": supertrend_dir,
            "psar_direction": psar_dir,
            "composite_bullish": composite_bull,
            "composite_bearish": composite_bear,
        }
    }


def compute_signal_strength(indicators: dict, direction: str) -> dict:
    """
    Compute overall signal strength based on all technical indicators.
    Returns breakdown of bullish/bearish signals.
    """
    bullish_signals = []
    bearish_signals = []
    neutral_signals = []
    
    # RSI
    rsi = indicators.get("rsi", 50)
    if rsi < 30:
        bullish_signals.append(("rsi_oversold", rsi))
    elif rsi > 70:
        bearish_signals.append(("rsi_overbought", rsi))
    else:
        neutral_signals.append(("rsi_neutral", rsi))
    
    # MACD
    macd_dir = indicators.get("macd_direction", "neutral")
    if macd_dir == "bullish":
        bullish_signals.append(("macd_bullish", indicators.get("macd_histogram", 0)))
    elif macd_dir == "bearish":
        bearish_signals.append(("macd_bearish", indicators.get("macd_histogram", 0)))
    else:
        neutral_signals.append(("macd_neutral", 0))
    
    # Stochastic
    stoch_k = indicators.get("stoch_k", 50)
    if stoch_k < 20:
        bullish_signals.append(("stoch_oversold", stoch_k))
    elif stoch_k > 80:
        bearish_signals.append(("stoch_overbought", stoch_k))
    
    # Bollinger Bands
    pct_b = indicators.get("bb_pct_b", 0.5)
    if pct_b < 0.2:
        bullish_signals.append(("bb_lower_band", pct_b))
    elif pct_b > 0.8:
        bearish_signals.append(("bb_upper_band", pct_b))
    
    # ADX trend strength
    adx = indicators.get("adx", 0)
    if adx > 25:
        if direction == "LONG":
            bullish_signals.append(("adx_strong_trend", adx))
        else:
            bearish_signals.append(("adx_strong_trend", adx))
    elif adx < 20:
        neutral_signals.append(("adx_weak_trend", adx))
    
    # CCI
    cci = indicators.get("cci", 0)
    if cci < -100:
        bullish_signals.append(("cci_oversold", cci))
    elif cci > 100:
        bearish_signals.append(("cci_overbought", cci))
    
    # Williams %R
    williams = indicators.get("williams_r", -50)
    if williams < -80:
        bullish_signals.append(("williams_oversold", williams))
    elif williams > -20:
        bearish_signals.append(("williams_overbought", williams))
    
    # MFI
    mfi = indicators.get("mfi", 50)
    if mfi < 20:
        bullish_signals.append(("mfi_oversold", mfi))
    elif mfi > 80:
        bearish_signals.append(("mfi_overbought", mfi))
    
    # VWAP
    vwap_dist = indicators.get("vwap_distance_pct", 0)
    if vwap_dist < -1:
        bullish_signals.append(("vwap_below", vwap_dist))
    elif vwap_dist > 1:
        bearish_signals.append(("vwap_above", vwap_dist))
    
    # Ichimoku
    ichimoku = indicators.get("ichimoku_trend", "neutral")
    if ichimoku == "bullish":
        bullish_signals.append(("ichimoku_bullish", 1))
    elif ichimoku == "bearish":
        bearish_signals.append(("ichimoku_bearish", 1))
    
    # Volume
    vol_ratio = indicators.get("volume_ratio", 1)
    vol_trend = indicators.get("obv_trend", "neutral")
    if vol_ratio > 1.5 and vol_trend == "accumulation":
        bullish_signals.append(("volume_accumulation", vol_ratio))
    elif vol_ratio > 1.5 and vol_trend == "distribution":
        bearish_signals.append(("volume_distribution", vol_ratio))
    
    # Trend alignment
    trend = indicators.get("trend", "UNKNOWN")
    if direction == "LONG" and "UP" in trend:
        bullish_signals.append(("trend_aligned", trend))
    elif direction == "SHORT" and "DOWN" in trend:
        bearish_signals.append(("trend_aligned", trend))
    
    # === NEW INDICATORS v3 ===
    # Supertrend
    supertrend_dir = indicators.get("supertrend_direction", "neutral")
    if supertrend_dir == "bullish" and direction == "LONG":
        bullish_signals.append(("supertrend_bullish", 1))
    elif supertrend_dir == "bearish" and direction == "SHORT":
        bearish_signals.append(("supertrend_bearish", 1))
    
    # Parabolic SAR
    psar_dir = indicators.get("psar_direction", "neutral")
    if psar_dir == "bullish" and direction == "LONG":
        bullish_signals.append(("psar_bullish", 1))
    elif psar_dir == "bearish" and direction == "SHORT":
        bearish_signals.append(("psar_bearish", 1))
    
    # Keltner Channel squeeze
    if indicators.get("kc_squeeze", False):
        neutral_signals.append(("kc_squeeze", 1))
    
    # Donchian breakout
    donchian = indicators.get("donchian_signal", "neutral")
    if donchian == "bullish_breakout":
        bullish_signals.append(("donchian_breakout", 1))
    elif donchian == "bearish_breakout":
        bearish_signals.append(("donchian_breakout", 1))
    
    # Pivot point zone
    pivot_zone = indicators.get("pivot_zone", "neutral")
    if "bullish" in pivot_zone and direction == "LONG":
        bullish_signals.append(("pivot_zone", 1))
    elif "bearish" in pivot_zone and direction == "SHORT":
        bearish_signals.append(("pivot_zone", 1))
    
    # Composite score validation
    composite_bull = indicators.get("composite_bullish_score", 0)
    composite_bear = indicators.get("composite_bearish_score", 0)
    if composite_bull >= 10:
        bullish_signals.append(("composite_strong_bull", composite_bull))
    elif composite_bear >= 10:
        bearish_signals.append(("composite_strong_bear", composite_bear))
    
    # Calculate net signal
    net_signals = len(bullish_signals) - len(bearish_signals)
    
    # Determine signal strength
    if net_signals >= 4:
        strength = "STRONG"
    elif net_signals >= 2:
        strength = "MODERATE"
    elif net_signals >= 0:
        strength = "WEAK"
    elif net_signals >= -2:
        strength = "BEARISH_WEAK"
    else:
        strength = "BEARISH_STRONG"
    
    return {
        "strength": strength,
        "net_signals": net_signals,
        "bullish_count": len(bullish_signals),
        "bearish_count": len(bearish_signals),
        "neutral_count": len(neutral_signals),
        "bullish_signals": [s[0] for s in bullish_signals],
        "bearish_signals": [s[0] for s in bearish_signals],
    }


def calculate_enhanced_score(
    pick: dict,
    indicators: dict,
    regime_data: dict,
    confluence_data: dict,
    asset_class: AssetClass
) -> dict:
    """Calculate enhanced conviction score with all technical indicators."""
    base_confidence = pick.get("confidence_pct", 50)
    direction = pick.get("direction", "LONG").upper()
    
    score = base_confidence
    breakdown = {"base": base_confidence}
    notes = []
    warnings = []
    
    regime = regime_data.get("regime", MarketRegime.UNKNOWN)
    regime_confidence = regime_data.get("confidence", 0)
    
    # === REGIME-BASED ADJUSTMENTS ===
    if regime == MarketRegime.BULL:
        if direction == "LONG":
            score += 12
            breakdown["bull_long"] = 12
            notes.append("Regime-aligned LONG in BULL market")
        else:
            score -= 10
            breakdown["bull_short"] = -10
            warnings.append("Counter-trend SHORT in BULL market - risky")
            
    elif regime == MarketRegime.BEAR:
        if direction == "SHORT":
            score += 12
            breakdown["bear_short"] = 12
            notes.append("Regime-aligned SHORT in BEAR market")
        else:
            score -= 10
            breakdown["bear_long"] = -10
            warnings.append("Counter-trend LONG in BEAR market - risky")
            
    elif regime == MarketRegime.SIDEWAYS:
        score -= 3
        breakdown["sideways"] = -3
        notes.append("Sideways market - use tight stops")
    
    elif regime == MarketRegime.VOLATILE:
        score -= 5
        breakdown["volatile"] = -5
        warnings.append("High volatility - reduce position size")
    
    # Regime confidence
    if regime_confidence > 0.7:
        score += 5
        breakdown["regime_confidence"] = 5
    
    # === SIGNAL STRENGTH ===
    signal_strength = compute_signal_strength(indicators, direction)
    strength = signal_strength.get("strength", "WEAK")
    
    if "STRONG" in strength and direction == "LONG":
        score += 10
        breakdown["strong_bullish_signal"] = 10
    elif "STRONG" in strength and direction == "SHORT":
        score += 10
        breakdown["strong_bearish_signal"] = 10
    elif "MODERATE" in strength:
        score += 5
        breakdown["moderate_signal"] = 5
    elif "BEARISH" in strength and direction == "LONG":
        score -= 8
        breakdown["signal_mismatch"] = -8
        warnings.append("Bearish technicals but LONG direction")
    elif "BEARISH" in strength and direction == "SHORT":
        score += 3
        breakdown["signal_aligned"] = 3
    
    # === CROSS-ASSET CONFLUENCE ===
    if confluence_data.get("confluence", False):
        score += 8
        breakdown["cross_asset_confluence"] = 8
        group = confluence_data.get("group", "unknown")
        notes.append(f"Cross-asset confluence: {group}")
    
    # === TECHNICAL INDICATOR VALIDATION ===
    
    # RSI validation
    rsi = indicators.get("rsi", 50)
    if direction == "LONG" and rsi < 35:
        score += 5
        breakdown["rsi_oversold"] = 5
    elif direction == "SHORT" and rsi > 65:
        score += 5
        breakdown["rsi_overbought"] = 5
    elif direction == "LONG" and rsi > 75:
        score -= 5
        breakdown["rsi_overbought_long"] = -5
        warnings.append("RSI overbought for LONG")
    
    # MACD validation
    macd_dir = indicators.get("macd_direction", "neutral")
    if direction == "LONG" and macd_dir == "bullish":
        score += 5
        breakdown["macd_bullish"] = 5
    elif direction == "SHORT" and macd_dir == "bearish":
        score += 5
        breakdown["macd_bearish"] = 5
    
    # ADX trend confirmation
    adx = indicators.get("adx", 0)
    if adx > 30 and (direction == "LONG" or direction == "SHORT"):
        score += 3
        breakdown["strong_trend_adx"] = 3
    elif adx < 15:
        score -= 3
        breakdown["weak_trend_adx"] = -3
    
    # Volume validation
    vol_ratio = indicators.get("volume_ratio", 1)
    if vol_ratio > 2.0:
        score += 3
        breakdown["high_volume"] = 3
        notes.append("High volume expansion")
    elif vol_ratio < 0.5:
        warnings.append("Low volume - weak conviction")
    
    # Bollinger squeeze (volatility compression = potential breakout)
    if indicators.get("bb_squeeze", False):
        score += 4
        breakdown["bb_squeeze"] = 4
        notes.append("Bollinger squeeze - volatility compression")
    
    # VWAP distance
    vwap_dist = indicators.get("vwap_distance_pct", 0)
    if abs(vwap_dist) < 0.5:
        score += 2
        breakdown["near_vwap"] = 2
    
    # === ASSET CLASS SPECIFIC ===
    if asset_class == AssetClass.CRYPTO:
        if regime == MarketRegime.VOLATILE:
            warnings.append("High volatility regime + crypto - use smaller size")
    elif asset_class == AssetClass.FOREX:
        score = min(score, 80)
    
    # === CAP AND VALIDATE ===
    final_score = min(max(score, 0), 100)
    
    # Determine validation status
    if final_score >= 80 and len(warnings) == 0:
        validation = "high_conviction"
    elif final_score >= 65:
        validation = "moderate"
    else:
        validation = "low_confidence"
    
    if final_score >= 90:
        warnings.append("EXTREME SCORE - verify manually")
    if final_score < 25:
        warnings.append("Very low score - likely to fail")
    
    return {
        "enhanced_score": final_score,
        "breakdown": breakdown,
        "validation": validation,
        "regime": regime,
        "regime_confidence": regime_confidence,
        "signal_strength": signal_strength.get("strength", "UNKNOWN"),
        "confluence": confluence_data.get("confluence", False),
        "asset_class": asset_class.value,
        "notes": notes,
        "warnings": warnings,
        "technical_indicators": indicators,
        "recommendations": generate_recommendations(regime, direction, asset_class, final_score, indicators)
    }


def generate_recommendations(regime: str, direction: str, asset_class: AssetClass, score: float, indicators: dict) -> dict:
    """Generate position sizing and risk recommendations."""
    recs = {}
    
    # Position size
    if score >= 80:
        recs["position_size"] = "8-10% of portfolio"
        recs["confidence"] = "HIGH"
    elif score >= 65:
        recs["position_size"] = "5-7% of portfolio"
        recs["confidence"] = "MODERATE"
    else:
        recs["position_size"] = "2-4% of portfolio"
        recs["confidence"] = "LOW"
    
    # Asset class TP/SL
    asset_config = get_asset_config(asset_class)
    recs["stop_loss_pct"] = f"{asset_config.default_sl_pct * 100:.1f}%"
    recs["take_profit_pct"] = f"{asset_config.default_tp_pct * 100:.1f}%"
    
    # Regime advice
    regime_advice = {
        MarketRegime.BULL: "Trend is your friend - use trailing stops",
        MarketRegime.BEAR: "Protect gains - tighter stops recommended",
        MarketRegime.SIDEWAYS: "Range-bound - book profits at range edges",
        MarketRegime.VOLATILE: "High volatility - reduce size by 50%",
    }
    recs["regime_advice"] = regime_advice.get(regime, "Monitor closely")
    
    # ATR-based position sizing
    atr_pct = indicators.get("atr_pct", 0)
    if atr_pct > 5:
        recs["volatility_warning"] = f"HIGH volatility: {atr_pct:.1f}% ATR"
        recs["suggested_size_reduction"] = "50%"
    elif atr_pct < 1.5:
        recs["volatility_warning"] = f"Low volatility: {atr_pct:.1f}% ATR"
        recs["suggested_size_increase"] = "25%"
    
    return recs


def compute_cross_asset_confluence(symbol: str, all_picks: list) -> dict:
    """Detect cross-asset confluence."""
    CONFLUENCE_PAIRS = [
        (["BTCUSDT", "BTC", "GBTC", "BITO", "IBIT"], "Bitcoin"),
        (["ETHUSDT", "ETH", "ETHE", "EETH"], "Ethereum"),
        (["GC=F", "GLD", "IAU"], "Gold"),
        (["SI=F", "SLV", "SIVR"], "Silver"),
        (["CL=F", "USO", "UCO"], "Oil"),
        (["ES=F", "SPY", "VOO", "IVV"], "S&P 500"),
        (["NQ=F", "QQQ", "QQQM"], "Nasdaq"),
        (["YM=F", "DIA"], "Dow"),
        (["RTY=F", "IWM", "VTWO"], "Russell 2000"),
    ]
    
    symbol_upper = symbol.upper().replace("USDT", "")
    matched_group = None
    group_name = None
    
    for group, name in CONFLUENCE_PAIRS:
        if any(symbol_upper in s.upper() for s in group):
            matched_group = group
            group_name = name
            break
    
    if not matched_group:
        return {"confluence": False, "group": None, "aligned_count": 0}
    
    aligned_count = 0
    total_in_group = 0
    
    for pick in all_picks:
        pick_symbol = pick.get("symbol", pick.get("symbol_hint", "")).upper().replace("USDT", "")
        
        if any(pick_symbol in s.upper() for s in matched_group):
            total_in_group += 1
            direction = (pick.get("direction") or "LONG").upper()
            if direction in ["LONG", "SHORT"]:
                aligned_count += 1
    
    has_confluence = aligned_count > 1 and (aligned_count / max(total_in_group, 1)) > 0.5
    
    return {
        "confluence": has_confluence,
        "group": group_name,
        "aligned_count": aligned_count,
        "total_in_group": total_in_group
    }


class EnhancedTechnicalScorer:
    """
    Enhanced technical scoring for hyrotrader picks.
    Uses multi-timeframe regime detection for robust trend confirmation.
    """
    
    def __init__(self, fetch_data: bool = True, use_multi_timeframe: bool = True):
        self.fetch_data = fetch_data
        self.use_multi_timeframe = use_multi_timeframe
        self.indicators_cache: dict[str, dict] = {}
        self.multi_tf_cache: dict[str, dict] = {}
        self.regime_cache: dict[str, dict] = {}
        
    def score_picks(self, picks: list) -> list:
        """Score all picks with enhanced technical analysis."""
        enhanced_picks = []
        
        for pick in picks:
            symbol = pick.get("symbol_hint", pick.get("symbol", "")).replace("(match Hyro symbol)", "").strip()
            direction = pick.get("direction", "LONG").upper()
            
            # Normalize symbol
            if not symbol.endswith("USDT"):
                symbol = symbol.replace("USDT", "") + "USDT"

            # Sim 2026-04-10: BTC-short stopped out against 8 correct LONG calls
            # Hedge SHORTs on BTC/ETH are redundant in strong uptrends — skip them
            _pick_regime = str(pick.get("regime", "")).lower()
            if (direction == "SHORT"
                    and symbol in ("BTCUSDT", "ETHUSDT")
                    and _pick_regime in ("strong_uptrend", "uptrend", "bull")):
                continue  # skip this pick

            # Get asset class
            asset_class = classify_asset(symbol)
            
            # Get indicators (cached) - pass direction for composite scoring
            if symbol not in self.indicators_cache and self.fetch_data:
                klines = fetch_klines(symbol, "4h", 200)
                if klines:
                    self.indicators_cache[symbol] = compute_all_indicators(klines, "4h", direction)
                else:
                    self.indicators_cache[symbol] = {}
            
            indicators = self.indicators_cache.get(symbol, {})
            
            # Get regime data - use multi-timeframe if enabled
            if symbol not in self.regime_cache:
                if self.use_multi_timeframe and self.fetch_data:
                    # Try multi-timeframe regime detection
                    if symbol not in self.multi_tf_cache:
                        self.multi_tf_cache[symbol] = compute_multi_timeframe_regime(symbol, direction)
                    regime_data = self.multi_tf_cache[symbol]
                    # Also store in regime_cache for consistent caching
                    self.regime_cache[symbol] = regime_data
                elif indicators:
                    self.regime_cache[symbol] = compute_regime(None, indicators)
                    regime_data = self.regime_cache[symbol]
                else:
                    regime_data = {"regime": MarketRegime.UNKNOWN, "confidence": 0}
            else:
                regime_data = self.regime_cache.get(symbol, {"regime": MarketRegime.UNKNOWN, "confidence": 0})
            
            # Get cross-asset confluence
            confluence_data = compute_cross_asset_confluence(symbol, picks)
            
            # Calculate enhanced score
            scoring = calculate_enhanced_score(pick, indicators, regime_data, confluence_data, asset_class)
            
            # Create enhanced pick
            enhanced = {
                **pick,
                "asset_class": asset_class.value,
                "regime": scoring["regime"],
                "regime_confidence": scoring["regime_confidence"],
                "signal_strength": scoring["signal_strength"],
                "confluence_detected": scoring["confluence"],
                "enhanced_scoring": scoring,
                "processed_at": datetime.now(timezone.utc).isoformat()
            }
            
            enhanced_picks.append(enhanced)
            
            if self.fetch_data:
                time.sleep(0.2)
        
        return enhanced_picks
    
    def get_summary(self, enhanced_picks: list) -> dict:
        """Get summary statistics."""
        total = len(enhanced_picks)
        
        regimes = {}
        validations = {}
        asset_classes = {}
        signal_strengths = {}
        
        for pick in enhanced_picks:
            regime = pick.get("regime", "UNKNOWN")
            validation = pick.get("enhanced_scoring", {}).get("validation", "unknown")
            asset_class = pick.get("asset_class", "UNKNOWN")
            strength = pick.get("signal_strength", "UNKNOWN")
            
            regimes[regime] = regimes.get(regime, 0) + 1
            validations[validation] = validations.get(validation, 0) + 1
            asset_classes[asset_class] = asset_classes.get(asset_class, 0) + 1
            signal_strengths[strength] = signal_strengths.get(strength, 0) + 1
        
        return {
            "total_picks": total,
            "regimes": regimes,
            "validations": validations,
            "asset_classes": asset_classes,
            "signal_strengths": signal_strengths,
            "avg_score": sum(p.get("enhanced_scoring", {}).get("enhanced_score", 0) for p in enhanced_picks) / max(total, 1)
        }


def main():
    """Main function to enhance hyrotrader picks."""
    print("=" * 60)
    print("HYROTRADER ENHANCED TECHNICAL SCORING v3")
    print("Multi-timeframe regime detection + 20+ technical indicators")
    print("=" * 60)
    
    if not _PICKS_PATH.exists():
        print(f"ERROR: Picks file not found: {_PICKS_PATH}")
        return
        
    with open(_PICKS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    
    picks = data.get("picks", [])
    print(f"\nLoaded {len(picks)} hyrotrader picks")
    
    # Score with enhanced technical analysis
    scorer = EnhancedTechnicalScorer(fetch_data=True)
    enhanced_picks = scorer.score_picks(picks)
    
    # Get summary
    summary = scorer.get_summary(enhanced_picks)
    
    print("\n" + "=" * 60)
    print("ENHANCEMENT SUMMARY")
    print("=" * 60)
    print(f"Total picks: {summary['total_picks']}")
    print(f"Average score: {summary['avg_score']:.1f}")
    print(f"\nRegimes: {summary['regimes']}")
    print(f"Validations: {summary['validations']}")
    print(f"Signal strengths: {summary['signal_strengths']}")
    
    # Show top picks
    print("\n" + "=" * 60)
    print("TOP 5 PICKS BY SCORE")
    print("=" * 60)
    
    sorted_picks = sorted(
        enhanced_picks,
        key=lambda p: p.get("enhanced_scoring", {}).get("enhanced_score", 0),
        reverse=True
    )
    
    for i, pick in enumerate(sorted_picks[:5]):
        score_data = pick.get("enhanced_scoring", {})
        score = score_data.get("enhanced_score", 0)
        regime = pick.get("regime", "UNKNOWN")
        direction = pick.get("direction", "LONG")
        strength = pick.get("signal_strength", "UNKNOWN")
        symbol = pick.get("symbol_hint", pick.get("symbol", "")).replace("(match Hyro symbol)", "").strip()
        
        print(f"{i+1}. {symbol} | {direction} | Score: {score} | Regime: {regime} | Signal: {strength}")
    
    # Save results
    output_data = {
        "picks": enhanced_picks,
        "summary": summary,
        "enhanced_at": datetime.now(timezone.utc).isoformat()
    }
    
    with open(_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, default=str)
    
    print(f"\nResults saved to: {_OUTPUT_PATH}")


if __name__ == "__main__":
    main()