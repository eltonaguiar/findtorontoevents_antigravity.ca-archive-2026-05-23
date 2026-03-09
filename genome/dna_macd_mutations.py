#!/usr/bin/env python3
"""
DNA MACD Mutations — MACD-Based Trading Strategy Variants
==========================================================

8 MACD mutation strategies with different parameters and signal logic,
all based on the standard MACD indicator (EMA-based, like TradingView default).

Mutation Variants:
  1. macd_classic_crossover    — Standard MACD(12,26,9) crossover (baseline)
  2. macd_fast_scalp           — Faster MACD(8,17,6) for 1h scalping
  3. macd_histogram_reversal   — Histogram slope analysis for early entries/exits
  4. macd_zero_line_bounce     — MACD bouncing off zero line (trend pullback)
  5. macd_divergence_hunter    — Price/MACD divergence detection (highest conviction)
  6. macd_multi_timeframe      — 1h + 4h MACD alignment required
  7. macd_rsi_confluence       — MACD crossover + RSI(14) confirmation
  8. macd_volume_confirmed     — MACD crossover + volume > 1.5x average

All mutations are SANDBOX tier until proven via forward testing.

Data Sources: Binance API (klines)
Output: Standard pick format consumed by forward_validator / battleground pipeline
"""

from __future__ import annotations

import json
import math
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

# ── Path setup ────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# Try importing indicators from ml_battleground shared
try:
    sys.path.insert(0, str(ROOT / "ml_battleground"))
    from shared.indicators import rsi, atr, sma, ema
    _HAS_INDICATORS = True
except ImportError:
    _HAS_INDICATORS = False

if not _HAS_INDICATORS:
    # Inline fallback indicators
    def sma(series: pd.Series, period: int) -> pd.Series:
        return series.rolling(period).mean()

    def ema(series: pd.Series, period: int) -> pd.Series:
        return series.ewm(span=period, adjust=False).mean()

    def rsi(close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / loss.replace(0, np.nan)
        return (100 - 100 / (1 + rs)).fillna(50.0)

    def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        return tr.rolling(period).mean()


# ── Helpers ───────────────────────────────────────────────────────────────

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _smart_round(value: float) -> float:
    if value is None or not np.isfinite(value):
        return 0.0
    if abs(value) >= 1000:
        return round(value, 2)
    if abs(value) >= 1:
        return round(value, 4)
    if abs(value) >= 0.01:
        return round(value, 6)
    return round(value, 8)


def _macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """Compute MACD using EMA (TradingView-compatible). Returns (macd_line, signal_line, histogram)."""
    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def _base_signal(strategy: str, symbol: str, signal_type: str, entry: float,
                 tp: float, sl: float, confidence: float, reason: str,
                 trust_weight: float = 0.3, **extra) -> dict:
    """Create standardized signal dict with MACD mutation metadata."""
    rr = 0.0
    if signal_type == "BUY" and entry > sl:
        rr = (tp - entry) / (entry - sl)
    elif signal_type == "SELL" and sl > entry:
        rr = (entry - tp) / (sl - entry)

    sig = {
        "strategy": strategy,
        "symbol": symbol,
        "signal_type": signal_type,
        "direction": signal_type,
        "entry_price": _smart_round(entry),
        "take_profit": _smart_round(tp),
        "stop_loss": _smart_round(sl),
        "confidence": round(min(0.85, confidence), 4),
        "risk_reward": round(max(0, rr), 2),
        "reason": reason,
        "timestamp": _now_iso(),
        "category": "crypto",
        "trust_tier": "SANDBOX",
        "trust_weight": trust_weight,
        "source_system": "genome",
        "parent_system": "macd_dna_mutations",
        "mutation_type": strategy,
    }
    sig.update(extra)
    return sig


# ── Data Fetching (Binance klines) ────────────────────────────────────────

BINANCE_MIRRORS = [
    "https://api.binance.com", "https://api1.binance.com",
    "https://api2.binance.com", "https://api3.binance.com",
    "https://data-api.binance.vision",
]

SCAN_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "ADAUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT",
    "DOGEUSDT", "ATOMUSDT", "LTCUSDT", "TRXUSDT", "ETCUSDT",
    "MATICUSDT", "UNIUSDT", "AAVEUSDT", "FILUSDT", "APEUSDT",
]


def fetch_binance_klines(symbol: str, interval: str = "1h", limit: int = 300) -> pd.DataFrame:
    """Fetch OHLCV from Binance with mirror rotation."""
    for base in BINANCE_MIRRORS:
        url = f"{base}/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MACDMutations/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            if data and isinstance(data, list) and len(data) > 20:
                df = pd.DataFrame(data, columns=[
                    "open_time", "Open", "High", "Low", "Close", "Volume",
                    "close_time", "qav", "num_trades", "taker_buy_base",
                    "taker_buy_quote", "ignore"
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
                df.set_index("open_time", inplace=True)
                return df
        except Exception:
            continue
    return pd.DataFrame()


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 1: MACD CLASSIC CROSSOVER — MACD(12,26,9) baseline
# Standard crossover: BUY when MACD > signal, SELL when MACD < signal
# Trust weight: 0.35
# ═══════════════════════════════════════════════════════════════════════════

def macd_classic_crossover(data: dict) -> list[dict]:
    """
    Standard MACD(12,26,9) crossover.
    BUY when MACD line crosses above signal line.
    SELL when MACD line crosses below signal line.
    TP = 2x ATR, SL = 1.5x ATR.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 50:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, signal_line, histogram = _macd(close, 12, 26, 9)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        macd_now = float(macd_line.iloc[-1])
        macd_prev = float(macd_line.iloc[-2])
        sig_now = float(signal_line.iloc[-1])
        sig_prev = float(signal_line.iloc[-2])

        if pd.isna(macd_now) or pd.isna(sig_now) or pd.isna(macd_prev) or pd.isna(sig_prev):
            continue

        # Bullish crossover: MACD crosses above signal
        if macd_prev <= sig_prev and macd_now > sig_now:
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
            conf = 0.45 + min(0.25, abs(macd_now - sig_now) / current * 1000)
            signals.append(_base_signal(
                strategy="macd_classic_crossover",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD(12,26,9) bullish crossover, MACD={macd_now:.6f} > Signal={sig_now:.6f}",
                trust_weight=0.35,
            ))

        # Bearish crossover: MACD crosses below signal
        elif macd_prev >= sig_prev and macd_now < sig_now:
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
            conf = 0.45 + min(0.25, abs(sig_now - macd_now) / current * 1000)
            signals.append(_base_signal(
                strategy="macd_classic_crossover",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD(12,26,9) bearish crossover, MACD={macd_now:.6f} < Signal={sig_now:.6f}",
                trust_weight=0.35,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 2: MACD FAST SCALP — MACD(8,17,6) for quick entries
# Tighter TP/SL for scalping on 1h timeframe
# Trust weight: 0.25
# ═══════════════════════════════════════════════════════════════════════════

def macd_fast_scalp(data: dict) -> list[dict]:
    """
    Fast MACD(8,17,6) for scalping.
    Tighter risk management: TP = 1.5x ATR, SL = 1.0x ATR.
    Only triggers when histogram confirms momentum direction.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 30:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, signal_line, histogram = _macd(close, 8, 17, 6)
        atr_val = float(atr(df["High"], df["Low"], close, 10).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        macd_now = float(macd_line.iloc[-1])
        macd_prev = float(macd_line.iloc[-2])
        sig_now = float(signal_line.iloc[-1])
        sig_prev = float(signal_line.iloc[-2])
        hist_now = float(histogram.iloc[-1])

        if pd.isna(macd_now) or pd.isna(sig_now) or pd.isna(macd_prev) or pd.isna(sig_prev):
            continue

        # Bullish crossover with positive histogram confirmation
        if macd_prev <= sig_prev and macd_now > sig_now and hist_now > 0:
            tp = current + 1.5 * atr_val
            sl = current - 1.0 * atr_val
            conf = 0.40 + min(0.20, abs(hist_now) / current * 2000)
            signals.append(_base_signal(
                strategy="macd_fast_scalp",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"Fast MACD(8,17,6) bullish crossover, hist={hist_now:.6f}",
                trust_weight=0.25,
            ))

        # Bearish crossover with negative histogram confirmation
        elif macd_prev >= sig_prev and macd_now < sig_now and hist_now < 0:
            tp = current - 1.5 * atr_val
            sl = current + 1.0 * atr_val
            conf = 0.40 + min(0.20, abs(hist_now) / current * 2000)
            signals.append(_base_signal(
                strategy="macd_fast_scalp",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"Fast MACD(8,17,6) bearish crossover, hist={hist_now:.6f}",
                trust_weight=0.25,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 3: MACD HISTOGRAM REVERSAL — Momentum fading / expanding
# Entry on histogram expansion, exit on histogram decline
# Trust weight: 0.30
# ═══════════════════════════════════════════════════════════════════════════

def macd_histogram_reversal(data: dict) -> list[dict]:
    """
    Uses MACD(12,26,9) histogram slope as signal.
    BUY when histogram turns from declining to expanding (momentum shift up).
    SELL when histogram turns from expanding to declining (momentum fading).
    Requires 3 bars of context for slope analysis.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 50:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        _, _, histogram = _macd(close, 12, 26, 9)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        # Need 3 bars of histogram for slope analysis
        h3 = float(histogram.iloc[-3])
        h2 = float(histogram.iloc[-2])
        h1 = float(histogram.iloc[-1])

        if pd.isna(h3) or pd.isna(h2) or pd.isna(h1):
            continue

        slope_prev = h2 - h3
        slope_now = h1 - h2

        # Bullish reversal: histogram was declining, now expanding upward
        if slope_prev < 0 and slope_now > 0 and h1 > h2:
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
            momentum_shift = abs(slope_now - slope_prev)
            conf = 0.42 + min(0.25, momentum_shift / current * 500)
            signals.append(_base_signal(
                strategy="macd_histogram_reversal",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"Histogram reversal UP: slope {slope_prev:.6f} -> {slope_now:.6f}",
                trust_weight=0.30,
            ))

        # Bearish reversal: histogram was expanding, now declining
        elif slope_prev > 0 and slope_now < 0 and h1 < h2:
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
            momentum_shift = abs(slope_prev - slope_now)
            conf = 0.42 + min(0.25, momentum_shift / current * 500)
            signals.append(_base_signal(
                strategy="macd_histogram_reversal",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"Histogram reversal DOWN: slope {slope_prev:.6f} -> {slope_now:.6f}",
                trust_weight=0.30,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 4: MACD ZERO LINE BOUNCE — Trend pullback entries
# BUY when MACD bounces off zero from above (uptrend pullback)
# SELL when MACD bounces off zero from below (downtrend rally)
# Trust weight: 0.35
# ═══════════════════════════════════════════════════════════════════════════

def macd_zero_line_bounce(data: dict) -> list[dict]:
    """
    Trend-following: enter on pullbacks to the zero line.
    BUY when MACD approaches zero from above and turns back up.
    SELL when MACD approaches zero from below and turns back down.
    Zero zone defined as abs(MACD) < 0.3 * ATR to be scale-invariant.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 50:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, signal_line, _ = _macd(close, 12, 26, 9)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        # Look at recent MACD history (last 5 bars)
        macd_recent = [float(macd_line.iloc[-i]) for i in range(1, 6)]
        if any(pd.isna(v) for v in macd_recent):
            continue

        zero_zone = 0.3 * atr_val  # scale-invariant zero proximity

        # Bullish zero bounce: MACD was positive, dipped near zero, turning up
        # Check bars -4 to -2 were positive, bar -2 or -1 near zero, bar -1 turning up
        was_positive = all(v > 0 for v in macd_recent[2:])  # bars -3, -4, -5
        near_zero = abs(macd_recent[1]) < zero_zone  # bar -2 near zero
        turning_up = macd_recent[0] > macd_recent[1]  # bar -1 rising
        still_above = macd_recent[0] > -zero_zone  # didn't go deeply negative

        if was_positive and near_zero and turning_up and still_above:
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
            conf = 0.48 + min(0.20, (macd_recent[0] - macd_recent[1]) / current * 1000)
            signals.append(_base_signal(
                strategy="macd_zero_line_bounce",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD zero-line bounce UP: pullback to {macd_recent[1]:.6f}, now {macd_recent[0]:.6f}",
                trust_weight=0.35,
            ))

        # Bearish zero bounce: MACD was negative, rallied near zero, turning down
        was_negative = all(v < 0 for v in macd_recent[2:])
        near_zero_neg = abs(macd_recent[1]) < zero_zone
        turning_down = macd_recent[0] < macd_recent[1]
        still_below = macd_recent[0] < zero_zone

        if was_negative and near_zero_neg and turning_down and still_below:
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
            conf = 0.48 + min(0.20, abs(macd_recent[1] - macd_recent[0]) / current * 1000)
            signals.append(_base_signal(
                strategy="macd_zero_line_bounce",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD zero-line bounce DOWN: rally to {macd_recent[1]:.6f}, now {macd_recent[0]:.6f}",
                trust_weight=0.35,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 5: MACD DIVERGENCE HUNTER — Price/MACD divergence
# Most selective, highest conviction signals
# Trust weight: 0.40
# ═══════════════════════════════════════════════════════════════════════════

def macd_divergence_hunter(data: dict) -> list[dict]:
    """
    Detects price/MACD divergences over a lookback window.
    Bullish divergence: price makes lower low, MACD makes higher low.
    Bearish divergence: price makes higher high, MACD makes lower high.
    Uses 20-bar lookback for swing detection. Most selective variant.
    TP = 2.5x ATR, SL = 1.5x ATR (higher conviction = wider TP).
    """
    signals = []
    lookback = 20

    for symbol, df in data.items():
        if len(df) < lookback + 30:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, _, _ = _macd(close, 12, 26, 9)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        # Find swing lows and swing highs in recent history
        price_window = close.iloc[-lookback:]
        macd_window = macd_line.iloc[-lookback:]

        if macd_window.isna().any():
            continue

        # Find two most recent local lows (for bullish divergence)
        price_vals = price_window.values
        macd_vals = macd_window.values

        # Simple swing detection: find local minima/maxima
        lows_idx = []
        highs_idx = []
        for i in range(1, len(price_vals) - 1):
            if price_vals[i] < price_vals[i-1] and price_vals[i] < price_vals[i+1]:
                lows_idx.append(i)
            if price_vals[i] > price_vals[i-1] and price_vals[i] > price_vals[i+1]:
                highs_idx.append(i)

        # Bullish divergence: price lower low + MACD higher low
        if len(lows_idx) >= 2:
            prev_low_i = lows_idx[-2]
            curr_low_i = lows_idx[-1]
            price_lower_low = price_vals[curr_low_i] < price_vals[prev_low_i]
            macd_higher_low = macd_vals[curr_low_i] > macd_vals[prev_low_i]

            # Current bar should be near/after the divergence (within 3 bars)
            if price_lower_low and macd_higher_low and (len(price_vals) - 1 - curr_low_i) <= 3:
                tp = current + 2.5 * atr_val
                sl = current - 1.5 * atr_val
                div_strength = abs(macd_vals[curr_low_i] - macd_vals[prev_low_i]) / current
                conf = 0.55 + min(0.25, div_strength * 500)
                signals.append(_base_signal(
                    strategy="macd_divergence_hunter",
                    symbol=symbol,
                    signal_type="BUY",
                    entry=current,
                    tp=tp, sl=sl,
                    confidence=conf,
                    reason=f"Bullish divergence: price low {price_vals[curr_low_i]:.2f}<{price_vals[prev_low_i]:.2f}, MACD low rising",
                    trust_weight=0.40,
                ))

        # Bearish divergence: price higher high + MACD lower high
        if len(highs_idx) >= 2:
            prev_high_i = highs_idx[-2]
            curr_high_i = highs_idx[-1]
            price_higher_high = price_vals[curr_high_i] > price_vals[prev_high_i]
            macd_lower_high = macd_vals[curr_high_i] < macd_vals[prev_high_i]

            if price_higher_high and macd_lower_high and (len(price_vals) - 1 - curr_high_i) <= 3:
                tp = current - 2.5 * atr_val
                sl = current + 1.5 * atr_val
                div_strength = abs(macd_vals[prev_high_i] - macd_vals[curr_high_i]) / current
                conf = 0.55 + min(0.25, div_strength * 500)
                signals.append(_base_signal(
                    strategy="macd_divergence_hunter",
                    symbol=symbol,
                    signal_type="SELL",
                    entry=current,
                    tp=tp, sl=sl,
                    confidence=conf,
                    reason=f"Bearish divergence: price high {price_vals[curr_high_i]:.2f}>{price_vals[prev_high_i]:.2f}, MACD high falling",
                    trust_weight=0.40,
                ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 6: MACD MULTI-TIMEFRAME — 1h + 4h alignment
# Only enters when both timeframes agree on direction
# Trust weight: 0.40
# ═══════════════════════════════════════════════════════════════════════════

def macd_multi_timeframe(data_1h: dict, data_4h: dict) -> list[dict]:
    """
    Multi-timeframe MACD alignment.
    Only triggers when 1h MACD crossover aligns with 4h MACD direction.
    1h provides entry timing, 4h provides trend confirmation.
    TP = 2.5x ATR(1h), SL = 1.5x ATR(1h).
    """
    signals = []

    for symbol in data_1h:
        df_1h = data_1h.get(symbol)
        df_4h = data_4h.get(symbol)
        if df_1h is None or df_4h is None:
            continue
        if len(df_1h) < 50 or len(df_4h) < 50:
            continue

        close_1h = df_1h["Close"]
        close_4h = df_4h["Close"]
        current = float(close_1h.iloc[-1])
        if current <= 0:
            continue

        macd_1h, sig_1h, _ = _macd(close_1h, 12, 26, 9)
        macd_4h, sig_4h, _ = _macd(close_4h, 12, 26, 9)
        atr_val = float(atr(df_1h["High"], df_1h["Low"], close_1h, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        m1_now = float(macd_1h.iloc[-1])
        m1_prev = float(macd_1h.iloc[-2])
        s1_now = float(sig_1h.iloc[-1])
        s1_prev = float(sig_1h.iloc[-2])
        m4_now = float(macd_4h.iloc[-1])
        s4_now = float(sig_4h.iloc[-1])

        if any(pd.isna(v) for v in [m1_now, m1_prev, s1_now, s1_prev, m4_now, s4_now]):
            continue

        # Bullish: 1h crossover up + 4h MACD > signal (uptrend)
        if m1_prev <= s1_prev and m1_now > s1_now and m4_now > s4_now:
            tp = current + 2.5 * atr_val
            sl = current - 1.5 * atr_val
            conf = 0.55 + min(0.20, abs(m4_now - s4_now) / current * 500)
            signals.append(_base_signal(
                strategy="macd_multi_timeframe",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MTF BUY: 1h crossover + 4h bullish (4h MACD={m4_now:.6f} > sig={s4_now:.6f})",
                trust_weight=0.40,
            ))

        # Bearish: 1h crossover down + 4h MACD < signal (downtrend)
        elif m1_prev >= s1_prev and m1_now < s1_now and m4_now < s4_now:
            tp = current - 2.5 * atr_val
            sl = current + 1.5 * atr_val
            conf = 0.55 + min(0.20, abs(s4_now - m4_now) / current * 500)
            signals.append(_base_signal(
                strategy="macd_multi_timeframe",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MTF SELL: 1h crossover + 4h bearish (4h MACD={m4_now:.6f} < sig={s4_now:.6f})",
                trust_weight=0.40,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 7: MACD + RSI CONFLUENCE — Double confirmation
# MACD crossover + RSI not overbought/oversold filter
# Trust weight: 0.35
# ═══════════════════════════════════════════════════════════════════════════

def macd_rsi_confluence(data: dict) -> list[dict]:
    """
    MACD(12,26,9) crossover with RSI(14) confirmation.
    BUY when MACD crosses up AND RSI < 45 (room to run, not overbought).
    SELL when MACD crosses down AND RSI > 55 (room to fall, not oversold).
    TP = 2x ATR, SL = 1.5x ATR.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 50:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, signal_line, _ = _macd(close, 12, 26, 9)
        rsi_14 = rsi(close, 14)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        macd_now = float(macd_line.iloc[-1])
        macd_prev = float(macd_line.iloc[-2])
        sig_now = float(signal_line.iloc[-1])
        sig_prev = float(signal_line.iloc[-2])
        rsi_now = float(rsi_14.iloc[-1])

        if any(pd.isna(v) for v in [macd_now, macd_prev, sig_now, sig_prev, rsi_now]):
            continue

        # Bullish: MACD crossover up + RSI < 45
        if macd_prev <= sig_prev and macd_now > sig_now and rsi_now < 45:
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
            conf = 0.50 + min(0.25, (45 - rsi_now) / 100)
            signals.append(_base_signal(
                strategy="macd_rsi_confluence",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD bullish crossover + RSI={rsi_now:.1f} (below 45, room to run)",
                trust_weight=0.35,
            ))

        # Bearish: MACD crossover down + RSI > 55
        elif macd_prev >= sig_prev and macd_now < sig_now and rsi_now > 55:
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
            conf = 0.50 + min(0.25, (rsi_now - 55) / 100)
            signals.append(_base_signal(
                strategy="macd_rsi_confluence",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD bearish crossover + RSI={rsi_now:.1f} (above 55, room to fall)",
                trust_weight=0.35,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# STRATEGY 8: MACD VOLUME CONFIRMED — Volume spike validation
# MACD crossover only when volume > 1.5x average
# Trust weight: 0.35
# ═══════════════════════════════════════════════════════════════════════════

def macd_volume_confirmed(data: dict) -> list[dict]:
    """
    MACD(12,26,9) crossover with volume confirmation.
    Only valid when current volume > 1.5x 20-period average volume.
    Higher volume = institutional participation = more reliable moves.
    TP = 2x ATR, SL = 1.5x ATR.
    """
    signals = []

    for symbol, df in data.items():
        if len(df) < 50:
            continue

        close = df["Close"]
        volume = df["Volume"]
        current = float(close.iloc[-1])
        if current <= 0:
            continue

        macd_line, signal_line, _ = _macd(close, 12, 26, 9)
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if pd.isna(atr_val) or atr_val <= 0:
            continue

        macd_now = float(macd_line.iloc[-1])
        macd_prev = float(macd_line.iloc[-2])
        sig_now = float(signal_line.iloc[-1])
        sig_prev = float(signal_line.iloc[-2])

        if any(pd.isna(v) for v in [macd_now, macd_prev, sig_now, sig_prev]):
            continue

        # Volume confirmation check
        vol_avg = float(volume.rolling(20).mean().iloc[-1])
        vol_now = float(volume.iloc[-1])
        if pd.isna(vol_avg) or vol_avg <= 0:
            continue
        vol_ratio = vol_now / vol_avg

        if vol_ratio < 1.5:
            continue  # Volume too low, skip

        # Bullish crossover + volume confirmation
        if macd_prev <= sig_prev and macd_now > sig_now:
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
            conf = 0.48 + min(0.25, (vol_ratio - 1.5) * 0.1)
            signals.append(_base_signal(
                strategy="macd_volume_confirmed",
                symbol=symbol,
                signal_type="BUY",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD bullish crossover + volume {vol_ratio:.1f}x avg (confirmed)",
                trust_weight=0.35,
            ))

        # Bearish crossover + volume confirmation
        elif macd_prev >= sig_prev and macd_now < sig_now:
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
            conf = 0.48 + min(0.25, (vol_ratio - 1.5) * 0.1)
            signals.append(_base_signal(
                strategy="macd_volume_confirmed",
                symbol=symbol,
                signal_type="SELL",
                entry=current,
                tp=tp, sl=sl,
                confidence=conf,
                reason=f"MACD bearish crossover + volume {vol_ratio:.1f}x avg (confirmed)",
                trust_weight=0.35,
            ))

    return signals


# ═══════════════════════════════════════════════════════════════════════════
# MUTATION REGISTRY
# ═══════════════════════════════════════════════════════════════════════════

MACD_MUTATIONS = {
    "macd_classic_crossover": {
        "fn": macd_classic_crossover,
        "parent": "macd_dna",
        "mutation": "classic_crossover",
        "trust_weight": 0.35,
        "description": "Standard MACD(12,26,9) crossover — baseline",
        "needs_4h": False,
    },
    "macd_fast_scalp": {
        "fn": macd_fast_scalp,
        "parent": "macd_dna",
        "mutation": "fast_scalp",
        "trust_weight": 0.25,
        "description": "Faster MACD(8,17,6) for scalping — tighter TP/SL",
        "needs_4h": False,
    },
    "macd_histogram_reversal": {
        "fn": macd_histogram_reversal,
        "parent": "macd_dna",
        "mutation": "histogram_reversal",
        "trust_weight": 0.30,
        "description": "Histogram slope reversal — early momentum detection",
        "needs_4h": False,
    },
    "macd_zero_line_bounce": {
        "fn": macd_zero_line_bounce,
        "parent": "macd_dna",
        "mutation": "zero_line_bounce",
        "trust_weight": 0.35,
        "description": "MACD zero-line bounce — trend pullback entries",
        "needs_4h": False,
    },
    "macd_divergence_hunter": {
        "fn": macd_divergence_hunter,
        "parent": "macd_dna",
        "mutation": "divergence_hunter",
        "trust_weight": 0.40,
        "description": "Price/MACD divergence — highest conviction",
        "needs_4h": False,
    },
    "macd_multi_timeframe": {
        "fn": macd_multi_timeframe,
        "parent": "macd_dna",
        "mutation": "multi_timeframe",
        "trust_weight": 0.40,
        "description": "1h + 4h MACD alignment — most confirmation",
        "needs_4h": True,
    },
    "macd_rsi_confluence": {
        "fn": macd_rsi_confluence,
        "parent": "macd_dna",
        "mutation": "rsi_confluence",
        "trust_weight": 0.35,
        "description": "MACD crossover + RSI(14) filter — double confirmation",
        "needs_4h": False,
    },
    "macd_volume_confirmed": {
        "fn": macd_volume_confirmed,
        "parent": "macd_dna",
        "mutation": "volume_confirmed",
        "trust_weight": 0.35,
        "description": "MACD crossover + volume > 1.5x avg — institutional confirmation",
        "needs_4h": False,
    },
}


# ═══════════════════════════════════════════════════════════════════════════
# RUN ALL
# ═══════════════════════════════════════════════════════════════════════════

def run_all(interval: str = "1h", limit: int = 300) -> dict:
    """
    Fetch market data and run all 8 MACD mutation strategies.

    Returns:
        {
            "metadata": {...},
            "picks": [...],
            "mutations_triggered": [...],
            "mutations_silent": [...]
        }
    """
    print(f"\n{'='*70}")
    print(f"MACD DNA MUTATIONS — {len(MACD_MUTATIONS)} strategies")
    print(f"Scanning {len(SCAN_SYMBOLS)} symbols on {interval}")
    print(f"{'='*70}\n")

    # Fetch 1h data for all symbols
    data_1h = {}
    for symbol in SCAN_SYMBOLS:
        df = fetch_binance_klines(symbol, interval=interval, limit=limit)
        if not df.empty and len(df) > 20:
            data_1h[symbol] = df
            print(f"  [OK] {symbol} ({interval}): {len(df)} bars")
        else:
            print(f"  [--] {symbol} ({interval}): no data")

    print(f"\nFetched {interval} data for {len(data_1h)}/{len(SCAN_SYMBOLS)} symbols")

    # Fetch 4h data for multi-timeframe strategy
    data_4h = {}
    print("\nFetching 4h data for multi-timeframe strategy...")
    for symbol in SCAN_SYMBOLS:
        df = fetch_binance_klines(symbol, interval="4h", limit=limit)
        if not df.empty and len(df) > 20:
            data_4h[symbol] = df
            print(f"  [OK] {symbol} (4h): {len(df)} bars")
        else:
            print(f"  [--] {symbol} (4h): no data")

    print(f"Fetched 4h data for {len(data_4h)}/{len(SCAN_SYMBOLS)} symbols\n")

    # Run all mutations
    all_picks = []
    triggered = []
    silent = []

    for name, info in MACD_MUTATIONS.items():
        try:
            if info["needs_4h"]:
                picks = info["fn"](data_1h, data_4h)
            else:
                picks = info["fn"](data_1h)

            if picks:
                for p in picks:
                    p["timeframe"] = p.get("timeframe", interval)
                all_picks.extend(picks)
                triggered.append({
                    "strategy": name,
                    "parent": info["parent"],
                    "mutation": info["mutation"],
                    "picks": len(picks),
                })
                print(f"  [SIGNAL] {name}: {len(picks)} picks")
            else:
                silent.append(name)
                print(f"  [quiet] {name}: 0 picks")
        except Exception as e:
            silent.append(name)
            print(f"  [ERROR] {name}: {e}")

    # Sort by confidence
    all_picks.sort(key=lambda x: x.get("confidence", 0), reverse=True)

    result = {
        "metadata": {
            "timestamp": _now_iso(),
            "total_mutations": len(MACD_MUTATIONS),
            "total_picks": len(all_picks),
            "mutations_triggered": len(triggered),
            "mutations_silent": len(silent),
            "symbols_scanned": len(data_1h),
            "interval": interval,
            "system": "macd_dna_mutations",
        },
        "picks": all_picks,
        "mutations_triggered": triggered,
        "mutations_silent": silent,
    }

    print(f"\n{'='*70}")
    print(f"RESULTS: {len(all_picks)} picks from {len(triggered)}/{len(MACD_MUTATIONS)} mutations")
    print(f"{'='*70}\n")

    return result


# ═══════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="MACD DNA Mutations Scanner")
    parser.add_argument("--interval", default="1h", choices=["1h", "4h", "1d"],
                        help="Kline interval (default: 1h)")
    parser.add_argument("--limit", type=int, default=300,
                        help="Number of bars to fetch (default: 300)")
    parser.add_argument("--output", default=None,
                        help="Output JSON path (default: genome/data/macd_mutation_picks.json)")
    args = parser.parse_args()

    output_path = args.output or str(ROOT / "genome" / "data" / "macd_mutation_picks.json")

    result = run_all(interval=args.interval, limit=args.limit)

    # Save results
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(result, f, indent=2, default=str)

    print(f"Saved {result['metadata']['total_picks']} picks to {output_path}")

    # Summary
    if result["picks"]:
        print("\nTop 5 picks by confidence:")
        for i, p in enumerate(result["picks"][:5], 1):
            print(f"  {i}. {p['symbol']} {p['signal_type']} | "
                  f"conf={p['confidence']:.2f} | "
                  f"R:R={p['risk_reward']:.1f} | "
                  f"{p['strategy']} ({p['mutation_type']})")
