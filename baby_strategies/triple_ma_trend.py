"""
TripleMaTrendStrategy - Baby Strat
====================================

Created by: Perplexity AI Strategy Bundle
Date: 2026-02-28

Practitioner Source: Triple moving average crossover for trend/momentum
  filtering. CME Group "Speed of Trend-Following" (2018). PrimeXBT and
  TrendSpider document triple EMA alignment as a standard trend filter.

Strategy Logic:
- Entry: All three EMAs aligned (fast > mid > slow = bull, reverse = bear)
  AND price closes beyond the fast EMA in trend direction
- LONG: EMA 10 > EMA 30 > EMA 90 AND close > EMA 10
- SHORT: EMA 10 < EMA 30 < EMA 90 AND close < EMA 10
- Exit: ATR-based TP/SL only

Why it works:
- Triple alignment reduces whipsaws vs single crossover
- EMAs capture medium-speed trend components
- Requires persistent regime shift to trigger, filtering noise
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


class TripleMaTrendStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast_period = self.params.get("fast_period", 10)
        self.mid_period = self.params.get("mid_period", 30)
        self.slow_period = self.params.get("slow_period", 90)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 4.0)  # wider for trend
        self.sl_atr_mult = self.params.get("sl_atr_mult", 2.0)

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = self.slow_period + 15
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        # Three EMAs
        ema_fast = close.ewm(span=self.fast_period, adjust=False).mean()
        ema_mid = close.ewm(span=self.mid_period, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_period, adjust=False).mean()

        # ATR
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()

        current_price = float(close.iloc[-1])
        prev_price = float(close.iloc[-2])
        ef = float(ema_fast.iloc[-1])
        em = float(ema_mid.iloc[-1])
        es = float(ema_slow.iloc[-1])
        prev_ef = float(ema_fast.iloc[-2])
        current_atr = float(atr.iloc[-1])

        if current_atr <= 0:
            return []

        signals = []

        # LONG: bull stack + price crosses above fast EMA
        if ef > em > es and current_price > ef and prev_price <= prev_ef:
            tp = current_price + self.tp_atr_mult * current_atr
            sl = current_price - self.sl_atr_mult * current_atr

            # Confidence from EMA spread (wider = stronger trend)
            spread = (ef - es) / current_atr
            confidence = min(0.5 + spread * 0.05, 0.90)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Triple MA bull stack: EMA {self.fast_period}={ef:.2f} > {self.mid_period}={em:.2f} > {self.slow_period}={es:.2f}, price breakout",
                )
            )

        # SHORT: bear stack + price crosses below fast EMA
        elif ef < em < es and current_price < ef and prev_price >= prev_ef:
            tp = current_price - self.tp_atr_mult * current_atr
            sl = current_price + self.sl_atr_mult * current_atr

            spread = (es - ef) / current_atr
            confidence = min(0.5 + spread * 0.05, 0.90)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"Triple MA bear stack: EMA {self.fast_period}={ef:.2f} < {self.mid_period}={em:.2f} < {self.slow_period}={es:.2f}, price breakdown",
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

    strategy = TripleMaTrendStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
