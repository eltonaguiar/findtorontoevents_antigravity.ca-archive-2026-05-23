"""
Commodity Breakout Failure Reversal (Daily) - Baby Strategy
===========================================================

Asset class focus: Commodity ETFs

Idea:
- Commodities frequently produce false breakouts around recent range extremes.
- A failed downside breakdown followed by close reclaim often snaps back.

Entry:
- LONG when low breaks a 20-day rolling low but close finishes back above it,
  in non-trending regime.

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


class CommodityBreakoutFailureReversalStrategy:
    NAME = "commodity_breakout_failure_reversal"
    DESCRIPTION = "False downside breakout reclaim in low-ADX commodity regimes."
    ENTRY_RULES = "LONG on failed 20-day low breakdown + close reclaim + ADX filter."
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "False-breakout and mean-reversion behavior around support levels."
    EXPECTED_WR = "52-62%"
    EXPECTED_TRADES_PER_YEAR = "8-30 per symbol"

    def __init__(self, tp_atr_mult: float = 2.1, sl_atr_mult: float = 1.3, max_hold_days: int = 10):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "GLD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 140:
            return []

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        atr = _atr(df, 14)
        adx = _adx(df, 14)
        rolling_low_20 = low.rolling(20, min_periods=20).min().shift(1)

        signals: list[dict] = []
        for i in range(60, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(adx.iloc[i]) or pd.isna(rolling_low_20.iloc[i]):
                continue
            curr_atr = float(atr.iloc[i])
            if curr_atr <= 0:
                continue

            # Filter out strong directional trends.
            if float(adx.iloc[i]) >= 24:
                continue

            prior_floor = float(rolling_low_20.iloc[i])
            broke_down = float(low.iloc[i]) < prior_floor
            reclaimed = float(close.iloc[i]) > prior_floor

            if broke_down and reclaimed:
                entry = float(close.iloc[i])
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": entry,
                        "take_profit": float(entry + curr_atr * self.tp_atr_mult),
                        "stop_loss": float(entry - curr_atr * self.sl_atr_mult),
                        "strength": 66,
                        "reason": "Failed 20-day breakdown with close reclaim",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

        return signals
