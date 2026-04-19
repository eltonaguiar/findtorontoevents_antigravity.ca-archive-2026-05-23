"""
Equity Low-Volatility Momentum Pullback (Daily) — Baby Strategy
==============================================================

Round-2 hypothesis: the prior 52w-high momentum variant worked well; this tests the **low-volatility
anomaly / defensive quality** strand (Ang, Hodrick, Xing & Zhang 2006; related low-vol premia).

Logic:
- Estimate trailing realized volatility (20d stdev of log returns, annualized scale optional — here raw stdev rank).
- When **short-term vol is in the lower fraction** of its 1y history, the name is in a “calm” regime.
- Require structural uptrend (close > SMA200).
- Buy shallow RSI(5) dips — momentum in a low-volatility tape.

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


def _rsi(series: pd.Series, period: int = 5) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.rolling(period, min_periods=period).mean()
    avg_loss = loss.rolling(period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


class EquityLowVolMomentumPullbackStrategy:
    NAME = "equity_low_vol_momentum_pullback"
    DESCRIPTION = "Low realized-vol percentile vs 1y + SMA200 uptrend + RSI(5) dip long."
    ENTRY_RULES = "rv20 percentile < vol_pct_max vs 252d AND close>SMA200 AND RSI(5)<rsi_max"
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Low-volatility anomaly / flight-to-quality calm regimes (Ang et al.)."
    EXPECTED_WR = "50-58%"
    EXPECTED_TRADES_PER_YEAR = "25-90 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.2,
        sl_atr_mult: float = 1.2,
        max_hold_days: int = 10,
        vol_lookback: int = 20,
        vol_rank_window: int = 252,
        vol_pct_max: float = 38.0,
        rsi_max: float = 46.0,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.vol_lookback = int(vol_lookback)
        self.vol_rank_window = int(vol_rank_window)
        self.vol_pct_max = float(vol_pct_max)
        self.rsi_max = float(rsi_max)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "SPY") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < self.vol_rank_window + self.vol_lookback + 30:
            return []

        close = df["close"].astype(float)
        log_ret = np.log(close / close.shift(1))
        rv = log_ret.rolling(self.vol_lookback, min_periods=self.vol_lookback).std()
        atr = _atr(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()
        rsi5 = _rsi(close, 5)

        signals: list[dict] = []
        start = self.vol_rank_window + self.vol_lookback + 5
        for i in range(start, len(df)):
            if pd.isna(rv.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(rsi5.iloc[i]):
                continue
            hist = rv.iloc[i - self.vol_rank_window : i]
            if hist.isna().all():
                continue
            rank = 100.0 * float((hist < rv.iloc[i]).sum()) / float(len(hist))
            if rank > self.vol_pct_max:
                continue
            c = float(close.iloc[i])
            if c <= float(sma200.iloc[i]):
                continue
            if float(rsi5.iloc[i]) >= self.rsi_max:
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
                    "strength": 65,
                    "reason": "Low-vol percentile + SMA200 bull + RSI(5) pullback",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
