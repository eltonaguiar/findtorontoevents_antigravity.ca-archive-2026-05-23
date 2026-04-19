"""
Forex Range Reclaim Reversion (Daily)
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


def _adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c = df["close"].astype(float)
    up = h.diff()
    dn = -l.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = pd.concat([(h - l), (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    atr = tr.rolling(period, min_periods=period).mean()
    plus_di = 100.0 * plus_dm.rolling(period, min_periods=period).sum() / atr
    minus_di = 100.0 * minus_dm.rolling(period, min_periods=period).sum() / atr
    dx = (100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di)).fillna(0.0)
    return dx.rolling(period, min_periods=period).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    up = delta.clip(lower=0.0)
    dn = (-delta).clip(lower=0.0)
    avg_up = up.rolling(period, min_periods=period).mean()
    avg_dn = dn.rolling(period, min_periods=period).mean()
    rs = avg_up / avg_dn.replace(0.0, pd.NA)
    return (100.0 - 100.0 / (1.0 + rs)).fillna(50.0)


class ForexRangeReclaimReversionStrategy:
    NAME = "forex_range_reclaim_reversion"

    def __init__(self, tp_atr_mult: float = 1.6, sl_atr_mult: float = 1.0, max_hold_days: int = 5):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD=X") -> list[dict]:
        df = _coerce(df)
        need = {"open", "high", "low", "close", "volume"}
        if not need.issubset(set(df.columns)) or len(df) < 90:
            return []

        close = df["close"].astype(float)
        low = df["low"].astype(float)
        high = df["high"].astype(float)
        atr = _atr(df, 14)
        adx = _adx(df, 14)
        roll_low = low.shift(1).rolling(20, min_periods=20).min()
        rsi = _rsi(close, 14)

        out: list[dict] = []
        for i in range(40, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(adx.iloc[i]) or pd.isna(roll_low.iloc[i]) or pd.isna(rsi.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            range_mode = float(adx.iloc[i]) < 23.0
            false_break_down = float(low.iloc[i]) < float(roll_low.iloc[i]) and c > float(roll_low.iloc[i])
            oversold = float(rsi.iloc[i]) <= 42.0

            if range_mode and false_break_down and oversold:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 63,
                        "reason": "False downside break reclaimed + RSI oversold in low ADX range",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
