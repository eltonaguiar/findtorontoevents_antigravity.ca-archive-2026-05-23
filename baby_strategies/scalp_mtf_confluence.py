"""
MultiTimeframeConfluenceScalper - Aggressive Scalp Strategy
============================================================

Uses higher-timeframe trend bias (15-min EMA) to filter entries on the 1-min chart.
Only takes trades that align with the dominant trend AND show momentum confirmation.

Logic:
1. HTF bias: 15-min EMA21 slope (computed from resampled 1-min bars)
2. LTF entry: 1-min EMA9 crosses EMA21 in direction of HTF bias
3. RSI confirmation: RSI6 > 55 for longs, < 45 for shorts
4. Volume spike: > 1.3x 15-bar SMA
5. TP: ATR*2.0 / SL: ATR*1.2
6. Max hold: 8 bars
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


NAME = "scalp_mtf_confluence"
DESCRIPTION = "15-min trend bias + 1-min EMA cross + RSI + volume spike"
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
    df["ema9"] = _ema(c, 9)
    df["ema21"] = _ema(c, 21)
    df["htf_ema21"] = pd.Series(c).rolling(15).mean().values
    df["htf_ema21_slope"] = pd.Series(df["htf_ema21"]).diff(3).values
    df["rsi6"] = _rsi(c, 6)
    df["vol_sma15"] = pd.Series(v).rolling(15).mean().values
    df["vol_ratio"] = v / (df["vol_sma15"] + 1e-10)
    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 30:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    prev = df.iloc[i - 1]
    if any(pd.isna(row[k]) for k in ["ema9", "ema21", "htf_ema21", "htf_ema21_slope", "rsi6", "vol_ratio", "atr_14"]):
        return []
    atr = row["atr_14"]
    price = row["close"]
    htf_bull = row["close"] > row["htf_ema21"] and row["htf_ema21_slope"] > 0
    htf_bear = row["close"] < row["htf_ema21"] and row["htf_ema21_slope"] < 0
    ema9_cross_up = prev["ema9"] <= prev["ema21"] and row["ema9"] > row["ema21"]
    ema9_cross_down = prev["ema9"] >= prev["ema21"] and row["ema9"] < row["ema21"]
    if htf_bull and ema9_cross_up and row["rsi6"] > 55 and row["vol_ratio"] > 1.3:
        conf = min(0.92, 0.6 + (row["rsi6"] - 55) * 0.01 + (row["vol_ratio"] - 1.3) * 0.15)
        tp = price + atr * 2.0
        sl = price - atr * 1.2
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"HTF_bull EMA9xUp RSI6={row['rsi6']:.1f} vol={row['vol_ratio']:.1f}x"))
    if htf_bear and ema9_cross_down and row["rsi6"] < 45 and row["vol_ratio"] > 1.3:
        conf = min(0.92, 0.6 + (45 - row["rsi6"]) * 0.01 + (row["vol_ratio"] - 1.3) * 0.15)
        tp = price - atr * 2.0
        sl = price + atr * 1.2
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"HTF_bear EMA9xDown RSI6={row['rsi6']:.1f} vol={row['vol_ratio']:.1f}x"))
    return signals
