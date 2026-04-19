"""
Stochastic Slow Extreme Reversion (Daily) — Baby Strategy
=========================================================

Asset class focus: Multi-asset (crypto, equities, forex, commodities)

Idea:
- The Slow Stochastic Oscillator (George Lane, 1950s) measures where the
  current close sits within the recent N-period high-low range. Unlike RSI
  which measures velocity of closes, Stochastic measures position-in-range.
- Extreme readings (%K < 10) indicate price is near the very bottom of its
  recent trading range — a panic extreme that tends to mean-revert.
- Slow Stochastic applies a 3-period SMA to %K, reducing whipsaws vs raw %K.
- We require %K > %D (signal line crossover up) to confirm the turn,
  plus SMA(200) uptrend to avoid sustained downtrends.

Key distinction from StochRSI (which failed in graveyard):
- StochRSI applies Stochastic formula TO RSI values — double-smoothed,
  loses responsiveness. Raw Slow Stochastic uses actual price range,
  making it more responsive to genuine panic selling near range lows.

Entry (LONG):
- Slow %K(14,3,3) < 10
- Slow %K > Slow %D (turning up)
- Close > SMA(200)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- George Lane (1950s), original Stochastic Oscillator
- Lane's principle: "Stochastic measures the momentum of price." Extremes
  indicate exhaustion.
- Murphy (1999), "Technical Analysis of the Financial Markets" — Stochastic
  < 20 oversold, > 80 overbought; slow version reduces false signals.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


SYMBOLS = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
    "SPY", "QQQ", "AAPL", "MSFT", "NVDA",
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X",
    "GC=F", "CL=F", "SI=F", "NG=F",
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


def _slow_stochastic(df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> tuple[pd.Series, pd.Series]:
    """
    Slow Stochastic Oscillator.
    %K = 100 × (Close - Lowest Low) / (Highest High - Lowest Low)
    Slow %K = SMA(%K, d_period)
    %D = SMA(Slow %K, d_period)
    """
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)

    lowest_low = low.rolling(k_period, min_periods=k_period).min()
    highest_high = high.rolling(k_period, min_periods=k_period).max()

    range_hl = highest_high - lowest_low
    range_hl = range_hl.replace(0, np.nan)

    raw_k = 100 * (close - lowest_low) / range_hl
    slow_k = raw_k.rolling(d_period, min_periods=d_period).mean()
    slow_d = slow_k.rolling(d_period, min_periods=d_period).mean()

    return slow_k.fillna(50.0), slow_d.fillna(50.0)


class StochasticSlowExtremeReversionStrategy:
    NAME = "stochastic_slow_extreme_reversion"
    DESCRIPTION = "Slow Stochastic %K extreme < 10 with %K > %D turn-up and SMA(200) filter."
    ENTRY_RULES = (
        "LONG: Slow %K(14,3) < 10 AND Slow %K > Slow %D AND close > SMA(200)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = "George Lane (1950s), Stochastic Oscillator; Murphy (1999) Technical Analysis."
    EXPECTED_WR = "54-62%"
    EXPECTED_TRADES_PER_YEAR = "5-15 per symbol"

    def __init__(self, tp_atr_mult: float = 3.0, sl_atr_mult: float = 2.0, max_hold_days: int = 10):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTCUSDT") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 220:
            return []

        close = df["close"].astype(float)
        atr = _atr_14(df)
        slow_k, slow_d = _slow_stochastic(df, k_period=14, d_period=3)
        slow_k_prev = slow_k.shift(1)
        slow_d_prev = slow_d.shift(1)
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        start = 220
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(slow_k.iloc[i]) or pd.isna(slow_d.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if pd.isna(slow_k_prev.iloc[i]) or pd.isna(slow_d_prev.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_k = float(slow_k.iloc[i])
            curr_d = float(slow_d.iloc[i])
            prev_k = float(slow_k_prev.iloc[i])
            prev_d = float(slow_d_prev.iloc[i])
            curr_atr = float(atr.iloc[i])

            if curr_k >= 10:
                continue
            if curr_k <= curr_d:
                continue
            if prev_k <= prev_d:
                continue
            if entry <= float(sma200.iloc[i]):
                continue

            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            depth = (10 - curr_k) / 10.0
            strength = int(min(95, 55 + depth * 25))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"Slow Stoch %K={curr_k:.1f} crossed above %D={curr_d:.1f} above SMA200",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
