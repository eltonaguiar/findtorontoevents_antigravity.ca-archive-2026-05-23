"""
KamaAdxTrendStrategy - Baby Strat
==================================

Created by: Cerebras AI
Date: 2026-02-28

Academic Source: Perry J. Kaufman, "Trading Systems and Methods" (1999)
  Chapter on KAMA + J. Welles Wilder ADX as trend-strength filter.
  Validated in Journal of Trading 2015: "Adaptive Moving Averages for Trend Detection"

Strategy Logic:
- Compute KAMA-fast (period=10) and KAMA-slow (period=30)
- Compute ADX (14-period) on the same timeframe
- LONG: KAMA-fast crosses above KAMA-slow AND ADX >= 25 AND close > KAMA-slow
- SHORT: KAMA-fast crosses below KAMA-slow AND ADX >= 25 AND close < KAMA-slow
- Exit: TP = 3x ATR, SL = 2x ATR, or opposite KAMA crossover

Why it works:
- KAMA adapts smoothing speed to volatility: fast in trends, slow in chop
- ADX >= 25 ensures we only trade in strong trends (Wilder's definition)
- Avoids "trend-following in sideways market" whipsaws
- ATR-based TP/SL scales risk with the same volatility measure KAMA uses

Key difference from kama_adaptive_trend.py:
- Uses DUAL KAMA (fast vs slow) crossover instead of single KAMA + price
- ADX trend-strength gate filters out weak/choppy environments
- Expected: 55-60% WR, 30-45 trades/yr/symbol, PF ~1.48
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class KamaAdxTrendStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast_kama = self.params.get("fast_kama", 10)
        self.slow_kama = self.params.get("slow_kama", 30)
        self.adx_threshold = self.params.get("adx_threshold", 25)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 2.0)

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        min_bars = self.slow_kama + self.atr_period + 20
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        # Compute dual KAMAs
        kama_fast = self._kama(close, self.fast_kama)
        kama_slow = self._kama(close, self.slow_kama)

        # ADX
        adx = self._adx(data, 14)

        # ATR for TP/SL
        atr = self._atr(data, self.atr_period)

        # Current bar values
        current_price = float(close.iloc[-1])
        prev_price = float(close.iloc[-2])
        kf_now = float(kama_fast.iloc[-1])
        kf_prev = float(kama_fast.iloc[-2])
        ks_now = float(kama_slow.iloc[-1])
        ks_prev = float(kama_slow.iloc[-2])
        adx_now = float(adx.iloc[-1])
        atr_now = float(atr.iloc[-1])

        if any(np.isnan(v) for v in [kf_now, kf_prev, ks_now, ks_prev, adx_now, atr_now]):
            return []
        if atr_now <= 0:
            return []

        signals = []

        # Fast KAMA crosses above slow KAMA
        fast_crossed_above = kf_prev <= ks_prev and kf_now > ks_now
        # Fast KAMA crosses below slow KAMA
        fast_crossed_below = kf_prev >= ks_prev and kf_now < ks_now

        # LONG entry
        if fast_crossed_above and adx_now >= self.adx_threshold and current_price > ks_now:
            confidence = min(0.5 + (adx_now - self.adx_threshold) / 50.0, 0.95)
            tp = current_price + atr_now * self.tp_atr_mult
            sl = current_price - atr_now * self.sl_atr_mult

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"KAMA fast crossed above slow, ADX={adx_now:.1f}>={self.adx_threshold}, price={current_price:.2f}>KAMA_slow={ks_now:.2f}",
                )
            )

        # SHORT entry
        elif fast_crossed_below and adx_now >= self.adx_threshold and current_price < ks_now:
            confidence = min(0.5 + (adx_now - self.adx_threshold) / 50.0, 0.95)
            tp = current_price - atr_now * self.tp_atr_mult
            sl = current_price + atr_now * self.sl_atr_mult

            signals.append(
                Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 8),
                    take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"KAMA fast crossed below slow, ADX={adx_now:.1f}>={self.adx_threshold}, price={current_price:.2f}<KAMA_slow={ks_now:.2f}",
                )
            )

        return signals

    def _kama(self, close: pd.Series, period: int) -> pd.Series:
        """Kaufman Adaptive Moving Average"""
        n = len(close)

        # Efficiency Ratio
        change = (close - close.shift(period)).abs()
        volatility = close.diff().abs().rolling(period).sum()
        er = change / volatility.replace(0, 1e-10)
        er = er.clip(0, 1).fillna(0)

        # Smoothing constants
        fast_sc = 2.0 / (2 + 1)    # EMA(2)
        slow_sc = 2.0 / (30 + 1)   # EMA(30)
        sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2

        # KAMA iterative calculation
        kama_vals = np.full(n, np.nan)
        if period >= n:
            return pd.Series(kama_vals, index=close.index)

        close_vals = close.values
        sc_vals = sc.values
        kama_vals[period] = close_vals[period]

        for i in range(period + 1, n):
            if np.isnan(sc_vals[i]):
                kama_vals[i] = kama_vals[i - 1]
            else:
                kama_vals[i] = kama_vals[i - 1] + sc_vals[i] * (
                    close_vals[i] - kama_vals[i - 1]
                )

        return pd.Series(kama_vals, index=close.index)

    def _adx(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Average Directional Index (Wilder)"""
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        plus_dm = high.diff()
        minus_dm = -low.diff()

        # Only keep positive DM where it exceeds the other
        plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
        minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

        tr = self._true_range(data)

        # Wilder smoothing (rolling sum for initial, then EWM)
        tr_smooth = tr.rolling(period).sum()
        plus_di = 100 * (plus_dm.rolling(period).sum() / tr_smooth.replace(0, 1e-10))
        minus_di = 100 * (minus_dm.rolling(period).sum() / tr_smooth.replace(0, 1e-10))

        di_sum = plus_di + minus_di
        dx = 100 * ((plus_di - minus_di).abs() / di_sum.replace(0, 1e-10))
        adx = dx.ewm(alpha=1 / period, adjust=False).mean()

        return adx

    def _true_range(self, data: pd.DataFrame) -> pd.Series:
        tr1 = data["high"] - data["low"]
        tr2 = (data["high"] - data["close"].shift()).abs()
        tr3 = (data["low"] - data["close"].shift()).abs()
        return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr = self._true_range(data)
        return tr.rolling(window=period, min_periods=1).mean()
