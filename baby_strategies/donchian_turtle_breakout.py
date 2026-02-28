"""
DonchianTurtleBreakoutStrategy - Baby Strat
============================================

Created by: Perplexity AI Strategy Bundle
Date: 2026-02-28

Academic/Practitioner Source: Richard Dennis "Turtle Trading" system (1983).
  Donchian channel breakouts are canonical trend-following, validated across
  futures, crypto, and FX. CME Group "Speed of Trend-Following" (2018)
  confirms persistent trend capture from slow information diffusion.

Strategy Logic:
- Entry: Close breaks above 20-bar high (LONG) or below 20-bar low (SHORT)
- Trend-following: low win rate (~40%) but high R:R payoff
- Exit: ATR-based TP/SL only

Why it works:
- Captures persistent trends from macro shocks and slow information diffusion
- Donchian breakouts approximate MA crossover signals but are simpler
- Profitable across decades of data on multiple asset classes
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class DonchianTurtleBreakoutStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.channel_length = self.params.get("channel_length", 20)
        self.atr_period = self.params.get("atr_period", 20)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 4.0)  # wider for trend
        self.sl_atr_mult = self.params.get("sl_atr_mult", 2.0)

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = self.channel_length + 15
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        # Donchian channel (excluding current bar)
        upper = high.shift(1).rolling(self.channel_length, min_periods=5).max()
        lower = low.shift(1).rolling(self.channel_length, min_periods=5).min()

        # ATR
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()

        current_price = float(close.iloc[-1])
        prev_price = float(close.iloc[-2])
        current_upper = float(upper.iloc[-1])
        current_lower = float(lower.iloc[-1])
        current_atr = float(atr.iloc[-1])

        if current_atr <= 0 or not np.isfinite(current_upper):
            return []

        signals = []

        # LONG: breakout above N-bar high
        if current_price > current_upper and prev_price <= float(upper.iloc[-2]):
            tp = current_price + self.tp_atr_mult * current_atr
            sl = current_price - self.sl_atr_mult * current_atr

            # Confidence based on breakout strength
            breakout_strength = (current_price - current_upper) / current_atr
            confidence = min(0.45 + breakout_strength * 0.15, 0.85)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Donchian breakout: price {current_price:.2f} > {self.channel_length}-bar high {current_upper:.2f}",
                )
            )

        # SHORT: breakdown below N-bar low
        elif current_price < current_lower and prev_price >= float(lower.iloc[-2]):
            tp = current_price - self.tp_atr_mult * current_atr
            sl = current_price + self.sl_atr_mult * current_atr

            breakout_strength = (current_lower - current_price) / current_atr
            confidence = min(0.45 + breakout_strength * 0.15, 0.85)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Donchian breakdown: price {current_price:.2f} < {self.channel_length}-bar low {current_lower:.2f}",
                )
            )

        return signals


if __name__ == "__main__":
    np.random.seed(42)
    n = 200
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))

    test_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.001, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.01, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.01, n))),
            "close": prices,
            "volume": np.random.uniform(100, 1000, n),
        }
    )

    strategy = DonchianTurtleBreakoutStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
