"""
EnsembleWeightedSignalCombiner - Aggressive Scalp Strategy
==========================================================

Combines multiple weak/independent signals into a single strong conviction score.
Each sub-signal contributes a weighted vote; only fires when the ensemble score
exceeds a threshold.

Sub-signals (each scored 0-1, weighted):
1. EMA momentum (EMA9 vs EMA21 slope)          weight=0.20
2. RSI zone (bullish/bearish territory)          weight=0.15
3. Volume spike (vs 20-bar median)               weight=0.20
4. MACD histogram direction                      weight=0.15
5. Bollinger Band position (mean-reversion)      weight=0.15
6. Price vs VWAP (institutional bias)            weight=0.15

Entry: ensemble_score > 0.65, TP/SL: ATR-scaled, Max hold: 8 bars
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


NAME = "scalp_ensemble_signal_combiner"
DESCRIPTION = "Weighted ensemble of 6 independent indicators for high-conviction scalps"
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
    df["ema9_slope"] = pd.Series(df["ema9"]).diff(3).values
    df["rsi14"] = _rsi(c, 14)
    df["median_vol_20"] = pd.Series(v).rolling(20).median().values
    df["vol_ratio"] = v / (df["median_vol_20"] + 1e-10)

    ema12 = _ema(c, 12)
    ema26 = _ema(c, 26)
    macd_line = ema12 - ema26
    df["macd_hist"] = macd_line - _ema(macd_line, 9)
    df["macd_hist_prev"] = pd.Series(df["macd_hist"]).shift(1).values

    df["bb_mid"] = pd.Series(c).rolling(20).mean().values
    bb_std = pd.Series(c).rolling(20).std().values
    df["bb_upper"] = df["bb_mid"] + 2 * bb_std
    df["bb_lower"] = df["bb_mid"] - 2 * bb_std
    df["bb_pct"] = (c - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"] + 1e-10)

    cum_vol = pd.Series(v).rolling(30).sum().values
    cum_vp = pd.Series(c * v).rolling(30).sum().values
    df["vwap"] = cum_vp / (cum_vol + 1e-10)

    prev_c = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    df["atr_14"] = pd.Series(tr).rolling(14).mean().values
    return df


WEIGHTS = {"ema": 0.20, "rsi": 0.15, "volume": 0.20, "macd": 0.15, "bb": 0.15, "vwap": 0.15}
THRESHOLD = 0.65


def _score_long(row) -> dict:
    scores = {}
    scores["ema"] = min(1.0, 0.5 + abs(row["ema9_slope"]) * 0.001) if (row["ema9"] > row["ema21"] and row["ema9_slope"] > 0) else 0.0
    scores["rsi"] = (row["rsi14"] - 50) / 20 if 50 < row["rsi14"] < 70 else 0.0
    scores["volume"] = min(1.0, (row["vol_ratio"] - 1.0) / 1.5) if row["vol_ratio"] > 1.3 else 0.0
    scores["macd"] = min(1.0, row["macd_hist"] * 100) if (row["macd_hist"] > 0 and row["macd_hist"] > row["macd_hist_prev"]) else 0.0
    if row["bb_pct"] < 0.3:
        scores["bb"] = 1.0 - row["bb_pct"] / 0.3
    elif row["bb_pct"] < 0.5:
        scores["bb"] = 0.5
    else:
        scores["bb"] = 0.0
    scores["vwap"] = min(1.0, (row["close"] - row["vwap"]) / (row["atr_14"] + 1e-10)) if row["close"] > row["vwap"] else 0.0
    return scores


def _score_short(row) -> dict:
    scores = {}
    scores["ema"] = min(1.0, 0.5 + abs(row["ema9_slope"]) * 0.001) if (row["ema9"] < row["ema21"] and row["ema9_slope"] < 0) else 0.0
    scores["rsi"] = (50 - row["rsi14"]) / 20 if 30 < row["rsi14"] < 50 else 0.0
    scores["volume"] = min(1.0, (row["vol_ratio"] - 1.0) / 1.5) if row["vol_ratio"] > 1.3 else 0.0
    scores["macd"] = min(1.0, abs(row["macd_hist"]) * 100) if (row["macd_hist"] < 0 and row["macd_hist"] < row["macd_hist_prev"]) else 0.0
    if row["bb_pct"] > 0.7:
        scores["bb"] = (row["bb_pct"] - 0.7) / 0.3
    elif row["bb_pct"] > 0.5:
        scores["bb"] = 0.5
    else:
        scores["bb"] = 0.0
    scores["vwap"] = min(1.0, (row["vwap"] - row["close"]) / (row["atr_14"] + 1e-10)) if row["close"] < row["vwap"] else 0.0
    return scores


def generate_signals(data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
    if len(data) < 40:
        return []
    df = compute_indicators(data)
    signals = []
    i = len(df) - 1
    row = df.iloc[i]
    required = ["ema9", "ema21", "ema9_slope", "rsi14", "vol_ratio", "macd_hist", "macd_hist_prev", "bb_pct", "vwap", "atr_14"]
    if any(pd.isna(row[k]) for k in required):
        return []
    atr = row["atr_14"]
    price = row["close"]

    long_scores = _score_long(row)
    long_ensemble = sum(long_scores[k] * WEIGHTS[k] for k in WEIGHTS)
    active_long = sum(1 for k in long_scores if long_scores[k] > 0.3)
    if long_ensemble >= THRESHOLD and active_long >= 3:
        conf = min(0.92, 0.5 + long_ensemble * 0.4)
        tp = price + atr * 2.0
        sl = price - atr * 1.2
        contrib = " + ".join(f"{k}={long_scores[k]:.2f}" for k in long_scores if long_scores[k] > 0.3)
        signals.append(Signal(symbol=symbol, direction="BUY", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"Ensemble={long_ensemble:.2f} [{contrib}]"))

    short_scores = _score_short(row)
    short_ensemble = sum(short_scores[k] * WEIGHTS[k] for k in WEIGHTS)
    active_short = sum(1 for k in short_scores if short_scores[k] > 0.3)
    if short_ensemble >= THRESHOLD and active_short >= 3:
        conf = min(0.92, 0.5 + short_ensemble * 0.4)
        tp = price - atr * 2.0
        sl = price + atr * 1.2
        contrib = " + ".join(f"{k}={short_scores[k]:.2f}" for k in short_scores if short_scores[k] > 0.3)
        signals.append(Signal(symbol=symbol, direction="SELL", confidence=round(conf, 3),
            entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
            reason=f"Ensemble={short_ensemble:.2f} [{contrib}]"))
    return signals
