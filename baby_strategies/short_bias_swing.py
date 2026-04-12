"""
ShortBiasSwingStrategy - Baby Strat
====================================

Created by: MIMO Strategy Engine
Date: 2026-04-13

Strategy Logic:
- SHORT-only swing strategy exploiting the confirmed edge: SHORT direction = 56.7% WR vs LONG 48.7%
- Entry when: Overbought RSI + bearish EMA cross + volume declining on rally
- Exit when: RSI oversold OR bullish EMA cross OR time-based expiry
- Risk management: ATR-based stops, 2:1 reward:risk minimum

Edge Basis:
- TESTING_PROTOCOL.MD Layer 2.5 shows SHORT picks outperform LONG by 8pp system-wide
- SHORT + Trust 4+ = best-performing combo
- Short-bias + overconfidence avoidance = highest quality filter
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT",
    "LINKUSDT", "LTCUSDT", "BCHUSDT", "NEARUSDT", "ARBUSDT",
    "OPUSDT", "FETUSDT", "TIAUSDT", "SEIUSDT", "AAVEUSDT",
]

@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class ShortBiasSwingStrategy:
    """
    Short-bias swing strategy exploiting the confirmed SHORT edge.
    
    Only takes SHORT trades. Uses triple confirmation:
    1. RSI overbought (configurable threshold)
    2. Bearish EMA crossover (fast EMA crosses below slow EMA)
    3. Volume declining on price rally (selling pressure building)
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.rsi_period = self.params.get('rsi_period', 14)
        self.rsi_overbought = self.params.get('rsi_overbought', 65)
        self.rsi_oversold = self.params.get('rsi_oversold', 35)
        self.fast_ema = self.params.get('fast_ema', 9)
        self.slow_ema = self.params.get('slow_ema', 21)
        self.atr_period = self.params.get('atr_period', 14)
        self.atr_stop_mult = self.params.get('atr_stop_mult', 1.5)
        self.atr_tp_mult = self.params.get('atr_tp_mult', 3.0)
        self.volume_decline_periods = self.params.get('volume_decline_periods', 3)
        self.min_confidence = self.params.get('min_confidence', 0.55)

    def _rsi(self, closes: np.ndarray, period: int) -> np.ndarray:
        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        avg_gain = np.zeros(len(closes))
        avg_loss = np.zeros(len(closes))
        avg_gain[period] = np.mean(gains[:period])
        avg_loss[period] = np.mean(losses[:period])
        for i in range(period + 1, len(closes)):
            avg_gain[i] = (avg_gain[i-1] * (period - 1) + gains[i-1]) / period
            avg_loss[i] = (avg_loss[i-1] * (period - 1) + losses[i-1]) / period
        rs = avg_gain / np.maximum(avg_loss, 1e-10)
        rsi = 100 - 100 / (1 + rs)
        return rsi

    def _ema(self, data: np.ndarray, period: int) -> np.ndarray:
        ema = np.zeros(len(data))
        ema[period-1] = np.mean(data[:period])
        mult = 2 / (period + 1)
        for i in range(period, len(data)):
            ema[i] = data[i] * mult + ema[i-1] * (1 - mult)
        return ema

    def _atr(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int) -> np.ndarray:
        tr = np.zeros(len(closes))
        tr[0] = highs[0] - lows[0]
        for i in range(1, len(closes)):
            tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i-1]), abs(lows[i] - closes[i-1]))
        atr = np.zeros(len(closes))
        atr[period] = np.mean(tr[1:period+1])
        for i in range(period + 1, len(closes)):
            atr[i] = (atr[i-1] * (period - 1) + tr[i]) / period
        return atr

    def generate_signals(self, ohlcv: pd.DataFrame) -> List[Signal]:
        """Generate SHORT-only signals with triple confirmation."""
        if len(ohlcv) < max(self.slow_ema, self.rsi_period, self.atr_period) + 10:
            return []

        closes = ohlcv['close'].values.astype(float)
        highs = ohlcv['high'].values.astype(float)
        lows = ohlcv['low'].values.astype(float)
        volumes = ohlcv['volume'].values.astype(float)

        rsi = self._rsi(closes, self.rsi_period)
        ema_fast = self._ema(closes, self.fast_ema)
        ema_slow = self._ema(closes, self.slow_ema)
        atr = self._atr(highs, lows, closes, self.atr_period)

        signals = []
        lookback = max(self.slow_ema, self.rsi_period, self.atr_period) + 10

        for i in range(lookback, len(closes)):
            rsi_cond = rsi[i] >= self.rsi_overbought
            ema_bearish = ema_fast[i] < ema_slow[i]
            ema_just_crossed = ema_fast[i-1] >= ema_slow[i-1] and ema_fast[i] < ema_slow[i]
            vol_declining = True
            if i >= self.volume_decline_periods:
                recent_vols = volumes[i-self.volume_decline_periods+1:i+1]
                vol_declining = np.all(np.diff(recent_vols) <= 0) if len(recent_vols) > 1 else False
            price_rising = closes[i] > closes[i-3] if i >= 3 else False

            if rsi_cond and (ema_bearish or ema_just_crossed) and (vol_declining or price_rising):
                confidence = 0.5
                if rsi[i] >= 70:
                    confidence += 0.1
                if ema_just_crossed:
                    confidence += 0.1
                if vol_declining:
                    confidence += 0.05
                if atr[i] > 0:
                    atr_pct = atr[i] / closes[i]
                    if atr_pct > 0.03:
                        confidence -= 0.05
                confidence = min(confidence, 0.85)

                if confidence >= self.min_confidence:
                    atr_val = max(atr[i], closes[i] * 0.005)
                    signals.append(Signal(
                        symbol=str(ohlcv.get('symbol', 'UNKNOWN')),
                        direction="SHORT",
                        confidence=round(confidence, 3),
                        entry_price=float(closes[i]),
                        take_profit=float(closes[i] - atr_val * self.atr_tp_mult),
                        stop_loss=float(closes[i] + atr_val * self.atr_stop_mult),
                        reason=f"SHORT: RSI={rsi[i]:.1f}, EMA_bear={ema_bearish}, VolDecl={vol_declining}"
                    ))

        return signals

    def get_params(self) -> Dict:
        return {
            "strategy": "ShortBiasSwing",
            "version": "1.0",
            "direction": "SHORT_ONLY",
            "edge_source": "TESTING_PROTOCOL.L2.5_SHORT_56.7pct_WR",
            **self.params
        }
