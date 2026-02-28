"""
ParabolicSarAdxTrend - Baby Strat
==================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Entry when: Parabolic SAR flips direction AND ADX confirms strong trend (>25)
- Exit when: SAR flips opposite or trailing stop hit
- Risk management: ATR-based stops, confidence scaled by ADX strength

Unique Value Proposition:
Combines Wilder's Parabolic SAR (adaptive trailing stop system) with ADX trend
strength filter to avoid whipsaws in ranging markets. SAR provides precise entry
timing while ADX prevents false signals during consolidation. No existing baby
strat uses Parabolic SAR.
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


class ParabolicSarAdxTrendStrategy:
    """
    Parabolic SAR + ADX Trend Strategy

    Parabolic SAR identifies trend direction and provides trailing stops.
    ADX filters for trending conditions (ADX > 25) to avoid whipsaws.
    +DI/-DI crossovers confirm directional bias.
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.sar_af_start = self.params.get('sar_af_start', 0.02)
        self.sar_af_step = self.params.get('sar_af_step', 0.02)
        self.sar_af_max = self.params.get('sar_af_max', 0.20)
        self.adx_period = self.params.get('adx_period', 14)
        self.adx_threshold = self.params.get('adx_threshold', 25)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.adx_period, self.atr_period) + 20
        if len(data) < min_bars:
            return []

        sar = self._parabolic_sar(data)
        adx, plus_di, minus_di = self._adx(data, self.adx_period)
        atr = self._atr(data, self.atr_period)

        current_price = data['close'].iloc[-1]
        current_sar = sar.iloc[-1]
        prev_sar = sar.iloc[-2]
        prev_price = data['close'].iloc[-2]
        current_adx = adx.iloc[-1]
        current_plus_di = plus_di.iloc[-1]
        current_minus_di = minus_di.iloc[-1]
        current_atr = atr.iloc[-1]

        if any(np.isnan(v) for v in [current_sar, prev_sar, current_adx, current_atr]):
            return []
        if current_atr <= 0:
            return []

        signals = []

        # SAR flip to bullish (price crosses above SAR)
        sar_bullish_flip = prev_price <= prev_sar and current_price > current_sar
        # SAR flip to bearish (price crosses below SAR)
        sar_bearish_flip = prev_price >= prev_sar and current_price < current_sar

        # Bullish: SAR flips up + ADX strong + +DI > -DI
        if sar_bullish_flip and current_adx > self.adx_threshold and current_plus_di > current_minus_di:
            adx_boost = min((current_adx - self.adx_threshold) / 50, 0.3)
            confidence = min(0.55 + adx_boost, 0.95)

            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_sar - current_atr * 0.5

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"SAR bullish flip, ADX={current_adx:.1f}, +DI={current_plus_di:.1f}"
            ))

        # Bearish: SAR flips down + ADX strong + -DI > +DI
        elif sar_bearish_flip and current_adx > self.adx_threshold and current_minus_di > current_plus_di:
            adx_boost = min((current_adx - self.adx_threshold) / 50, 0.3)
            confidence = min(0.55 + adx_boost, 0.95)

            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_sar + current_atr * 0.5

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"SAR bearish flip, ADX={current_adx:.1f}, -DI={current_minus_di:.1f}"
            ))

        return signals

    def _parabolic_sar(self, data: pd.DataFrame) -> pd.Series:
        high = data['high'].values
        low = data['low'].values
        close = data['close'].values
        n = len(data)

        sar = np.zeros(n)
        af = self.sar_af_start
        ep = high[0]
        is_long = True
        sar[0] = low[0]

        for i in range(1, n):
            if is_long:
                sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
                sar[i] = min(sar[i], low[i - 1])
                if i >= 2:
                    sar[i] = min(sar[i], low[i - 2])

                if low[i] < sar[i]:
                    is_long = False
                    sar[i] = ep
                    af = self.sar_af_start
                    ep = low[i]
                else:
                    if high[i] > ep:
                        ep = high[i]
                        af = min(af + self.sar_af_step, self.sar_af_max)
            else:
                sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
                sar[i] = max(sar[i], high[i - 1])
                if i >= 2:
                    sar[i] = max(sar[i], high[i - 2])

                if high[i] > sar[i]:
                    is_long = True
                    sar[i] = ep
                    af = self.sar_af_start
                    ep = high[i]
                else:
                    if low[i] < ep:
                        ep = low[i]
                        af = min(af + self.sar_af_step, self.sar_af_max)

        return pd.Series(sar, index=data.index)

    def _adx(self, data: pd.DataFrame, period: int):
        high = data['high']
        low = data['low']
        close = data['close']

        plus_dm = high.diff()
        minus_dm = -low.diff()

        plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
        minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        atr_smooth = tr.rolling(window=period, min_periods=1).mean()
        plus_di = 100 * (plus_dm.rolling(window=period, min_periods=1).mean() / (atr_smooth + 1e-10))
        minus_di = 100 * (minus_dm.rolling(window=period, min_periods=1).mean() / (atr_smooth + 1e-10))

        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
        adx = dx.rolling(window=period, min_periods=1).mean()

        return adx, plus_di, minus_di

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

    strategy = ParabolicSarAdxTrendStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
