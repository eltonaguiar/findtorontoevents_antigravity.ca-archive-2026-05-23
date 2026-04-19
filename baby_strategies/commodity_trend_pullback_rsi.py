"""
Commodity ETF: SMA200 trend + pullback to rising 20 EMA + RSI not overbought (daily).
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


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0.0)
    dn = (-delta).clip(lower=0.0)
    ma_up = up.ewm(alpha=1.0 / period, adjust=False).mean()
    ma_dn = dn.ewm(alpha=1.0 / period, adjust=False).mean()
    rs = ma_up / ma_dn.replace(0.0, 1e-12)
    return 100.0 - (100.0 / (1.0 + rs))


class CommodityTrendPullbackRsiStrategy:
    NAME = "commodity_trend_pullback_rsi"

    def __init__(
        self,
        rsi_max: float = 55.0,
        tp_atr_mult: float = 2.0,
        sl_atr_mult: float = 1.2,
        max_hold_days: int = 12,
    ):
        self.rsi_max = float(rsi_max)
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "DBC") -> list[dict]:
        df = _coerce(df)
        if not {"open", "high", "low", "close", "volume"}.issubset(df.columns) or len(df) < 220:
            return []

        close = df["close"].astype(float)
        low = df["low"].astype(float)
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema200 = close.ewm(span=200, adjust=False).mean()
        rsi14 = _rsi(close, 14)
        atr = _atr(df, 14)
        out: list[dict] = []

        for i in range(200, len(df)):
            if pd.isna(atr.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            uptrend = c > float(ema200.iloc[i]) and float(ema20.iloc[i]) > float(ema200.iloc[i])
            touched = float(low.iloc[i]) <= float(ema20.iloc[i]) + 0.28 * a
            rsi_ok = float(rsi14.iloc[i]) < self.rsi_max
            reclaim = c >= float(ema20.iloc[i])

            if uptrend and touched and rsi_ok and reclaim:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 64,
                        "reason": "Trend + EMA20 pullback + RSI filter",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
