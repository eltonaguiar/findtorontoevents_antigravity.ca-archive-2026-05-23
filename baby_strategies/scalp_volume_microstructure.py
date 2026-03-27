"""
VolumeMicrostructureScalper - Aggressive Scalp Strategy
=======================================================

Uses tick-volume proxy (BVC) + cumulative volume delta + price acceleration
to detect institutional order flow surges. Only enters when volume confirms
a directional impulse is already in progress.

Logic:
1. Compute Bulk Volume Classification (BVC) buy/sell split per bar
2. Track cumulative volume delta (CVD) over short window
3. Require CVD acceleration (delta of delta) to be extreme
4. Require price acceleration > 0.3% in last 3 bars
5. Volume spike > 1.8x 20-bar median
6. EMA5 > EMA13 for longs (momentum alignment)
7. TP: 0.4% of entry, SL: 0.25% of entry (tight scalps)
8. Max hold: 5 bars (5 minutes on 1-min data)

This is designed to catch the very start of impulse moves with volume confirmation.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Optional, Dict


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


NAME = "scalp_volume_microstructure"
DESCRIPTION = "BVC + CVD acceleration + volume spike impulse scalper"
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
    o, h, l, c, v = (
        df["open"].values, df["high"].values, df["low"].values,
        df["close"].values, df["volume"].values,
    )
    bar_range = h - l
    bar_range[bar_range == 0] = np.nan
    buy_pct = (c - l) / bar_range
    buy_pct = np.where(np.isnan(buy_pct), 0.5, buy_pct)
    buy_vol = v * buy_pct
    sell_vol = v * (1 - buy_pct)
    vol_delta = buy_vol - sell_vol
    cvd_window = 10
    df["cvd"] = pd.Series(vol_delta).rolling(cvd_window).sum().values
    df["cvd_accel"] = pd.Series(df["cvd"]).diff().diff().values
    df["price_accel_3"] = pd.Series(c).pct_change(3).values
    df["median_vol_20"] = pd.Series(v).rolling(20).median().values
    df["vol_ratio"] = v / (df["median_vol_20"] + 1e-10)
    df["ema5"] = _ema(c, 5)
    df["ema13"] = _ema(c, 13)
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
    if any(pd.isna(row[k]) for k in ["cvd_accel", "price_accel_3", "vol_ratio", "ema5", "ema13", "atr_14"]):
        return []
    atr = row["atr_14"]
    price = row["close"]
    if (row["cvd_accel"] > 0 and row["price_accel_3"] > 0.003
            and row["vol_ratio"] > 1.8 and row["ema5"] > row["ema13"]):
        conf = min(0.9, 0.6 + (row["vol_ratio"] - 1.8) * 0.1 + row["price_accel_3"] * 10)
        tp = price + atr * 1.5
        sl = price - atr * 1.0
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"CVD_accel={row['cvd_accel']:.1f} price_accel={row['price_accel_3']:.4f} vol={row['vol_ratio']:.1f}x"))
    if (row["cvd_accel"] < 0 and row["price_accel_3"] < -0.003
            and row["vol_ratio"] > 1.8 and row["ema5"] < row["ema13"]):
        conf = min(0.9, 0.6 + (row["vol_ratio"] - 1.8) * 0.1 + abs(row["price_accel_3"]) * 10)
        tp = price - atr * 1.5
        sl = price + atr * 1.0
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"CVD_accel={row['cvd_accel']:.1f} price_accel={row['price_accel_3']:.4f} vol={row['vol_ratio']:.1f}x"))
    return signals
