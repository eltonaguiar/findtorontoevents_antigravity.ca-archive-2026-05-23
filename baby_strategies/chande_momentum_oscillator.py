"""
ChandeMomentumOscillator - Baby Strat
========================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- CMO = (Sum_Up - Sum_Down) / (Sum_Up + Sum_Down) * 100; range [-100, +100]
- Unlike RSI, CMO uses both up and down momentum in both numerator and denominator
- Entry on extreme readings with reversal confirmation
- CMO > +50 overbought, CMO < -50 oversold (more sensitive than RSI)

Unique Value Proposition:
Tushar Chande's CMO is mathematically related to RSI but provides a more
symmetrical oscillator with true zero centerline. It's unsmoothed, making it
faster to react than RSI. The equal weighting of up/down moves makes it
especially effective in crypto's volatile, symmetric price action.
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


class ChandeMomentumOscillatorStrategy:
    """
    Chande Momentum Oscillator Strategy

    CMO = 100 * (Sum(gains, n) - Sum(losses, n)) / (Sum(gains, n) + Sum(losses, n))
    Range: [-100, +100]
    Buy: CMO reverses from below -50 (oversold)
    Sell: CMO reverses from above +50 (overbought)
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.cmo_period = self.params.get('cmo_period', 14)
        self.overbought = self.params.get('overbought', 50)
        self.oversold = self.params.get('oversold', -50)
        self.ema_filter_period = self.params.get('ema_filter_period', 50)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.cmo_period, self.ema_filter_period, self.atr_period) + 10
        if len(data) < min_bars:
            return []

        close = data['close']
        cmo = self._cmo(close, self.cmo_period)
        ema = close.ewm(span=self.ema_filter_period, adjust=False).mean()
        atr = self._atr(data, self.atr_period)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]
        cmo_now = cmo.iloc[-1]
        cmo_prev = cmo.iloc[-2]
        cmo_prev2 = cmo.iloc[-3]
        ema_now = ema.iloc[-1]

        if any(np.isnan(v) for v in [current_atr, cmo_now, cmo_prev, cmo_prev2, ema_now]):
            return []
        if current_atr <= 0:
            return []

        signals = []

        # Bullish: CMO was below oversold, now reversing upward
        cmo_reversing_up = cmo_prev < cmo_prev2 and cmo_now > cmo_prev  # V-shape
        if cmo_now < self.oversold and cmo_reversing_up:
            depth_boost = min(abs(cmo_now + 50) / 100, 0.25)
            trend_boost = 0.1 if current_price > ema_now else 0.0
            confidence = min(0.55 + depth_boost + trend_boost, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"CMO oversold reversal ({cmo_now:.1f}), trend={'up' if current_price > ema_now else 'down'}"
            ))

        # Bearish: CMO was above overbought, now reversing downward
        cmo_reversing_down = cmo_prev > cmo_prev2 and cmo_now < cmo_prev  # Inverted V
        if cmo_now > self.overbought and cmo_reversing_down:
            depth_boost = min(abs(cmo_now - 50) / 100, 0.25)
            trend_boost = 0.1 if current_price < ema_now else 0.0
            confidence = min(0.55 + depth_boost + trend_boost, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"CMO overbought reversal ({cmo_now:.1f}), trend={'down' if current_price < ema_now else 'up'}"
            ))

        return signals

    def _cmo(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate Chande Momentum Oscillator."""
        delta = prices.diff()
        gains = delta.clip(lower=0)
        losses = (-delta.clip(upper=0))

        sum_gains = gains.rolling(window=period, min_periods=period).sum()
        sum_losses = losses.rolling(window=period, min_periods=period).sum()

        cmo = 100 * (sum_gains - sum_losses) / (sum_gains + sum_losses + 1e-10)
        return cmo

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

    strategy = ChandeMomentumOscillatorStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
