"""
Elder Ray Bear Power Extreme Reversion (Daily) — Baby Strategy
===============================================================

Asset class focus: Crypto (also works on Equities, Forex)

Idea:
- Elder Ray (Dr. Alexander Elder, 1989) decomposes price into
  Bull Power (High - EMA13) and Bear Power (Low - EMA13).
- Extreme negative Bear Power means price is far below its 13-period
  EMA — a short-term overreversion that tends to snap back.
- We filter with SMA(200) uptrend and require Bear Power turning up
  to avoid sustained downtrends.

Entry (LONG):
- Bear Power(13) < -1.5 * ATR(14) (extreme deviation below EMA13)
- Bear Power(13) > Bear Power(13)[1] (turning up)
- Close > SMA(200)

Exit:
- ATR-based TP/SL with max-hold safety.

Academic basis:
- Alexander Elder (1989), "Trading for a Living"
- Bear Power extremes in uptrends represent panic selling that
  typically mean-reverts within 3-10 bars.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


SYMBOLS = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD", "ADA-USDT",
    "AVAX-USDT", "LINK-USDT", "DOT-USDT", "NEAR-USDT",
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


class CryptoEldersRayBearPowerStrategy:
    NAME = "crypto_elders_ray_bear_power"
    DESCRIPTION = "Elder Ray Bear Power extreme below -1.5*ATR with turn-up and SMA(200) filter."
    ENTRY_RULES = (
        "LONG: Bear Power(13) < -1.5*ATR(14) AND Bear Power > Bear Power[1] "
        "AND close > SMA(200)."
    )
    EXIT_RULES = "TP/SL via ATR multiples; force exit after max_hold_days."
    ACADEMIC_SOURCE = "Alexander Elder (1989), Trading for a Living."
    EXPECTED_WR = "54-60%"
    EXPECTED_TRADES_PER_YEAR = "6-18 per symbol"

    def __init__(self, tp_atr_mult: float = 4.0, sl_atr_mult: float = 2.0, max_hold_days: int = 15):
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
        low = df["low"].astype(float)
        atr = _atr_14(df)
        ema13 = close.ewm(span=13, min_periods=13).mean()
        bear_power = low - ema13
        bear_power_prev = bear_power.shift(1)
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        start = 220
        for i in range(start, len(df)):
            if pd.isna(atr.iloc[i]) or float(atr.iloc[i]) <= 0:
                continue
            if pd.isna(bear_power.iloc[i]) or pd.isna(bear_power_prev.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_bp = float(bear_power.iloc[i])
            prev_bp = float(bear_power_prev.iloc[i])
            curr_atr = float(atr.iloc[i])

            if curr_bp >= -1.5 * curr_atr:
                continue
            if curr_bp <= prev_bp:
                continue
            if entry <= float(sma200.iloc[i]):
                continue

            tp = entry + curr_atr * self.tp_atr_mult
            sl = entry - curr_atr * self.sl_atr_mult

            depth = abs(curr_bp) / curr_atr if curr_atr > 0 else 0.0
            strength = int(min(95, 55 + depth * 10))

            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": entry,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": strength,
                    "reason": f"Bear Power={curr_bp:.2f} ({depth:.1f} ATR below EMA13) turning up above SMA200",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
