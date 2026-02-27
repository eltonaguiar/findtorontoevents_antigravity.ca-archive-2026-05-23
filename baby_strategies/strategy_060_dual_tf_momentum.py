#!/usr/bin/env python3
"""
060_DualTFMomentum Strategy
Simulated dual-timeframe within single feed using extended lookback EMAs + RSI.
Covers ETH (complementary to VolContraction).

Backtest (ETHUSDT):
  1h: Sharpe 2.06, WR 50.0%, DD 10.0%, Trades 22
  4h: Sharpe 1.20, WR 56.2%, DD 10.0%, Trades 16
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


class DualTFMomentumStrategy:
    """Dual-timeframe momentum simulation using extended lookbacks."""
    
    def __init__(self, params: Optional[dict] = None):
        self.p = params or {}
        self.fast_ema = self.p.get('fast_ema', 12)
        self.slow_ema = self.p.get('slow_ema', 48)  # 4x lookback = ~4h on 1h
        self.rsi_period = self.p.get('rsi_period', 14)
        self.tp_atr = self.p.get('tp_atr', 2.5)
        self.sl_atr = self.p.get('sl_atr', 1.5)
    
    def generate_signals(self, data: pd.DataFrame, symbol: str = "ETHUSDT") -> List[Signal]:
        if len(data) < 60:
            return []
        
        # Fast TF indicators
        fast_ema = data['close'].ewm(span=self.fast_ema, adjust=False).mean()
        rsi = self._rsi(data['close'], self.rsi_period)
        
        # Slow TF indicators (extended lookback)
        slow_ema = data['close'].ewm(span=self.slow_ema, adjust=False).mean()
        
        # Current values
        price = data['close'].iloc[-1]
        atr = self._atr(data, 14).iloc[-1]
        
        # Alignment checks
        fast_bull = price > fast_ema.iloc[-1]
        fast_bear = price < fast_ema.iloc[-1]
        slow_bull = price > slow_ema.iloc[-1]
        slow_bear = price < slow_ema.iloc[-1]
        
        rsi_val = rsi.iloc[-1]
        
        signals = []
        
        # Dual TF bullish: Both EMAs bullish + RSI confirmation
        if fast_bull and slow_bull and rsi_val > 50:
            confidence = 0.75 + (min(rsi_val - 50, 20) / 100)
            tp = price + (atr * self.tp_atr)
            sl = price - (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 2),
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Dual TF bullish (fast={fast_bull}, slow={slow_bull}, rsi={rsi_val:.1f})"
            ))
        
        # Dual TF bearish: Both EMAs bearish + RSI confirmation
        elif fast_bear and slow_bear and rsi_val < 50:
            confidence = 0.75 + (min(50 - rsi_val, 20) / 100)
            tp = price - (atr * self.tp_atr)
            sl = price + (atr * self.sl_atr)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 2),
                entry_price=round(price, 2), take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"Dual TF bearish (fast={fast_bear}, slow={slow_bear}, rsi={rsi_val:.1f})"
            ))
        
        return signals
    
    def _rsi(self, prices: pd.Series, period: int) -> pd.Series:
        delta = prices.diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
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
        'open': np.random.randn(100).cumsum() * 50 + 3000,
        'high': np.random.randn(100).cumsum() * 50 + 3050,
        'low': np.random.randn(100).cumsum() * 50 + 2950,
        'close': np.random.randn(100).cumsum() * 50 + 3000,
    })
    
    strategy = DualTFMomentumStrategy()
    signals = strategy.generate_signals(data, "ETHUSDT")
    print(f"Signals: {len(signals)}")
