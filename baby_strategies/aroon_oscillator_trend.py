"""
AroonOscillatorTrend - Baby Strat
==================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Entry when: Aroon Oscillator crosses key thresholds signaling new trend
- Aroon Up measures bars since highest high, Aroon Down since lowest low
- Oscillator = Aroon Up - Aroon Down; range [-100, +100]
- Enter long when oscillator crosses above +50, short below -50

Unique Value Proposition:
Aroon is uniquely time-based rather than price-based — it measures how recently
extremes occurred. This makes it fundamentally different from momentum or moving
average strategies. Detects trends earlier by identifying when new highs/lows
are forming with increasing frequency.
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


class AroonOscillatorTrendStrategy:
    """
    Aroon Oscillator Trend Strategy

    Aroon Up = ((period - bars since highest high) / period) * 100
    Aroon Down = ((period - bars since lowest low) / period) * 100
    Oscillator = Aroon Up - Aroon Down

    Bullish when oscillator > +50 (recent highs dominating)
    Bearish when oscillator < -50 (recent lows dominating)
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.aroon_period = self.params.get('aroon_period', 25)
        self.entry_threshold = self.params.get('entry_threshold', 50)
        self.strong_threshold = self.params.get('strong_threshold', 80)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.volume_confirm = self.params.get('volume_confirm', True)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.aroon_period + 10
        if len(data) < min_bars:
            return []

        aroon_up, aroon_down, oscillator = self._aroon(data, self.aroon_period)
        atr = self._atr(data, self.atr_period)

        current_price = data['close'].iloc[-1]
        current_atr = atr.iloc[-1]
        osc_now = oscillator.iloc[-1]
        osc_prev = oscillator.iloc[-2]
        aroon_up_now = aroon_up.iloc[-1]
        aroon_down_now = aroon_down.iloc[-1]

        if any(np.isnan(v) for v in [current_atr, osc_now, osc_prev]):
            return []
        if current_atr <= 0:
            return []

        # Volume confirmation: current volume > 20-period average
        vol_ok = True
        if self.volume_confirm and 'volume' in data.columns:
            vol_avg = data['volume'].rolling(20).mean().iloc[-1]
            vol_ok = data['volume'].iloc[-1] > vol_avg

        signals = []

        # Bullish: oscillator crosses above threshold
        if osc_prev <= self.entry_threshold and osc_now > self.entry_threshold and vol_ok:
            is_strong = osc_now > self.strong_threshold
            base_conf = 0.65 if is_strong else 0.55
            aroon_boost = min(aroon_up_now / 400, 0.2)
            confidence = min(base_conf + aroon_boost, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Aroon oscillator bullish crossover ({osc_now:.0f}), Up={aroon_up_now:.0f}"
            ))

        # Bearish: oscillator crosses below -threshold
        elif osc_prev >= -self.entry_threshold and osc_now < -self.entry_threshold and vol_ok:
            is_strong = osc_now < -self.strong_threshold
            base_conf = 0.65 if is_strong else 0.55
            aroon_boost = min(aroon_down_now / 400, 0.2)
            confidence = min(base_conf + aroon_boost, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Aroon oscillator bearish crossover ({osc_now:.0f}), Down={aroon_down_now:.0f}"
            ))

        return signals

    def _aroon(self, data: pd.DataFrame, period: int):
        high = data['high']
        low = data['low']

        aroon_up = pd.Series(index=data.index, dtype=float)
        aroon_down = pd.Series(index=data.index, dtype=float)

        for i in range(period, len(data)):
            window_high = high.iloc[i - period:i + 1]
            window_low = low.iloc[i - period:i + 1]

            bars_since_high = period - window_high.values.argmax()
            bars_since_low = period - window_low.values.argmin()

            aroon_up.iloc[i] = ((period - bars_since_high) / period) * 100
            aroon_down.iloc[i] = ((period - bars_since_low) / period) * 100

        oscillator = aroon_up - aroon_down
        return aroon_up, aroon_down, oscillator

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

    strategy = AroonOscillatorTrendStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
