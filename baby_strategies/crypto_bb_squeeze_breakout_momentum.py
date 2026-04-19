"""
Crypto Bollinger Squeeze Breakout Momentum (Daily) — Baby Strategy
=================================================================

Round-2 hypothesis (after review): pure mean-reversion / skew signals were uneven on alts;
trend continuation after **volatility compression** is a standard complement (Bollinger 1992
squeeze; Nelson-style expansion trades).

Logic:
- Measure Bollinger bandwidth (upper−lower)/middle over 20 bars.
- When bandwidth is in the **lower tail** of its long-window distribution → compression regime.
- Enter LONG on **bullish expansion**: close breaks above the upper band with volume confirmation,
  while medium-term trend (SMA50 > SMA200) supports continuation.

Exit: ATR TP/SL + max-hold (same engine as other baby strategies).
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


class CryptoBbSqueezeBreakoutMomentumStrategy:
    NAME = "crypto_bb_squeeze_breakout_momentum"
    DESCRIPTION = "Bollinger bandwidth compression + upper-band expansion with volume in bull regime."
    ENTRY_RULES = (
        "BB width in lower tail vs 252d AND SMA50>SMA200 AND close crosses above upper BB "
        "with volume > 1.15×20d avg"
    )
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Bollinger squeeze / volatility breakout; trend-aligned expansion."
    EXPECTED_WR = "48-58%"
    EXPECTED_TRADES_PER_YEAR = "15-45 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.8,
        sl_atr_mult: float = 1.5,
        max_hold_days: int = 12,
        bb_period: int = 20,
        bb_std: float = 2.0,
        width_rank_window: int = 252,
        width_pctile_max: float = 22.0,
        vol_mult: float = 1.15,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.bb_period = int(bb_period)
        self.bb_std = float(bb_std)
        self.width_rank_window = int(width_rank_window)
        self.width_pctile_max = float(width_pctile_max)
        self.vol_mult = float(vol_mult)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTC-USD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < self.width_rank_window + self.bb_period + 50:
            return []

        close = df["close"].astype(float)
        volume = df["volume"].astype(float)
        atr = _atr(df, 14)
        sma50 = close.rolling(50, min_periods=50).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        mid = close.rolling(self.bb_period, min_periods=self.bb_period).mean()
        sd = close.rolling(self.bb_period, min_periods=self.bb_period).std(ddof=0)
        upper = mid + self.bb_std * sd
        lower = mid - self.bb_std * sd
        width = (upper - lower) / mid.replace(0.0, np.nan)
        vol_ma = volume.rolling(20, min_periods=20).mean()

        signals: list[dict] = []
        start = self.width_rank_window + self.bb_period + 10
        for i in range(start, len(df)):
            if (
                pd.isna(atr.iloc[i])
                or pd.isna(width.iloc[i])
                or pd.isna(upper.iloc[i])
                or pd.isna(sma50.iloc[i])
                or pd.isna(sma200.iloc[i])
                or pd.isna(vol_ma.iloc[i])
            ):
                continue
            if float(sma50.iloc[i]) <= float(sma200.iloc[i]):
                continue

            hist = width.iloc[i - self.width_rank_window : i]
            if hist.isna().all():
                continue
            rank = 100.0 * float((hist < width.iloc[i]).sum()) / float(len(hist))
            if rank > self.width_pctile_max:
                continue

            c = float(close.iloc[i])
            u_now = float(upper.iloc[i])
            u_prev = float(upper.iloc[i - 1])
            c_prev = float(close.iloc[i - 1])
            if not (c_prev <= u_prev and c > u_now):
                continue
            if float(volume.iloc[i]) < self.vol_mult * float(vol_ma.iloc[i]):
                continue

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
                    "strength": 66,
                    "reason": "BB squeeze + upper-band expansion + volume in SMA50>SMA200 regime",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
