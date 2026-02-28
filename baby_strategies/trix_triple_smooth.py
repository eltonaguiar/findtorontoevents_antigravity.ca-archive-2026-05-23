"""
TrixTripleSmooth - Baby Strat
===============================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- TRIX = 1-period % change of triple-EMA of close prices
- Triple smoothing eliminates short-term noise while preserving trend direction
- Signal line = EMA(TRIX, signal_period)
- Entry when TRIX crosses signal line + zero-line confirmation

Unique Value Proposition:
TRIX (Triple Exponential Average) by Jack Hutson applies EMA three times,
creating a momentum oscillator that is remarkably resistant to whipsaws and
market noise. The triple smoothing acts as a natural filter — only strong,
sustained moves produce clear TRIX signals. Excellent for avoiding false
breakouts in choppy crypto markets.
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


class TrixTripleSmoothStrategy:
    """
    TRIX Triple Smooth Momentum Strategy

    TRIX = 100 * (EMA3 - EMA3[1]) / EMA3[1]
    where EMA3 = EMA(EMA(EMA(close, n), n), n)
    Signal = EMA(TRIX, signal_period)
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.trix_period = self.params.get('trix_period', 15)
        self.signal_period = self.params.get('signal_period', 9)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.zero_line_confirm = self.params.get('zero_line_confirm', False)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.trix_period * 3 + self.signal_period + 10
        if len(data) < min_bars:
            return []

        close = data['close']
        trix, signal_line = self._trix(close, self.trix_period, self.signal_period)
        atr = self._atr(data, self.atr_period)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]
        trix_now = trix.iloc[-1]
        trix_prev = trix.iloc[-2]
        sig_now = signal_line.iloc[-1]
        sig_prev = signal_line.iloc[-2]

        if any(np.isnan(v) for v in [current_atr, trix_now, trix_prev, sig_now, sig_prev]):
            return []
        if current_atr <= 0:
            return []

        signals = []

        # Bullish: TRIX crosses above signal line
        if trix_prev <= sig_prev and trix_now > sig_now:
            # Optional zero-line confirmation
            if self.zero_line_confirm and trix_now < 0:
                return signals

            separation = abs(trix_now - sig_now)
            confidence = min(0.55 + separation * 50, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"TRIX bullish crossover (trix={trix_now:.4f}, signal={sig_now:.4f})"
            ))

        # Bearish: TRIX crosses below signal line
        elif trix_prev >= sig_prev and trix_now < sig_now:
            if self.zero_line_confirm and trix_now > 0:
                return signals

            separation = abs(trix_now - sig_now)
            confidence = min(0.55 + separation * 50, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"TRIX bearish crossover (trix={trix_now:.4f}, signal={sig_now:.4f})"
            ))

        return signals

    def _trix(self, prices: pd.Series, period: int, signal_period: int):
        """Calculate TRIX and its signal line."""
        ema1 = prices.ewm(span=period, adjust=False).mean()
        ema2 = ema1.ewm(span=period, adjust=False).mean()
        ema3 = ema2.ewm(span=period, adjust=False).mean()

        # TRIX = percentage rate of change of triple EMA
        trix = 100 * ema3.pct_change()

        # Signal line = EMA of TRIX
        signal_line = trix.ewm(span=signal_period, adjust=False).mean()

        return trix, signal_line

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

    strategy = TrixTripleSmoothStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
