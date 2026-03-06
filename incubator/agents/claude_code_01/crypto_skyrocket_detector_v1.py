"""Crypto Skyrocket Detector v1 - 11 strategies for detecting imminent pumps.

Identifies coins about to pump within 1h or 24h using volume, momentum,
squeeze, order flow, and composite scoring approaches.

Strategies:
  1h (imminent pumps):
    1. SkyrocketVolumeSurge1h        - Volume spike > 3x + RSI rising from <50
    2. SkyrocketMomentumIgnition1h   - 3 green candles + increasing vol + MACD pos
    3. SkyrocketSqueezeBreak1h       - BB squeeze breakout + volume
    4. SkyrocketOrderFlowProxy1h     - Large body candle + vol spike + close near high
    5. SkyrocketAcceleration1h       - Price velocity accelerating + volume rising

  24h (multi-hour pumps):
    6. SkyrocketBreakoutAccum24h     - Breakout above 20-period high + volume accum
    7. SkyrocketTrendIgnition24h     - EMA cross + ADX > 25 + volume
    8. SkyrocketVolumeProfile24h     - Above VWAP + volume profile accumulation
    9. SkyrocketMomentumStack24h     - RSI + MACD + full EMA stack alignment

  Composite:
    10. SkyrocketComposite1h         - 0-10 score from 1h sub-signals, BUY >= 6
    11. SkyrocketComposite24h        - 0-10 score from 24h sub-signals, BUY >= 6

Dependencies: numpy, pandas only.
"""

import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass, field


@dataclass
class Signal:
    symbol: str
    direction: str          # "BUY" or "SELL"
    entry_price: float
    take_profit: float
    stop_loss: float
    confidence: float       # 0.0 to 1.0
    strategy_name: str
    metadata: Dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window).mean()


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, 1e-10)
    return 100 - 100 / (1 + rs)


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _macd(close: pd.Series, fast=12, slow=26, signal=9):
    ema_fast = _ema(close, fast)
    ema_slow = _ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = _ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def _bollinger_bands(close: pd.Series, period=20, std_mult=2.0):
    mid = _sma(close, period)
    std = close.rolling(period).std()
    upper = mid + std_mult * std
    lower = mid - std_mult * std
    width = (upper - lower) / mid
    return upper, mid, lower, width


def _adx(high: pd.Series, low: pd.Series, close: pd.Series, period=14) -> pd.Series:
    plus_dm = high.diff().clip(lower=0)
    minus_dm = (-low.diff()).clip(lower=0)
    # Only keep the larger
    plus_dm[plus_dm < minus_dm] = 0
    minus_dm[minus_dm < plus_dm] = 0
    atr_vals = _atr(high, low, close, period)
    plus_di = 100 * _ema(plus_dm, period) / atr_vals.replace(0, 1e-10)
    minus_di = 100 * _ema(minus_dm, period) / atr_vals.replace(0, 1e-10)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, 1e-10)
    adx_val = _ema(dx, period)
    return adx_val


def _vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period=20) -> pd.Series:
    typical = (high + low + close) / 3
    cum_tp_vol = (typical * volume).rolling(period).sum()
    cum_vol = volume.rolling(period).sum()
    return cum_tp_vol / cum_vol.replace(0, 1e-10)


# ---------------------------------------------------------------------------
# 1h STRATEGIES
# ---------------------------------------------------------------------------

class SkyrocketVolumeSurge1hStrategy:
    """Volume spike > 3x avg + price starting to move up + RSI rising from below 50."""

    NAME = "SkyrocketVolumeSurge1h"
    VERSION = "1.0"

    def __init__(self, vol_mult=3.0, rsi_threshold=50, tp_atr=1.75, sl_atr=0.6):
        self.vol_mult = vol_mult
        self.rsi_threshold = rsi_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 30:
            return []
        df = data.copy()
        df['vol_avg'] = _sma(df['volume'], 20)
        df['rsi'] = _rsi(df['close'], 14)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        row = df.iloc[i]

        if pd.isna(row['vol_avg']) or pd.isna(row['rsi']) or pd.isna(row['atr']):
            return []

        vol_ratio = row['volume'] / max(row['vol_avg'], 1e-10)
        rsi_now = row['rsi']
        rsi_prev = df['rsi'].iloc[i - 1] if i > 0 else rsi_now
        price_up = row['close'] > row['open']
        rsi_rising = rsi_now > rsi_prev and rsi_now < self.rsi_threshold + 20

        if vol_ratio >= self.vol_mult and price_up and rsi_rising and rsi_prev < self.rsi_threshold:
            conf = min(0.4 + (vol_ratio - self.vol_mult) * 0.1 + (rsi_now - 30) * 0.005, 0.95)
            atr_val = max(row['atr'], row['close'] * 0.001)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"vol_ratio": round(vol_ratio, 2), "rsi": round(rsi_now, 1)}
            )]
        return []


class SkyrocketMomentumIgnition1hStrategy:
    """3 consecutive green candles with increasing volume + close above EMA(9) + MACD hist positive."""

    NAME = "SkyrocketMomentumIgnition1h"
    VERSION = "1.0"

    def __init__(self, tp_atr=2.0, sl_atr=0.65):
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 30:
            return []
        df = data.copy()
        df['ema9'] = _ema(df['close'], 9)
        _, _, df['macd_hist'] = _macd(df['close'])
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        if i < 3:
            return []

        # 3 consecutive green candles
        greens = all(df['close'].iloc[i - j] > df['open'].iloc[i - j] for j in range(3))
        # Increasing volume
        inc_vol = (df['volume'].iloc[i] > df['volume'].iloc[i - 1] > df['volume'].iloc[i - 2])
        # Close above EMA(9)
        above_ema = df['close'].iloc[i] > df['ema9'].iloc[i]
        # MACD histogram positive
        macd_pos = df['macd_hist'].iloc[i] > 0

        if greens and inc_vol and above_ema and macd_pos:
            atr_val = max(df['atr'].iloc[i], df['close'].iloc[i] * 0.001)
            vol_growth = df['volume'].iloc[i] / max(df['volume'].iloc[i - 2], 1e-10)
            conf = min(0.5 + (vol_growth - 1) * 0.1 + (0.1 if df['macd_hist'].iloc[i] > df['macd_hist'].iloc[i - 1] else 0), 0.95)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=df['close'].iloc[i],
                take_profit=df['close'].iloc[i] + self.tp_atr * atr_val,
                stop_loss=df['close'].iloc[i] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"consecutive_green": 3, "vol_growth": round(vol_growth, 2), "macd_hist": round(df['macd_hist'].iloc[i], 4)}
            )]
        return []


class SkyrocketSqueezeBreak1hStrategy:
    """BB width at 20-period low (squeeze) + breakout above upper band + volume > 2x avg."""

    NAME = "SkyrocketSqueezeBreak1h"
    VERSION = "1.0"

    def __init__(self, vol_mult=2.0, tp_atr=1.5, sl_atr=0.5):
        self.vol_mult = vol_mult
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 40:
            return []
        df = data.copy()
        upper, mid, lower, width = _bollinger_bands(df['close'], 20, 2.0)
        df['bb_upper'] = upper
        df['bb_width'] = width
        df['bb_width_min20'] = df['bb_width'].rolling(20).min()
        df['vol_avg'] = _sma(df['volume'], 20)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        row = df.iloc[i]

        if pd.isna(row['bb_width']) or pd.isna(row['vol_avg']) or pd.isna(row['atr']):
            return []

        # Squeeze: current width near 20-bar low (within 10%)
        squeeze = row['bb_width'] <= row['bb_width_min20'] * 1.1 if not pd.isna(row['bb_width_min20']) else False
        # Breakout above upper band
        breakout = row['close'] > row['bb_upper']
        # Volume > 2x avg
        vol_ok = row['volume'] > self.vol_mult * row['vol_avg']

        # Also check previous bar was in squeeze (width was tight)
        if i > 0 and not pd.isna(df['bb_width'].iloc[i - 1]):
            prev_squeeze = df['bb_width'].iloc[i - 1] <= df['bb_width_min20'] * 1.15 if not pd.isna(row['bb_width_min20']) else False
        else:
            prev_squeeze = False

        if (squeeze or prev_squeeze) and breakout and vol_ok:
            atr_val = max(row['atr'], row['close'] * 0.001)
            vol_ratio = row['volume'] / max(row['vol_avg'], 1e-10)
            conf = min(0.55 + (vol_ratio - self.vol_mult) * 0.05, 0.90)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"bb_width": round(row['bb_width'], 4), "vol_ratio": round(vol_ratio, 2), "squeeze": True}
            )]
        return []


class SkyrocketOrderFlowProxy1hStrategy:
    """Large body candle (>80% range) + volume > 2.5x avg + close near high (buying pressure)."""

    NAME = "SkyrocketOrderFlowProxy1h"
    VERSION = "1.0"

    def __init__(self, body_pct=0.80, vol_mult=2.5, close_near_high_pct=0.85, tp_atr=1.75, sl_atr=0.55):
        self.body_pct = body_pct
        self.vol_mult = vol_mult
        self.close_near_high_pct = close_near_high_pct
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 25:
            return []
        df = data.copy()
        df['vol_avg'] = _sma(df['volume'], 20)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        row = df.iloc[i]

        if pd.isna(row['vol_avg']) or pd.isna(row['atr']):
            return []

        bar_range = row['high'] - row['low']
        if bar_range <= 0:
            return []

        body = abs(row['close'] - row['open'])
        body_ratio = body / bar_range
        # Close near high: (close - low) / range
        close_position = (row['close'] - row['low']) / bar_range
        vol_ratio = row['volume'] / max(row['vol_avg'], 1e-10)
        is_green = row['close'] > row['open']

        if body_ratio >= self.body_pct and vol_ratio >= self.vol_mult and close_position >= self.close_near_high_pct and is_green:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.5 + body_ratio * 0.2 + (vol_ratio - 2) * 0.05, 0.92)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"body_ratio": round(body_ratio, 3), "close_position": round(close_position, 3), "vol_ratio": round(vol_ratio, 2)}
            )]
        return []


class SkyrocketAcceleration1hStrategy:
    """Price velocity accelerating + volume rising."""

    NAME = "SkyrocketAcceleration1h"
    VERSION = "1.0"

    def __init__(self, vel_threshold=0.01, tp_atr=2.0, sl_atr=0.75):
        self.vel_threshold = vel_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 30:
            return []
        df = data.copy()
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)
        df['vol_avg'] = _sma(df['volume'], 20)

        i = len(df) - 1
        if i < 6:
            return []

        row = df.iloc[i]
        if pd.isna(row['atr']):
            return []

        # Velocity = (close - close[3]) / close[3]
        close_now = df['close'].iloc[i]
        close_3ago = df['close'].iloc[i - 3]
        close_6ago = df['close'].iloc[i - 6]

        if close_3ago <= 0 or close_6ago <= 0:
            return []

        velocity_now = (close_now - close_3ago) / close_3ago
        velocity_prev = (close_3ago - close_6ago) / close_6ago

        # Acceleration: velocity is increasing
        acceleration = velocity_now - velocity_prev
        # Volume rising
        vol_rising = df['volume'].iloc[i] > df['volume'].iloc[i - 1] and df['volume'].iloc[i] > df['volume'].iloc[i - 2]

        if velocity_now > self.vel_threshold and acceleration > 0 and vol_rising:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.45 + velocity_now * 5 + acceleration * 10, 0.90)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"velocity": round(velocity_now, 4), "acceleration": round(acceleration, 4), "vol_rising": True}
            )]
        return []


# ---------------------------------------------------------------------------
# 24h STRATEGIES
# ---------------------------------------------------------------------------

class SkyrocketBreakoutAccum24hStrategy:
    """Price above 20-period high + accumulated vol last 5 bars > 2x avg + RSI 60-80."""

    NAME = "SkyrocketBreakoutAccum24h"
    VERSION = "1.0"

    def __init__(self, vol_mult=2.0, rsi_low=60, rsi_high=80, tp_atr=3.0, sl_atr=1.2):
        self.vol_mult = vol_mult
        self.rsi_low = rsi_low
        self.rsi_high = rsi_high
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 30:
            return []
        df = data.copy()
        df['high_20'] = df['high'].rolling(20).max()
        df['vol_avg'] = _sma(df['volume'], 20)
        df['rsi'] = _rsi(df['close'], 14)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        if i < 5:
            return []
        row = df.iloc[i]

        if pd.isna(row['high_20']) or pd.isna(row['rsi']) or pd.isna(row['atr']):
            return []

        # Breakout: close above 20-period high (excluding current bar)
        prev_high_20 = df['high'].iloc[max(0, i - 20):i].max()
        breakout = row['close'] > prev_high_20

        # Accumulated volume
        vol_last5 = df['volume'].iloc[i - 4:i + 1].mean()
        vol_ratio = vol_last5 / max(row['vol_avg'], 1e-10)

        # RSI room to run
        rsi_ok = self.rsi_low <= row['rsi'] <= self.rsi_high

        if breakout and vol_ratio >= self.vol_mult and rsi_ok:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.5 + (vol_ratio - self.vol_mult) * 0.1 + (row['rsi'] - 50) * 0.005, 0.90)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"breakout_above": round(prev_high_20, 2), "vol_ratio_5bar": round(vol_ratio, 2), "rsi": round(row['rsi'], 1)}
            )]
        return []


class SkyrocketTrendIgnition24hStrategy:
    """EMA(9) crosses above EMA(21) + ADX > 25 + volume above avg."""

    NAME = "SkyrocketTrendIgnition24h"
    VERSION = "1.0"

    def __init__(self, adx_threshold=25, tp_atr=2.5, sl_atr=1.0):
        self.adx_threshold = adx_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 40:
            return []
        df = data.copy()
        df['ema9'] = _ema(df['close'], 9)
        df['ema21'] = _ema(df['close'], 21)
        df['adx'] = _adx(df['high'], df['low'], df['close'], 14)
        df['vol_avg'] = _sma(df['volume'], 20)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        if i < 1:
            return []
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        if pd.isna(row['adx']) or pd.isna(row['atr']):
            return []

        # EMA crossover
        cross = row['ema9'] > row['ema21'] and prev['ema9'] <= prev['ema21']
        # ADX trending
        adx_ok = row['adx'] > self.adx_threshold
        # Volume above average
        vol_ok = row['volume'] > row['vol_avg'] if not pd.isna(row['vol_avg']) else False

        if cross and adx_ok and vol_ok:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.5 + (row['adx'] - 25) * 0.01, 0.85)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"adx": round(row['adx'], 1), "ema_cross": True}
            )]
        return []


class SkyrocketVolumeProfile24hStrategy:
    """Close above VWAP(20) + volume profile accumulation + price > SMA(50)."""

    NAME = "SkyrocketVolumeProfile24h"
    VERSION = "1.0"

    def __init__(self, tp_atr=3.0, sl_atr=1.2):
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 55:
            return []
        df = data.copy()
        df['vwap'] = _vwap(df['high'], df['low'], df['close'], df['volume'], 20)
        df['sma50'] = _sma(df['close'], 50)
        df['vol_avg'] = _sma(df['volume'], 20)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        if i < 10:
            return []
        row = df.iloc[i]

        if pd.isna(row['vwap']) or pd.isna(row['sma50']) or pd.isna(row['atr']):
            return []

        # Close above VWAP
        above_vwap = row['close'] > row['vwap']
        # Volume profile: last 5 bars avg vol > prev 5 bars
        if i >= 10:
            vol_recent = df['volume'].iloc[i - 4:i + 1].mean()
            vol_prior = df['volume'].iloc[i - 9:i - 4].mean()
            vol_accum = vol_recent > vol_prior
        else:
            vol_accum = False
        # Price > SMA(50)
        above_sma50 = row['close'] > row['sma50']

        if above_vwap and vol_accum and above_sma50:
            atr_val = max(row['atr'], row['close'] * 0.001)
            vol_ratio = vol_recent / max(vol_prior, 1e-10)
            conf = min(0.5 + (vol_ratio - 1) * 0.15, 0.88)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"above_vwap": True, "vol_ratio_5v5": round(vol_ratio, 2), "above_sma50": True}
            )]
        return []


class SkyrocketMomentumStack24hStrategy:
    """RSI > 60 + MACD > signal + close > EMA(9) > EMA(21) > EMA(50) + volume > avg."""

    NAME = "SkyrocketMomentumStack24h"
    VERSION = "1.0"

    def __init__(self, rsi_threshold=60, tp_atr=3.5, sl_atr=1.5):
        self.rsi_threshold = rsi_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 55:
            return []
        df = data.copy()
        df['ema9'] = _ema(df['close'], 9)
        df['ema21'] = _ema(df['close'], 21)
        df['ema50'] = _ema(df['close'], 50)
        df['rsi'] = _rsi(df['close'], 14)
        macd_line, signal_line, hist = _macd(df['close'])
        df['macd'] = macd_line
        df['macd_signal'] = signal_line
        df['vol_avg'] = _sma(df['volume'], 20)
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        row = df.iloc[i]

        if pd.isna(row['ema50']) or pd.isna(row['rsi']) or pd.isna(row['atr']):
            return []

        # Full EMA stack
        ema_stack = row['close'] > row['ema9'] > row['ema21'] > row['ema50']
        # RSI > threshold
        rsi_ok = row['rsi'] > self.rsi_threshold
        # MACD above signal
        macd_ok = row['macd'] > row['macd_signal']
        # Volume above average
        vol_ok = row['volume'] > row['vol_avg'] if not pd.isna(row['vol_avg']) else False

        if ema_stack and rsi_ok and macd_ok and vol_ok:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.55 + (row['rsi'] - 60) * 0.005, 0.90)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata={"ema_stack": True, "rsi": round(row['rsi'], 1), "macd_above_signal": True}
            )]
        return []


# ---------------------------------------------------------------------------
# COMPOSITE STRATEGIES
# ---------------------------------------------------------------------------

class SkyrocketComposite1hStrategy:
    """Composite 0-10 score from multiple 1h sub-signals. BUY if score >= threshold."""

    NAME = "SkyrocketComposite1h"
    VERSION = "1.0"

    def __init__(self, score_threshold=6, tp_atr=1.75, sl_atr=0.6):
        self.score_threshold = score_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 40:
            return []
        df = data.copy()
        df['vol_avg'] = _sma(df['volume'], 20)
        df['rsi'] = _rsi(df['close'], 14)
        _, _, df['macd_hist'] = _macd(df['close'])
        upper, mid, lower, width = _bollinger_bands(df['close'], 20, 2.0)
        df['bb_width'] = width
        df['bb_width_min20'] = df['bb_width'].rolling(20).min()
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        if i < 6:
            return []
        row = df.iloc[i]

        if pd.isna(row['vol_avg']) or pd.isna(row['rsi']) or pd.isna(row['atr']):
            return []

        score = 0
        details = {}

        # 1. Volume surge > 2x (+2)
        vol_ratio = row['volume'] / max(row['vol_avg'], 1e-10)
        if vol_ratio >= 2.0:
            score += 2
            details['vol_surge'] = round(vol_ratio, 2)

        # 2. Momentum: 3 consecutive green candles (+2)
        if all(df['close'].iloc[i - j] > df['open'].iloc[i - j] for j in range(3)):
            score += 2
            details['3_green'] = True

        # 3. BB squeeze (+1)
        if not pd.isna(row['bb_width_min20']) and row['bb_width'] <= row['bb_width_min20'] * 1.15:
            score += 1
            details['squeeze'] = True

        # 4. RSI rising (+1)
        if i > 0 and row['rsi'] > df['rsi'].iloc[i - 1] and row['rsi'] < 75:
            score += 1
            details['rsi_rising'] = True

        # 5. MACD histogram positive (+1)
        if not pd.isna(row['macd_hist']) and row['macd_hist'] > 0:
            score += 1
            details['macd_pos'] = True

        # 6. Body ratio > 70% (+1)
        bar_range = row['high'] - row['low']
        if bar_range > 0:
            body_ratio = abs(row['close'] - row['open']) / bar_range
            if body_ratio > 0.70:
                score += 1
                details['body_ratio'] = round(body_ratio, 3)

        # 7. Close near high (top 15% of range) (+1)
        if bar_range > 0:
            close_pos = (row['close'] - row['low']) / bar_range
            if close_pos > 0.85:
                score += 1
                details['close_near_high'] = round(close_pos, 3)

        # 8. Acceleration (+1)
        if i >= 6:
            close_now = df['close'].iloc[i]
            close_3 = df['close'].iloc[i - 3]
            close_6 = df['close'].iloc[i - 6]
            if close_3 > 0 and close_6 > 0:
                vel_now = (close_now - close_3) / close_3
                vel_prev = (close_3 - close_6) / close_6
                if vel_now > vel_prev and vel_now > 0:
                    score += 1
                    details['acceleration'] = True

        details['total_score'] = score

        if score >= self.score_threshold:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.4 + score * 0.06, 0.95)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata=details
            )]
        return []


class SkyrocketComposite24hStrategy:
    """Composite 0-10 score from multiple 24h sub-signals. BUY if score >= threshold."""

    NAME = "SkyrocketComposite24h"
    VERSION = "1.0"

    def __init__(self, score_threshold=6, tp_atr=3.0, sl_atr=1.2):
        self.score_threshold = score_threshold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if len(data) < 55:
            return []
        df = data.copy()
        df['ema9'] = _ema(df['close'], 9)
        df['ema21'] = _ema(df['close'], 21)
        df['ema50'] = _ema(df['close'], 50)
        df['sma50'] = _sma(df['close'], 50)
        df['rsi'] = _rsi(df['close'], 14)
        df['adx'] = _adx(df['high'], df['low'], df['close'], 14)
        macd_line, signal_line, hist = _macd(df['close'])
        df['macd'] = macd_line
        df['macd_signal'] = signal_line
        df['vwap'] = _vwap(df['high'], df['low'], df['close'], df['volume'], 20)
        df['vol_avg'] = _sma(df['volume'], 20)
        df['high_20'] = df['high'].rolling(20).max()
        df['atr'] = _atr(df['high'], df['low'], df['close'], 14)

        i = len(df) - 1
        row = df.iloc[i]

        if pd.isna(row['ema50']) or pd.isna(row['rsi']) or pd.isna(row['atr']):
            return []

        score = 0
        details = {}

        # 1. Breakout above 20-period high (+2)
        if i >= 20:
            prev_high = df['high'].iloc[i - 20:i].max()
            if row['close'] > prev_high:
                score += 2
                details['breakout'] = True

        # 2. EMA stack aligned: close > ema9 > ema21 > ema50 (+2)
        if row['close'] > row['ema9'] > row['ema21'] > row['ema50']:
            score += 2
            details['ema_stack'] = True

        # 3. ADX > 25 (+1)
        if not pd.isna(row['adx']) and row['adx'] > 25:
            score += 1
            details['adx_trending'] = round(row['adx'], 1)

        # 4. Above VWAP (+1)
        if not pd.isna(row['vwap']) and row['close'] > row['vwap']:
            score += 1
            details['above_vwap'] = True

        # 5. Volume rising (last 5 > prev 5 avg) (+1)
        if i >= 10 and not pd.isna(row['vol_avg']):
            vol_recent = df['volume'].iloc[i - 4:i + 1].mean()
            vol_prior = df['volume'].iloc[i - 9:i - 4].mean()
            if vol_prior > 0 and vol_recent > vol_prior:
                score += 1
                details['vol_rising'] = round(vol_recent / vol_prior, 2)

        # 6. RSI 60-80 (room to run) (+1)
        if 60 <= row['rsi'] <= 80:
            score += 1
            details['rsi_zone'] = round(row['rsi'], 1)

        # 7. MACD above signal (+1)
        if not pd.isna(row['macd']) and not pd.isna(row['macd_signal']) and row['macd'] > row['macd_signal']:
            score += 1
            details['macd_pos'] = True

        # 8. Above SMA(50) (+1)
        if not pd.isna(row['sma50']) and row['close'] > row['sma50']:
            score += 1
            details['above_sma50'] = True

        details['total_score'] = score

        if score >= self.score_threshold:
            atr_val = max(row['atr'], row['close'] * 0.001)
            conf = min(0.4 + score * 0.06, 0.95)
            return [Signal(
                symbol=symbol, direction="BUY",
                entry_price=row['close'],
                take_profit=row['close'] + self.tp_atr * atr_val,
                stop_loss=row['close'] - self.sl_atr * atr_val,
                confidence=round(conf, 3),
                strategy_name=self.NAME,
                metadata=details
            )]
        return []


# ---------------------------------------------------------------------------
# Registry for external use
# ---------------------------------------------------------------------------

ALL_STRATEGIES = {
    # 1h strategies
    "SkyrocketVolumeSurge1h": {"class": SkyrocketVolumeSurge1hStrategy, "horizon": "1h"},
    "SkyrocketMomentumIgnition1h": {"class": SkyrocketMomentumIgnition1hStrategy, "horizon": "1h"},
    "SkyrocketSqueezeBreak1h": {"class": SkyrocketSqueezeBreak1hStrategy, "horizon": "1h"},
    "SkyrocketOrderFlowProxy1h": {"class": SkyrocketOrderFlowProxy1hStrategy, "horizon": "1h"},
    "SkyrocketAcceleration1h": {"class": SkyrocketAcceleration1hStrategy, "horizon": "1h"},
    # 24h strategies
    "SkyrocketBreakoutAccum24h": {"class": SkyrocketBreakoutAccum24hStrategy, "horizon": "24h"},
    "SkyrocketTrendIgnition24h": {"class": SkyrocketTrendIgnition24hStrategy, "horizon": "24h"},
    "SkyrocketVolumeProfile24h": {"class": SkyrocketVolumeProfile24hStrategy, "horizon": "24h"},
    "SkyrocketMomentumStack24h": {"class": SkyrocketMomentumStack24hStrategy, "horizon": "24h"},
    # Composite strategies
    "SkyrocketComposite1h": {"class": SkyrocketComposite1hStrategy, "horizon": "1h"},
    "SkyrocketComposite24h": {"class": SkyrocketComposite24hStrategy, "horizon": "24h"},
}


if __name__ == "__main__":
    print(f"Skyrocket Detector v1 — {len(ALL_STRATEGIES)} strategies loaded")
    for name, info in ALL_STRATEGIES.items():
        print(f"  {name} ({info['horizon']})")
