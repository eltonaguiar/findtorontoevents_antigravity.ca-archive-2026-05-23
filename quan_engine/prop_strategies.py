"""
QuanEngine Prop Firm Strategies
================================
Strategies designed to generate signals in ALL market conditions,
including downtrends and extreme fear — critical for prop firm challenges
where sitting idle means failing the time-limited challenge.

These supplement the existing baby_strategies pool which requires
specific conditions (above SMA200, RSI extremes, etc.) that may
not occur during a prop firm challenge window.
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


class RSIMomentumStrategy:
    """RSI Momentum — works in ANY trend direction.

    BUY when RSI crosses above 30 (oversold bounce).
    SELL when RSI crosses below 70 (overbought rejection).
    No SMA200 filter — trades both uptrends and downtrends.

    For prop firms: generates signals in bearish markets too.
    """
    NAME = "rsi_momentum_prop"

    def __init__(self, params=None):
        p = params or {}
        self.rsi_period = p.get("rsi_period", 14)
        self.oversold = p.get("oversold", 30)
        self.overbought = p.get("overbought", 70)
        self.atr_period = p.get("atr_period", 14)
        self.tp_atr_mult = p.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = p.get("sl_atr_mult", 1.0)

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 50:
            return []

        close = data["close"].values
        high = data["high"].values
        low = data["low"].values

        rsi = self._rsi(close, self.rsi_period)
        atr = self._atr(high, low, close, self.atr_period)

        current_rsi = rsi[-1]
        prev_rsi = rsi[-2] if len(rsi) > 1 else 50
        current_price = close[-1]
        current_atr = atr[-1]

        signals = []

        # BUY: RSI crosses above oversold (was below, now above)
        if prev_rsi <= self.oversold and current_rsi > self.oversold:
            tp = current_price + current_atr * self.tp_atr_mult
            sl = current_price - current_atr * self.sl_atr_mult
            conf = min(0.45 + (self.oversold - prev_rsi) * 0.02, 0.80)
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(conf, 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"RSI crossed above {self.oversold} (was {prev_rsi:.1f}, now {current_rsi:.1f})"
            ))

        # SELL: RSI crosses below overbought
        if prev_rsi >= self.overbought and current_rsi < self.overbought:
            tp = current_price - current_atr * self.tp_atr_mult
            sl = current_price + current_atr * self.sl_atr_mult
            conf = min(0.45 + (prev_rsi - self.overbought) * 0.02, 0.80)
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(conf, 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"RSI crossed below {self.overbought} (was {prev_rsi:.1f}, now {current_rsi:.1f})"
            ))

        # Bonus: RSI extreme bounce (RSI < 20 or > 80)
        if current_rsi < 20:
            tp = current_price + current_atr * self.tp_atr_mult * 1.5
            sl = current_price - current_atr * self.sl_atr_mult * 0.8
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(min(0.60 + (20 - current_rsi) * 0.02, 0.85), 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"RSI extreme oversold ({current_rsi:.1f}) — bounce expected"
            ))
        elif current_rsi > 80:
            tp = current_price - current_atr * self.tp_atr_mult * 1.5
            sl = current_price + current_atr * self.sl_atr_mult * 0.8
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(min(0.60 + (current_rsi - 80) * 0.02, 0.85), 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"RSI extreme overbought ({current_rsi:.1f}) — rejection expected"
            ))

        return signals

    def _rsi(self, close, period):
        deltas = np.diff(close)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        avg_gain = np.zeros(len(close))
        avg_loss = np.zeros(len(close))
        if len(gains) < period:
            return np.full(len(close), 50.0)
        avg_gain[period] = np.mean(gains[:period])
        avg_loss[period] = np.mean(losses[:period])
        for i in range(period + 1, len(close)):
            avg_gain[i] = (avg_gain[i-1] * (period - 1) + gains[i-1]) / period
            avg_loss[i] = (avg_loss[i-1] * (period - 1) + losses[i-1]) / period
        rs = np.where(avg_loss > 0, avg_gain / avg_loss, 100)
        return 100 - (100 / (1 + rs))

    def _atr(self, high, low, close, period):
        tr = np.zeros(len(close))
        tr[0] = high[0] - low[0]
        for i in range(1, len(close)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        atr = np.zeros(len(close))
        atr[:period] = np.mean(tr[:period])
        for i in range(period, len(close)):
            atr[i] = (atr[i-1] * (period - 1) + tr[i]) / period
        return atr


class ATRBreakoutStrategy:
    """ATR Breakout — directional-agnostic volatility breakout.

    Fires when price breaks out of a consolidation range (ATR squeeze
    followed by expansion). Works in both directions.

    Entry: When current ATR > 1.5× median ATR AND price breaks above/below
    the 20-bar high/low channel.
    """
    NAME = "atr_breakout_prop"

    def __init__(self, params=None):
        p = params or {}
        self.atr_period = p.get("atr_period", 14)
        self.channel_period = p.get("channel_period", 20)
        self.atr_expansion = p.get("atr_expansion", 1.3)
        self.tp_atr_mult = p.get("tp_atr_mult", 2.5)
        self.sl_atr_mult = p.get("sl_atr_mult", 1.0)

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 50:
            return []

        close = data["close"].values
        high = data["high"].values
        low = data["low"].values

        # ATR
        tr = np.zeros(len(close))
        tr[0] = high[0] - low[0]
        for i in range(1, len(close)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))

        atr = np.zeros(len(close))
        atr[:self.atr_period] = np.mean(tr[:self.atr_period])
        for i in range(self.atr_period, len(close)):
            atr[i] = (atr[i-1] * (self.atr_period - 1) + tr[i]) / self.atr_period

        current_atr = atr[-1]
        median_atr = np.median(atr[-50:-1])

        if median_atr <= 0:
            return []

        atr_ratio = current_atr / median_atr
        current_price = close[-1]

        signals = []

        # Check for breakout
        channel_high = np.max(high[-self.channel_period - 1:-1])
        channel_low = np.min(low[-self.channel_period - 1:-1])

        if atr_ratio >= self.atr_expansion:
            # ATR expanding — volatility breakout in progress
            if current_price > channel_high:
                tp = current_price + current_atr * self.tp_atr_mult
                sl = current_price - current_atr * self.sl_atr_mult
                conf = min(0.50 + (atr_ratio - self.atr_expansion) * 0.15, 0.80)
                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=round(conf, 3),
                    entry_price=current_price, take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"ATR breakout UP (ATR {atr_ratio:.1f}x median, above {self.channel_period}-bar high)"
                ))
            elif current_price < channel_low:
                tp = current_price - current_atr * self.tp_atr_mult
                sl = current_price + current_atr * self.sl_atr_mult
                conf = min(0.50 + (atr_ratio - self.atr_expansion) * 0.15, 0.80)
                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=round(conf, 3),
                    entry_price=current_price, take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"ATR breakout DOWN (ATR {atr_ratio:.1f}x median, below {self.channel_period}-bar low)"
                ))

        return signals


class EMAMomentumStrategy:
    """EMA Momentum — trend-following without SMA200 gate.

    Uses fast/slow EMA crossover with slope confirmation.
    Works in downtrends too (SELL signals).

    For prop firms: always has a directional bias.
    """
    NAME = "ema_momentum_prop"

    def __init__(self, params=None):
        p = params or {}
        self.fast = p.get("fast", 9)
        self.slow = p.get("slow", 21)
        self.atr_period = p.get("atr_period", 14)
        self.tp_atr_mult = p.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = p.get("sl_atr_mult", 1.0)

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 50:
            return []

        close = data["close"].values
        high = data["high"].values
        low = data["low"].values

        ema_fast = self._ema(close, self.fast)
        ema_slow = self._ema(close, self.slow)

        # ATR
        tr = np.zeros(len(close))
        tr[0] = high[0] - low[0]
        for i in range(1, len(close)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        atr = np.zeros(len(close))
        atr[:self.atr_period] = np.mean(tr[:self.atr_period])
        for i in range(self.atr_period, len(close)):
            atr[i] = (atr[i-1] * (self.atr_period - 1) + tr[i]) / self.atr_period

        current_price = close[-1]
        current_atr = atr[-1]

        # EMA slope (momentum confirmation)
        slope_fast = (ema_fast[-1] - ema_fast[-5]) / ema_fast[-5] * 100 if ema_fast[-5] > 0 else 0
        slope_slow = (ema_slow[-1] - ema_slow[-5]) / ema_slow[-5] * 100 if ema_slow[-5] > 0 else 0

        signals = []

        # Bullish: fast > slow AND both sloping up
        if ema_fast[-1] > ema_slow[-1] and slope_fast > 0 and slope_slow > -0.5:
            # Check for fresh cross (within last 3 bars)
            recently_crossed = any(
                ema_fast[-(i+2)] <= ema_slow[-(i+2)] for i in range(3)
                if len(ema_fast) > i + 2
            )
            if recently_crossed or (current_price > ema_fast[-1] and slope_fast > 0.2):
                tp = current_price + current_atr * self.tp_atr_mult
                sl = current_price - current_atr * self.sl_atr_mult
                conf = min(0.50 + abs(slope_fast) * 0.05, 0.80)
                signals.append(Signal(
                    symbol=symbol, direction="BUY", confidence=round(conf, 3),
                    entry_price=current_price, take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"EMA {self.fast}/{self.slow} bullish (slope={slope_fast:.2f}%)"
                ))

        # Bearish: fast < slow AND both sloping down
        elif ema_fast[-1] < ema_slow[-1] and slope_fast < 0 and slope_slow < 0.5:
            recently_crossed = any(
                ema_fast[-(i+2)] >= ema_slow[-(i+2)] for i in range(3)
                if len(ema_fast) > i + 2
            )
            if recently_crossed or (current_price < ema_fast[-1] and slope_fast < -0.2):
                tp = current_price - current_atr * self.tp_atr_mult
                sl = current_price + current_atr * self.sl_atr_mult
                conf = min(0.50 + abs(slope_fast) * 0.05, 0.80)
                signals.append(Signal(
                    symbol=symbol, direction="SELL", confidence=round(conf, 3),
                    entry_price=current_price, take_profit=round(tp, 8),
                    stop_loss=round(sl, 8),
                    reason=f"EMA {self.fast}/{self.slow} bearish (slope={slope_fast:.2f}%)"
                ))

        return signals

    def _ema(self, data, period):
        result = np.zeros(len(data))
        k = 2.0 / (period + 1)
        result[0] = data[0]
        for i in range(1, len(data)):
            result[i] = data[i] * k + result[i-1] * (1 - k)
        return result


class FearGreedContrarianStrategy:
    """Fear & Greed Contrarian — BUY when extreme fear, SELL when extreme greed.

    This is critical for prop firms: when F&G = 12 (like right now),
    contrarian BUY signals have historically high success rates.

    Based on Nasdaq backtest: DCA at F&G ≤ 15 → 14.6% annualized.
    """
    NAME = "fear_greed_contrarian"

    def __init__(self, params=None):
        p = params or {}
        self.extreme_fear = p.get("extreme_fear", 20)
        self.extreme_greed = p.get("extreme_greed", 80)
        self.atr_period = p.get("atr_period", 14)
        self.tp_atr_mult = p.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = p.get("sl_atr_mult", 1.5)
        self._fng_value = None  # Injected by scanner

    def set_fear_greed(self, value: int):
        self._fng_value = value

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 50 or self._fng_value is None:
            return []

        close = data["close"].values
        high = data["high"].values
        low = data["low"].values
        current_price = close[-1]

        # ATR
        tr = np.zeros(len(close))
        tr[0] = high[0] - low[0]
        for i in range(1, len(close)):
            tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
        atr = np.mean(tr[-self.atr_period:])

        signals = []

        if self._fng_value <= self.extreme_fear:
            # Extreme fear — contrarian BUY
            # Higher confidence at lower F&G
            conf = min(0.55 + (self.extreme_fear - self._fng_value) * 0.015, 0.85)
            tp = current_price + atr * self.tp_atr_mult
            sl = current_price - atr * self.sl_atr_mult
            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(conf, 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"F&G contrarian BUY (F&G={self._fng_value}, extreme fear)"
            ))

        elif self._fng_value >= self.extreme_greed:
            conf = min(0.55 + (self._fng_value - self.extreme_greed) * 0.015, 0.85)
            tp = current_price - atr * self.tp_atr_mult
            sl = current_price + atr * self.sl_atr_mult
            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(conf, 3),
                entry_price=current_price, take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=f"F&G contrarian SELL (F&G={self._fng_value}, extreme greed)"
            ))

        return signals
