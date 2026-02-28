"""
AccumulationDistributionDivergence - Baby Strat
=================================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Calculates Accumulation/Distribution Line (A/D Line)
- Detects divergence between price and A/D Line
- Bullish divergence: price makes lower low but A/D makes higher low (buying pressure)
- Bearish divergence: price makes higher high but A/D makes lower high (selling pressure)

Unique Value Proposition:
The A/D Line (Marc Chaikin) incorporates the close's position within the high-low
range, weighting volume by where price closed. This captures the true buying/selling
pressure behind price moves. Divergences between A/D and price predict reversals
because they show when "smart money" disagrees with the prevailing trend.
Different from Chaikin Money Flow (which uses a fixed period) — the A/D Line is cumulative.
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


class AccumulationDistributionDivergenceStrategy:
    """
    Accumulation/Distribution Divergence Strategy

    A/D Line = cumsum(CLV * Volume)
    CLV (Close Location Value) = ((Close - Low) - (High - Close)) / (High - Low)
    Divergence = price trend != A/D trend over lookback window.
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.divergence_lookback = self.params.get('divergence_lookback', 20)
        self.pivot_window = self.params.get('pivot_window', 5)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.min_price_change_pct = self.params.get('min_price_change_pct', 0.01)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.divergence_lookback + self.pivot_window + 20
        if len(data) < min_bars:
            return []

        ad_line = self._ad_line(data)
        atr = self._atr(data, self.atr_period)

        current_price = data['close'].iloc[-1]
        current_atr = atr.iloc[-1]

        if np.isnan(current_atr) or current_atr <= 0:
            return []

        # Find recent pivots for divergence detection
        price_lows, price_highs = self._find_pivots(
            data['close'].iloc[-self.divergence_lookback:], self.pivot_window
        )
        ad_lows, ad_highs = self._find_pivots(
            ad_line.iloc[-self.divergence_lookback:], self.pivot_window
        )

        signals = []

        # Bullish divergence: price lower low + A/D higher low
        if len(price_lows) >= 2 and len(ad_lows) >= 2:
            price_lower_low = price_lows[-1][1] < price_lows[-2][1]
            ad_higher_low = ad_lows[-1][1] > ad_lows[-2][1]

            price_change = abs(price_lows[-1][1] - price_lows[-2][1]) / price_lows[-2][1]

            if price_lower_low and ad_higher_low and price_change > self.min_price_change_pct:
                confidence = min(0.55 + price_change * 5, 0.95)

                tp = current_price + current_atr * self.tp_atr_mult
                sl = current_price - current_atr * self.sl_atr_mult

                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"A/D bullish divergence (price lower low, A/D higher low)"
                ))

        # Bearish divergence: price higher high + A/D lower high
        if len(price_highs) >= 2 and len(ad_highs) >= 2 and not signals:
            price_higher_high = price_highs[-1][1] > price_highs[-2][1]
            ad_lower_high = ad_highs[-1][1] < ad_highs[-2][1]

            price_change = abs(price_highs[-1][1] - price_highs[-2][1]) / price_highs[-2][1]

            if price_higher_high and ad_lower_high and price_change > self.min_price_change_pct:
                confidence = min(0.55 + price_change * 5, 0.95)

                tp = current_price - current_atr * self.tp_atr_mult
                sl = current_price + current_atr * self.sl_atr_mult

                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"A/D bearish divergence (price higher high, A/D lower high)"
                ))

        return signals

    def _ad_line(self, data: pd.DataFrame) -> pd.Series:
        """Calculate Accumulation/Distribution Line."""
        high = data['high']
        low = data['low']
        close = data['close']
        volume = data['volume']

        # Close Location Value
        clv = ((close - low) - (high - close)) / (high - low + 1e-10)
        clv = clv.clip(-1, 1)

        # A/D = cumulative sum of CLV * Volume
        ad = (clv * volume).cumsum()
        return ad

    def _find_pivots(self, series: pd.Series, window: int):
        """Find pivot lows and highs in a series."""
        values = series.values
        n = len(values)
        lows = []
        highs = []

        for i in range(window, n - window):
            if all(values[i] <= values[i - j] for j in range(1, window + 1)) and \
               all(values[i] <= values[i + j] for j in range(1, window + 1)):
                lows.append((i, values[i]))

            if all(values[i] >= values[i - j] for j in range(1, window + 1)) and \
               all(values[i] >= values[i + j] for j in range(1, window + 1)):
                highs.append((i, values[i]))

        return lows, highs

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

    strategy = AccumulationDistributionDivergenceStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
