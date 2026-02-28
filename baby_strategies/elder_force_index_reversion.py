"""
ElderForceIndexReversion - Baby Strat
=======================================

Created by: Claude Opus (strategy design + implementation)
Date: 2026-02-28

Academic Source: Alexander Elder, "Trading for a Living" (1993), Chapter 18 "Force Index"

Strategy Logic:
- Force Index = (Close - Close_prev) * Volume
- Smoothed with 13-period EMA to filter noise
- LONG: FI_EMA(13) crosses from negative to positive while Close > SMA(200)
  (pullback in uptrend exhausted, buying pressure resumed)
- SHORT: FI_EMA(13) crosses from positive to negative while Close < SMA(200)
  (rally in downtrend exhausted, selling pressure resumed)
- Exit: ATR-based TP/SL brackets + max hold period

Why it works:
  Force Index multiplicatively combines price change and volume, capturing the
  actual FORCE behind each move. During uptrend pullbacks, selling volume pushes
  FI negative. When FI crosses back above zero, it signals that buying force has
  overcome selling force — the pullback is over. This is fundamentally different
  from price-only oscillators (RSI, Williams %R) or volatility bands (Bollinger,
  Keltner) because it measures volume-weighted momentum direction.

Unique Value Proposition:
  No existing baby strategy uses the multiplicative price*volume Force Index.
  Elder Ray (separate strategy) uses High-EMA/Low-EMA for bull/bear power.
  VWAP MR uses volume to weight price levels (additive). Force Index uses
  volume to weight price CHANGES (multiplicative) — different information channel.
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


class ElderForceIndexReversionStrategy:

    NAME = "elder_force_index_reversion"
    DESCRIPTION = "Mean reversion via Elder Force Index zero-cross in trend direction"
    ENTRY_RULES = "LONG: FI_EMA(13) crosses above zero + Close > SMA(200); SHORT: mirror"
    EXIT_RULES = "TP=3*ATR(14), SL=2*ATR(14), max hold 15 days"
    ACADEMIC_SOURCE = "Alexander Elder 1993, Trading for a Living, Chapter 18"
    EXPECTED_WR = "~55-62% (NEEDS BACKTEST)"
    EXPECTED_TRADES_PER_YEAR = "8-15 per symbol"

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        # Tunable parameter (1 only — minimal overfitting risk)
        self.fi_period = self.params.get('fi_period', 13)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 2.0)
        # Fixed parameters
        self.sma_period = 200
        self.atr_period = 14
        self.max_hold_days = 15

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.sma_period + self.fi_period + 5
        if len(data) < min_bars:
            return []

        close = data['close'].astype(float)
        volume = data['volume'].astype(float)

        # Force Index = price_change * volume
        force_raw = close.diff() * volume
        fi_ema = force_raw.ewm(span=self.fi_period, adjust=False).mean()

        # Trend filter: SMA(200)
        sma200 = close.rolling(self.sma_period).mean()

        # ATR for TP/SL
        atr = self._atr(data, self.atr_period)

        signals = []

        for i in range(self.sma_period + 1, len(data)):
            current_fi = fi_ema.iloc[i]
            prev_fi = fi_ema.iloc[i - 1]
            current_close = close.iloc[i]
            current_sma = sma200.iloc[i]
            current_atr = atr.iloc[i]

            if np.isnan(current_fi) or np.isnan(prev_fi) or np.isnan(current_sma):
                continue
            if np.isnan(current_atr) or current_atr <= 0:
                continue

            # LONG: FI crosses from negative to positive in uptrend
            fi_cross_up = prev_fi < 0 and current_fi >= 0
            # SHORT: FI crosses from positive to negative in downtrend
            fi_cross_down = prev_fi > 0 and current_fi <= 0

            if fi_cross_up and current_close > current_sma:
                tp = current_close + current_atr * self.tp_atr_mult
                sl = current_close - current_atr * self.sl_atr_mult
                # Confidence scales with how negative FI was (deeper pullback = stronger signal)
                depth = min(abs(prev_fi) / (abs(current_fi) + abs(prev_fi) + 1e-12), 1.0)
                confidence = min(0.5 + depth * 0.3, 0.95)
                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                    entry_price=round(current_close, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"FI({self.fi_period}) crossed above zero, uptrend (close>{current_sma:.0f})"
                ))

            if fi_cross_down and current_close < current_sma:
                tp = current_close - current_atr * self.tp_atr_mult
                sl = current_close + current_atr * self.sl_atr_mult
                depth = min(abs(prev_fi) / (abs(current_fi) + abs(prev_fi) + 1e-12), 1.0)
                confidence = min(0.5 + depth * 0.3, 0.95)
                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                    entry_price=round(current_close, 2),
                    take_profit=round(tp, 2), stop_loss=round(sl, 2),
                    reason=f"FI({self.fi_period}) crossed below zero, downtrend (close<{current_sma:.0f})"
                ))

        return signals

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr1 = data['high'] - data['low']
        tr2 = abs(data['high'] - data['close'].shift())
        tr3 = abs(data['low'] - data['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()
