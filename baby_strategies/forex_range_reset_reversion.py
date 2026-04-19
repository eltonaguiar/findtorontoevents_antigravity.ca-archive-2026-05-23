"""
Forex Range Reset Reversion (Daily) - Baby Strategy
===================================================

Asset class focus: Major FX pairs

Idea:
- FX pairs spend long periods in low-ADX mean-reverting ranges.
- Extremes beyond a Keltner envelope often reset toward the EMA mean.

Entry:
- LONG in low-ADX regime when close is below lower Keltner and intrabar rejection appears.
- SHORT in low-ADX regime when close is above upper Keltner and intrabar rejection appears.

Exit:
- ATR TP/SL with max-hold safety.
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


def _adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.rolling(period, min_periods=period).mean()

    plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(period, min_periods=period).sum() / atr.replace(0.0, np.nan)
    minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(period, min_periods=period).sum() / atr.replace(0.0, np.nan)
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
    return dx.rolling(period, min_periods=period).mean()


class ForexRangeResetReversionStrategy:
    NAME = "forex_range_reset_reversion"
    DESCRIPTION = "Low-ADX Keltner extreme fade with rejection confirmation."
    ENTRY_RULES = "Fade Keltner extremes only in low-trend regimes."
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Range-trading microstructure in major FX and volatility clustering literature."
    EXPECTED_WR = "53-63%"
    EXPECTED_TRADES_PER_YEAR = "20-70 per pair"

    def __init__(self, tp_atr_mult: float = 1.8, sl_atr_mult: float = 1.2, max_hold_days: int = 6):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD=X") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 160:
            return []

        open_ = df["open"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        atr = _atr(df, 14)
        adx = _adx(df, 14)
        ema20 = close.ewm(span=20, adjust=False).mean()
        upper = ema20 + 1.7 * atr
        lower = ema20 - 1.7 * atr

        signals: list[dict] = []
        for i in range(60, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(adx.iloc[i]) or pd.isna(upper.iloc[i]) or pd.isna(lower.iloc[i]):
                continue
            if float(atr.iloc[i]) <= 0:
                continue

            # Trade only in range regime.
            if float(adx.iloc[i]) >= 23:
                continue

            body = float(close.iloc[i] - open_.iloc[i])
            bar_range = max(1e-9, float(high.iloc[i] - low.iloc[i]))
            entry = float(close.iloc[i])
            curr_atr = float(atr.iloc[i])

            # Long rejection from downside extension.
            if entry < float(lower.iloc[i]) and body > 0 and (entry - float(low.iloc[i])) / bar_range > 0.45:
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": entry,
                        "take_profit": float(entry + curr_atr * self.tp_atr_mult),
                        "stop_loss": float(entry - curr_atr * self.sl_atr_mult),
                        "strength": 64,
                        "reason": "Low-ADX downside Keltner extension with bullish rejection",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

            # Short rejection from upside extension.
            elif entry > float(upper.iloc[i]) and body < 0 and (float(high.iloc[i]) - entry) / bar_range > 0.45:
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "SHORT",
                        "entry_price": entry,
                        "take_profit": float(entry - curr_atr * self.tp_atr_mult),
                        "stop_loss": float(entry + curr_atr * self.sl_atr_mult),
                        "strength": 64,
                        "reason": "Low-ADX upside Keltner extension with bearish rejection",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

        return signals
