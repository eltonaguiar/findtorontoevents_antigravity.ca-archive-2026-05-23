"""
Crypto: short ATR / long ATR compression then expansion with upside break (daily).

5d ATR < 0.78 * 20d ATR, close > 50 EMA, close breaks prior 3-day high.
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


class CryptoAtrRatioExpansionLongStrategy:
    NAME = "crypto_atr_ratio_expansion_long"

    def __init__(
        self,
        ratio_max: float = 0.78,
        tp_atr_mult: float = 2.5,
        sl_atr_mult: float = 1.15,
        max_hold_days: int = 10,
    ):
        self.ratio_max = float(ratio_max)
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTC-USD") -> list[dict]:
        df = _coerce(df)
        if not {"open", "high", "low", "close", "volume"}.issubset(df.columns) or len(df) < 220:
            return []

        close = df["close"].astype(float)
        high = df["high"].astype(float)
        ema50 = close.ewm(span=50, adjust=False).mean()
        atr5 = _atr(df, 5)
        atr20 = _atr(df, 20)
        atr14 = _atr(df, 14)
        out: list[dict] = []

        for i in range(200, len(df)):
            if pd.isna(atr5.iloc[i]) or pd.isna(atr20.iloc[i]) or pd.isna(atr14.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr14.iloc[i])
            if a <= 0 or float(atr20.iloc[i]) <= 0:
                continue

            ratio = float(atr5.iloc[i]) / float(atr20.iloc[i])
            prior_high = max(float(high.iloc[i - 1]), float(high.iloc[i - 2]), float(high.iloc[i - 3]))
            compress = ratio < self.ratio_max
            trend = c > float(ema50.iloc[i])
            breakout = c > prior_high

            if compress and trend and breakout:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 65,
                        "reason": "ATR5/20 compression + EMA50 + 3d high break",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
