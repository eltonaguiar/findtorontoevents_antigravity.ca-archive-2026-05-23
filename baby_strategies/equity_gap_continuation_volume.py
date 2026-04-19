"""
Equity Gap Continuation With Volume (Daily)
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


class EquityGapContinuationVolumeStrategy:
    NAME = "equity_gap_reclaim_trend"

    def __init__(self, tp_atr_mult: float = 1.8, sl_atr_mult: float = 1.1, max_hold_days: int = 6):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "SPY") -> list[dict]:
        df = _coerce(df)
        need = {"open", "high", "low", "close", "volume"}
        if not need.issubset(set(df.columns)) or len(df) < 240:
            return []

        open_ = df["open"].astype(float)
        close = df["close"].astype(float)
        vol = df["volume"].astype(float)
        atr = _atr(df, 14)
        ema200 = close.ewm(span=200, adjust=False).mean()
        vol_ma = vol.rolling(20, min_periods=20).mean()

        out: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(vol_ma.iloc[i]):
                continue
            c = float(close.iloc[i])
            o = float(open_.iloc[i])
            prev_c = float(close.iloc[i - 1])
            a = float(atr.iloc[i])
            if a <= 0:
                continue

            in_uptrend = c > float(ema200.iloc[i])
            gap_down = o <= prev_c - 0.8 * a
            reclaim = c > o
            vol_ok = float(vol.iloc[i]) >= 1.2 * float(vol_ma.iloc[i])

            if in_uptrend and gap_down and reclaim and vol_ok:
                out.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": c + a * self.tp_atr_mult,
                        "stop_loss": c - a * self.sl_atr_mult,
                        "strength": 66,
                        "reason": "Gap-down reclaim in uptrend with volume confirmation",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return out
