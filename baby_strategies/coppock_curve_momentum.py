"""
CoppockCurveMomentum - Baby Strat
====================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Coppock Curve = WMA(10) of (ROC(14) + ROC(11)) — originally for monthly charts
- Adapted here for 4h/1h crypto with shorter periods
- Entry when Coppock crosses zero from below (buy) or above (sell)
- Historically one of the most reliable long-term bottom indicators

Unique Value Proposition:
Edwin Coppock designed this in 1962 for finding major market bottoms. It combines
two rates of change (capturing both short and intermediate momentum) smoothed by
a WMA. The zero-line crossover has an exceptional track record for identifying
the start of major bull runs. Adapted here for crypto timeframes.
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


class CoppockCurveMomentumStrategy:
    """
    Coppock Curve Momentum Strategy

    Coppock = WMA(wma_period, ROC(long_roc) + ROC(short_roc))
    Buy signal: Coppock crosses above zero
    Sell signal: Coppock crosses below zero
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.long_roc = self.params.get('long_roc', 14)
        self.short_roc = self.params.get('short_roc', 11)
        self.wma_period = self.params.get('wma_period', 10)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.min_curve_slope = self.params.get('min_curve_slope', 0.0)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.long_roc, self.short_roc) + self.wma_period + 10
        if len(data) < min_bars:
            return []

        close = data['close']
        coppock = self._coppock_curve(close)
        atr = self._atr(data, self.atr_period)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]
        cop_now = coppock.iloc[-1]
        cop_prev = coppock.iloc[-2]

        if any(np.isnan(v) for v in [current_atr, cop_now, cop_prev]):
            return []
        if current_atr <= 0:
            return []

        # Slope of Coppock curve
        slope = cop_now - cop_prev

        signals = []

        # Bullish: Coppock crosses above zero with positive slope
        if cop_prev <= 0 and cop_now > 0 and slope > self.min_curve_slope:
            slope_boost = min(abs(slope) * 10, 0.3)
            confidence = min(0.55 + slope_boost, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Coppock bullish zero-cross (val={cop_now:.3f}, slope={slope:.4f})"
            ))

        # Bearish: Coppock crosses below zero with negative slope
        elif cop_prev >= 0 and cop_now < 0 and slope < -self.min_curve_slope:
            slope_boost = min(abs(slope) * 10, 0.3)
            confidence = min(0.55 + slope_boost, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Coppock bearish zero-cross (val={cop_now:.3f}, slope={slope:.4f})"
            ))

        return signals

    def _coppock_curve(self, prices: pd.Series) -> pd.Series:
        """Calculate Coppock Curve = WMA(ROC_long + ROC_short)."""
        roc_long = prices.pct_change(self.long_roc) * 100
        roc_short = prices.pct_change(self.short_roc) * 100
        combined_roc = roc_long + roc_short

        coppock = self._wma(combined_roc, self.wma_period)
        return coppock

    def _wma(self, series: pd.Series, period: int) -> pd.Series:
        """Weighted Moving Average."""
        weights = np.arange(1, period + 1, dtype=float)
        return series.rolling(window=period).apply(
            lambda x: np.dot(x, weights) / weights.sum(), raw=True
        )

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

    strategy = CoppockCurveMomentumStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
