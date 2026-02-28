"""
MassIndexReversal - Baby Strat
================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Mass Index detects trend reversals via range narrowing/widening ("reversal bulge")
- When Mass Index rises above 27 then drops below 26.5, a reversal is likely
- Combine with EMA direction to determine reversal direction
- Entry on "reversal bulge" completion with EMA confirmation

Unique Value Proposition:
Donald Dorsey's Mass Index is a volatility-based reversal indicator that doesn't
depend on price direction — only on the high-low range expansion/contraction pattern.
It catches reversals that momentum indicators miss because it detects the
volatility signature that precedes reversals. No existing baby strat uses Mass Index.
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


class MassIndexReversalStrategy:
    """
    Mass Index Reversal Strategy

    Mass Index = Sum(EMA(H-L, 9) / EMA(EMA(H-L, 9), 9)) over 25 bars
    "Reversal Bulge": MI > 27 then drops below 26.5
    Direction determined by 9-period EMA of close.
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ema_range_period = self.params.get('ema_range_period', 9)
        self.mass_sum_period = self.params.get('mass_sum_period', 25)
        self.bulge_high = self.params.get('bulge_high', 27.0)
        self.bulge_low = self.params.get('bulge_low', 26.5)
        self.direction_ema = self.params.get('direction_ema', 9)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.mass_sum_period + self.ema_range_period * 2 + 20
        if len(data) < min_bars:
            return []

        mass_index = self._mass_index(data)
        ema = data['close'].ewm(span=self.direction_ema, adjust=False).mean()
        atr = self._atr(data, self.atr_period)

        current_price = data['close'].iloc[-1]
        current_atr = atr.iloc[-1]
        mi_now = mass_index.iloc[-1]
        ema_now = ema.iloc[-1]

        if any(np.isnan(v) for v in [current_atr, mi_now, ema_now]):
            return []
        if current_atr <= 0:
            return []

        # Check for reversal bulge: MI was above bulge_high, now dropped below bulge_low
        lookback = 10
        recent_mi = mass_index.iloc[-lookback:]
        had_bulge = any(v > self.bulge_high for v in recent_mi.values if not np.isnan(v))
        bulge_complete = had_bulge and mi_now < self.bulge_low

        if not bulge_complete:
            return []

        signals = []

        # Direction from EMA: if price below EMA, expect bullish reversal (upward)
        if current_price < ema_now:
            mi_peak = recent_mi.max()
            confidence = min(0.55 + (mi_peak - self.bulge_high) * 0.05, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Mass Index reversal bulge (peak={mi_peak:.1f}), bullish reversal"
            ))

        # If price above EMA, expect bearish reversal (downward)
        elif current_price > ema_now:
            mi_peak = recent_mi.max()
            confidence = min(0.55 + (mi_peak - self.bulge_high) * 0.05, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Mass Index reversal bulge (peak={mi_peak:.1f}), bearish reversal"
            ))

        return signals

    def _mass_index(self, data: pd.DataFrame) -> pd.Series:
        """Calculate Mass Index."""
        hl_range = data['high'] - data['low']

        # Single EMA of range
        ema_single = hl_range.ewm(span=self.ema_range_period, adjust=False).mean()

        # Double EMA of range
        ema_double = ema_single.ewm(span=self.ema_range_period, adjust=False).mean()

        # Ratio
        ratio = ema_single / (ema_double + 1e-10)

        # Mass Index = rolling sum of ratio
        mass_idx = ratio.rolling(window=self.mass_sum_period, min_periods=self.mass_sum_period).sum()

        return mass_idx

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr1 = data['high'] - data['low']
        tr2 = abs(data['high'] - data['close'].shift())
        tr3 = abs(data['low'] - data['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(42)
    n = 300
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })

    strategy = MassIndexReversalStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
