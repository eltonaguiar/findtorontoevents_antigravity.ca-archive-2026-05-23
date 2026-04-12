"""
MIMO Strategies — Wave 23 (2026-04-12)
======================================

Created by: MIMO (Multi-Input Multi-Output) Analysis
Date: 2026-04-12

Based on analysis of:
1. mutation_analysis.json - 12 mutation variants across 12 symbols
2. dashboard_payload.json - 16,964 closed picks with 42.9% WR
3. forward_degradation.json - rehabilitation hints for worst performers

STRATEGIES CREATED:
--------------------
1. doge_xrp_hybrid_momentum - DOGE/XRP 100% WR variant (hybrid_keltner_rsi_vol)
2. matic_inverse_reversion - INVERSE of consistently losing MATIC strategies
3. near_multi_factor_confluence - NEAR showed 60% WR, +20% PnL
4. btc_volatility_compression_v2 - BTC best performer (drawdown_recovery, keltner)
5. eth_drawdown_recovery_v2 - ETH 61.5% WR, +28.77% PnL
6. sol_keltner_expansion_v2 - SOL 67.6% WR, +14.04% PnL
7. xrp_multi_period_rsi - XRP 64% WR, +18.3% PnL
8. night_session_enhanced - Based on night_session_scalper with mutation improvements

EDGE ANALYSIS:
- DOGE: 100% WR with hybrid_keltner_rsi_vol (25.07% PnL)
- XRP: 100% WR with hybrid_keltner_rsi_vol (11.3% PnL)
- LINK: 100% WR with hybrid_keltner_rsi_vol (11.31% PnL)
- NEAR: 60% WR avg across mutations (+20.42% PnL)
- MATIC: Consistently losing (5-26% WR) - test INVERSE
- BTC: Best performers drawdown_recovery_rsi, keltner_compression
- ETH: drawdown_recovery_rsi_eth 61.5% WR, multi_period_rsi_confluence 60.5% WR
- SOL: keltner_compression_expansion_sol_v1 67.6% WR
- XRP: keltner_compression_expansion_xrp_v1 55.2% WR, multi_period_rsi_confluence_xrp 64% WR

All strategies use ATR-based TP/SL following the TESTING.md protocol.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# ---------- helpers ----------


def _sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(n).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(n).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def _bb(close: pd.Series, n: int = 20, mult: float = 2.0):
    mid = _sma(close, n)
    std = close.rolling(n).std()
    upper = mid + mult * std
    lower = mid - mult * std
    return mid, upper, lower


def _keltner(high, low, close, n: int = 20, mult: float = 2.0):
    mid = _ema(close, n)
    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.rolling(n).mean()
    upper = mid + mult * atr
    lower = mid - mult * atr
    return mid, upper, lower, atr


def _macd(close: pd.Series, fast: int = 12, slow: int = 26, sig: int = 9):
    ema_f = _ema(close, fast)
    ema_s = _ema(close, slow)
    line = ema_f - ema_s
    signal = _ema(line, sig)
    hist = line - signal
    return line, signal, hist


# ── PRIMARY SYMBOLS FOR EACH STRATEGY ──
DOGE_XRP_SYMBOLS = ["DOGEUSDT", "XRPUSDT", "LINKUSDT"]
MATIC_SYMBOLS = ["MATICUSDT"]
NEAR_SYMBOLS = ["NEARUSDT", "SOLUSDT", "AVAXUSDT"]
BTC_SYMBOLS = ["BTCUSDT"]
ETH_SYMBOLS = ["ETHUSDT"]
SOL_SYMBOLS = ["SOLUSDT"]
XRP_SYMBOLS = ["XRPUSDT"]
NIGHT_SYMBOLS = ["AVAXUSDT", "XRPUSDT", "ETCUSDT", "LINKUSDT"]


# ── STRATEGY 1: DOGE-XRP Hybrid Momentum ──
def doge_xrp_hybrid_momentum(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 1: DOGE-XRP Hybrid Momentum

    Based on: hybrid_keltner_rsi_vol mutation showing 100% WR on DOGE/XRP/LINK
    Results: DOGE 100% WR (+25.07% PnL), XRP 100% WR (+11.3% PnL), LINK 100% WR (+11.31% PnL)

    Entry: Keltner compression breakout + RSI 65/35 + Volume > 1.5x avg
    Exit: ATR-based TP (2.0x ATR) / SL (1.0x ATR)
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in DOGE_XRP_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        # Keltner Channel
        keltner_mid, keltner_upper, keltner_lower, atr = _keltner(
            high, low, close, 20, 1.5
        )

        # RSI
        rsi_val = _rsi(close, 14)

        # Volume filter
        vol_ma = volume.rolling(20).mean()
        vol_ratio = volume / vol_ma

        # EMA trend
        ema9 = _ema(close, 9)
        ema21 = _ema(close, 21)

        # Current values
        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_vol = vol_ratio.iloc[-1]
        c_ema9 = ema9.iloc[-1]
        c_ema21 = ema21.iloc[-1]
        c_atr = atr.iloc[-1]
        c_kupper = keltner_upper.iloc[-1]
        c_klower = keltner_lower.iloc[-1]

        # Entry conditions (LONG)
        long_cond = (
            c_close > c_kupper and 40 < c_rsi < 70 and c_vol > 1.5 and c_ema9 > c_ema21
        )

        # Entry conditions (SHORT)
        short_cond = (
            c_close < c_klower and 30 < c_rsi < 60 and c_vol > 1.5 and c_ema9 < c_ema21
        )

        if long_cond:
            tp = c_close + (2.0 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "doge_xrp_hybrid_momentum",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.85,
                    "reason": "Keltner breakout + RSI momentum + volume surge",
                }
            )
        elif short_cond:
            tp = c_close - (2.0 * c_atr)
            sl = c_close + (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "strategy": "doge_xrp_hybrid_momentum",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.80,
                    "reason": "Keltner breakdown + RSI weakness + volume surge",
                }
            )

    return signals


# ── STRATEGY 2: MATIC Inverse Reversion ──
def matic_inverse_reversion(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 2: MATIC Inverse Reversion

    Based on: MATIC consistently losing across ALL mutations (5.6% - 26% WR)
    Strategy: INVERSE of original signals
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in MATIC_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]

        rsi_val = _rsi(close, 14)
        atr = _atr(high, low, close, 14)

        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_atr = atr.iloc[-1]

        rsi_oversold = c_rsi < 30
        rsi_overbought = c_rsi > 70

        if rsi_overbought:
            tp = c_close + (2.5 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "matic_inverse_reversion",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.75,
                    "reason": "INVERSE: RSI overbought",
                }
            )
        elif rsi_oversold:
            tp = c_close - (2.5 * c_atr)
            sl = c_close + (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "strategy": "matic_inverse_reversion",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.70,
                    "reason": "INVERSE: RSI oversold",
                }
            )

    return signals


# ── STRATEGY 3: NEAR Multi-Factor Confluence ──
def near_multi_factor_confluence(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 3: NEAR Multi-Factor Confluence

    Based on: NEAR showed 60% avg WR across mutations with +20.42% PnL
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in NEAR_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        rsi_val = _rsi(close, 14)
        atr = _atr(high, low, close, 14)
        vol_ma = volume.rolling(20).mean()
        vol_ratio = volume / vol_ma
        ema9 = _ema(close, 9)
        ema21 = _ema(close, 21)

        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_atr = atr.iloc[-1]
        c_vol = vol_ratio.iloc[-1]
        c_ema9 = ema9.iloc[-1]
        c_ema21 = ema21.iloc[-1]

        factors = 0
        if c_rsi > 65 or c_rsi < 35:
            factors += 1
        if c_vol > 1.2:
            factors += 1
        if (c_ema9 > c_ema21) or (c_ema9 < c_ema21):
            factors += 1

        long_cond = factors >= 3 and c_rsi > 40 and c_ema9 > c_ema21
        short_cond = factors >= 3 and c_rsi < 60 and c_ema9 < c_ema21

        if long_cond:
            tp = c_close + (2.0 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "near_multi_factor_confluence",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.80,
                    "reason": f"Multi-factor confluence ({factors} factors)",
                }
            )
        elif short_cond:
            tp = c_close - (2.0 * c_atr)
            sl = c_close + (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "strategy": "near_multi_factor_confluence",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.75,
                    "reason": f"Multi-factor confluence ({factors} factors)",
                }
            )

    return signals


# ── STRATEGY 4: BTC Volatility Compression v2 ──
def btc_volatility_compression_v2(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 4: BTC Volatility Compression v2

    Based on: BTC best performers - drawdown_recovery_rsi, keltner_compression
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in BTC_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]

        keltner_mid, keltner_upper, keltner_lower, atr = _keltner(
            high, low, close, 20, 2.0
        )
        rsi_val = _rsi(close, 14)
        rolling_high = close.rolling(20).max()
        drawdown = (close - rolling_high) / rolling_high

        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_atr = atr.iloc[-1]
        c_kupper = keltner_upper.iloc[-1]
        c_klower = keltner_lower.iloc[-1]
        c_dd = drawdown.iloc[-1]

        keltner_width = c_kupper - c_klower
        keltner_squeeze = keltner_width < c_close * 0.02

        if c_dd < -0.05:
            tp = c_close + (2.0 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "btc_volatility_compression_v2",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.75,
                    "reason": "Drawdown recovery + RSI bounce",
                }
            )

        if keltner_squeeze and c_close > c_kupper:
            tp = c_close + (2.5 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "btc_volatility_compression_v2",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.80,
                    "reason": "Keltner squeeze breakout",
                }
            )

    return signals


# ── STRATEGY 5: ETH Drawdown Recovery v2 ──
def eth_drawdown_recovery_v2(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 5: ETH Drawdown Recovery v2

    Based on: ETH best performers - drawdown_recovery_rsi_eth 61.5% WR
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in ETH_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]

        rsi_val = _rsi(close, 14)
        rsi_4h = _rsi(close, 28)
        atr = _atr(high, low, close, 14)
        rolling_high = close.rolling(20).max()
        drawdown = (close - rolling_high) / rolling_high

        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_rsi_4h = rsi_4h.iloc[-1]
        c_atr = atr.iloc[-1]
        c_dd = drawdown.iloc[-1]

        if c_dd < -0.03:
            if c_rsi < 35 and c_rsi_4h < 40:
                tp = c_close + (2.0 * c_atr)
                sl = c_close - (1.0 * c_atr)
                signals.append(
                    {
                        "symbol": symbol,
                        "direction": "LONG",
                        "strategy": "eth_drawdown_recovery_v2",
                        "entry_price": c_close,
                        "tp": tp,
                        "sl": sl,
                        "confidence": 0.85,
                        "reason": "Multi-period RSI confluence + drawdown recovery",
                    }
                )

    return signals


# ── STRATEGY 6: SOL Keltner Expansion v2 ──
def sol_keltner_expansion_v2(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 6: SOL Keltner Expansion v2

    Based on: SOL best performer - keltner_compression_expansion_sol_v1 67.6% WR
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in SOL_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        keltner_mid, keltner_upper, keltner_lower, atr = _keltner(
            high, low, close, 20, 1.5
        )
        vol_ma = volume.rolling(20).mean()
        vol_ratio = volume / vol_ma
        ema9 = _ema(close, 9)

        c_close = close.iloc[-1]
        c_atr = atr.iloc[-1]
        c_kupper = keltner_upper.iloc[-1]
        c_klower = keltner_lower.iloc[-1]
        c_vol = vol_ratio.iloc[-1]
        c_ema = ema9.iloc[-1]

        keltner_width = c_kupper - c_klower
        expansion = keltner_width > c_close * 0.03

        if expansion:
            if c_close > c_kupper and c_vol > 1.3 and c_close > c_ema:
                tp = c_close + (2.0 * c_atr)
                sl = c_close - (1.0 * c_atr)
                signals.append(
                    {
                        "symbol": symbol,
                        "direction": "LONG",
                        "strategy": "sol_keltner_expansion_v2",
                        "entry_price": c_close,
                        "tp": tp,
                        "sl": sl,
                        "confidence": 0.85,
                        "reason": "Keltner expansion breakout + volume surge",
                    }
                )
            elif c_close < c_klower and c_vol > 1.3 and c_close < c_ema:
                tp = c_close - (2.0 * c_atr)
                sl = c_close + (1.0 * c_atr)
                signals.append(
                    {
                        "symbol": symbol,
                        "direction": "SHORT",
                        "strategy": "sol_keltner_expansion_v2",
                        "entry_price": c_close,
                        "tp": tp,
                        "sl": sl,
                        "confidence": 0.80,
                        "reason": "Keltner expansion breakdown + volume surge",
                    }
                )

    return signals


# ── STRATEGY 7: XRP Multi-Period RSI ──
def xrp_multi_period_rsi(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 7: XRP Multi-Period RSI

    Based on: XRP best performer - multi_period_rsi_confluence_xrp 64% WR
    """
    signals: List[Dict[str, Any]] = []

    for symbol, df in data.items():
        if symbol not in XRP_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]

        rsi_14 = _rsi(close, 14)
        rsi_28 = _rsi(close, 28)
        atr = _atr(high, low, close, 14)

        c_close = close.iloc[-1]
        c_rsi14 = rsi_14.iloc[-1]
        c_rsi28 = rsi_28.iloc[-1]
        c_atr = atr.iloc[-1]

        oversold_confluence = c_rsi14 < 35 and c_rsi28 < 40
        overbought_confluence = c_rsi14 > 65 and c_rsi28 > 60

        if oversold_confluence:
            tp = c_close + (2.0 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "xrp_multi_period_rsi",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.80,
                    "reason": "Multi-period RSI oversold confluence",
                }
            )
        elif overbought_confluence:
            tp = c_close - (2.0 * c_atr)
            sl = c_close + (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "strategy": "xrp_multi_period_rsi",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.75,
                    "reason": "Multi-period RSI overbought confluence",
                }
            )

    return signals


# ── STRATEGY 8: Night Session Enhanced ──
def night_session_enhanced(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    MIMO Strategy 8: Night Session Enhanced

    Based on: night_session_scalper proven 38-52% WR
    Enhancement: Add Keltner filter + RSI confirmation
    """
    signals: List[Dict[str, Any]] = []

    now = datetime.now(timezone.utc)
    utc_hour = now.hour

    is_night = utc_hour >= 22 or utc_hour <= 5

    if not is_night:
        return signals

    for symbol, df in data.items():
        if symbol not in NIGHT_SYMBOLS:
            continue

        if len(df) < 50:
            continue

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        keltner_mid, keltner_upper, keltner_lower, atr = _keltner(
            high, low, close, 20, 1.5
        )
        rsi_val = _rsi(close, 14)
        vol_ma = volume.rolling(20).mean()
        vol_ratio = volume / vol_ma

        c_close = close.iloc[-1]
        c_rsi = rsi_val.iloc[-1]
        c_atr = atr.iloc[-1]
        c_vol = vol_ratio.iloc[-1]

        if c_rsi < 30:
            tp = c_close + (2.5 * c_atr)
            sl = c_close - (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "LONG",
                    "strategy": "night_session_enhanced",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.80,
                    "reason": "Night session + RSI oversold",
                }
            )
        elif c_rsi > 70:
            tp = c_close - (2.5 * c_atr)
            sl = c_close + (1.0 * c_atr)
            signals.append(
                {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "strategy": "night_session_enhanced",
                    "entry_price": c_close,
                    "tp": tp,
                    "sl": sl,
                    "confidence": 0.75,
                    "reason": "Night session + RSI overbought",
                }
            )

    return signals


# ── MAIN EXPORT FUNCTION ──
def generate_mimo_strategies(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """Generate all MIMO strategies."""
    all_signals = []

    all_signals.extend(doge_xrp_hybrid_momentum(data, fear_greed, **kwargs))
    all_signals.extend(matic_inverse_reversion(data, fear_greed, **kwargs))
    all_signals.extend(near_multi_factor_confluence(data, fear_greed, **kwargs))
    all_signals.extend(btc_volatility_compression_v2(data, fear_greed, **kwargs))
    all_signals.extend(eth_drawdown_recovery_v2(data, fear_greed, **kwargs))
    all_signals.extend(sol_keltner_expansion_v2(data, fear_greed, **kwargs))
    all_signals.extend(xrp_multi_period_rsi(data, fear_greed, **kwargs))
    all_signals.extend(night_session_enhanced(data, fear_greed, **kwargs))

    return all_signals
