"""
Forex RSI(2) Regime Strategy (Daily) — Baby Strategy
=====================================================

Asset class: Major FX

Research:
- Connors & Raschke, "Street Smarts" — very short RSI on daily bars as mean-reversion trigger.
- Connors, Alvarez, Connors Research — RSI(2) on equities/ETFs; adapted here to FX *with*
  a 200-day regime filter so shorts only occur in structural downtrends (TESTING_PROTOCOL
  SHORT-bias observation).

Idea:
- In an uptrend (close > SMA200), buy RSI(2) washouts.
- In a downtrend (close < SMA200), sell RSI(2) spikes.

Exit:
- ATR TP/SL + max-hold (same engine as other baby strategies).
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


def _rsi(series: pd.Series, period: int = 2) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.rolling(period, min_periods=period).mean()
    avg_loss = loss.rolling(period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


class ForexConnorsRsi2RegimeStrategy:
    NAME = "forex_connors_rsi2_regime"
    DESCRIPTION = "RSI(2) mean reversion longs in SMA200 bull regime; shorts in bear regime."
    ENTRY_RULES = "LONG: close>SMA200 and RSI(2)<long_thresh; SHORT: close<SMA200 and RSI(2)>short_thresh"
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Connors & Raschke; Connors Research RSI(2) short-term reversal."
    EXPECTED_WR = "52-62%"
    EXPECTED_TRADES_PER_YEAR = "25-90 per pair"

    def __init__(
        self,
        tp_atr_mult: float = 1.65,
        sl_atr_mult: float = 1.05,
        max_hold_days: int = 5,
        long_rsi2_max: float = 12.0,
        short_rsi2_min: float = 88.0,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.long_rsi2_max = float(long_rsi2_max)
        self.short_rsi2_min = float(short_rsi2_min)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD=X") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 260:
            return []

        close = df["close"].astype(float)
        atr = _atr(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()
        rsi2 = _rsi(close, 2)

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(rsi2.iloc[i]):
                continue
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            c = float(close.iloc[i])
            s200 = float(sma200.iloc[i])
            r = float(rsi2.iloc[i])

            if c > s200 and r < self.long_rsi2_max:
                tp = c + a * self.tp_atr_mult
                sl = c - a * self.sl_atr_mult
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": float(tp),
                        "stop_loss": float(sl),
                        "strength": 62,
                        "reason": "SMA200 bull + RSI(2) oversold",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
            elif c < s200 and r > self.short_rsi2_min:
                tp = c - a * self.tp_atr_mult
                sl = c + a * self.sl_atr_mult
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "SHORT",
                        "entry_price": c,
                        "take_profit": float(tp),
                        "stop_loss": float(sl),
                        "strength": 62,
                        "reason": "SMA200 bear + RSI(2) overbought",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

        return signals
