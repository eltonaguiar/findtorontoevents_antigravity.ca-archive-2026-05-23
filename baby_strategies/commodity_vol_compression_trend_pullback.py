"""
Commodity Volatility Compression Trend Pullback (Daily) — Baby Strategy
========================================================================

Asset class: Commodity ETFs (GLD, USO, DBC, …)

Research:
- Ang & Timmermann (2012) — regime shifts in volatility; low short-term vol vs long-term vol
  often coincides with stable trends where pullbacks are bought.
- Garman–Klass / Parkinson family (used elsewhere in repo) — range-based vol estimators;
  here we use a simple short/long ATR ratio as a *compression* proxy on ETF prices.

Idea:
- In an established uptrend (close > SMA200), when short-horizon ATR is muted relative to
  a longer ATR (compression), buy shallow RSI dips — institutional “carry the trend” behavior
  in slow-grind commodity bull phases.

Entry:
- LONG when SMA200 trend filter, ATR20 / ATR100 < threshold, RSI(3) oversold.

Exit:
- ATR TP/SL + max-hold.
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


def _rsi(series: pd.Series, period: int = 3) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.rolling(period, min_periods=period).mean()
    avg_loss = loss.rolling(period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


class CommodityVolCompressionTrendPullbackStrategy:
    NAME = "commodity_vol_compression_trend_pullback"
    DESCRIPTION = "Trend (SMA200) + ATR compression + very short RSI dip long."
    ENTRY_RULES = "close > SMA200 AND ATR20/ATR100 < comp_max AND RSI(3) < rsi_cap"
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Volatility regime / trend pullback literature; commodity ETF behavior."
    EXPECTED_WR = "52-61%"
    EXPECTED_TRADES_PER_YEAR = "10-35 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.0,
        sl_atr_mult: float = 1.35,
        max_hold_days: int = 11,
        comp_max: float = 0.82,
        rsi_cap: float = 38.0,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.comp_max = float(comp_max)
        self.rsi_cap = float(rsi_cap)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "GLD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 260:
            return []

        close = df["close"].astype(float)
        atr_s = _atr(df, 20)
        atr_l = _atr(df, 100)
        sma200 = close.rolling(200, min_periods=200).mean()
        rsi3 = _rsi(close, 3)

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(atr_s.iloc[i]) or pd.isna(atr_l.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if pd.isna(rsi3.iloc[i]):
                continue
            a = float(atr_s.iloc[i])
            al = float(atr_l.iloc[i])
            if a <= 0 or al <= 0:
                continue
            if float(close.iloc[i]) <= float(sma200.iloc[i]):
                continue
            if (a / al) >= self.comp_max:
                continue
            if float(rsi3.iloc[i]) >= self.rsi_cap:
                continue

            c = float(close.iloc[i])
            tp = c + a * self.tp_atr_mult
            sl = c - a * self.sl_atr_mult
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": 63,
                    "reason": "Uptrend + ATR compression + RSI(3) dip",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
