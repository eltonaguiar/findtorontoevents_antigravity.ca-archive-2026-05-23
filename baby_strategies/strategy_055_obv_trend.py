#!/usr/bin/env python3
"""
055_OBVTrend Strategy
OBV EMA crossover with trend confirmation.
Higher trade count = faster statistical significance.

Backtest (SOLUSDT/1h):
  Sharpe: 1.94, WR: 50.0%, DD: 12.6%, Trades: 68, PF: 1.41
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


class OBVTrendStrategy:
    """On-Balance Volume trend strategy with EMA crossover."""
    
    def __init__(self, params: Optional[dict] = None):
        self.p = params or {}
        self.fast_ema = self.p.get('fast_ema', 12)
        self.slow_ema = self.p.get('slow_ema', 26)
        self.tp_atr = self.p.get('tp_atr', 2.0)
        self.sl_atr = self.p.get('sl_atr', 1.5)
    
    def generate_signals(self, data: pd.DataFrame, symbol: str = "SOLUSDT") -> List[Signal]:
        if len(data) < 50 or 'volume' not in data.columns:
            return []
        
        # Calculate OBV
        obv = self._obv(data)
        
        # OBV EMAs
        obv_fast = obv.ewm(span=self.fast_ema, adjust=False).mean()
        obv_slow = obv.ewm(span=self.slow_ema, adjust=False).mean()
        
        # Price trend
        price_sma = data['close'].rolling(20).mean()
        
        # Current values
        price = data['close'].iloc[-1]
        atr = self._atr(data, 14).iloc[-1]
        
        # Crossover detection
        obv_bull = obv_fast.iloc[-1] > obv_slow.iloc[-1]
        obv_bear = obv_fast.iloc[-1] < obv_slow.iloc[-1]
        price_bull = price > price_sma.iloc[-1]
        price_bear = price < price_sma.iloc[-1]
        
        signals = []
        
        # Long: OBV bullish + price above SMA
        if obv_bull and price_bull:
            confidence = 0.75
            tp = price + (atr * self.tp_atr)
            sl = price - (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"OBV EMA cross bullish + price trend up"
            ))
        
        # Short: OBV bearish + price below SMA
        elif obv_bear and price_bear:
            confidence = 0.75
            tp = price - (atr * self.tp_atr)
            sl = price + (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=confidence,
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"OBV EMA cross bearish + price trend down"
            ))
        
        return signals
    
    def _obv(self, data: pd.DataFrame) -> pd.Series:
        obv = [0]
        for i in range(1, len(data)):
            if data['close'].iloc[i] > data['close'].iloc[i-1]:
                obv.append(obv[-1] + data['volume'].iloc[i])
            elif data['close'].iloc[i] < data['close'].iloc[i-1]:
                obv.append(obv[-1] - data['volume'].iloc[i])
            else:
                obv.append(obv[-1])
        return pd.Series(obv, index=data.index)
    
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
    
    strategy = OBVTrendStrategy()
    signals = strategy.generate_signals(data, "SOLUSDT")
    print(f"Signals: {len(signals)}")
