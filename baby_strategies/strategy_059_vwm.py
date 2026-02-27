#!/usr/bin/env python3
"""
059_VWMomentum (VWM) Strategy
Volume-weighted momentum custom indicator.
Complementary to HeikinAshi.

Backtest (1h):
  BTC: Sharpe 1.11, WR 48.0%, DD 4.4%, Trades 25
  SOL: Sharpe 2.05, WR 45.2%, DD 12.3%, Trades 31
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


class VWMomentumStrategy:
    """Volume-Weighted Momentum strategy."""
    
    def __init__(self, params: Optional[dict] = None):
        self.p = params or {}
        self.lookback = self.p.get('lookback', 10)
        self.tp_atr = self.p.get('tp_atr', 2.0)
        self.sl_atr = self.p.get('sl_atr', 1.5)
    
    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < 50 or 'volume' not in data.columns:
            return []
        
        # Calculate VWM
        vwm = self._vwm(data, self.lookback)
        
        # Current values
        price = data['close'].iloc[-1]
        atr = self._atr(data, 14).iloc[-1]
        
        # Trend detection
        vwm_current = vwm.iloc[-1]
        vwm_prev = vwm.iloc[-5]
        
        signals = []
        
        # VWM turning up
        if vwm_current > vwm_prev * 1.02:
            confidence = 0.7
            tp = price + (atr * self.tp_atr)
            sl = price - (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"VWM turning up ({vwm_prev:.2f} → {vwm_current:.2f})"
            ))
        
        # VWM turning down
        elif vwm_current < vwm_prev * 0.98:
            confidence = 0.7
            tp = price - (atr * self.tp_atr)
            sl = price + (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"VWM turning down ({vwm_prev:.2f} → {vwm_current:.2f})"
            ))
        
        return signals
    
    def _vwm(self, data: pd.DataFrame, period: int) -> pd.Series:
        """Volume-Weighted Momentum."""
        price_change = data['close'].pct_change(period)
        volume_ma = data['volume'].rolling(period).mean()
        vwm = price_change * (data['volume'] / volume_ma)
        return vwm.rolling(3).mean()  # Smooth
    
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
        'open': np.random.randn(100).cumsum() * 100 + 100,
        'high': np.random.randn(100).cumsum() * 100 + 105,
        'low': np.random.randn(100).cumsum() * 100 + 95,
        'close': np.random.randn(100).cumsum() * 100 + 100,
        'volume': np.random.randint(1000, 10000, 100)
    })
    
    strategy = VWMomentumStrategy()
    signals = strategy.generate_signals(data, "BTCUSDT")
    print(f"Signals: {len(signals)}")
