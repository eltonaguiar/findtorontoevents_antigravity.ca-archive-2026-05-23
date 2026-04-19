"""
Chande Momentum Oscillator (CMO) Extreme Reversion (Daily) — Baby Strategy
===========================================================================

Asset class focus: Cross-asset (Crypto, Equities, Forex, Commodities)

Idea:
- The Chande Momentum Oscillator (Tushar Chande, 1993) measures raw
  momentum over N periods. Unlike RSI, it does NOT smooth gains/losses
  with Wilder's average — it uses simple sums. This makes CMO more
  responsive to recent price changes and produces faster signals.
- Extreme negative readings (< -50) indicate severe downside momentum
  exhaustion. When combined with a turn-up confirmation and long-term
  uptrend filter, the probability of mean reversion is elevated.
- CMO is bounded [-100, +100] like RSI but with different smoothing
  mechanics, providing a non-correlated signal source.

Entry (LONG):
- CMO(14) < -50
- CMO(14) > CMO(14)[1] (turning up)
- Close > SMA(200) (long-term uptrend)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- Tushar Chande (1993), "The New Technical Trader"
- CMO's raw-sum construction responds faster to momentum exhaustion
  than RSI's smoothed approach, making it effective for short-horizon
  mean reversion in volatile markets.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


SYMBOLS = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD", "ADA-USDT",
    "SPY", "QQQ", "IWM", "AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA",
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X",
    "GLD", "SLV", "USO", "UNG",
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


def _cmo(close: pd.Series, period: int = 14) -> pd.Series:
    """Chande Momentum Oscillator using raw sums (not smoothed)."""
    diff = close.diff()
    gains = diff.where(diff > 0, 0.0).rolling(period, min_periods=period).sum()
    losses = (-diff.where(diff < 0, 0.0)).rolling(period, min_periods=period).sum()
    denom = (gains + losses).replace(0.0, np.nan)
    cmo = 100.0 * (gains - losses) / denom
    return cmo


class CmoExtremeReversionStrategy:
    NAME = "cmo_extreme_reversion"
    DESCRIPTION = "CMO(14) extreme oversold (<-50) with turn-up and SMA(200) trend filter."
    ENTRY_RULES = (
        "LONG: CMO(14) < -50 AND CMO(14) > CMO(14)[1] (turning up) "
        "AND close > SMA(200)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = "Tushar Chande (1993), The New Technical Trader."
    EXPECTED_WR = "52-58%"
    EXPECTED_TRADES_PER_YEAR = "3-12 per symbol"

    def __init__(self, tp_atr_mult: float = 2.5, sl_atr_mult: float = 1.8, max_hold_days: int = 12):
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
        cmo = _cmo(close, period=14)
        cmo_prev = cmo.shift(1)
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        start = 220
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(cmo.iloc[i]) or pd.isna(cmo_prev.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_cmo = float(cmo.iloc[i])
            prev_cmo = float(cmo_prev.iloc[i])

            if curr_cmo >= -50:
                continue
            if curr_cmo <= prev_cmo:
                continue
            if entry <= float(sma200.iloc[i]):
                continue

            curr_atr = float(atr.iloc[i])
            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            depth = abs(curr_cmo + 50)
            strength = int(min(95, 55 + depth * 1.2))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"CMO(14)={curr_cmo:.1f} extreme oversold turning up above SMA200",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
