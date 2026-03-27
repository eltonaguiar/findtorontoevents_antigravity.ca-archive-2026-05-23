"""
AdaptiveVolatilityRegimeScalper - Aggressive Scalp Strategy
============================================================

Only trades during favorable volatility regimes. Uses ATR percentile ranking
to classify market state and adjusts entry strictness accordingly.

Logic:
1. ATR percentile over 100 bars: HIGH (>75), MED (30-75), LOW (<30: skip)
2. Donchian breakout (10-bar high/low) with RSI + volume confirmation
3. TP/SL scale with ATR (adaptive to regime)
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


NAME = "scalp_adaptive_vol_regime"
DESCRIPTION = "ATR regime filter + momentum breakout + adaptive stops"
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
    df["atr"] = pd.Series(tr).rolling(14).mean().values
    atr_series = pd.Series(df["atr"])
    df["atr_pct_rank"] = atr_series.rolling(100).apply(
        lambda x: pd.Series(x).rank(pct=True).iloc[-1] * 100, raw=False).values
    df["high_10"] = pd.Series(h).rolling(10).max().values
    df["low_10"] = pd.Series(l).rolling(10).min().values
    df["prev_high_10"] = pd.Series(df["high_10"]).shift(1).values
    df["prev_low_10"] = pd.Series(df["low_10"]).shift(1).values
    df["rsi14"] = _rsi(c, 14)
    df["vol_sma20"] = pd.Series(v).rolling(20).mean().values
    df["vol_ratio"] = v / (df["vol_sma20"] + 1e-10)
    df["ema55"] = _ema(c, 55)
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 110:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    required = ["atr", "atr_pct_rank", "prev_high_10", "prev_low_10", "rsi14", "vol_ratio", "ema55"]
    if any(pd.isna(row[k]) for k in required):
        return []
    if row["atr_pct_rank"] < 30:
        return []
    atr = row["atr"]
    price = row["close"]
    if row["atr_pct_rank"] > 75:
        tp_mult, sl_mult = 2.5, 1.5
    else:
        tp_mult, sl_mult = 1.8, 1.0
    if (price > row["prev_high_10"] and 40 < row["rsi14"] < 75
            and row["vol_ratio"] > 1.2 and price > row["ema55"]):
        conf = min(0.88, 0.55 + (row["atr_pct_rank"] / 200) + (row["vol_ratio"] - 1.2) * 0.1)
        tp = price + atr * tp_mult
        sl = price - atr * sl_mult
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"Breakout>10H regime={row['atr_pct_rank']:.0f}% RSI={row['rsi14']:.1f} vol={row['vol_ratio']:.1f}x"))
    if (price < row["prev_low_10"] and 25 < row["rsi14"] < 60
            and row["vol_ratio"] > 1.2 and price < row["ema55"]):
        conf = min(0.88, 0.55 + (row["atr_pct_rank"] / 200) + (row["vol_ratio"] - 1.2) * 0.1)
        tp = price - atr * tp_mult
        sl = price + atr * sl_mult
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"Breakout<10L regime={row['atr_pct_rank']:.0f}% RSI={row['rsi14']:.1f} vol={row['vol_ratio']:.1f}x"))
    return signals
