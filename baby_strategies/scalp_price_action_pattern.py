"""
PriceActionPatternRecognition - Aggressive Scalp Strategy
=========================================================

Detects candlestick micro-structure patterns combined with volume and trend context.
Patterns: engulfing, pin bar/hammer, inside bar breakout, three-bar reversal.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


NAME = "scalp_price_action_pattern"
DESCRIPTION = "Candlestick pattern recognition (engulf, pin bar, inside bar) + volume + level context"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


def _ema(series: np.ndarray, period: int) -> np.ndarray:
    k = 2 / (period + 1)
    ema = np.full_like(series, np.nan, dtype=float)
    ema[period - 1] = np.mean(series[:period])
    for i in range(period, len(series)):
        ema[i] = series[i] * k + ema[i - 1] * (1 - k)
    return ema


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    c = df["close"].values
    o = df["open"].values
    h = df["high"].values
    l = df["low"].values
    v = df["volume"].values

    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values

    df["bb_mid"] = pd.Series(c).rolling(20).mean().values
    bb_std = pd.Series(c).rolling(20).std().values
    df["bb_upper"] = df["bb_mid"] + 2 * bb_std
    df["bb_lower"] = df["bb_mid"] - 2 * bb_std

    df["ema21"] = _ema(c, 21)
    df["ema55"] = _ema(c, 55)
    df["vol_sma20"] = pd.Series(v).rolling(20).mean().values
    df["vol_ratio"] = v / (df["vol_sma20"] + 1e-10)

    df["body"] = c - o
    df["abs_body"] = np.abs(c - o)
    df["range"] = h - l + 1e-10
    df["body_pct"] = df["abs_body"] / df["range"]
    df["upper_wick_pct"] = (h - np.maximum(c, o)) / df["range"]
    df["lower_wick_pct"] = (np.minimum(c, o) - l) / df["range"]
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 30:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    if i < 3:
        return []

    curr = df.iloc[i]
    prev = df.iloc[i - 1]
    prev2 = df.iloc[i - 2]

    required = ["atr_14", "ema21", "ema55", "bb_upper", "bb_lower", "vol_ratio", "body", "abs_body", "range"]
    if any(pd.isna(curr[k]) for k in required):
        return []

    atr = curr["atr_14"]
    price = curr["close"]
    if curr["vol_ratio"] < 1.2:
        return []

    near_ema = abs(price - curr["ema21"]) < 0.5 * atr or abs(price - curr["ema55"]) < 0.5 * atr
    near_bb = abs(price - curr["bb_lower"]) < 0.5 * atr or abs(price - curr["bb_upper"]) < 0.5 * atr
    at_level = near_ema or near_bb

    patterns = []

    # Bullish engulfing
    if (prev["body"] < 0 and curr["body"] > 0 and curr["close"] > prev["open"]
            and curr["open"] < prev["close"] and curr["abs_body"] > prev["abs_body"] * 1.2):
        patterns.append(("BUY", "bull_engulf", 0.75))

    # Bearish engulfing
    if (prev["body"] > 0 and curr["body"] < 0 and curr["close"] < prev["open"]
            and curr["open"] > prev["close"] and curr["abs_body"] > prev["abs_body"] * 1.2):
        patterns.append(("SELL", "bear_engulf", 0.75))

    # Hammer (bullish pin bar)
    if curr["lower_wick_pct"] > 0.6 and curr["body_pct"] < 0.25 and curr["upper_wick_pct"] < 0.15:
        patterns.append(("BUY", "hammer", 0.70))

    # Shooting star (bearish pin bar)
    if curr["upper_wick_pct"] > 0.6 and curr["body_pct"] < 0.25 and curr["lower_wick_pct"] < 0.15:
        patterns.append(("SELL", "shooting_star", 0.70))

    # Inside bar breakout
    if prev["high"] <= prev2["high"] and prev["low"] >= prev2["low"]:
        if curr["close"] > prev2["high"]:
            patterns.append(("BUY", "inside_bar_break", 0.65))
        elif curr["close"] < prev2["low"]:
            patterns.append(("SELL", "inside_bar_break", 0.65))

    # Three-bar reversal
    if (prev2["body"] < 0 and prev2["abs_body"] > prev2["range"] * 0.5
            and prev["body_pct"] < 0.2 and curr["body"] > 0
            and curr["abs_body"] > curr["range"] * 0.5 and curr["close"] > prev2["open"]):
        patterns.append(("BUY", "morning_star", 0.72))
    if (prev2["body"] > 0 and prev2["abs_body"] > prev2["range"] * 0.5
            and prev["body_pct"] < 0.2 and curr["body"] < 0
            and curr["abs_body"] > curr["range"] * 0.5 and curr["close"] < prev2["open"]):
        patterns.append(("SELL", "evening_star", 0.72))

    for direction, name, base_conf in patterns:
        conf = base_conf + (0.10 if at_level else 0.0)
        conf = min(0.92, conf + (curr["vol_ratio"] - 1.2) * 0.05)
        if direction == "BUY":
            tp, sl = price + atr * 2.0, price - atr * 1.2
        else:
            tp, sl = price - atr * 2.0, price + atr * 1.2
        level_str = "@ EMA" if near_ema else ("@ BB" if near_bb else "")
        signals.append(Signal(symbol=symbol, direction=direction, confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"{name} {level_str} vol={curr['vol_ratio']:.1f}x"))
    return signals
