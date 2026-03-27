"""
MomentumExhaustionReversalScalper - Aggressive Scalp Strategy
=============================================================

Fades momentum moves at statistical extremes. Detects when price has moved
too far, too fast and is likely to snap back.

Conditions (need 3 of 5):
1. Price deviation from VWAP > 2 ATR
2. RSI extreme (>80 short, <20 long)
3. Volume climax (>2.5x median)
4. Wick rejection (long wick, small body)
5. Stochastic K/D crossover in extreme zone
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


NAME = "scalp_momentum_exhaustion_reversal"
DESCRIPTION = "Fade overextended moves using RSI + VWAP deviation + volume climax + wick rejection"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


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
    o = df["open"].values
    h = df["high"].values
    l = df["low"].values
    v = df["volume"].values

    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values

    cum_vol = pd.Series(v).rolling(30).sum().values
    cum_vp = pd.Series(c * v).rolling(30).sum().values
    df["vwap"] = cum_vp / (cum_vol + 1e-10)
    df["vwap_dev"] = (c - df["vwap"]) / (df["atr_14"] + 1e-10)

    df["rsi6"] = _rsi(c, 6)
    df["median_vol_20"] = pd.Series(v).rolling(20).median().values
    df["vol_ratio"] = v / (df["median_vol_20"] + 1e-10)

    body = np.abs(c - o)
    full_range = h - l + 1e-10
    df["body_ratio"] = body / full_range
    df["upper_wick_ratio"] = (h - np.maximum(c, o)) / full_range
    df["lower_wick_ratio"] = (np.minimum(c, o) - l) / full_range

    lowest_low = pd.Series(l).rolling(14).min().values
    highest_high = pd.Series(h).rolling(14).max().values
    k_val = 100 * (c - lowest_low) / (highest_high - lowest_low + 1e-10)
    d_val = pd.Series(k_val).rolling(3).mean().values
    df["stoch_k"] = k_val
    df["stoch_d"] = d_val
    df["stoch_k_prev"] = pd.Series(k_val).shift(1).values
    df["stoch_d_prev"] = pd.Series(d_val).shift(1).values
    return df


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 40:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    required = ["atr_14", "vwap_dev", "rsi6", "vol_ratio", "body_ratio",
                 "upper_wick_ratio", "lower_wick_ratio", "stoch_k", "stoch_d",
                 "stoch_k_prev", "stoch_d_prev"]
    if any(pd.isna(row[k]) for k in required):
        return []

    atr = row["atr_14"]
    price = row["close"]

    # LONG FADE (bearish exhaustion -> buy dip)
    lc = []
    reasons = []
    if row["vwap_dev"] < -2.0:
        lc.append(True); reasons.append(f"VWAP={row['vwap_dev']:.1f}")
    if row["rsi6"] < 20:
        lc.append(True); reasons.append(f"RSI={row['rsi6']:.1f}")
    if row["vol_ratio"] > 2.5:
        lc.append(True); reasons.append(f"vol={row['vol_ratio']:.1f}x")
    if row["lower_wick_ratio"] > 0.5 and row["body_ratio"] < 0.3:
        lc.append(True); reasons.append("wick")
    if (row["stoch_k_prev"] < 20 and row["stoch_k"] > row["stoch_d"]
            and row["stoch_k_prev"] <= row["stoch_d_prev"]):
        lc.append(True); reasons.append(f"stoch={row['stoch_k']:.0f}")
    if sum(lc) >= 3:
        n = sum(lc)
        conf = min(0.90, 0.55 + n * 0.08)
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(price + atr * 1.5, 2),
            stop_loss=round(price - atr * 1.8, 2),
            reason=f"Exhaust_LONG({n}/5): {'+'.join(reasons)}"))

    # SHORT FADE (bullish exhaustion -> sell rip)
    sc = []
    reasons = []
    if row["vwap_dev"] > 2.0:
        sc.append(True); reasons.append(f"VWAP={row['vwap_dev']:.1f}")
    if row["rsi6"] > 80:
        sc.append(True); reasons.append(f"RSI={row['rsi6']:.1f}")
    if row["vol_ratio"] > 2.5:
        sc.append(True); reasons.append(f"vol={row['vol_ratio']:.1f}x")
    if row["upper_wick_ratio"] > 0.5 and row["body_ratio"] < 0.3:
        sc.append(True); reasons.append("wick")
    if (row["stoch_k_prev"] > 80 and row["stoch_k"] < row["stoch_d"]
            and row["stoch_k_prev"] >= row["stoch_d_prev"]):
        sc.append(True); reasons.append(f"stoch={row['stoch_k']:.0f}")
    if sum(sc) >= 3:
        n = sum(sc)
        conf = min(0.90, 0.55 + n * 0.08)
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(price - atr * 1.5, 2),
            stop_loss=round(price + atr * 1.8, 2),
            reason=f"Exhaust_SHORT({n}/5): {'+'.join(reasons)}"))
    return signals
