"""
ForexRangeBreakoutDonchianStrategy - Baby Strat
================================================

Strategy: Donchian channel range breakout on major forex pairs.

Hypothesis:
    Price consolidating inside a tight Donchian channel accumulates
    energy.  A close above the upper channel signals demand absorption
    and the start of a trend; a close below signals supply.  A volume
    (or range-size) filter confirms genuine breakouts over fakeouts.

Suitable for: EUR/USD, GBP/USD, USD/JPY, AUD/USD (daily or 4H).

Parameters:
    channel_period  (default 20)  — Donchian channel lookback
    confirm_bars    (default 1)   — bars price must stay outside channel
    atr_period      (default 14)
    tp_mult         (default 2.0)
    sl_mult         (default 1.0)
    min_range_pct   (default 0.005) — min channel range vs price (avoids choppy)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd
import numpy as np

SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD",
    "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "GBPJPY",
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


class ForexRangeBreakoutDonchianStrategy:
    """Donchian channel breakout on major forex pairs with range-size filter."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.channel_period = int(p.get("channel_period", 20))
        self.confirm_bars = int(p.get("confirm_bars", 1))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.0))
        self.sl_mult = float(p.get("sl_mult", 1.0))
        self.min_range_pct = float(p.get("min_range_pct", 0.005))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "EURUSD",
    ) -> List[Signal]:
        min_len = max(self.channel_period, self.atr_period) + self.confirm_bars + 5
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        # Donchian channel (exclude current bar from channel calculation)
        upper = high.shift(1).rolling(self.channel_period).max()
        lower = low.shift(1).rolling(self.channel_period).min()
        channel_range = upper - lower

        price = float(close.iloc[-1])
        current_upper = float(upper.iloc[-1])
        current_lower = float(lower.iloc[-1])
        current_range = float(channel_range.iloc[-1])

        if current_range < price * self.min_range_pct:
            return []  # channel too tight — avoid choppy market

        atr = float(self._atr(data, self.atr_period).iloc[-1])

        # Confirm breakout: last N bars all above/below channel
        recent_close = close.tail(self.confirm_bars + 1)
        recent_upper = upper.tail(self.confirm_bars + 1)
        recent_lower = lower.tail(self.confirm_bars + 1)

        signals: List[Signal] = []
        breakout_long = bool((recent_close.iloc[1:] > recent_upper.iloc[1:]).all())
        breakout_short = bool((recent_close.iloc[1:] < recent_lower.iloc[1:]).all())

        if breakout_long:
            confidence = min(0.80, 0.55 + current_range / (price + 1e-9))
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 5),
                take_profit=round(price + self.tp_mult * atr, 5),
                stop_loss=round(current_lower, 5),
                reason=f"Donchian breakout LONG: price {price:.5f} > upper {current_upper:.5f}",
            ))

        elif breakout_short:
            confidence = min(0.80, 0.55 + current_range / (price + 1e-9))
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 5),
                take_profit=round(price - self.tp_mult * atr, 5),
                stop_loss=round(current_upper, 5),
                reason=f"Donchian breakout SHORT: price {price:.5f} < lower {current_lower:.5f}",
            ))

        return signals

    # ------------------------------------------------------------------
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
