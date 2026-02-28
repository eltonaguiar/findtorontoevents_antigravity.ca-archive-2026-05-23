"""
KAMASlopeReversalStrategy - Baby Strat
=======================================

Created by: Claude AI
Date: 2026-02-28

Source: Perry Kaufman, "Smarter Trading" (1995) and "Trading Systems and
Methods" (5th ed., 2013). The Efficiency Ratio concept adapts the moving
average speed to market conditions.

Strategy Logic:
- Entry: KAMA slope reverses from flat period (>=5 bars with |slope| < 0.1%)
- LONG: KAMA slope turns positive after flat AND RSI(14) < 60
- SHORT: KAMA slope turns negative after flat AND RSI(14) > 40
- Exit: ATR-based TP/SL

Why It Works:
KAMA accelerates in trends and flattens in noise. A slope reversal after a
flat period signals regime transition — the market is moving from range to
trend. Early entry captures beginning of new moves before breakout traders.

Expected: 50-55% WR, ~30-50 trades/year per symbol on 4h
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


class KAMASlopeReversalStrategy:

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.er_period = self.params.get('er_period', 10)
        self.slope_lookback = self.params.get('slope_lookback', 5)
        self.flat_threshold = self.params.get('flat_threshold', 0.001)  # 0.1% per bar
        self.rsi_period = self.params.get('rsi_period', 14)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 2.0)

    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = self.er_period + self.slope_lookback * 2 + 30
        if len(data) < min_bars:
            return []

        close = data['close'].astype(float)

        # KAMA
        kama = self._calculate_kama(close, self.er_period)
        kama_slope = kama.pct_change(self.slope_lookback)

        # RSI
        rsi = self._calculate_rsi(close, self.rsi_period)

        # ATR
        atr = self._calculate_atr(data, self.atr_period)

        signals = []

        # Check latest bar
        i = len(data) - 1
        if i < self.slope_lookback + 1:
            return []

        curr_slope = kama_slope.iloc[i]
        curr_rsi = rsi.iloc[i]
        curr_close = float(close.iloc[i])
        curr_atr = atr.iloc[i]

        if any(pd.isna(v) for v in [curr_slope, curr_rsi, curr_atr]):
            return []
        if curr_atr <= 0:
            return []

        # Check if prior bars were flat
        prior_slopes = kama_slope.iloc[i - self.slope_lookback:i]
        if prior_slopes.isna().any():
            return []
        was_flat = (prior_slopes.abs() < self.flat_threshold).all()

        if not was_flat:
            return []

        # LONG: slope turns positive after flat, RSI not overbought
        if curr_slope > self.flat_threshold and curr_rsi < 60:
            tp = curr_close + self.tp_atr_mult * curr_atr
            sl = curr_close - self.sl_atr_mult * curr_atr
            confidence = min(abs(curr_slope) / 0.01, 0.95)
            confidence = max(confidence, 0.4)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(curr_close, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"KAMA slope turned positive ({curr_slope:.4f}) after {self.slope_lookback} flat bars, RSI={curr_rsi:.1f}"
            ))

        # SHORT: slope turns negative after flat, RSI not oversold
        elif curr_slope < -self.flat_threshold and curr_rsi > 40:
            tp = curr_close - self.tp_atr_mult * curr_atr
            sl = curr_close + self.sl_atr_mult * curr_atr
            confidence = min(abs(curr_slope) / 0.01, 0.95)
            confidence = max(confidence, 0.4)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(curr_close, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"KAMA slope turned negative ({curr_slope:.4f}) after {self.slope_lookback} flat bars, RSI={curr_rsi:.1f}"
            ))

        return signals

    def _calculate_kama(self, series: pd.Series, er_period: int = 10) -> pd.Series:
        fast_sc = 2 / (2 + 1)
        slow_sc = 2 / (30 + 1)

        direction = (series - series.shift(er_period)).abs()
        volatility = series.diff().abs().rolling(er_period).sum()
        er = direction / volatility.replace(0, np.nan)
        sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2

        kama = pd.Series(np.nan, index=series.index)
        start = series.first_valid_index()
        if start is None:
            return kama
        start_idx = series.index.get_loc(start) + er_period
        if start_idx >= len(series):
            return kama
        kama.iloc[start_idx] = series.iloc[start_idx]

        for idx in range(start_idx + 1, len(series)):
            if np.isnan(kama.iloc[idx - 1]) or np.isnan(sc.iloc[idx]):
                kama.iloc[idx] = kama.iloc[idx - 1]
            else:
                kama.iloc[idx] = kama.iloc[idx - 1] + sc.iloc[idx] * (series.iloc[idx] - kama.iloc[idx - 1])
        return kama

    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = (-delta.where(delta < 0, 0))
        avg_gains = gains.rolling(window=period, min_periods=1).mean()
        avg_losses = losses.rolling(window=period, min_periods=1).mean()
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        return rsi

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
