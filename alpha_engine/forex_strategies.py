#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Forex Strategies
================================
6 high-quality strategies for major FX pairs, academically backed + practitioner proven.
Strategies: Carry, Asian Range Breakout, ORB, Connors RSI2, Cross-Sectional Momentum, COT-adapted.

References:
- Carry: Academic carry trade literature (Lustig & Verdelhan)
- Connors RSI2: Connors & Alvarez (68% WR battle-tested)
- Momentum: Jegadeesh-Titman cross-sectional
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

from config import FOREX_SYMBOLS, CATEGORY_RISK
from indicators import (
    sma, ema, rsi, atr, adx, stoch, volume_ratio, zscore
)

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _get_cat(symbol: str) -> str:
    return FOREX_SYMBOLS.get(symbol, {}).get("cat", "forex")

# =========================================================================
# STRATEGY 1: Carry Trade (High Yield Long / Low Yield Short)
# =========================================================================
# Academic: Lustig & Verdelhan (2007) -- carry profitable due to crash risk premium.
def carry_trade(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    carry_scores = []
    for symbol, info in FOREX_SYMBOLS.items():
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue
        carry_diff = info.get("carry_yield_diff", 0)
        mom_20d = (df["Close"].iloc[-1] / df["Close"].iloc[-20] - 1)
        score = carry_diff + mom_20d * 10  # Carry + momentum
        carry_scores.append((symbol, score, df, carry_diff))
    
    carry_scores.sort(key=lambda x: x[1], reverse=True)
    top_long = carry_scores[:3]
    bottom_short = carry_scores[-3:][::-1]  # Highest negative first for short
    
    for symbol, score, df, carry in top_long + bottom_short:
        close = df["Close"]
        current = float(close.iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])
        if abs(rsi_val - 50) < 30:  # Neutral RSI
            atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
            direction = "BUY" if score > 0 else "SELL"
            tp_mult, sl_mult = (3.0, 1.5) if direction == "BUY" else (3.0, 1.5)
            entry = current
            tp = entry + tp_mult * atr_val if direction == "BUY" else entry - tp_mult * atr_val
            sl = entry - sl_mult * atr_val if direction == "BUY" else entry + sl_mult * atr_val
            rr = abs(tp - entry) / abs(entry - sl)
            if rr >= 1.5:
                signals.append({
                    "strategy": "carry_trade",
                    "symbol": symbol, "category": "forex",
                    "signal_type": direction,
                    "entry_price": round(entry, 5),
                    "take_profit": round(tp, 5),
                    "stop_loss": round(sl, 5),
                    "confidence": min(0.72, 0.50 + abs(carry)/10),
                    "risk_reward": round(rr, 2),
                    "reason": f"Carry {carry:.2f}% + mom, RSI={rsi_val:.0f}",
                    "timeframe": "1d",
                    "rsi_at_entry": round(rsi_val, 1),
                    "extra": {"carry_diff": carry},
                    "timestamp": _now_iso(),
                })
    return signals

# =========================================================================
# STRATEGY 2: Asian Range Breakout (Fleet clone)
# =========================================================================
# Low vol Asia session breakout. Adapt for daily: low ATR(24h) then breakout.
def asian_range_breakout(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue
        high = df["High"]
        low = df["Low"]
        close = df["Close"]
        current = float(close.iloc[-1])
        range_24h = float(high.iloc[-5:].max() - low.iloc[-5:].min())  # Approx Asia range
        atr_val = float(atr(high, low, close).iloc[-1])
        if range_24h < atr_val * 0.8:  # Tight range
            high_5d = float(high.iloc[-6:-1].max())
            if current > high_5d * 1.001:  # Breakout
                tp = current + 2 * atr_val
                sl = high_5d
                rr = (tp - current) / (current - sl)
                if rr >= 1.5:
                    signals.append({
                        "strategy": "asian_range_breakout",
                        "symbol": symbol, "category": "forex",
                        "signal_type": "BUY",
                        "entry_price": round(current, 5),
                        "take_profit": round(tp, 5),
                        "stop_loss": round(sl, 5),
                        "confidence": 0.70,
                        "risk_reward": round(rr, 2),
                        "reason": f"Tight range breakout {range_24h/atr_val:.2f}x ATR",
                        "timeframe": "1d",
                        "timestamp": _now_iso(),
                    })
    return signals

# =========================================================================
# STRATEGY 3: Opening Range Breakout (ORB, Fleet)
# =========================================================================
# Daily ORB: first 1h range breakout (approx with daily high-low prior).
def orb_breakout(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 5:
            continue
        high = df["High"]
        low = df["Low"]
        close = df["Close"]
        current = float(close.iloc[-1])
        orb_high = float(high.iloc[-2])
        orb_low = float(low.iloc[-2])
        if current > orb_high:
            tp = current + (orb_high - orb_low) * 1.5
            sl = orb_high - (orb_high - orb_low) * 0.5
            rr = (tp - current) / (current - sl)
            if rr >= 1.5:
                signals.append({
                    "strategy": "orb_breakout",
                    "symbol": symbol, "category": "forex",
                    "signal_type": "BUY",
                    "entry_price": round(current, 5),
                    "take_profit": round(tp, 5),
                    "stop_loss": round(sl, 5),
                    "confidence": 0.68,
                    "risk_reward": round(rr, 2),
                    "reason": f"ORB breakout {orb_high-orb_low:.4f} range",
                    "timeframe": "1d",
                    "timestamp": _now_iso(),
                })
    return signals

# =========================================================================
# STRATEGY 4: Connors RSI2 (Proven 68% WR)
# =========================================================================
def connors_rsi2_forex(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue
        close = df["Close"]
        rsi2 = rsi(close, 2)
        rrsi2 = rsi(rsi2, 2)
        stoch_k = stoch(df["High"], df["Low"], close, k=14, d=3)
        rsi2_val = float(rsi2.iloc[-1])
        rrsi2_val = float(rrsi2.iloc[-1])
        stoch_val = float(stoch_k.iloc[-1])
        current = float(close.iloc[-1])
        if rsi2_val < 5 and rrsi2_val < 10 and stoch_val < 20:
            atr_val = atr(df["High"], df["Low"], close).iloc[-1]
            tp = current + 3 * atr_val
            sl = current - 1.5 * atr_val
            rr = (tp - current) / (current - sl)
            if rr >= 1.5:
                signals.append({
                    "strategy": "connors_rsi2_forex",
                    "symbol": symbol, "category": "forex",
                    "signal_type": "BUY",
                    "entry_price": round(current, 5),
                    "take_profit": round(tp, 5),
                    "stop_loss": round(sl, 5),
                    "confidence": 0.72,
                    "risk_reward": round(rr, 2),
                    "reason": f"Connors RSI2 oversold: RSI2={rsi2_val:.1f}, RRSI2={rrsi2_val:.1f}, Stoch={stoch_val:.1f}",
                    "timeframe": "1d",
                    "timestamp": _now_iso(),
                })
    return signals

# =========================================================================
# STRATEGY 5: Cross-Sectional Momentum (Jegadeesh-Titman)
# =========================================================================
def cross_sectional_momentum_forex(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    mom_scores = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 252:
            continue
        close = df["Close"]
        mom_12m = (close.iloc[-22] / close.iloc[-252] - 1)  # Skip 1m
        mom_scores.append((symbol, float(mom_12m), df))
    
    mom_scores.sort(key=lambda x: x[1], reverse=True)
    top_n = max(2, len(mom_scores)//3)
    
    for symbol, mom, df in mom_scores[:top_n]:
        if mom < 0.02: continue
        close = df["Close"]
        current = float(close.iloc[-1])
        sma50 = sma(close, 50).iloc[-1]
        if current > float(sma50):
            atr_val = atr(df["High"], df["Low"], close).iloc[-1]
            tp = current + 3 * atr_val
            sl = current - 1.5 * atr_val
            rr = (tp - current) / (current - sl)
            if rr >= 1.5:
                signals.append({
                    "strategy": "cross_sectional_momentum_forex",
                    "symbol": symbol, "category": "forex",
                    "signal_type": "BUY",
                    "entry_price": round(current, 5),
                    "take_profit": round(tp, 5),
                    "stop_loss": round(sl, 5),
                    "confidence": min(0.72, 0.50 + mom),
                    "risk_reward": round(rr, 2),
                    "reason": f"12m mom {mom:.2%} > SMA50",
                    "timeframe": "1d",
                    "timestamp": _now_iso(),
                })
    return signals

# =========================================================================
# STRATEGY 6: COT Positioning Adapt (Futures-like for FX)
# =========================================================================
# Simple: Extreme net positioning proxy via momentum extremes.
def cot_positioning_forex(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals = []
    # Placeholder: extreme zscore positioning proxy
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 100:
            continue
        close = df["Close"]
        z = zscore(close, 50)
        z_val = float(z.iloc[-1])
        current = float(close.iloc[-1])
        if z_val < -1.5:  # Extreme "short" positioning, buy contrarian
            atr_val = atr(df["High"], df["Low"], close).iloc[-1]
            tp = current + 3 * atr_val
            sl = current - 1.5 * atr_val
            rr = (tp - current) / (current - sl)
            if rr >= 1.5:
                signals.append({
                    "strategy": "cot_positioning_forex",
                    "symbol": symbol, "category": "forex",
                    "signal_type": "BUY",
                    "entry_price": round(current, 5),
                    "take_profit": round(tp, 5),
                    "stop_loss": round(sl, 5),
                    "confidence": 0.70,
                    "risk_reward": round(rr, 2),
                    "reason": f"COT proxy zscore {z_val:.2f} extreme",
                    "timeframe": "1d",
                    "timestamp": _now_iso(),
                })
    return signals