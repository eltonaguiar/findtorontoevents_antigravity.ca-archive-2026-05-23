"""
Commodity Breakout Reclaim Trend (Daily)
"""

from __future__ import annotations

import pandas as pd


def _coerce(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    return out


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c = df["close"].astype(float)
    tr = pd.concat([(h - l), (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


class CommodityBreakoutReclaimTrendStrategy:
    NAME = "commodity_breakout_reclaim_trend"

    def __init__(self, tp_atr_mult: float = 2.1, sl_atr_mult: float = 1.2, max_hold_days: int = 10):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "GLD") -> list[dict]:
        df = _coerce(df)
        need = {"open", "high", "low", "close", "volume"}
        if not need.issubset(set(df.columns)) or len(df) < 180:
            return []

        close = df["close"].astype(float)
        low = df["low"].astype(float)
        atr = _atr(df, 14)
        ema100 = close.ewm(span=100, adjust=False).mean()
        roll_low = low.shift(1).rolling(20, min_periods=20).min()

        out: list[dict] = []
        for i in range(120, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(roll_low.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            trend_ok = c > float(ema100.iloc[i])
            flush = float(low.iloc[i]) < float(roll_low.iloc[i])
            reclaim = c > float(roll_low.iloc[i])

            if trend_ok and flush and reclaim:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 65,
                        "reason": "Commodity trend reclaim after false breakdown",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
