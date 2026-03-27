"""
SessionTimingFilteredBreakout - Aggressive Scalp Strategy
=========================================================

Only trades during statistically high-probability time windows.
London open (07-10 UTC) and US open (13-16 UTC) breakouts of Asian range.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


NAME = "scalp_session_timing_breakout"
DESCRIPTION = "Session-based breakout (London/US open) of Asian range with volume confirmation"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


def _ema(series: np.ndarray, period: int) -> np.ndarray:
    k = 2 / (period + 1)
    ema = np.full_like(series, np.nan, dtype=float)
    ema[period - 1] = np.mean(series[:period])
    for i in range(period, len(series)):
        ema[i] = series[i] * k + ema[i - 1] * (1 - k)
    return ema


def _rsi(close: np.ndarray, period: int) -> np.ndarray:
    delta = np.diff(close, prepend=close[0])
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    avg_gain = pd.Series(gain).rolling(period).mean().values
    avg_loss = pd.Series(loss).rolling(period).mean().values
    rs = avg_gain / (avg_loss + 1e-10)
    return 100 - (100 / (1 + rs))


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    v = df["volume"].values

    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values
    df["rsi14"] = _rsi(c, 14)
    df["median_vol_20"] = pd.Series(v).rolling(20).median().values
    df["vol_ratio"] = v / (df["median_vol_20"] + 1e-10)
    df["ema21"] = _ema(c, 21)

    if hasattr(df.index, 'hour'):
        df["hour"] = df.index.hour
    else:
        df["hour"] = np.arange(len(df)) % 24

    df["asian_high"] = pd.Series(h).rolling(7).max().values
    df["asian_low"] = pd.Series(l).rolling(7).min().values
    df["asian_range"] = df["asian_high"] - df["asian_low"]
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 30:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    required = ["atr_14", "rsi14", "vol_ratio", "asian_high", "asian_low", "asian_range", "ema21", "hour"]
    if any(pd.isna(row[k]) for k in required):
        return []

    hour = int(row["hour"])
    london = 7 <= hour <= 10
    us = 13 <= hour <= 16
    if not (london or us):
        return []

    session = "London" if london else "US"
    atr = row["atr_14"]
    price = row["close"]
    asian_range = row["asian_range"]
    if asian_range < atr * 0.5:
        return []

    if (price > row["asian_high"] and row["vol_ratio"] > 1.5
            and row["rsi14"] < 75 and price > row["ema21"]):
        conf = min(0.90, 0.6 + (row["vol_ratio"] - 1.5) * 0.1 + (row["rsi14"] - 50) * 0.005)
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(price + asian_range, 2),
            stop_loss=round(price - asian_range * 0.5, 2),
            reason=f"{session}_UP range={asian_range:.0f} vol={row['vol_ratio']:.1f}x"))

    if (price < row["asian_low"] and row["vol_ratio"] > 1.5
            and row["rsi14"] > 25 and price < row["ema21"]):
        conf = min(0.90, 0.6 + (row["vol_ratio"] - 1.5) * 0.1 + (50 - row["rsi14"]) * 0.005)
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(price - asian_range, 2),
            stop_loss=round(price + asian_range * 0.5, 2),
            reason=f"{session}_DOWN range={asian_range:.0f} vol={row['vol_ratio']:.1f}x"))
    return signals
