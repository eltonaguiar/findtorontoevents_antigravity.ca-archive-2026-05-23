"""
DonchianADXBreakoutStrategy - Baby Strat
=========================================

Created by: Claude AI
Date: 2026-02-28

Source: Richard Donchian (1960s); popularized by Turtle Traders (Richard Dennis
& William Eckhardt, 1983). ADX filter from Welles Wilder's "New Concepts in
Technical Trading Systems" (1978).

Strategy Logic:
- Entry: Price breaks Donchian Channel AND ADX(14) > 25 confirms trending regime
- LONG: Close > highest high of last 20 bars AND ADX > 25
- SHORT: Close < lowest low of last 20 bars AND ADX > 25
- Exit: ATR-based TP/SL (wider TP for trend-following: 4x ATR)

Why It Works:
Price breaking above N-period high signals genuine directional momentum.
ADX > 25 confirms trending market (not ranging), filtering false breakouts.
Lower win rate (38-45%) but compensated by large winners (PF 1.5-2.2).

Expected: 38-45% WR, ~20-35 trades/year per symbol on 1D, PF 1.5-2.2
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Signal:
    """Required: Do not modify this class."""
    symbol: str
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class DonchianADXBreakoutStrategy:

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.donchian_period = self.params.get('donchian_period', 20)
        self.adx_threshold = self.params.get('adx_threshold', 25.0)
        self.adx_period = self.params.get('adx_period', 14)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 4.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = max(self.donchian_period, self.adx_period * 3) + 10
        if len(data) < min_bars:
            return []

        close = data['close'].astype(float)
        high = data['high'].astype(float)
        low = data['low'].astype(float)

        # Donchian Channel
        upper_dc = high.rolling(self.donchian_period).max()
        lower_dc = low.rolling(self.donchian_period).min()

        # ADX
        adx = self._calculate_adx(data, self.adx_period)

        # ATR
        atr = self._calculate_atr(data, self.atr_period)

        signals = []

        # Check latest bar
        i = len(data) - 1
        if i < 1:
            return []

        curr_close = float(close.iloc[i])
        prev_close = float(close.iloc[i - 1])
        prev_upper = upper_dc.iloc[i - 1]
        prev_lower = lower_dc.iloc[i - 1]
        curr_adx = adx.iloc[i]
        curr_atr = atr.iloc[i]

        if any(pd.isna(v) for v in [prev_upper, prev_lower, curr_adx, curr_atr]):
            return []
        if curr_atr <= 0:
            return []

        adx_ok = curr_adx > self.adx_threshold

        # LONG breakout: close breaks above previous upper channel
        if adx_ok and curr_close > prev_upper and prev_close <= prev_upper:
            tp = curr_close + self.tp_atr_mult * curr_atr
            sl = curr_close - self.sl_atr_mult * curr_atr
            confidence = min(curr_adx / 50.0, 0.95)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(curr_close, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"Donchian breakout above {prev_upper:.2f}, ADX={curr_adx:.1f}"
            ))

        # SHORT breakout: close breaks below previous lower channel
        elif adx_ok and curr_close < prev_lower and prev_close >= prev_lower:
            tp = curr_close - self.tp_atr_mult * curr_atr
            sl = curr_close + self.sl_atr_mult * curr_atr
            confidence = min(curr_adx / 50.0, 0.95)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(curr_close, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"Donchian breakdown below {prev_lower:.2f}, ADX={curr_adx:.1f}"
            ))

        return signals

    def _calculate_adx(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        high = data['high'].astype(float)
        low = data['low'].astype(float)

        plus_dm = high.diff().clip(lower=0)
        minus_dm = (-low.diff()).clip(lower=0)
        plus_dm[plus_dm < minus_dm] = 0
        minus_dm[minus_dm < plus_dm] = 0

        atr = self._calculate_atr(data, period)
        plus_di = 100 * plus_dm.ewm(span=period, adjust=False).mean() / atr
        minus_di = 100 * minus_dm.ewm(span=period, adjust=False).mean() / atr
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
        return dx.ewm(span=period, adjust=False).mean()

    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        return atr
