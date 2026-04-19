"""
Forex Trend Breakout + Range Expansion (Daily) — Baby Strategy
==============================================================

Round-2 hypothesis: daily mean-reversion (Connors / range) had weak aggregate PF on several
majors; **trend-following breakout** with an ADX/ATR filter is the natural orthogonal test.

Logic (Turtle / Donchian spirit, simplified):
- Structural uptrend: SMA50 > SMA200.
- Trend strength: ADX(14) above floor (avoid chop).
- Breakout: close > highest high of prior `breakout` days (exclude today — no lookahead).
- Participation: current bar range not collapsing vs ATR (avoid false dribbles).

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

    plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(period, min_periods=period).sum() / atr.replace(
        0.0, np.nan
    )
    minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(period, min_periods=period).sum() / atr.replace(
        0.0, np.nan
    )
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
    return dx.rolling(period, min_periods=period).mean()


class ForexTrendBreakoutAtrConfirmStrategy:
    NAME = "forex_trend_breakout_atr_confirm"
    DESCRIPTION = "SMA50>SMA200 + ADX floor + Donchian-style N-day high breakout with range filter."
    ENTRY_RULES = "Uptrend + ADX>=adx_min + close > prior rolling max(high,N) + (H−L) >= 0.65×ATR"
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Donchian breakouts; ADX filtering; ATR-based participation."
    EXPECTED_WR = "45-55%"
    EXPECTED_TRADES_PER_YEAR = "20-80 per pair"

    def __init__(
        self,
        tp_atr_mult: float = 2.4,
        sl_atr_mult: float = 1.2,
        max_hold_days: int = 8,
        breakout_days: int = 20,
        adx_min: float = 22.0,
        range_atr_min: float = 0.65,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.breakout_days = int(breakout_days)
        self.adx_min = float(adx_min)
        self.range_atr_min = float(range_atr_min)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD=X") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 260:
            return []

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        atr = _atr(df, 14)
        adx = _adx(df, 14)
        sma50 = close.rolling(50, min_periods=50).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        prior_max_high = high.shift(1).rolling(self.breakout_days, min_periods=self.breakout_days).max()

        signals: list[dict] = []
        for i in range(220, len(df)):
            if (
                pd.isna(atr.iloc[i])
                or pd.isna(adx.iloc[i])
                or pd.isna(prior_max_high.iloc[i])
                or pd.isna(sma50.iloc[i])
                or pd.isna(sma200.iloc[i])
            ):
                continue
            if float(sma50.iloc[i]) <= float(sma200.iloc[i]):
                continue
            if float(adx.iloc[i]) < self.adx_min:
                continue

            c = float(close.iloc[i])
            ph = float(prior_max_high.iloc[i])
            if c <= ph:
                continue

            rng = float(high.iloc[i] - low.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0 or rng < self.range_atr_min * a:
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
                    "strength": 58,
                    "reason": "Trend + ADX + N-day high breakout with ATR-confirmed range",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
