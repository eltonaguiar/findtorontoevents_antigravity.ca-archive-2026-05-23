"""
EquityLowFloatVolumeBreakoutStrategy - Baby Strat
==================================================

Strategy: Breakout from a tight consolidation range confirmed by an
          abnormal volume surge (proxy for low-float squeeze).

Hypothesis:
    Stocks with tight 10-day price ranges that experience a 2× average-
    volume session are typically experiencing institutional buying or a
    short-covering squeeze.  The price tends to continue in the breakout
    direction for 3–7 sessions.  An ADX filter ensures we are entering
    at the start of a new trend rather than in the middle of chop.

Suitable for: individual stocks, micro-cap ETFs (daily or intraday).

Parameters:
    range_period       (default 10)  — consolidation lookback
    volume_mult        (default 2.0) — volume must exceed N× 20-day avg
    volume_ma          (default 20)  — volume MA period
    adx_period         (default 14)
    adx_min            (default 20)  — minimum ADX on breakout
    atr_period         (default 14)
    tp_mult            (default 3.0)
    sl_mult            (default 1.5)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL",
    "META", "TSLA", "AMD", "SMCI", "PLTR",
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


class EquityLowFloatVolumeBreakoutStrategy:
    """Tight-range breakout confirmed by abnormal volume and ADX trend start."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.range_period = int(p.get("range_period", 10))
        self.volume_mult = float(p.get("volume_mult", 2.0))
        self.volume_ma = int(p.get("volume_ma", 20))
        self.adx_period = int(p.get("adx_period", 14))
        self.adx_min = float(p.get("adx_min", 20))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 3.0))
        self.sl_mult = float(p.get("sl_mult", 1.5))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "AAPL",
    ) -> List[Signal]:
        min_len = max(self.range_period, self.volume_ma, self.adx_period, self.atr_period) + 10
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)
        volume = data["volume"].astype(float)

        price = float(close.iloc[-1])

        # Consolidation range check (exclude current bar)
        prior_high = high.iloc[-self.range_period - 1:-1].max()
        prior_low = low.iloc[-self.range_period - 1:-1].min()
        range_pct = (prior_high - prior_low) / (prior_low + 1e-9)

        vol_avg = float(volume.rolling(self.volume_ma).mean().iloc[-1])
        current_vol = float(volume.iloc[-1])
        vol_ratio = current_vol / (vol_avg + 1e-9)

        adx = float(self._adx(data, self.adx_period).iloc[-1])
        atr = float(self._atr(data, self.atr_period).iloc[-1])

        signals: List[Signal] = []

        if vol_ratio < self.volume_mult or adx < self.adx_min:
            return signals

        # Breakout above consolidation high
        if price > prior_high and range_pct < 0.10:
            confidence = min(0.85, 0.55 + (vol_ratio - 1) * 0.05 + (adx - 20) * 0.004)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(prior_low, 2),
                reason=(
                    f"Low-float breakout LONG: vol={vol_ratio:.1f}×avg, "
                    f"ADX={adx:.1f}, range={range_pct:.2%}"
                ),
            ))

        # Breakdown below consolidation low
        elif price < prior_low and range_pct < 0.10:
            confidence = min(0.82, 0.55 + (vol_ratio - 1) * 0.05 + (adx - 20) * 0.004)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price - self.tp_mult * atr, 2),
                stop_loss=round(prior_high, 2),
                reason=(
                    f"Low-float breakdown SHORT: vol={vol_ratio:.1f}×avg, "
                    f"ADX={adx:.1f}, range={range_pct:.2%}"
                ),
            ))

        return signals

    # ------------------------------------------------------------------
    def _adx(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(period, min_periods=1).mean()
        dm_pos = pd.Series(
            np.where((h - h.shift()) > (l.shift() - l), np.maximum(h - h.shift(), 0), 0),
            index=data.index,
        )
        dm_neg = pd.Series(
            np.where((l.shift() - l) > (h - h.shift()), np.maximum(l.shift() - l, 0), 0),
            index=data.index,
        )
        di_pos = 100 * dm_pos.rolling(period, min_periods=1).mean() / (atr + 1e-9)
        di_neg = 100 * dm_neg.rolling(period, min_periods=1).mean() / (atr + 1e-9)
        dx = 100 * (di_pos - di_neg).abs() / (di_pos + di_neg + 1e-9)
        return dx.rolling(period, min_periods=1).mean()

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
