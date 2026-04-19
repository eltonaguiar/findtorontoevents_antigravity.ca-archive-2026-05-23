"""
Crypto Liquidity Trap Reversion (Daily) - Baby Strategy
=======================================================

Asset class focus: Crypto majors

Idea:
- In strong trend markets, panic candles often overshoot below a volatility envelope
  and snap back as liquidity refills.

Entry:
- LONG when price wicks below a 20-day Bollinger lower band and closes back above it,
  with volume expansion confirming capitulation.

Exit:
- ATR-based TP/SL with max-hold safety.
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


class CryptoLiquidityTrapReversionStrategy:
    NAME = "crypto_liquidity_trap_reversion"
    DESCRIPTION = "Capitulation wick reclaim below Bollinger lower band in higher-timeframe uptrend."
    ENTRY_RULES = "LONG when low breaches lower BB and close reclaims it, with volume spike and trend filter."
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Behavioral overreaction and short-horizon reversal literature."
    EXPECTED_WR = "55-66%"
    EXPECTED_TRADES_PER_YEAR = "18-55 per symbol"

    def __init__(self, tp_atr_mult: float = 2.4, sl_atr_mult: float = 1.4, max_hold_days: int = 8):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTC-USD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 260:
            return []

        close = df["close"].astype(float)
        low = df["low"].astype(float)
        volume = df["volume"].astype(float)

        atr = _atr(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()
        bb_mid = close.rolling(20, min_periods=20).mean()
        bb_std = close.rolling(20, min_periods=20).std(ddof=0)
        bb_low = bb_mid - 2.1 * bb_std
        vol_ma = volume.rolling(20, min_periods=20).mean()

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(bb_low.iloc[i]) or pd.isna(vol_ma.iloc[i]):
                continue

            entry = float(close.iloc[i])
            curr_atr = float(atr.iloc[i])
            if curr_atr <= 0:
                continue

            # Uptrend filter avoids catching structural downtrends.
            if entry < 0.93 * float(sma200.iloc[i]):
                continue

            wick_breach = float(low.iloc[i]) < float(bb_low.iloc[i])
            close_reclaim = entry > float(bb_low.iloc[i])
            volume_spike = float(volume.iloc[i]) > 1.25 * float(vol_ma.iloc[i])

            if wick_breach and close_reclaim and volume_spike:
                tp = entry + curr_atr * self.tp_atr_mult
                sl = entry - curr_atr * self.sl_atr_mult
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": entry,
                        "take_profit": float(tp),
                        "stop_loss": float(sl),
                        "strength": 69,
                        "reason": "Lower-band wick breach + close reclaim + volume expansion",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

        return signals
