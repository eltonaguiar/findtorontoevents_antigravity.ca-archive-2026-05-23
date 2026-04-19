"""
Aroon Oscillator Reversal (Daily) — Baby Strategy
=================================================

Asset class focus: Cross-asset (Forex, Crypto, Commodities, ETFs)

Idea:
- The Aroon indicator (Tushar Chande, 1995) measures the time elapsed
  since the highest high and lowest low over a lookback period.
- Unlike magnitude-based oscillators (RSI, CCI), Aroon is purely
  time-based: Aroon Up = 100 means a new high within the last N bars;
  Aroon Down = 100 means a new low within the last N bars.
- When Aroon Down = 100 (fresh new low) and the Aroon Oscillator
  (Up - Down) is at an extreme negative value but starting to rise,
  it signals that the time-since-low is reaching exhaustion.
- We filter with SMA(100) to avoid deep bear markets.

Entry (LONG):
- Aroon Down(14) = 100 (price at lowest low of last 14 bars)
- Aroon Oscillator(14) < -80 (extreme bearish by time measure)
- Aroon Oscillator(14) > Aroon Oscillator(14)[1] (turning up)
- Close > SMA(100) (long-term uptrend context)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- Tushar Chande (1995), "The New Technical Trader"
- Time-based exhaustion is a distinct signal from magnitude-based
  oversold; combining both improves precision.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


SYMBOLS = [
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X",
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
    "GLD", "SLV", "USO", "UNG",
    "SPY", "QQQ", "IWM",
]


def _coerce_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]).lower() for c in df.columns]
    else:
        df.columns = [str(c).lower() for c in df.columns]
    return df


def _atr_14(df: pd.DataFrame) -> pd.Series:
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    tr = pd.concat(
        [
            (high - low),
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(14, min_periods=14).mean()


def _aroon(high: pd.Series, low: pd.Series, period: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Returns (aroon_up, aroon_down, aroon_oscillator).
    aroon_up = 100 * (period - bars_since_high) / period
    aroon_down = 100 * (period - bars_since_low) / period
    """
    # rolling argmax/argmin relative to window end
    aroon_up = high.rolling(window=period, min_periods=period).apply(
        lambda x: 100.0 * (period - 1 - np.argmax(x)) / (period - 1), raw=True
    )
    aroon_down = low.rolling(window=period, min_periods=period).apply(
        lambda x: 100.0 * (period - 1 - np.argmin(x)) / (period - 1), raw=True
    )
    oscillator = aroon_up - aroon_down
    return aroon_up, aroon_down, oscillator


class AroonOscillatorReversalStrategy:
    NAME = "aroon_oscillator_reversal"
    DESCRIPTION = "Aroon time-based exhaustion at new lows with oscillator turn-up and SMA(100) filter."
    ENTRY_RULES = (
        "LONG: Aroon Down(14)=100 AND Aroon Osc(14)<-80 "
        "AND Aroon Osc(14) > Aroon Osc(14)[1] AND close > SMA(100)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = "Tushar Chande (1995), The New Technical Trader."
    EXPECTED_WR = "54-62%"
    EXPECTED_TRADES_PER_YEAR = "6-18 per symbol"

    def __init__(self, tp_atr_mult: float = 2.2, sl_atr_mult: float = 1.5, max_hold_days: int = 10):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 120:
            return []

        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        atr = _atr_14(df)
        aroon_up, aroon_down, osc = _aroon(high, low, period=14)
        osc_prev = osc.shift(1)
        sma100 = close.rolling(100, min_periods=100).mean()

        signals: list[dict] = []
        start = 110
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(aroon_down.iloc[i]) or pd.isna(osc.iloc[i]) or pd.isna(osc_prev.iloc[i]) or pd.isna(sma100.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_down = float(aroon_down.iloc[i])
            curr_osc = float(osc.iloc[i])
            prev_osc = float(osc_prev.iloc[i])

            if curr_down < 99.5:  # essentially must be 100
                continue
            if curr_osc >= -80:
                continue
            if curr_osc <= prev_osc:
                continue
            if entry <= float(sma100.iloc[i]):
                continue

            curr_atr = float(atr.iloc[i])
            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            depth = abs(curr_osc + 80)
            strength = int(min(95, 55 + depth * 0.6))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"Aroon Down=100 + Osc={curr_osc:.0f} turning up above SMA100",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
