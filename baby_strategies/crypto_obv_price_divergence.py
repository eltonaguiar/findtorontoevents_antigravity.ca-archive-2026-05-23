"""
CryptoOBVPriceDivergenceStrategy - Baby Strat
==============================================

Strategy: Detect bullish/bearish OBV-price divergence to anticipate trend reversals.

Hypothesis:
    On-Balance Volume (OBV) leads price because accumulation/distribution
    shows up in volume before a sustained price move.  When OBV makes higher
    lows while price makes lower lows (bullish divergence) smart money is
    accumulating.  The reverse (OBV lower highs, price higher highs) signals
    distribution before a sell-off.

Required data: close, volume (OHLCV; high/low used for ATR).
Parameters:
    lookback    (default 20)  — window to detect swing highs/lows
    rsi_period  (default 14)  — RSI confirmation filter
    rsi_min     (default 40)  — minimum RSI for bullish entry
    rsi_max     (default 60)  — maximum RSI for bearish entry
    atr_period  (default 14)
    tp_mult     (default 2.5)
    sl_mult     (default 1.2)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT", "ADAUSDT",
]


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoOBVPriceDivergenceStrategy:
    """OBV-price divergence strategy for crypto momentum reversals."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.lookback = int(p.get("lookback", 20))
        self.rsi_period = int(p.get("rsi_period", 14))
        self.rsi_min = float(p.get("rsi_min", 40))
        self.rsi_max = float(p.get("rsi_max", 60))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.5))
        self.sl_mult = float(p.get("sl_mult", 1.2))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT",
    ) -> List[Signal]:
        min_len = max(self.lookback, self.rsi_period, self.atr_period) * 2 + 10
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        volume = data["volume"].astype(float)

        obv = self._obv(close, volume)
        rsi = self._rsi(close, self.rsi_period)
        atr = self._atr(data, self.atr_period)

        price = float(close.iloc[-1])
        current_rsi = float(rsi.iloc[-1])
        current_atr = float(atr.iloc[-1])

        # Recent window for divergence detection
        w = self.lookback
        price_now = float(close.iloc[-1])
        price_prev = float(close.iloc[-w])
        obv_now = float(obv.iloc[-1])
        obv_prev = float(obv.iloc[-w])

        signals: List[Signal] = []

        # Bullish divergence: price LL, OBV HL
        if price_now < price_prev and obv_now > obv_prev and current_rsi >= self.rsi_min:
            div_strength = (obv_now - obv_prev) / (abs(obv_prev) + 1)
            confidence = min(0.82, 0.50 + min(abs(div_strength), 0.5) * 0.6)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * current_atr, 2),
                stop_loss=round(price - self.sl_mult * current_atr, 2),
                reason=(
                    f"Bullish OBV divergence: price {price_prev:.2f}->{price_now:.2f} "
                    f"OBV up, RSI={current_rsi:.1f}"
                ),
            ))

        # Bearish divergence: price HH, OBV LH
        elif price_now > price_prev and obv_now < obv_prev and current_rsi <= self.rsi_max:
            div_strength = (obv_prev - obv_now) / (abs(obv_prev) + 1)
            confidence = min(0.80, 0.50 + min(abs(div_strength), 0.5) * 0.6)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price - self.tp_mult * current_atr, 2),
                stop_loss=round(price + self.sl_mult * current_atr, 2),
                reason=(
                    f"Bearish OBV divergence: price {price_prev:.2f}->{price_now:.2f} "
                    f"OBV down, RSI={current_rsi:.1f}"
                ),
            ))

        return signals

    # ------------------------------------------------------------------
    def _obv(self, close: pd.Series, volume: pd.Series) -> pd.Series:
        direction = np.sign(close.diff().fillna(0))
        return (direction * volume).cumsum()

    def _rsi(self, series: pd.Series, period: int) -> pd.Series:
        delta = series.diff()
        gains = delta.clip(lower=0)
        losses = (-delta).clip(lower=0)
        avg_g = gains.rolling(period, min_periods=1).mean()
        avg_l = losses.rolling(period, min_periods=1).mean()
        rs = avg_g / avg_l.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
