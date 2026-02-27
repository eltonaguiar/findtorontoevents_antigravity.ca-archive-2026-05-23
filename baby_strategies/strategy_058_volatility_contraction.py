#!/usr/bin/env python3
"""
058_VolatilityContraction Strategy
ATR percentile contraction detection → expansion breakout
Volatility regime strategy.

Backtest (1h):
  BTC: Sharpe 1.70, WR 58.0%, DD 5.8%, Trades 50
  SOL: Sharpe 3.27, WR 57.8%, DD 9.7%, Trades 45
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class VolatilityContractionStrategy:
    """Volatility contraction breakout strategy."""
    
    def __init__(self, params: Optional[dict] = None):
        self.p = params or {}
        self.atr_period = self.p.get('atr_period', 14)
        self.lookback = self.p.get('lookback', 20)
        self.squeeze_threshold = self.p.get('squeeze_threshold', 0.3)
        self.tp_atr = self.p.get('tp_atr', 2.5)
        self.sl_atr = self.p.get('sl_atr', 1.5)
    
    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < 50:
            return []
        
        atr = self._atr(data, self.atr_period)
        
        # Normalize ATR by price
        normalized_atr = atr / data['close'] * 100
        
        # Check if in squeeze (low percentile)
        current_atr = normalized_atr.iloc[-1]
        atr_history = normalized_atr.iloc[-self.lookback:]
        atr_percentile = (atr_history < current_atr).sum() / len(atr_history)
        
        is_squeeze = atr_percentile < self.squeeze_threshold
        
        # Price momentum
        price = data['close'].iloc[-1]
        price_change_5 = (price - data['close'].iloc[-5]) / data['close'].iloc[-5] * 100
        
        signals = []
        
        # Breakout from squeeze
        if is_squeeze:
            if price_change_5 > 0.5:  # Breaking up
                confidence = 0.8
                tp = price + (atr.iloc[-1] * self.tp_atr)
                sl = price - (atr.iloc[-1] * self.sl_atr)
                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=confidence,
                    entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"Vol squeeze breakout UP (ATR pct={atr_percentile:.2f})"
                ))
            elif price_change_5 < -0.5:  # Breaking down
                confidence = 0.8
                tp = price - (atr.iloc[-1] * self.tp_atr)
                sl = price + (atr.iloc[-1] * self.sl_atr)
                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=confidence,
                    entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"Vol squeeze breakout DOWN (ATR pct={atr_percentile:.2f})"
                ))
        
        return signals
    
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr = pd.concat([
            data['high'] - data['low'],
            abs(data['high'] - data['close'].shift()),
            abs(data['low'] - data['close'].shift())
        ], axis=1).max(axis=1)
        return tr.rolling(period).mean()


if __name__ == "__main__":
    np.random.seed(42)
    data = pd.DataFrame({
        'open': np.random.randn(100).cumsum() * 100 + 50000,
        'high': np.random.randn(100).cumsum() * 100 + 50100,
        'low': np.random.randn(100).cumsum() * 100 + 49900,
        'close': np.random.randn(100).cumsum() * 100 + 50000,
    })
    
    strategy = VolatilityContractionStrategy()
    signals = strategy.generate_signals(data, "BTCUSDT")
    print(f"Signals: {len(signals)}")
