"""
DynamicTrailingStopQuickScalp - Aggressive Scalp Strategy
==========================================================

Fast EMA crossover entry with ATR-adaptive trailing stop that tightens as
profit grows. Trailing distance adjusts to volatility regime.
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


NAME = "scalp_dynamic_trailing_stop"
DESCRIPTION = "Fast EMA cross entry + ATR-adaptive trailing stop that tightens as profit grows"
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

    df["ema5"] = _ema(c, 5)
    df["ema13"] = _ema(c, 13)
    df["ema5_prev"] = pd.Series(df["ema5"]).shift(1).values
    df["ema13_prev"] = pd.Series(df["ema13"]).shift(1).values
    df["ema34"] = _ema(c, 34)
    df["rsi9"] = _rsi(c, 9)

    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values

    atr_s = pd.Series(df["atr_14"])
    df["atr_pct_rank"] = atr_s.rolling(50).apply(
        lambda x: pd.Series(x).rank(pct=True).iloc[-1] * 100, raw=False).values

    df["median_vol_15"] = pd.Series(v).rolling(15).median().values
    df["vol_ratio"] = v / (df["median_vol_15"] + 1e-10)
    df["roc3"] = pd.Series(c).pct_change(3).values
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 60:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    required = ["ema5", "ema13", "ema5_prev", "ema13_prev", "ema34",
                 "rsi9", "atr_14", "atr_pct_rank", "vol_ratio", "roc3"]
    if any(pd.isna(row[k]) for k in required):
        return []

    atr = row["atr_14"]
    price = row["close"]
    atr_pct = row["atr_pct_rank"]
    if atr_pct < 20:
        return []

    cross_up = row["ema5_prev"] <= row["ema13_prev"] and row["ema5"] > row["ema13"]
    cross_down = row["ema5_prev"] >= row["ema13_prev"] and row["ema5"] < row["ema13"]

    # Regime-adjusted trail widths
    if atr_pct > 75:
        p1, p2, p3 = 1.2 * atr, 1.0 * atr, 0.7 * atr
    elif atr_pct > 40:
        p1, p2, p3 = 1.0 * atr, 0.8 * atr, 0.5 * atr
    else:
        p1, p2, p3 = 0.8 * atr, 0.6 * atr, 0.4 * atr

    if (cross_up and price > row["ema34"] and row["rsi9"] > 55
            and row["roc3"] > 0 and row["vol_ratio"] > 1.3):
        conf = min(0.90, 0.6 + (row["rsi9"] - 55) * 0.005 + (row["vol_ratio"] - 1.3) * 0.1)
        sl = price - p1
        tp = price + atr * 3.0
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"EMA5xUp trail=[{p1:.0f}/{p2:.0f}/{p3:.0f}] RSI={row['rsi9']:.1f} vol={row['vol_ratio']:.1f}x"))

    if (cross_down and price < row["ema34"] and row["rsi9"] < 45
            and row["roc3"] < 0 and row["vol_ratio"] > 1.3):
        conf = min(0.90, 0.6 + (45 - row["rsi9"]) * 0.005 + (row["vol_ratio"] - 1.3) * 0.1)
        sl = price + p1
        tp = price - atr * 3.0
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"EMA5xDown trail=[{p1:.0f}/{p2:.0f}/{p3:.0f}] RSI={row['rsi9']:.1f} vol={row['vol_ratio']:.1f}x"))
    return signals
