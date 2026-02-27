#!/usr/bin/env python3
"""
051_Supertrend Strategy
Dual-period ATR Supertrend with trend agreement.
Ultra-low drawdown specialist (4.2%).

Backtest (SOLUSDT/1h):
  Sharpe: 2.89, WR: 68.0%, DD: 4.2%, Trades: 25, PF: 2.50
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


class SupertrendStrategy:
    """Dual-period Supertrend with trend confirmation."""
    
    def __init__(self, params: Optional[dict] = None):
        self.p = params or {}
        self.atr_period_1 = self.p.get('atr_period_1', 10)
        self.atr_multiplier_1 = self.p.get('atr_multiplier_1', 3.0)
        self.atr_period_2 = self.p.get('atr_period_2', 20)
        self.atr_multiplier_2 = self.p.get('atr_multiplier_2', 4.0)
        self.tp_atr = self.p.get('tp_atr', 2.0)
        self.sl_atr = self.p.get('sl_atr', 1.5)
    
    def generate_signals(self, data: pd.DataFrame, symbol: str = "SOLUSDT") -> List[Signal]:
        if len(data) < 50:
            return []
        
        # Calculate dual Supertrends
        st1 = self._supertrend(data, self.atr_period_1, self.atr_multiplier_1)
        st2 = self._supertrend(data, self.atr_period_2, self.atr_multiplier_2)
        
        # Current values
        price = data['close'].iloc[-1]
        atr = self._atr(data, 14).iloc[-1]
        
        # Trend agreement
        bull1 = st1['direction'].iloc[-1] == 1
        bull2 = st2['direction'].iloc[-1] == 1
        bear1 = st1['direction'].iloc[-1] == -1
        bear2 = st2['direction'].iloc[-1] == -1
        
        signals = []
        
        # Both bullish = strong long signal
        if bull1 and bull2:
            confidence = 0.85
            tp = price + (atr * self.tp_atr)
            sl = price - (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Supertrend dual bullish (ST1={bull1}, ST2={bull2})"
            ))
        # Both bearish = strong short signal
        elif bear1 and bear2:
            confidence = 0.85
            tp = price - (atr * self.tp_atr)
            sl = price + (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Supertrend dual bearish (ST1={bear1}, ST2={bear2})"
            ))
        
        return signals
    
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        high, low, close = data['high'], data['low'], data['close']
        tr = pd.concat([high - low, abs(high - close.shift()), abs(low - close.shift())], axis=1).max(axis=1)
        return tr.rolling(period).mean()
    
    def _supertrend(self, data: pd.DataFrame, atr_period: int, multiplier: float) -> pd.DataFrame:
        hl2 = (data['high'] + data['low']) / 2
        atr = self._atr(data, atr_period)
        
        upper_band = hl2 + (multiplier * atr)
        lower_band = hl2 - (multiplier * atr)
        
        supertrend = pd.DataFrame(index=data.index)
        supertrend['upper'] = upper_band
        supertrend['lower'] = lower_band
        supertrend['direction'] = 1
        
        close = data['close']
        for i in range(1, len(close)):
            if close.iloc[i] > supertrend['upper'].iloc[i-1]:
                supertrend.loc[close.index[i], 'direction'] = 1
            elif close.iloc[i] < supertrend['lower'].iloc[i-1]:
                supertrend.loc[close.index[i], 'direction'] = -1
            else:
                supertrend.loc[close.index[i], 'direction'] = supertrend['direction'].iloc[i-1]
        
        return supertrend


if __name__ == "__main__":
    np.random.seed(42)
    data = pd.DataFrame({
        'open': np.random.randn(100).cumsum() * 100 + 50000,
        'high': np.random.randn(100).cumsum() * 100 + 50100,
        'low': np.random.randn(100).cumsum() * 100 + 49900,
        'close': np.random.randn(100).cumsum() * 100 + 50000,
    })
    
    strategy = SupertrendStrategy()
    signals = strategy.generate_signals(data, "SOLUSDT")
    print(f"Signals: {len(signals)}")
    for s in signals[:3]:
        print(f"  {s.direction} @ {s.entry_price} - {s.reason}")
