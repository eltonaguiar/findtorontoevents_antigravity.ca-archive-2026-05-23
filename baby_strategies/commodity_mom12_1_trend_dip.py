"""
Commodity 12–1 Momentum Trend Dip (Daily) — Baby Strategy
=========================================================

Round-2 hypothesis: time-series **12–1 momentum** (Jegadeesh & Titman 1993; Asness value-mom)
identifies persistent winners; commodity ETFs often trend for macro reasons.

Approximation on daily data (no monthly bars):
- **12–1 skip** proxy: return from roughly 11 months ago to 1 month ago:
  `R = close.shift(21) / close.shift(252) - 1`
  (price one month ago vs ~one year ago — omits the most recent month’s return from the year).

Logic:
- Only long when this momentum is **positive** (winner persistence).
- Require **structural uptrend**: close > SMA200.
- Enter on **dip**: RSI(4) very short oversold while still above SMA200.

Exit: ATR TP/SL + max-hold.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _coerce_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    return out


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


def _rsi(series: pd.Series, period: int = 4) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.rolling(period, min_periods=period).mean()
    avg_loss = loss.rolling(period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


class CommodityMom121TrendDipStrategy:
    NAME = "commodity_mom12_1_trend_dip"
    DESCRIPTION = "Positive 12–1 skip momentum proxy + SMA200 + RSI(4) oversold dip."
    ENTRY_RULES = "mom12_1>mom_min AND close>SMA200 AND RSI(4)<rsi_buy"
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Jegadeesh & Titman momentum; Asness-style time-series mom on ETFs."
    EXPECTED_WR = "52-60%"
    EXPECTED_TRADES_PER_YEAR = "8-35 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.3,
        sl_atr_mult: float = 1.3,
        max_hold_days: int = 14,
        mom_min: float = 0.02,
        rsi_buy: float = 36.0,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.mom_min = float(mom_min)
        self.rsi_buy = float(rsi_buy)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "GLD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 280:
            return []

        close = df["close"].astype(float)
        atr = _atr(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()
        rsi4 = _rsi(close, 4)
        mom121 = close.shift(21) / close.shift(252) - 1.0

        signals: list[dict] = []
        for i in range(260, len(df)):
            if pd.isna(mom121.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(rsi4.iloc[i]):
                continue
            if float(mom121.iloc[i]) < self.mom_min:
                continue
            c = float(close.iloc[i])
            if c <= float(sma200.iloc[i]):
                continue
            if float(rsi4.iloc[i]) >= self.rsi_buy:
                continue

            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr_mult),
                    "stop_loss": float(c - a * self.sl_atr_mult),
                    "strength": 64,
                    "reason": "12–1 mom>0 + SMA200 + RSI(4) dip",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
