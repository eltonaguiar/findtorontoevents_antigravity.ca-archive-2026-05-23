"""
Equity 52-Week High Pullback Momentum (Daily) — Baby Strategy
=============================================================

Asset class: US equities / broad ETFs

Research:
- George & Hwang (2004), "The 52-Week High and Momentum Strategies"
  — anchoring near the 52-week high predicts continuation; strength begets strength.
- Liu et al. (2011) — 52w high signal robust across markets.

Idea:
- When price remains within a tight band of the rolling 252-session high (proximity to “anchored” highs),
  a short consolidation (1–2 down closes) followed by resumption offers a disciplined long entry
  without chasing vertical blow-offs.

Entry:
- LONG when close is within `proximity` of 252d max close, we see a red-to-green resumption bar,
  and volume is not collapsed vs its 20d average.

Exit:
- ATR TP/SL + max-hold.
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


class Equity52wHighPullbackMomentumStrategy:
    NAME = "equity_52w_high_pullback_momentum"
    DESCRIPTION = "52-week high proximity + shallow pullback + resumption bar (momentum)."
    ENTRY_RULES = (
        "close >= (1−proximity)×roll252max(close); prior day red; today green; volume ≥ 0.85×VolMA20"
    )
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "George & Hwang (2004) 52-week high momentum; anchoring theory."
    EXPECTED_WR = "53-62%"
    EXPECTED_TRADES_PER_YEAR = "8-28 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.4,
        sl_atr_mult: float = 1.25,
        max_hold_days: int = 12,
        high_lookback: int = 252,
        proximity: float = 0.03,
        vol_floor: float = 0.85,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.high_lookback = int(high_lookback)
        self.proximity = float(proximity)
        self.vol_floor = float(vol_floor)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "SPY") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < self.high_lookback + 30:
            return []

        open_ = df["open"].astype(float)
        close = df["close"].astype(float)
        volume = df["volume"].astype(float)
        atr = _atr(df, 14)
        # Prior-window high (no same-bar look-ahead vs today's close).
        roll_max = close.shift(1).rolling(self.high_lookback, min_periods=self.high_lookback).max()
        vol_ma = volume.rolling(20, min_periods=20).mean()

        signals: list[dict] = []
        for i in range(self.high_lookback + 5, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(roll_max.iloc[i]) or pd.isna(vol_ma.iloc[i]):
                continue
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            c = float(close.iloc[i])
            c_prev = float(close.iloc[i - 1])
            o_prev = float(open_.iloc[i - 1])
            rm = float(roll_max.iloc[i])
            if rm <= 0:
                continue

            if c < rm * (1.0 - self.proximity):
                continue
            if c_prev >= o_prev:
                continue
            if float(open_.iloc[i]) >= c:
                continue
            vma = float(vol_ma.iloc[i])
            if vma <= 0 or float(volume.iloc[i]) < self.vol_floor * vma:
                continue

            tp = c + a * self.tp_atr_mult
            sl = c - a * self.sl_atr_mult
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": 68,
                    "reason": "Near 52w high after shallow red day; resumption with volume",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
