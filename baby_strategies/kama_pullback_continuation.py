"""
KAMAPullbackContinuation - Baby Strat
======================================

Created by: ChatGPT 5.2 (proposal) + Claude Opus (implementation)
Date: 2026-02-28

Strategy Logic:
- Uses Kaufman Adaptive Moving Average (KAMA) to identify trend direction
- Waits for pullback below KAMA in uptrend (or above in downtrend)
- Enters on reclaim cross back through KAMA (continuation signal)
- KAMA adapts smoothing to market efficiency: fast in trends, slow in chop

Academic Source: Perry J. Kaufman, "Smarter Trading" (1995) — Adaptive Moving Average

Entry:
  LONG: KAMA slope up (t > t-5), prior 3 bars had close <= KAMA - 0.5*ATR,
        and close crosses up through KAMA
  SHORT: symmetric (KAMA slope down, pullback above, cross down)

Exit: ATR bracket — TP=3*ATR(14), SL=2*ATR(14) from entry

Why it works:
  In trends, pullbacks are driven by temporary order-imbalance (profit-taking,
  liquidation cascades). Once transient pressure exhausts, price reverts to
  the trend path. KAMA adapts: noisy chop -> more smoothing (fewer whipsaws),
  efficient trends -> tighter tracking (faster re-engagement).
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


class KAMAPullbackContinuationStrategy:

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        # Tunable parameters (max 3)
        self.pullback_atr = self.params.get('pullback_atr', 0.5)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 2.0)
        # Fixed KAMA parameters
        self.kama_period = 10
        self.kama_fast = 2
        self.kama_slow = 30
        self.atr_period = 14
        self.slope_lookback = 5
        self.pullback_lookback = 3

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.kama_period + self.slope_lookback + self.pullback_lookback + 10
        if len(data) < min_bars:
            return []

        close = data['close'].astype(float)
        atr = self._atr(data, self.atr_period)
        kama = self._kama(close, self.kama_period, self.kama_fast, self.kama_slow)

        current_atr = atr.iloc[-1]
        current_price = close.iloc[-1]
        current_kama = kama.iloc[-1]
        prev_kama = kama.iloc[-2]
        prev_close = close.iloc[-2]

        if np.isnan(current_atr) or current_atr <= 0:
            return []
        if np.isnan(current_kama) or np.isnan(prev_kama):
            return []

        # Slope check: KAMA direction over slope_lookback bars
        slope_kama = kama.iloc[-(self.slope_lookback + 1)]
        if np.isnan(slope_kama):
            return []

        slope_up = current_kama > slope_kama
        slope_down = current_kama < slope_kama

        # Pullback threshold in price units
        pullback_amt = self.pullback_atr * current_atr

        # Check for pullback in prior N bars (excluding current bar)
        lb = self.pullback_lookback
        prior_close = close.iloc[-(lb + 1):-1]
        prior_kama = kama.iloc[-(lb + 1):-1]

        if len(prior_close) < lb or prior_kama.isna().any():
            return []

        diff_prior = prior_close.values - prior_kama.values

        # Cross detection
        crossed_up = (current_price > current_kama) and (prev_close <= prev_kama)
        crossed_down = (current_price < current_kama) and (prev_close >= prev_kama)

        had_pullback_long = np.min(diff_prior) <= -pullback_amt
        had_pullback_short = np.max(diff_prior) >= pullback_amt

        signals = []

        if slope_up and had_pullback_long and crossed_up:
            tp = current_price + self.tp_atr_mult * current_atr
            sl = current_price - self.sl_atr_mult * current_atr
            reclaim_strength = abs(current_price - current_kama) / (pullback_amt + 1e-12)
            confidence = min(0.5 + reclaim_strength * 0.3, 0.95)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"KAMA slope up ({self.slope_lookback}b), pullback >={self.pullback_atr}*ATR, reclaim cross above KAMA"
            ))

        if slope_down and had_pullback_short and crossed_down:
            tp = current_price - self.tp_atr_mult * current_atr
            sl = current_price + self.sl_atr_mult * current_atr
            reject_strength = abs(current_kama - current_price) / (pullback_amt + 1e-12)
            confidence = min(0.5 + reject_strength * 0.3, 0.95)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"KAMA slope down ({self.slope_lookback}b), pullback >={self.pullback_atr}*ATR, rejection cross below KAMA"
            ))

        return signals

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr1 = data['high'] - data['low']
        tr2 = abs(data['high'] - data['close'].shift())
        tr3 = abs(data['low'] - data['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()

    def _kama(self, price: pd.Series, period: int, fast: int, slow: int) -> pd.Series:
        """
        Kaufman's Adaptive Moving Average:
        ER = |price - price_n| / sum(|diff|, n)
        SC = [ER*(fastSC - slowSC) + slowSC]^2
        KAMA_t = KAMA_{t-1} + SC_t * (price_t - KAMA_{t-1})
        """
        p = price.values.astype(float)
        n = len(p)
        kama_arr = np.full(n, np.nan)

        if n < period + 1:
            return pd.Series(kama_arr, index=price.index)

        fast_sc = 2.0 / (fast + 1.0)
        slow_sc = 2.0 / (slow + 1.0)

        # Seed KAMA with SMA of first `period` values
        sma_seed = np.mean(p[:period])
        kama_arr[period - 1] = sma_seed

        for i in range(period, n):
            # Efficiency Ratio
            change = abs(p[i] - p[i - period])
            volatility = np.sum(np.abs(np.diff(p[i - period:i + 1])))
            if volatility == 0:
                er = 0.0
            else:
                er = change / volatility

            # Smoothing Constant
            sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2

            # KAMA update
            kama_arr[i] = kama_arr[i - 1] + sc * (p[i] - kama_arr[i - 1])

        return pd.Series(kama_arr, index=price.index)
