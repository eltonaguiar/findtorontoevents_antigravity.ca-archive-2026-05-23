"""
EquityValueTrendCompositeStrategy - Baby Strat
===============================================

Strategy: Combine a value signal (price well below a long-term moving
          average as a book-value proxy) with an uptrend confirmation to
          buy deeply discounted stocks recovering into trend.

Hypothesis:
    Stocks trading significantly below their 200-day SMA but with a
    rebounding 50-day SMA (golden-cross in progress) exhibit the
    "value + trend" factor combination documented by Asness et al. (2013).
    Adding RSI oversold confirmation reduces the chance of catching
    falling knives.

Suitable for: large-cap equities, sector ETFs (daily).

Parameters:
    sma_long       (default 200) — long-term SMA for value proxy
    sma_short      (default 50)  — short-term SMA for trend
    discount_pct   (default 0.08)— price must be ≥ N% below sma_long
    rsi_period     (default 14)
    rsi_oversold   (default 40)
    atr_period     (default 14)
    tp_mult        (default 3.0)
    sl_mult        (default 1.5)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = [
    "AAPL", "MSFT", "AMZN", "GOOGL", "META",
    "JPM", "BAC", "XOM", "JNJ", "PG",
    "SPY", "QQQ", "IWM", "XLE", "XLF",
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


class EquityValueTrendCompositeStrategy:
    """Value-trend composite: discounted price + short-term SMA recovery + RSI."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.sma_long = int(p.get("sma_long", 200))
        self.sma_short = int(p.get("sma_short", 50))
        self.discount_pct = float(p.get("discount_pct", 0.08))
        self.rsi_period = int(p.get("rsi_period", 14))
        self.rsi_oversold = float(p.get("rsi_oversold", 40))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 3.0))
        self.sl_mult = float(p.get("sl_mult", 1.5))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "AAPL",
    ) -> List[Signal]:
        min_len = max(self.sma_long, self.sma_short, self.rsi_period, self.atr_period) + 5
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        price = float(close.iloc[-1])

        sma200 = float(close.rolling(self.sma_long).mean().iloc[-1])
        sma50_now = float(close.rolling(self.sma_short).mean().iloc[-1])
        sma50_prev = float(close.rolling(self.sma_short).mean().iloc[-2])

        discount = (sma200 - price) / (sma200 + 1e-9)
        rsi = float(self._rsi(close, self.rsi_period).iloc[-1])
        atr = float(self._atr(data, self.atr_period).iloc[-1])

        signals: List[Signal] = []

        # Value + trend recovery: price discounted AND 50-SMA curling up
        if (
            discount >= self.discount_pct
            and sma50_now > sma50_prev   # 50-SMA slope turning positive
            and rsi <= self.rsi_oversold
        ):
            confidence = min(0.82, 0.50 + discount * 1.5 + (self.rsi_oversold - rsi) / 100)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(price - self.sl_mult * atr, 2),
                reason=(
                    f"Value+trend: {discount:.1%} below SMA200, "
                    f"SMA50 recovering, RSI={rsi:.1f}"
                ),
            ))

        # Momentum short: price high above 200-SMA AND 50-SMA rolling over
        elif (
            (price - sma200) / (sma200 + 1e-9) >= self.discount_pct
            and sma50_now < sma50_prev
            and rsi >= 60
        ):
            confidence = min(0.75, 0.50 + (price / sma200 - 1) * 1.5 + (rsi - 60) / 100)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price - self.tp_mult * atr, 2),
                stop_loss=round(price + self.sl_mult * atr, 2),
                reason=(
                    f"Extended+rollover SHORT: {(price/sma200-1):.1%} above SMA200, "
                    f"SMA50 rolling over, RSI={rsi:.1f}"
                ),
            ))

        return signals

    # ------------------------------------------------------------------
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
