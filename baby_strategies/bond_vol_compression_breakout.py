"""
Bond Volatility Compression Breakout (Daily)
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


def _rsi(close: pd.Series, period: int = 2) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0.0)
    dn = (-d).clip(lower=0.0)
    avg_up = up.rolling(period, min_periods=period).mean()
    avg_dn = dn.rolling(period, min_periods=period).mean()
    rs = avg_up / avg_dn.replace(0.0, pd.NA)
    return (100.0 - 100.0 / (1.0 + rs)).fillna(50.0)


class BondVolCompressionBreakoutStrategy:
    NAME = "bond_rsi2_reclaim_defensive"

    def __init__(self, tp_atr_mult: float = 1.5, sl_atr_mult: float = 0.9, max_hold_days: int = 6):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "TLT") -> list[dict]:
        df = _coerce(df)
        need = {"open", "high", "low", "close", "volume"}
        if not need.issubset(set(df.columns)) or len(df) < 140:
            return []

        close = df["close"].astype(float)
        atr14 = _atr(df, 14)
        ema200 = close.ewm(span=200, adjust=False).mean()
        rsi2 = _rsi(close, 2)

        out: list[dict] = []
        for i in range(80, len(df)):
            if pd.isna(atr14.iloc[i]) or pd.isna(ema200.iloc[i]) or pd.isna(rsi2.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr14.iloc[i])
            if a <= 0:
                continue

            trend_ok = c >= 0.98 * float(ema200.iloc[i])
            oversold = float(rsi2.iloc[i]) <= 12.0
            reclaim = c > float(close.iloc[i - 1])

            if trend_ok and oversold and reclaim:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 64,
                        "reason": "Bond RSI2 oversold reclaim in defensive trend",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
