"""
Crypto ADX Pullback Continuation (Daily)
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


class CryptoAdxPullbackContinuationStrategy:
    NAME = "crypto_adx_pullback_continuation"

    def __init__(self, tp_atr_mult: float = 2.2, sl_atr_mult: float = 1.2, max_hold_days: int = 9):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTC-USD") -> list[dict]:
        df = _coerce(df)
        need = {"open", "high", "low", "close", "volume"}
        if not need.issubset(set(df.columns)) or len(df) < 240:
            return []

        close = df["close"].astype(float)
        vol = df["volume"].astype(float)
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        ema200 = close.ewm(span=200, adjust=False).mean()
        adx = _adx(df, 14)
        atr = _atr(df, 14)
        vol_ma = vol.rolling(20, min_periods=20).mean()

        out: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(adx.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(vol_ma.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            trend = float(ema50.iloc[i]) > float(ema200.iloc[i]) and float(adx.iloc[i]) >= 20.0
            pullback = float(close.iloc[i - 1]) < float(ema20.iloc[i - 1])
            reclaim = c > float(ema20.iloc[i])
            vol_ok = float(vol.iloc[i]) >= 1.1 * float(vol_ma.iloc[i])

            if trend and pullback and reclaim and vol_ok:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 67,
                        "reason": "ADX trend pullback reclaimed with volume",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
