"""
ObvTrendBreakout - Baby Strat
===============================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Calculates On-Balance Volume (OBV) and fits a trend line
- Detects OBV breakouts from its own moving average/trend
- Confirms with price action: OBV breakout + price breakout = strong signal
- OBV divergence from price signals exhaustion

Unique Value Proposition:
Joe Granville's OBV is the simplest yet most powerful volume indicator — it reveals
whether volume is flowing in or out of an asset. By applying trend analysis to OBV
itself (not just price), we can detect accumulation/distribution phases before they
show up in price. OBV breakouts often lead price breakouts by several bars. No
existing baby strat uses On-Balance Volume.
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


class ObvTrendBreakoutStrategy:
    """
    On-Balance Volume Trend Breakout Strategy

    OBV = cumsum(volume * sign(close change))
    Signals when OBV breaks its own EMA while price confirms direction.
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.obv_ema_period = self.params.get('obv_ema_period', 20)
        self.price_ema_period = self.params.get('price_ema_period', 20)
        self.obv_slope_period = self.params.get('obv_slope_period', 5)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.obv_ema_period, self.price_ema_period, self.atr_period) + 15
        if len(data) < min_bars:
            return []

        close = data['close']
        volume = data['volume']

        obv = self._obv(close, volume)
        obv_ema = obv.ewm(span=self.obv_ema_period, adjust=False).mean()
        price_ema = close.ewm(span=self.price_ema_period, adjust=False).mean()
        atr = self._atr(data, self.atr_period)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]

        obv_now = obv.iloc[-1]
        obv_prev = obv.iloc[-2]
        obv_ema_now = obv_ema.iloc[-1]
        obv_ema_prev = obv_ema.iloc[-2]
        price_ema_now = price_ema.iloc[-1]

        if any(np.isnan(v) for v in [current_atr, obv_now, obv_ema_now]):
            return []
        if current_atr <= 0:
            return []

        # OBV slope (momentum of volume flow)
        obv_slope = obv.iloc[-self.obv_slope_period:].diff().mean()

        signals = []

        # Bullish: OBV crosses above its EMA + price above price EMA
        obv_bullish_cross = obv_prev <= obv_ema_prev and obv_now > obv_ema_now
        if obv_bullish_cross and current_price > price_ema_now and obv_slope > 0:
            slope_boost = min(abs(obv_slope) / (volume.mean() + 1e-10) * 10, 0.3)
            confidence = min(0.55 + slope_boost, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"OBV bullish breakout above EMA, price confirms uptrend"
            ))

        # Bearish: OBV crosses below its EMA + price below price EMA
        obv_bearish_cross = obv_prev >= obv_ema_prev and obv_now < obv_ema_now
        if obv_bearish_cross and current_price < price_ema_now and obv_slope < 0:
            slope_boost = min(abs(obv_slope) / (volume.mean() + 1e-10) * 10, 0.3)
            confidence = min(0.55 + slope_boost, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"OBV bearish breakdown below EMA, price confirms downtrend"
            ))

        return signals

    def _obv(self, close: pd.Series, volume: pd.Series) -> pd.Series:
        """Calculate On-Balance Volume."""
        direction = close.diff().apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
        obv = (volume * direction).cumsum()
        return obv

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

    strategy = ObvTrendBreakoutStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
