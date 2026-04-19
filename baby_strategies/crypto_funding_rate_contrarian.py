"""
CryptoFundingRateContrarianStrategy - Baby Strat
=================================================

Strategy: Mean reversion triggered by extreme perpetual-swap funding rates.

Hypothesis:
    Perpetual futures funding rates measure the cost of leverage.  When
    funding is extremely positive (longs overpay) the market is crowded
    long and prone to a flush.  When extremely negative (shorts overpay)
    the market is crowded short and prone to a squeeze.  Contrarian entries
    timed with price returning inside a Bollinger Band produce mean-reversion
    edges.

Required data: close, high, low, volume plus an optional ``funding_rate``
    column (float, annualised).  If funding_rate is absent the strategy
    falls back to an OI-proxy using volume z-score.

Parameters:
    funding_extreme_long   (default  0.03)  — funding > threshold → crowded long
    funding_extreme_short  (default -0.01)  — funding < threshold → crowded short
    bb_period              (default 20)     — Bollinger period
    bb_std                 (default 2.0)    — Bollinger std multiplier
    atr_period             (default 14)
    tp_mult                (default 2.0)
    sl_mult                (default 1.0)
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


class CryptoFundingRateContrarianStrategy:
    """Contrarian mean-reversion triggered by extreme funding rates."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.funding_extreme_long = float(p.get("funding_extreme_long", 0.03))
        self.funding_extreme_short = float(p.get("funding_extreme_short", -0.01))
        self.bb_period = int(p.get("bb_period", 20))
        self.bb_std = float(p.get("bb_std", 2.0))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.0))
        self.sl_mult = float(p.get("sl_mult", 1.0))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT",
    ) -> List[Signal]:
        min_len = max(self.bb_period, self.atr_period) + 5
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        price = float(close.iloc[-1])

        # Bollinger Bands for price-location context
        ma = close.rolling(self.bb_period).mean()
        std = close.rolling(self.bb_period).std()
        upper = ma + self.bb_std * std
        lower = ma - self.bb_std * std

        atr = float(self._atr(data, self.atr_period).iloc[-1])

        # Funding rate (use column if present; else proxy via vol z-score)
        if "funding_rate" in data.columns:
            funding = float(data["funding_rate"].iloc[-1])
        else:
            vol = data["volume"].astype(float)
            vol_z = (vol - vol.rolling(self.bb_period).mean()) / vol.rolling(self.bb_period).std()
            funding = float(vol_z.iloc[-1]) * 0.01  # crude proxy

        signals: List[Signal] = []

        # Crowded long + price near upper band → fade
        if funding > self.funding_extreme_long and price >= float(upper.iloc[-1]) * 0.99:
            confidence = min(0.80, 0.5 + (funding - self.funding_extreme_long) * 5)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price - self.tp_mult * atr, 2),
                stop_loss=round(price + self.sl_mult * atr, 2),
                reason=f"Extreme funding LONG ({funding:.4f}), price at upper BB",
            ))

        # Crowded short + price near lower band → squeeze
        elif funding < self.funding_extreme_short and price <= float(lower.iloc[-1]) * 1.01:
            confidence = min(0.80, 0.5 + abs(funding - self.funding_extreme_short) * 5)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(price - self.sl_mult * atr, 2),
                reason=f"Extreme funding SHORT ({funding:.4f}), price at lower BB",
            ))

        return signals

    # ------------------------------------------------------------------
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
