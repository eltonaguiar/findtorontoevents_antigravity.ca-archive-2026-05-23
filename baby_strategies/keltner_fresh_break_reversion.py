"""
Keltner Fresh-Break Reversion (Daily) — Baby Strategy
=====================================================

Asset class focus: Cross-asset (Crypto, Equities, Forex, Commodities)

Idea:
- Keltner Channels (Chester Keltner, 1960) use an ATR-based envelope
  around an EMA centerline. Unlike Bollinger Bands (std-dev based),
  Keltner Channels respond to volatility via ATR, making them more
  stable during regime changes.
- When price touches the lower Keltner band (EMA20 - 2×ATR) in a
  long-term uptrend, it represents an extreme volatility-adjusted
  deviation that tends to mean-revert.
- The "fresh break" filter (prior close was above the lower band)
  avoids repeated signals during sustained band-walks / downtrends.
- This variant is DISTINCT from the existing KeltnerMeanReversionStrategy
  (exits at middle band) and KeltnerChannelReversionStrategy (uses RSI
  confirmation and 2.5×ATR width). This version uses 2.0×ATR, no RSI,
  and ATR-based TP/SL.

Entry (LONG):
- Close <= lower Keltner(20, 2.0)  (EMA20 - 2×ATR14)
- Close > SMA(200) (long-term uptrend)
- Prior close > prior lower band (fresh break, not band-walk)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- Chester Keltner (1960), "How to Make Money in Commodities"
- Linda Raschke (1990s) — modern ATR band applications
- ATR-based envelopes have been shown to capture volatility-adjusted
  extremes more robustly than std-dev bands in high-kurtosis markets.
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


class KeltnerFreshBreakReversionStrategy:
    NAME = "keltner_fresh_break_reversion"
    DESCRIPTION = "Keltner Channel lower-band touch (2×ATR) with fresh-break filter in uptrend."
    ENTRY_RULES = (
        "LONG: close <= EMA(20) - 2.0*ATR(14) AND close > SMA(200) "
        "AND prior close > prior lower band (fresh break)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = (
        "Chester Keltner (1960), How to Make Money in Commodities; "
        "Linda Raschke (1990s) ATR band trading."
    )
    EXPECTED_WR = "55-62%"
    EXPECTED_TRADES_PER_YEAR = "5-20 per symbol"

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
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        atr = _atr_14(df)
        ema20 = close.ewm(span=20, min_periods=20).mean()
        lower_band = ema20 - 2.0 * atr
        lower_band_prev = lower_band.shift(1)
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        start = 220
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(lower_band.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(lower_band_prev.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_lb = float(lower_band.iloc[i])

            if entry > curr_lb:
                continue
            if entry <= float(sma200.iloc[i]):
                continue
            # Fresh break: prior close was above the lower band
            if float(close.iloc[i - 1]) <= float(lower_band_prev.iloc[i]):
                continue

            curr_atr = float(atr.iloc[i])
            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            # Strength: deeper penetration = higher confidence
            penetration = (curr_lb - entry) / curr_atr if curr_atr > 0 else 0.0
            strength = int(min(95, 55 + penetration * 15))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"Close at lower Keltner(20,2.0) band, {penetration:.2f} ATR below, above SMA200",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
