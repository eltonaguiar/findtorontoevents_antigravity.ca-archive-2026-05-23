"""
Price vs SMA Deviation Extreme Reversion (Daily) — Baby Strategy
=================================================================

Asset class focus: Multi-asset (crypto, equities, forex, commodities)

Idea:
- When price falls far below its short-term SMA (20-period), it represents
  a panic deviation from the recent mean that tends to revert.
- We measure deviation in ATR units: (SMA20 - Close) / ATR(14).
- A deviation > 2.0 ATR units is statistically extreme (roughly 95th percentile
  for normally distributed residuals).
- The Close > Open filter ensures the panic day saw buying pressure into the close,
  increasing the probability of a snap-back.
- SMA(200) filter ensures we only trade in long-term uptrends.

Key distinction from existing strategies:
- No bounded oscillator (RSI, Stochastic, Williams %R). Uses pure price vs SMA.
- More responsive than TRIX or Slow Stochastic because SMA20 updates daily.
- Captures deviations that oscillators miss because oscillators are bounded
  and can get "stuck" in extreme territory.

Entry (LONG):
- Close < SMA(20) - 2.0 × ATR(14)
- Close > Open (bullish close after panic)
- Close > SMA(200)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- Bollinger (2001): price deviations from moving averages tend to revert.
- Crabel (1990): expansion days followed by contraction predict reversal.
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


class PriceSmaDeviationReversionStrategy:
    NAME = "price_sma_deviation_reversion"
    DESCRIPTION = "Price falls > 2.0 ATR below SMA(20) with bullish close and SMA(200) uptrend."
    ENTRY_RULES = (
        "LONG: Close < SMA(20) - 2.0*ATR(14) AND Close > Open AND Close > SMA(200)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = "Bollinger (2001) mean reversion; Crabel (1990) expansion-contraction."
    EXPECTED_WR = "55-62%"
    EXPECTED_TRADES_PER_YEAR = "8-20 per symbol"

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
        open_p = df["open"].astype(float)
        atr = _atr_14(df)
        sma20 = close.rolling(20, min_periods=20).mean()
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        start = 220
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(sma20.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_atr = float(atr.iloc[i])
            lower_band = float(sma20.iloc[i]) - 2.0 * curr_atr

            if entry >= lower_band:
                continue
            if entry <= float(open_p.iloc[i]):
                continue
            if entry <= float(sma200.iloc[i]):
                continue

            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            deviation = (float(sma20.iloc[i]) - entry) / curr_atr
            strength = int(min(95, 55 + deviation * 10))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"Price {deviation:.1f} ATR below SMA20 with bullish close above SMA200",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
