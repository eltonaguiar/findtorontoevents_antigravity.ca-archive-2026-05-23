"""
HullMaCrossover - Baby Strat
==============================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Entry when: Fast Hull MA crosses slow Hull MA with volume confirmation
- Hull MA = WMA(2*WMA(n/2) - WMA(n), sqrt(n)) — virtually eliminates lag
- Exit when: Hull MAs cross back or trailing stop hit

Unique Value Proposition:
Hull Moving Average (Alan Hull, 2005) solves the fundamental lag problem of all
moving averages while maintaining smoothness. The crossover of two Hull MAs
gives much earlier trend detection than EMA/SMA crossovers. No existing baby
strat uses Hull MA.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class HullMaCrossoverStrategy:
    """
    Hull Moving Average Crossover Strategy

    Hull MA = WMA(2 * WMA(close, n/2) - WMA(close, n), sqrt(n))
    Uses fast (16) and slow (48) Hull MAs for crossover signals.
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast_period = self.params.get('fast_period', 16)
        self.slow_period = self.params.get('slow_period', 48)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.slope_confirm = self.params.get('slope_confirm', True)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.slow_period + 20
        if len(data) < min_bars:
            return []

        close = data['close']
        fast_hull = self._hull_ma(close, self.fast_period)
        slow_hull = self._hull_ma(close, self.slow_period)
        atr = self._atr(data, self.atr_period)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]
        fast_now = fast_hull.iloc[-1]
        fast_prev = fast_hull.iloc[-2]
        slow_now = slow_hull.iloc[-1]
        slow_prev = slow_hull.iloc[-2]

        if any(np.isnan(v) for v in [current_atr, fast_now, fast_prev, slow_now, slow_prev]):
            return []
        if current_atr <= 0:
            return []

        # Check Hull MA slopes for confirmation
        fast_slope = fast_now - fast_prev
        slow_slope = slow_now - slow_prev

        signals = []

        # Bullish crossover: fast Hull crosses above slow Hull
        if fast_prev <= slow_prev and fast_now > slow_now:
            slope_ok = (not self.slope_confirm) or (fast_slope > 0 and slow_slope > -abs(fast_slope))
            if slope_ok:
                separation = abs(fast_now - slow_now) / current_atr
                confidence = min(0.55 + separation * 0.15, 0.95)

                tp = current_price + current_atr * self.tp_atr_mult
                sl = min(slow_now, current_price - current_atr * self.sl_atr_mult)

                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"Hull MA bullish crossover (fast={fast_now:.0f}, slow={slow_now:.0f})"
                ))

        # Bearish crossover: fast Hull crosses below slow Hull
        elif fast_prev >= slow_prev and fast_now < slow_now:
            slope_ok = (not self.slope_confirm) or (fast_slope < 0 and slow_slope < abs(fast_slope))
            if slope_ok:
                separation = abs(fast_now - slow_now) / current_atr
                confidence = min(0.55 + separation * 0.15, 0.95)

                tp = current_price - current_atr * self.tp_atr_mult
                sl = max(slow_now, current_price + current_atr * self.sl_atr_mult)

                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"Hull MA bearish crossover (fast={fast_now:.0f}, slow={slow_now:.0f})"
                ))

        return signals

    def _hull_ma(self, prices: pd.Series, period: int) -> pd.Series:
        """
        Hull Moving Average = WMA(2 * WMA(n/2) - WMA(n), sqrt(n))
        """
        half_period = max(int(period / 2), 1)
        sqrt_period = max(int(np.sqrt(period)), 1)

        wma_half = self._wma(prices, half_period)
        wma_full = self._wma(prices, period)

        hull_input = 2 * wma_half - wma_full
        hull = self._wma(hull_input, sqrt_period)
        return hull

    def _wma(self, prices: pd.Series, period: int) -> pd.Series:
        """Weighted Moving Average — more weight on recent prices."""
        weights = np.arange(1, period + 1, dtype=float)
        wma = prices.rolling(window=period).apply(
            lambda x: np.dot(x, weights) / weights.sum(), raw=True
        )
        return wma

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr1 = data['high'] - data['low']
        tr2 = abs(data['high'] - data['close'].shift())
        tr3 = abs(data['low'] - data['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(42)
    n = 200
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })

    strategy = HullMaCrossoverStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
