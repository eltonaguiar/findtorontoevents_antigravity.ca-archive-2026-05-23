"""
Donchian + ADX Trend Breakout — Baby Strategy (promoted from mega_sweep_runner robust leaders)

Two presets:
- **Commodity (55-day channel):** tuned from DBC / broad commodity ETF sweep (≥20 trades, strong PF).
- **Forex (20-day channel):** tuned from USDJPY major-pair sweep.

Logic:
- Structural uptrend: SMA50 > SMA200.
- Trend strength: ADX(14) ≥ floor.
- Breakout: close > prior N-session high (Donchian, exclude today — no lookahead).
- First break only: prior close was not already above prior channel (reduces churn).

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


def _adx_series(df: pd.DataFrame, period: int = 14) -> pd.Series:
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


class DonchianAdxTrendBreakoutStrategy:
    """Base: LONG on first close above rolling prior high with trend + ADX filters."""

    NAME = "donchian_adx_trend_breakout"

    def __init__(
        self,
        *,
        name: str,
        donchian_n: int,
        adx_min: float,
        tp_atr_mult: float,
        sl_atr_mult: float,
        max_hold_days: int,
    ):
        self.NAME = name
        self.donchian_n = int(donchian_n)
        self.adx_min = float(adx_min)
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = _coerce_ohlcv(df)
        if not {"high", "low", "close"}.issubset(set(df.columns)) or len(df) < 260:
            return []

        high = df["high"].astype(float)
        close = df["close"].astype(float)
        sma50 = close.rolling(50, min_periods=50).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        prior_max = high.shift(1).rolling(self.donchian_n, min_periods=self.donchian_n).max()
        atr = _atr(df, 14)
        adx = _adx_series(df, 14)

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(prior_max.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(adx.iloc[i]):
                continue
            if float(sma50.iloc[i]) <= float(sma200.iloc[i]):
                continue
            if float(adx.iloc[i]) < self.adx_min:
                continue
            if float(close.iloc[i]) <= float(prior_max.iloc[i]):
                continue
            if float(close.iloc[i - 1]) > float(prior_max.iloc[i - 1]):
                continue

            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr_mult),
                    "stop_loss": float(c - a * self.sl_atr_mult),
                    "strength": 62,
                    "reason": "Donchian high break + SMA50>SMA200 + ADX",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


class CommodityDonchian55AdxBreakoutStrategy(DonchianAdxTrendBreakoutStrategy):
    """55-day Donchian, ADX≥20 — mega-sweep robust leader on DBC-style ETFs."""

    def __init__(self) -> None:
        super().__init__(
            name="commodity_donchian_55_adx_breakout",
            donchian_n=55,
            adx_min=20.0,
            tp_atr_mult=2.5,
            sl_atr_mult=1.2,
            max_hold_days=8,
        )


class ForexDonchian20AdxBreakoutStrategy(DonchianAdxTrendBreakoutStrategy):
    """20-day Donchian, ADX≥20 — mega-sweep leader on USDJPY-style majors."""

    def __init__(self) -> None:
        super().__init__(
            name="forex_donchian_20_adx_breakout",
            donchian_n=20,
            adx_min=20.0,
            tp_atr_mult=2.5,
            sl_atr_mult=1.2,
            max_hold_days=8,
        )
