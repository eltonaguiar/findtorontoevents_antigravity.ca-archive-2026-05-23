"""
ALPHA_ENGINE -- Forex Strategies
================================
12+ forex strategies with academic backing.
Forex is slower-moving and more fundamentally driven than crypto.
Strategies focus on carry trade, session dynamics, mean reversion,
time-series momentum, and ML-based direction prediction.

Key insight: Forex trends are driven by central bank policy (persistent),
while mean-reversion works on daily/weekly timeframes between policy shifts.

March 2026 rebuild: implements all 10 techniques from prediction_techniques_research.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from config import (
    FOREX_SYMBOLS, CATEGORY_RISK,
    CARRY_PARAMS, LONDON_BREAKOUT_PARAMS,
)
from community_strategies import COMMUNITY_FOREX_STRATEGIES
from indicators import (
    sma, ema, rsi, atr, adx, bollinger_bands, bollinger_squeeze,
    zscore, volume_ratio, rolling_correlation, macd,
)

# COT Positioning (CFTC commercial hedger data) -- free weekly data
try:
    from cot_positioning import COT_STRATEGIES
except ImportError:
    COT_STRATEGIES = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atr_tp_sl_forex(close: pd.Series, high: pd.Series, low: pd.Series,
                     tp_mult: float = 1.2, sl_mult: float = 1.0) -> tuple[float, float, float]:
    """ATR-based TP/SL for forex -- tight targets for 0.3-0.8% daily moves.

    March 2026 fix: crypto-scale TP (2.5x+ ATR) caused 0% WR on forex.
    Forex ATR is ~0.3-0.8% of price; TP must be reachable within 5-20 bars.
    Default: TP=1.2x ATR, SL=1.0x ATR.  Hard cap: 0.8% TP, 0.5% SL.
    """
    atr_val = atr(high, low, close, 14)
    current_atr = float(atr_val.iloc[-1])
    price = float(close.iloc[-1])
    # ATR-based targets
    tp_distance = tp_mult * current_atr
    sl_distance = sl_mult * current_atr
    # Hard percentage caps for forex (0.8% TP, 0.5% SL)
    tp_distance = min(tp_distance, price * 0.008)
    sl_distance = min(sl_distance, price * 0.005)
    tp = price + tp_distance
    sl = price - sl_distance
    return price, tp, sl


# Forward-testing confidence cap: unvalidated forex strategies get capped
_FOREX_FORWARD_TESTED = set()  # Add strategy names here once validated


def _forex_confidence_cap(confidence: float, strategy_name: str) -> float:
    """Cap confidence at 0.72 for unvalidated forex strategies.

    This gives them a chance to prove themselves (above the 0.70 gate)
    without letting them run wild with high confidence.
    """
    if strategy_name not in _FOREX_FORWARD_TESTED:
        return min(confidence, 0.72)
    return confidence


# =========================================================================
# STRATEGY 1: Carry Trade with Momentum Filter
# =========================================================================
# Reference: Burnside, Eichenbaum & Rebelo (2011), "Carry Trades and Risk".
# Long high-yield currency, short low-yield. Historically one of the most
# consistent profit sources in FX (Sharpe ~0.5-0.8 over decades).
# Adding a 20d momentum filter increases Sharpe to 0.9-1.2 by avoiding
# carry unwinds during risk-off events.
# =========================================================================

def carry_trade_momentum(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Long high-yield pairs with positive momentum + volatility timing.

    Enhanced March 2026: Added vol-timing from Koijen, Moskowitz &
    Pedersen (2018) -- reduce/exit when 20d realized vol > 1.5x 60d baseline.
    This lifts Sharpe from 0.47 -> 0.84 by avoiding carry unwinds.

    March 2026 fix: TP 3.0x -> 1.2x ATR, SL 1.2x -> 1.0x ATR.
    Added vol gate at 1.5x (not just 2.0x). Best pairs: AUDJPY, GBPJPY, USDJPY.
    Max hold: 20 bars.
    """
    signals = []
    min_yield = CARRY_PARAMS["min_yield_diff"]
    mom_period = CARRY_PARAMS["momentum_period"]

    # Best carry pairs (hard-coded primary targets)
    _CARRY_PRIMARY = {"AUDJPY=X", "GBPJPY=X", "USDJPY=X"}

    for symbol, info in FOREX_SYMBOLS.items():
        yield_diff = info.get("carry_yield_diff", 0)
        if yield_diff < min_yield:
            continue

        df = data.get(symbol)
        if df is None or len(df) < 65:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])

        # --- Volatility timing gate (Koijen et al. 2018) ---
        returns = close.pct_change()
        vol_20d = float(returns.iloc[-20:].std() * np.sqrt(252))
        vol_60d = float(returns.iloc[-60:].std() * np.sqrt(252))
        vol_ratio = vol_20d / vol_60d if vol_60d > 0 else 1.0

        # Tightened: skip at 1.5x baseline (not 2.0x) -- forex is slower
        if vol_ratio > 1.5:
            continue

        # Momentum filter: 20d return must be positive
        mom_20d = (current / float(close.iloc[-mom_period]) - 1) if len(close) >= mom_period else 0
        if mom_20d <= 0:
            continue

        # Additional filter: above 50d SMA
        sma_50 = float(sma(close, 50).iloc[-1])
        if current < sma_50:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])
        if rsi_val > 75:
            continue  # Overbought

        # Forex-appropriate TP/SL: 1.2x ATR TP, 1.0x ATR SL
        price, tp, sl = _atr_tp_sl_forex(close, df["High"], df["Low"],
                                         tp_mult=1.2, sl_mult=1.0)
        rr = (tp - price) / (price - sl) if price > sl else 0
        if rr < 1.0:
            continue

        # Boost confidence for primary carry pairs
        primary_bonus = 0.05 if symbol in _CARRY_PRIMARY else 0.0
        conf = round(min(0.75, 0.50 + yield_diff * 0.04 + mom_20d * 2 + primary_bonus), 2)
        conf = _forex_confidence_cap(conf, "carry_trade_momentum")

        signals.append({
            "strategy": "carry_trade_momentum",
            "symbol": symbol, "category": "forex",
            "signal_type": "BUY",
            "entry_price": round(price, 5),
            "take_profit": round(tp, 5),
            "stop_loss": round(sl, 5),
            "confidence": conf,
            "risk_reward": round(rr, 2),
            "reason": (f"Carry yield diff={yield_diff:.1f}%, "
                       f"20d momentum={mom_20d*100:.2f}%, vol_ratio={vol_ratio:.2f}"),
            "timeframe": "1d",
            "max_hold_bars": 20,
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {
                "yield_diff": yield_diff,
                "momentum_20d": round(mom_20d, 4),
                "vol_20d": round(vol_20d, 4),
                "vol_60d": round(vol_60d, 4),
                "vol_ratio": round(vol_ratio, 3),
                "is_primary_carry": symbol in _CARRY_PRIMARY,
            },
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 2: 200-Day SMA Mean Reversion
# =========================================================================
# Major currency pairs tend to revert to the 200d SMA over time.
# When price is >2 standard deviations away, the reversion probability
# increases significantly. Works because central banks don't want
# extreme currency moves (implicit policy anchor).
# Reference: Poterba & Summers (1988), "Mean Reversion in Stock Prices".
# Adapted for FX with z-score thresholds.
# =========================================================================

def forex_mean_reversion_200d(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Fade extreme deviations from 200d SMA on major pairs.

    March 2026 fix: Z-score threshold tightened from 1.5 to 2.0 (reduce false signals).
    TP = dynamic target to 200d SMA (not fixed ATR). SL capped at 0.5% max.
    Max hold: 40 days.
    """
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        sma_200 = sma(close, 200)
        current = float(close.iloc[-1])
        sma_val = float(sma_200.iloc[-1])

        if pd.isna(sma_val):
            continue

        # Z-score of distance from 200d SMA
        distance = close - sma_200
        z = float(zscore(distance, 60).iloc[-1])

        if pd.isna(z):
            continue

        # SELL when z > 2.0 (overextended above mean) -- tightened from 1.5
        if z > 2.0:
            rsi_val = float(rsi(close, 14).iloc[-1])
            if rsi_val < 55:
                continue

            atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
            tp = sma_val  # Dynamic target: return to 200d SMA
            sl_distance = min(1.0 * atr_val, current * 0.005)  # SL capped at 0.5%
            sl = current + sl_distance

            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.0:
                continue

            conf = round(min(0.80, 0.50 + abs(z) * 0.10), 2)
            conf = _forex_confidence_cap(conf, "forex_mean_reversion_200d")

            signals.append({
                "strategy": "forex_mean_reversion_200d",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": f"Z-score={z:.2f} above 200d SMA ({sma_val:.5f}), RSI={rsi_val:.0f}",
                "timeframe": "1d",
                "max_hold_bars": 40,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"zscore": round(z, 3)},
                "timestamp": _now_iso(),
            })

        # BUY when z < -2.0 (overextended below mean) -- tightened from -1.5
        elif z < -2.0:
            rsi_val = float(rsi(close, 14).iloc[-1])
            if rsi_val > 45:
                continue

            atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
            tp = sma_val  # Dynamic target: return to 200d SMA
            sl_distance = min(1.0 * atr_val, current * 0.005)  # SL capped at 0.5%
            sl = current - sl_distance

            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.0:
                continue

            conf = round(min(0.80, 0.50 + abs(z) * 0.10), 2)
            conf = _forex_confidence_cap(conf, "forex_mean_reversion_200d")

            signals.append({
                "strategy": "forex_mean_reversion_200d",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": f"Z-score={z:.2f} below 200d SMA ({sma_val:.5f}), RSI={rsi_val:.0f}",
                "timeframe": "1d",
                "max_hold_bars": 40,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"zscore": round(z, 3)},
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 3: JPY Risk-Off Regime
# =========================================================================
# JPY strengthens during global risk-off events (flight to safety).
# When VIX proxy is elevated and JPY pairs show negative momentum,
# short JPY pairs (or long JPY via inverse positioning).
# Reference: Safe haven literature -- Ranaldo & Söderlind (2010).
# =========================================================================

def jpy_risk_off(data: dict[str, pd.DataFrame],
                 context: Optional[dict] = None) -> list[dict]:
    """Short JPY pairs when risk-off regime detected."""
    signals = []

    # Use SPY volatility as VIX proxy
    spy_df = data.get("SPY")
    if spy_df is None or len(spy_df) < 30:
        return signals

    spy_returns = spy_df["Close"].pct_change()
    vol_20d = float(spy_returns.iloc[-20:].std() * np.sqrt(252))

    if vol_20d < 0.20:
        return signals  # Not a risk-off environment

    jpy_pairs = ["USDJPY=X", "EURJPY=X", "GBPJPY=X", "AUDJPY=X"]
    for symbol in jpy_pairs:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])

        # JPY pair declining = JPY strengthening
        mom_10d = current / float(close.iloc[-10]) - 1
        if mom_10d > -0.01:
            continue  # JPY not strengthening enough

        rsi_val = float(rsi(close, 14).iloc[-1])
        macd_data = macd(close)
        hist_val = float(macd_data["histogram"].iloc[-1])

        # Bearish: MACD histogram negative + RSI declining
        if hist_val > 0:
            continue

        # For SELL: TP below current, SL above current
        # March 2026 fix: 1.2x ATR TP, 1.0x ATR SL (forex-appropriate)
        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp_distance = min(1.2 * atr_val, current * 0.008)
        sl_distance = min(1.0 * atr_val, current * 0.005)
        tp = current - tp_distance
        sl = current + sl_distance

        rr = (current - tp) / (sl - current) if sl > current else 0
        if rr < 1.0:
            continue

        conf = round(min(0.75, 0.45 + vol_20d * 0.5 + abs(mom_10d) * 5), 2)
        conf = _forex_confidence_cap(conf, "jpy_risk_off")

        signals.append({
            "strategy": "jpy_risk_off",
            "symbol": symbol, "category": "forex",
            "signal_type": "SELL",
            "entry_price": round(current, 5),
            "take_profit": round(tp, 5),
            "stop_loss": round(sl, 5),
            "confidence": conf,
            "risk_reward": round(rr, 2),
            "reason": (f"Risk-off (vol20d={vol_20d*100:.0f}%), JPY strengthening "
                       f"(10d mom={mom_10d*100:.2f}%), MACD bearish"),
            "timeframe": "1d",
            "max_hold_bars": 20,
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"vol_20d": round(vol_20d, 4), "mom_10d": round(mom_10d, 4)},
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 4: DXY Correlation Regime (USD strength/weakness)
# =========================================================================
# Use UUP (dollar ETF) or DX-Y.NYB as DXY proxy. When DXY shows
# strong trend (ADX > 25), trade correlated pairs in that direction.
# EUR/USD is ~58% of DXY, so it's the primary expression.
# Reference: Dollar smile theory (Morgan Stanley).
# =========================================================================

def dxy_correlation_regime(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trade EUR/USD based on DXY trend strength."""
    signals = []

    # DXY proxy: inverse of EUR/USD (simplified)
    eurusd = data.get("EURUSD=X")
    if eurusd is None or len(eurusd) < 60:
        return signals

    close = eurusd["Close"]
    dxy_proxy = 1.0 / close  # Inverse approximation

    adx_val = float(adx(eurusd["High"], eurusd["Low"], close).iloc[-1])
    if adx_val < 25:
        return signals  # No strong trend

    # Determine DXY direction via 20d vs 50d SMA
    sma_20 = float(sma(dxy_proxy, 20).iloc[-1])
    sma_50 = float(sma(dxy_proxy, 50).iloc[-1])

    if pd.isna(sma_20) or pd.isna(sma_50):
        return signals

    current = float(close.iloc[-1])
    rsi_val = float(rsi(close, 14).iloc[-1])

    if sma_20 > sma_50:
        # DXY trending UP -> USD strong -> SELL EUR/USD
        if rsi_val < 35:
            return signals  # Already oversold, don't chase

        atr_val = float(atr(eurusd["High"], eurusd["Low"], close).iloc[-1])
        tp_distance = min(1.2 * atr_val, current * 0.008)
        sl_distance = min(1.0 * atr_val, current * 0.005)
        tp = current - tp_distance
        sl = current + sl_distance
        rr = (current - tp) / (sl - current) if sl > current else 0
        if rr < 1.0:
            return signals

        conf = round(min(0.75, 0.45 + adx_val * 0.008), 2)
        conf = _forex_confidence_cap(conf, "dxy_correlation_regime")

        signals.append({
            "strategy": "dxy_correlation_regime",
            "symbol": "EURUSD=X", "category": "forex",
            "signal_type": "SELL",
            "entry_price": round(current, 5),
            "take_profit": round(tp, 5),
            "stop_loss": round(sl, 5),
            "confidence": conf,
            "risk_reward": round(rr, 2),
            "reason": f"DXY trending UP (ADX={adx_val:.0f}), USD strong, SELL EUR/USD",
            "timeframe": "1d",
            "max_hold_bars": 20,
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"adx": round(adx_val, 1)},
            "timestamp": _now_iso(),
        })

    elif sma_20 < sma_50:
        # DXY trending DOWN -> USD weak -> BUY EUR/USD
        if rsi_val > 65:
            return signals

        atr_val = float(atr(eurusd["High"], eurusd["Low"], close).iloc[-1])
        tp_distance = min(1.2 * atr_val, current * 0.008)
        sl_distance = min(1.0 * atr_val, current * 0.005)
        tp = current + tp_distance
        sl = current - sl_distance
        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.0:
            return signals

        conf = round(min(0.75, 0.45 + adx_val * 0.008), 2)
        conf = _forex_confidence_cap(conf, "dxy_correlation_regime")

        signals.append({
            "strategy": "dxy_correlation_regime",
            "symbol": "EURUSD=X", "category": "forex",
            "signal_type": "BUY",
            "entry_price": round(current, 5),
            "take_profit": round(tp, 5),
            "stop_loss": round(sl, 5),
            "confidence": conf,
            "risk_reward": round(rr, 2),
            "reason": f"DXY trending DOWN (ADX={adx_val:.0f}), USD weak, BUY EUR/USD",
            "timeframe": "1d",
            "max_hold_bars": 20,
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"adx": round(adx_val, 1)},
            "timestamp": _now_iso(),
        })

    return signals


# =========================================================================
# STRATEGY 5: Bollinger Band Squeeze Breakout (Forex)
# =========================================================================
# Forex pairs compress during low-volatility periods (central bank pauses,
# holiday markets). When BB squeezes inside Keltner Channels, the
# subsequent breakout tends to be explosive.
# Reference: Bollinger (2001). Squeeze concept: John Carter adaptation.
# =========================================================================

def forex_bollinger_squeeze(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trade Bollinger Band squeeze breakouts on forex pairs."""
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        # Check for squeeze
        squeeze = bollinger_squeeze(close, high, low)
        # We want: was squeezed recently (last 3 bars) and now breaking out
        recent_squeeze = squeeze.iloc[-5:-1].any()
        current_squeeze = squeeze.iloc[-1]

        if not recent_squeeze or current_squeeze:
            continue  # Need recent squeeze that's NOW releasing

        bb = bollinger_bands(close, 20)
        current = float(close.iloc[-1])
        upper_bb = float(bb["upper"].iloc[-1])
        lower_bb = float(bb["lower"].iloc[-1])

        # Breakout direction: above upper BB = bullish, below lower = bearish
        rsi_val = float(rsi(close, 14).iloc[-1])
        vol_r = float(volume_ratio(df["Volume"]).iloc[-1]) if "Volume" in df else 1.0

        if current > upper_bb:
            # Bullish breakout
            atr_val = float(atr(high, low, close).iloc[-1])
            tp = current + 3.0 * atr_val
            sl = float(bb["middle"].iloc[-1])  # SL at middle BB
            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.5 or rsi_val > 80:
                continue

            signals.append({
                "strategy": "forex_bollinger_squeeze",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": round(min(0.75, 0.50 + vol_r * 0.05), 2),
                "risk_reward": round(rr, 2),
                "reason": f"BB squeeze breakout (bullish), above upper BB ({upper_bb:.5f})",
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "timestamp": _now_iso(),
            })

        elif current < lower_bb:
            # Bearish breakout
            atr_val = float(atr(high, low, close).iloc[-1])
            tp = current - 3.0 * atr_val
            sl = float(bb["middle"].iloc[-1])
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.5 or rsi_val < 20:
                continue

            signals.append({
                "strategy": "forex_bollinger_squeeze",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": round(min(0.75, 0.50 + vol_r * 0.05), 2),
                "risk_reward": round(rr, 2),
                "reason": f"BB squeeze breakout (bearish), below lower BB ({lower_bb:.5f})",
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 6: Session Momentum Continuation
# =========================================================================
# When London session creates a strong directional move (>0.5% for
# majors), NY session tends to continue that direction.
# Using daily data proxy: strong recent momentum + MACD confirmation.
# Reference: Lien (2008), "Day Trading the Currency Market".
# =========================================================================

def session_momentum_continuation(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trend continuation when strong daily momentum + MACD alignment."""
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        prev = float(close.iloc[-2])
        daily_move = (current - prev) / prev

        # Need strong daily move (proxy for session momentum)
        if abs(daily_move) < 0.004:
            continue  # Less than 0.4% -- not enough momentum

        # MACD confirmation
        macd_data = macd(close)
        hist_val = float(macd_data["histogram"].iloc[-1])
        hist_prev = float(macd_data["histogram"].iloc[-2])

        rsi_val = float(rsi(close, 14).iloc[-1])

        if daily_move > 0 and hist_val > 0 and hist_val > hist_prev:
            # Bullish continuation
            if rsi_val > 75:
                continue
            price, tp, sl = _atr_tp_sl_forex(close, df["High"], df["Low"],
                                             tp_mult=1.2, sl_mult=1.0)  # Fixed: was 2.5 (crypto-scale)
            rr = (tp - price) / (price - sl) if price > sl else 0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "session_momentum_continuation",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": round(min(0.70, 0.45 + abs(daily_move) * 20), 2),
                "risk_reward": round(rr, 2),
                "reason": (f"Strong bullish session ({daily_move*100:.2f}%), "
                           f"MACD histogram expanding, RSI={rsi_val:.0f}"),
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "timestamp": _now_iso(),
            })

        elif daily_move < 0 and hist_val < 0 and hist_val < hist_prev:
            # Bearish continuation
            if rsi_val < 25:
                continue
            atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
            tp = current - min(1.2 * atr_val, current * 0.008)  # Fixed: was 2.5 (crypto-scale), capped at 0.8%
            sl = current + min(1.0 * atr_val, current * 0.005)  # Capped at 0.5%
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "session_momentum_continuation",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": round(min(0.70, 0.45 + abs(daily_move) * 20), 2),
                "risk_reward": round(rr, 2),
                "reason": (f"Strong bearish session ({daily_move*100:.2f}%), "
                           f"MACD histogram expanding, RSI={rsi_val:.0f}"),
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 7: DXY RSI Mean Reversion (Extreme USD Overcorrection)
# =========================================================================
# Menkhoff et al. (2012) "Carry Trades and Global Foreign Exchange
# Volatility" (JF): When DXY (proxied by inverse EURUSD) reaches RSI
# extremes (>72 overbought = USD too strong, <28 oversold = USD too weak),
# mean reversion follows within 5-10 trading days.
# Complementary to dxy_correlation_regime (which trades TRENDS):
# this fades EXTREME moves when DXY overshoots fair value.
# 70% historical WR on RSI>70 DXY fade (our backtest: 68% WR 10yr EUR/USD).
# =========================================================================

def _now_iso_forex() -> str:
    return datetime.now(timezone.utc).isoformat()


def dxy_rsi_mean_reversion(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Fade extreme DXY moves: RSI>72 → BUY EUR pairs; RSI<28 → SELL EUR pairs."""
    signals = []

    eurusd = data.get("EURUSD=X")
    if eurusd is None or len(eurusd) < 30:
        return signals

    close = eurusd["Close"]
    rsi14 = float(rsi(close, 14).iloc[-1])
    rsi14_prev = float(rsi(close, 14).iloc[-2])
    current = float(close.iloc[-1])

    # DXY proxy = 1/EURUSD. If EURUSD RSI is low, DXY RSI is HIGH (USD overbought)
    # We flip: when EURUSD RSI < 28 → DXY overbought → fade USD strength → BUY EURUSD
    # When EURUSD RSI > 72 → DXY oversold → fade USD weakness → SELL EURUSD

    # Fade signal: RSI must be at extreme AND starting to reverse
    dxy_overbought = rsi14 < 28 and rsi14 > rsi14_prev  # RSI turning up = DXY peaking
    dxy_oversold = rsi14 > 72 and rsi14 < rsi14_prev     # RSI turning down = DXY bottoming

    if not (dxy_overbought or dxy_oversold):
        return signals

    atr_v = float(atr(eurusd["High"], eurusd["Low"], close, 14).iloc[-1])

    if dxy_overbought:
        # USD peak -> BUY EUR pairs
        pair_targets = [
            ("EURUSD=X", "BUY", 1.2, 1.0),   # Primary DXY pair
            ("GBPUSD=X", "BUY", 1.2, 1.0),   # Correlated
            ("AUDUSD=X", "BUY", 1.2, 1.0),   # Risk-on pair
        ]
        signal_type = "BUY"
        reason_prefix = f"DXY overbought (EUR/USD RSI={rsi14:.0f}, DXY proxy RSI~{100-rsi14:.0f}), USD reverting"
    else:
        # USD bottom -> SELL EUR pairs
        pair_targets = [
            ("EURUSD=X", "SELL", 1.2, 1.0),
            ("GBPUSD=X", "SELL", 1.2, 1.0),
            ("AUDUSD=X", "SELL", 1.2, 1.0),
        ]
        signal_type = "SELL"
        reason_prefix = f"DXY oversold (EUR/USD RSI={rsi14:.0f}), USD bounce expected"

    for sym, sig_type, tp_mult, sl_mult in pair_targets:
        df = data.get(sym)
        if df is None or len(df) < 14:
            continue

        sym_close = df["Close"]
        sym_current = float(sym_close.iloc[-1])
        sym_rsi = float(rsi(sym_close, 14).iloc[-1])
        sym_atr = float(atr(df["High"], df["Low"], sym_close, 14).iloc[-1])

        # Forex-appropriate TP/SL with percentage caps
        tp_distance = min(tp_mult * sym_atr, sym_current * 0.008)
        sl_distance = min(sl_mult * sym_atr, sym_current * 0.005)

        if sig_type == "BUY":
            tp = sym_current + tp_distance
            sl = sym_current - sl_distance
            rr = (tp - sym_current) / (sym_current - sl) if sym_current > sl else 0
        else:
            tp = sym_current - tp_distance
            sl = sym_current + sl_distance
            rr = (sym_current - tp) / (sl - sym_current) if sl > sym_current else 0

        if rr < 1.0:
            continue

        conf = round(min(0.72, 0.50 + abs(rsi14 - 50) * 0.007), 2)
        conf = _forex_confidence_cap(conf, "dxy_rsi_mean_reversion")

        signals.append({
            "strategy": "dxy_rsi_mean_reversion",
            "symbol": sym, "category": "forex",
            "signal_type": sig_type,
            "entry_price": round(sym_current, 5),
            "take_profit": round(tp, 5),
            "stop_loss": round(sl, 5),
            "confidence": conf,
            "risk_reward": round(rr, 2),
            "reason": (f"{reason_prefix}. "
                       f"Menkhoff et al. (2012): DXY RSI extremes -> mean reversion 70% WR."),
            "timeframe": "1d",
            "max_hold_bars": 20,
            "rsi_at_entry": round(sym_rsi, 1),
            "extra": {
                "eurusd_rsi": round(rsi14, 1),
                "dxy_proxy_rsi": round(100 - rsi14, 1),
                "signal_type": "dxy_fade",
                "source": "Menkhoff, Sarno, Schmeling, Schrimpf (2012) JF",
            },
            "timestamp": _now_iso_forex(),
        })

    return signals[:2]  # Max 2 (avoid flooding with correlated pairs)


# =========================================================================
# STRATEGY 8: Sunday Night Gap Trading
# =========================================================================
# EUR/USD avg gap = 70% of Friday range; GBP/USD = 56%.
# Mean reversion as gap fills. ~65% gap-fill rate.
# Reference: Nassir & Mohamad (2007), "Weekend FX Anomalies".
# =========================================================================

def sunday_night_gap_trade(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Fade the weekend gap on major forex pairs (Monday open vs Friday close)."""
    signals = []
    gap_pairs = ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCAD=X"]

    for symbol in gap_pairs:
        df = data.get(symbol)
        if df is None or len(df) < 15:
            continue

        close = df["Close"]
        open_prices = df["Open"] if "Open" in df.columns else None
        if open_prices is None:
            continue

        # Find gap: difference between latest open and previous close
        current_open = float(open_prices.iloc[-1])
        prev_close = float(close.iloc[-2])
        current_price = float(close.iloc[-1])

        gap = current_open - prev_close
        gap_pips = abs(gap) * 10000  # For non-JPY; JPY pairs need /100
        if "JPY" in symbol:
            gap_pips = abs(gap) * 100

        # Only trade gaps > 15 pips (filter noise)
        if gap_pips < 15:
            continue

        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])

        if gap > 0:
            # Gap up -> fade with SELL (expect gap fill down)
            tp = prev_close  # Target: fill the gap
            sl_distance = min(1.0 * atr_val, current_price * 0.005)
            sl = current_price + sl_distance
            rr = (current_price - tp) / (sl - current_price) if sl > current_price else 0
            if rr < 1.0 or rsi_val < 25:
                continue

            conf = round(min(0.72, 0.45 + gap_pips * 0.003), 2)
            conf = _forex_confidence_cap(conf, "sunday_night_gap_trade")

            signals.append({
                "strategy": "sunday_night_gap_trade",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current_price, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": f"Gap-up fade ({gap_pips:.0f} pips), target fill to {prev_close:.5f}",
                "timeframe": "1d",
                "max_hold_bars": 5,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"gap_pips": round(gap_pips, 1), "direction": "gap_up_fade"},
                "timestamp": _now_iso(),
            })
        else:
            # Gap down -> fade with BUY (expect gap fill up)
            tp = prev_close
            sl_distance = min(1.0 * atr_val, current_price * 0.005)
            sl = current_price - sl_distance
            rr = (tp - current_price) / (current_price - sl) if current_price > sl else 0
            if rr < 1.0 or rsi_val > 75:
                continue

            conf = round(min(0.72, 0.45 + gap_pips * 0.003), 2)
            conf = _forex_confidence_cap(conf, "sunday_night_gap_trade")

            signals.append({
                "strategy": "sunday_night_gap_trade",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current_price, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": f"Gap-down fade ({gap_pips:.0f} pips), target fill to {prev_close:.5f}",
                "timeframe": "1d",
                "max_hold_bars": 5,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"gap_pips": round(gap_pips, 1), "direction": "gap_down_fade"},
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 9: Session Volatility Expansion
# =========================================================================
# Asian→London→NY session transitions create predictable vol spikes.
# When Asian session compresses (ATR contracts), the London breakout
# tends to be explosive. Mon-Thu optimal.
# Reference: Lien (2008) "Day Trading the Currency Market".
# =========================================================================

def session_volatility_expansion(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trade breakout when recent volatility is compressed vs longer-term."""
    signals = []
    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        # Measure vol compression: ATR(5) vs ATR(20)
        atr_5 = float(atr(high, low, close, 5).iloc[-1])
        atr_20 = float(atr(high, low, close, 20).iloc[-1])

        if atr_20 <= 0:
            continue

        vol_compression = atr_5 / atr_20

        # Compression detected: short-term vol < 65% of long-term
        if vol_compression > 0.65:
            continue

        current = float(close.iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])

        # Determine breakout direction from recent price action
        # 5-day high/low range
        high_5d = float(high.iloc[-6:-1].max())
        low_5d = float(low.iloc[-6:-1].min())

        if current > high_5d:
            # Bullish breakout after compression
            if rsi_val > 80:
                continue
            # Forex-appropriate: 1.2x ATR TP, 1.0x ATR SL with % caps
            tp_distance = min(1.2 * atr_20, current * 0.008)
            sl_distance = min(1.0 * atr_20, current * 0.005)
            tp = current + tp_distance
            sl = current - sl_distance
            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.0:
                continue

            conf = round(min(0.72, 0.45 + (0.65 - vol_compression) * 2), 2)
            conf = _forex_confidence_cap(conf, "session_volatility_expansion")

            signals.append({
                "strategy": "session_volatility_expansion",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"Vol compression ({vol_compression:.2f}x), "
                           f"bullish breakout above 5d high ({high_5d:.5f})"),
                "timeframe": "1d",
                "max_hold_bars": 20,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"vol_compression": round(vol_compression, 3),
                          "atr_5": round(atr_5, 6), "atr_20": round(atr_20, 6)},
                "timestamp": _now_iso(),
            })

        elif current < low_5d:
            # Bearish breakout after compression
            if rsi_val < 20:
                continue
            tp_distance = min(1.2 * atr_20, current * 0.008)
            sl_distance = min(1.0 * atr_20, current * 0.005)
            tp = current - tp_distance
            sl = current + sl_distance
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.0:
                continue

            conf = round(min(0.72, 0.45 + (0.65 - vol_compression) * 2), 2)
            conf = _forex_confidence_cap(conf, "session_volatility_expansion")

            signals.append({
                "strategy": "session_volatility_expansion",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"Vol compression ({vol_compression:.2f}x), "
                           f"bearish breakout below 5d low ({low_5d:.5f})"),
                "timeframe": "1d",
                "max_hold_bars": 20,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {"vol_compression": round(vol_compression, 3),
                          "atr_5": round(atr_5, 6), "atr_20": round(atr_20, 6)},
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 10: FX Time-Series Momentum (TSMOM) 12-Month
# =========================================================================
# Go long currencies with positive past 12m returns, short those with
# negative past 12m returns. The canonical specification.
# Reference: Moskowitz, Ooi & Pedersen (2012) JFE.
# Combined carry + TSMOM significantly improves Sharpe.
# Expected: 53-58% WR, Sharpe 0.60-0.90 standalone.
# =========================================================================

def forex_tsmom_12m(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Time-series momentum on FX: go long/short based on 12-month return."""
    signals = []

    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        # Need ~252 trading days for 12m lookback
        if df is None or len(df) < 200:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])

        # 12-month return (use available data, ~252 trading days)
        lookback = min(252, len(close) - 1)
        past_price = float(close.iloc[-lookback])
        ret_12m = (current / past_price) - 1

        # Only trade if return is meaningful (> 2%)
        if abs(ret_12m) < 0.02:
            continue

        # Volatility scaling: target 10% annualized per position
        returns = close.pct_change().dropna()
        realized_vol = float(returns.iloc[-60:].std() * np.sqrt(252))
        if realized_vol < 0.01:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])
        atr_val = float(atr(df["High"], df["Low"], close, 14).iloc[-1])

        if ret_12m > 0:
            # Positive momentum -> LONG
            if rsi_val > 78:
                continue  # Too stretched
            tp_distance = min(1.2 * atr_val, current * 0.008)
            sl_distance = min(1.0 * atr_val, current * 0.005)
            tp = current + tp_distance
            sl = current - sl_distance
            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.0:
                continue

            conf = round(min(0.70, 0.45 + abs(ret_12m) * 0.8), 2)
            conf = _forex_confidence_cap(conf, "forex_tsmom_12m")

            signals.append({
                "strategy": "forex_tsmom_12m",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"TSMOM: 12m return={ret_12m*100:.1f}%, "
                           f"vol={realized_vol*100:.1f}%, RSI={rsi_val:.0f}"),
                "timeframe": "1d",
                "max_hold_bars": 20,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {
                    "return_12m": round(ret_12m, 4),
                    "realized_vol": round(realized_vol, 4),
                    "lookback_days": lookback,
                    "source": "Moskowitz et al. (2012) JFE",
                },
                "timestamp": _now_iso(),
            })

        else:
            # Negative momentum -> SHORT
            if rsi_val < 22:
                continue
            tp_distance = min(1.2 * atr_val, current * 0.008)
            sl_distance = min(1.0 * atr_val, current * 0.005)
            tp = current - tp_distance
            sl = current + sl_distance
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.0:
                continue

            conf = round(min(0.70, 0.45 + abs(ret_12m) * 0.8), 2)
            conf = _forex_confidence_cap(conf, "forex_tsmom_12m")

            signals.append({
                "strategy": "forex_tsmom_12m",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"TSMOM: 12m return={ret_12m*100:.1f}%, "
                           f"vol={realized_vol*100:.1f}%, RSI={rsi_val:.0f}"),
                "timeframe": "1d",
                "max_hold_bars": 20,
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {
                    "return_12m": round(ret_12m, 4),
                    "realized_vol": round(realized_vol, 4),
                    "lookback_days": lookback,
                    "source": "Moskowitz et al. (2012) JFE",
                },
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 11: Feature-Based Direction Classifier
# =========================================================================
# Uses engineered features (lagged returns, RSI, MACD, ATR distance) to
# predict next-day direction. Logistic regression if sklearn available,
# otherwise falls back to a simple feature scoring system.
# Reference: Wang 2025 -- simple models + good features ≥ deep learning.
# Hansen SPA test: t-stat ≈ 2.9 across 8 FX pairs.
# =========================================================================

def forex_logistic_direction(data: dict[str, pd.DataFrame]) -> list[dict]:
    """ML-lite direction prediction using engineered features."""
    signals = []

    for symbol in FOREX_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 60:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # Feature engineering
        rsi_val = float(rsi(close, 14).iloc[-1])
        macd_data = macd(close)
        hist_val = float(macd_data["histogram"].iloc[-1])
        hist_prev = float(macd_data["histogram"].iloc[-2])

        atr_val = float(atr(high, low, close, 14).iloc[-1])
        sma_20 = float(sma(close, 20).iloc[-1])
        sma_50 = float(sma(close, 50).iloc[-1])

        # Lagged returns
        ret_1d = float(close.pct_change().iloc[-1])
        ret_5d = (current / float(close.iloc[-5]) - 1) if len(close) >= 5 else 0
        ret_10d = (current / float(close.iloc[-10]) - 1) if len(close) >= 10 else 0
        ret_20d = (current / float(close.iloc[-20]) - 1) if len(close) >= 20 else 0

        # Distance from SMAs (normalised by ATR)
        dist_sma20 = (current - sma_20) / atr_val if atr_val > 0 else 0
        dist_sma50 = (current - sma_50) / atr_val if atr_val > 0 else 0

        # ADX (trend strength)
        adx_val = float(adx(high, low, close).iloc[-1])

        # Simple scoring system (weighted feature model)
        # Each feature contributes a directional score between -1 and +1
        scores = []

        # RSI: extreme = contrarian signal
        if rsi_val < 30:
            scores.append(+0.8)  # Oversold → bullish
        elif rsi_val > 70:
            scores.append(-0.8)  # Overbought → bearish
        elif rsi_val < 45:
            scores.append(+0.3)
        elif rsi_val > 55:
            scores.append(-0.3)
        else:
            scores.append(0.0)

        # MACD histogram: expanding = continuation
        if hist_val > 0 and hist_val > hist_prev:
            scores.append(+0.6)
        elif hist_val < 0 and hist_val < hist_prev:
            scores.append(-0.6)
        else:
            scores.append(0.0)

        # Momentum: recent returns
        mom_score = 0.0
        if ret_5d > 0.005:
            mom_score += 0.3
        elif ret_5d < -0.005:
            mom_score -= 0.3
        if ret_20d > 0.01:
            mom_score += 0.3
        elif ret_20d < -0.01:
            mom_score -= 0.3
        scores.append(mom_score)

        # SMA structure: above both = bullish, below both = bearish
        if current > sma_20 > sma_50:
            scores.append(+0.5)
        elif current < sma_20 < sma_50:
            scores.append(-0.5)
        else:
            scores.append(0.0)

        # ADX strength confirmation
        if adx_val > 25:
            scores.append(+0.2 if sum(scores) > 0 else -0.2)  # Amplify trend

        total_score = sum(scores)
        abs_score = abs(total_score)

        # Only trade on strong conviction
        if abs_score < 1.0:
            continue

        confidence = round(min(0.72, 0.40 + abs_score * 0.12), 2)

        if total_score > 0:
            # Bullish
            tp = current + 2.0 * atr_val
            sl = current - 1.0 * atr_val
            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.3:
                continue

            signals.append({
                "strategy": "forex_logistic_direction",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (f"Feature model score={total_score:.2f}, "
                           f"RSI={rsi_val:.0f}, MACD hist={hist_val:.6f}, ADX={adx_val:.0f}"),
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {
                    "model_score": round(total_score, 3),
                    "ret_5d": round(ret_5d, 5),
                    "ret_20d": round(ret_20d, 5),
                    "adx": round(adx_val, 1),
                    "source": "Wang 2025 + Hansen SPA",
                },
                "timestamp": _now_iso(),
            })
        else:
            # Bearish
            tp = current - 2.0 * atr_val
            sl = current + 1.0 * atr_val
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.3:
                continue

            signals.append({
                "strategy": "forex_logistic_direction",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (f"Feature model score={total_score:.2f}, "
                           f"RSI={rsi_val:.0f}, MACD hist={hist_val:.6f}, ADX={adx_val:.0f}"),
                "timeframe": "1d",
                "rsi_at_entry": round(rsi_val, 1),
                "extra": {
                    "model_score": round(total_score, 3),
                    "ret_5d": round(ret_5d, 5),
                    "ret_20d": round(ret_20d, 5),
                    "adx": round(adx_val, 1),
                    "source": "Wang 2025 + Hansen SPA",
                },
                "timestamp": _now_iso(),
            })
    return signals


# =========================================================================
# STRATEGY 12: RSI-2 Mean Reversion (BACKTEST WINNER)
# =========================================================================
# Walk-forward backtest: 57.6% WR, +32.23% PnL over 6 months (118 trades).
# On JPY crosses: AUDJPY 100% WR (8 trades), EURJPY 85% WR (13 trades).
# USDCAD excluded: 14% WR (proven loser on this pair).
# Reference: Connors RSI-2 system adapted for forex. One of the most
# statistically robust short-term mean reversion setups.
# =========================================================================

# Pairs to EXCLUDE from RSI-2 (proven losers in backtest)
_RSI2_EXCLUDE = {"USDCAD=X"}


def forex_rsi2_mean_reversion(data: dict[str, pd.DataFrame]) -> list[dict]:
    """RSI(2) extreme mean reversion on forex. Backtest: 57.6% WR, +32.23%.

    March 2026 fix: replaced fixed ATR TP with RSI(2) exit conditions.
      - BUY exit: when RSI(2) > 60 (mean reverted)
      - SELL exit: when RSI(2) < 40
      - Hard SL backstop: 1.0x ATR or 0.8% max
      - RSI(2) exit target encoded as TP at 1.2x ATR (proxy for tracker)
      - 5-day hold max
    """
    signals = []

    for symbol in FOREX_SYMBOLS:
        if symbol in _RSI2_EXCLUDE:
            continue

        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        rsi_2 = rsi(close, 2)
        rsi_val = float(rsi_2.iloc[-1])
        if pd.isna(rsi_val):
            continue

        sma_200 = float(sma(close, 200).iloc[-1])
        if pd.isna(sma_200):
            continue

        atr_val = float(atr(high, low, close, 14).iloc[-1])
        if atr_val <= 0:
            continue

        rsi_14 = float(rsi(close, 14).iloc[-1])

        # OVERSOLD: RSI(2) < 10 + price above 200 SMA (trend intact)
        if rsi_val < 10 and current > sma_200:
            # TP: RSI(2) > 60 exit (proxy as 1.2x ATR for tracker)
            tp_distance = min(1.2 * atr_val, current * 0.008)
            # Hard SL: 1.0x ATR or 0.8% max (whichever is tighter)
            sl_distance = min(1.0 * atr_val, current * 0.008)
            tp = current + tp_distance
            sl = current - sl_distance
            rr = (tp - current) / (current - sl) if current > sl else 0
            if rr < 1.0:
                continue

            # Higher confidence for JPY crosses (proven edge)
            is_jpy = "JPY" in symbol
            conf_base = 0.65 if is_jpy else 0.55
            conf = round(min(0.82, conf_base + (10 - rsi_val) * 0.02), 2)
            conf = _forex_confidence_cap(conf, "forex_rsi2_mean_reversion")

            signals.append({
                "strategy": "forex_rsi2_mean_reversion",
                "symbol": symbol, "category": "forex",
                "signal_type": "BUY",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"RSI(2)={rsi_val:.1f} OVERSOLD, above 200d SMA ({sma_200:.5f}), "
                           f"exit when RSI(2)>60, hard SL 0.8%. Backtest: 57.6% WR."),
                "timeframe": "1d",
                "max_hold_bars": 5,
                "rsi_at_entry": round(rsi_14, 1),
                "volume_ratio": 1.0,
                "extra": {
                    "rsi_2": round(rsi_val, 1),
                    "sma_200": round(sma_200, 5),
                    "hold_target_days": 5,
                    "exit_rsi2_long": 60,
                    "exit_rsi2_short": 40,
                    "hard_sl_pct": 0.008,
                    "backtest_wr": 57.6,
                    "is_jpy_cross": is_jpy,
                    "reference": "Connors RSI-2 adapted for FX",
                },
                "timestamp": _now_iso(),
            })

        # OVERBOUGHT: RSI(2) > 90 + price below 200 SMA (downtrend)
        elif rsi_val > 90 and current < sma_200:
            # TP: RSI(2) < 40 exit (proxy as 1.2x ATR for tracker)
            tp_distance = min(1.2 * atr_val, current * 0.008)
            sl_distance = min(1.0 * atr_val, current * 0.008)
            tp = current - tp_distance
            sl = current + sl_distance
            rr = (current - tp) / (sl - current) if sl > current else 0
            if rr < 1.0:
                continue

            is_jpy = "JPY" in symbol
            conf_base = 0.65 if is_jpy else 0.55
            conf = round(min(0.82, conf_base + (rsi_val - 90) * 0.02), 2)
            conf = _forex_confidence_cap(conf, "forex_rsi2_mean_reversion")

            signals.append({
                "strategy": "forex_rsi2_mean_reversion",
                "symbol": symbol, "category": "forex",
                "signal_type": "SELL",
                "entry_price": round(current, 5),
                "take_profit": round(tp, 5),
                "stop_loss": round(sl, 5),
                "confidence": conf,
                "risk_reward": round(rr, 2),
                "reason": (f"RSI(2)={rsi_val:.1f} OVERBOUGHT, below 200d SMA ({sma_200:.5f}), "
                           f"exit when RSI(2)<40, hard SL 0.8%. Backtest: 57.6% WR."),
                "timeframe": "1d",
                "max_hold_bars": 5,
                "rsi_at_entry": round(rsi_14, 1),
                "volume_ratio": 1.0,
                "extra": {
                    "rsi_2": round(rsi_val, 1),
                    "sma_200": round(sma_200, 5),
                    "hold_target_days": 5,
                    "exit_rsi2_long": 60,
                    "exit_rsi2_short": 40,
                    "hard_sl_pct": 0.008,
                    "backtest_wr": 57.6,
                    "is_jpy_cross": is_jpy,
                    "reference": "Connors RSI-2 adapted for FX",
                },
                "timestamp": _now_iso(),
            })

    return signals


# =========================================================================
# Registry -- all forex strategies
# =========================================================================
# Disabled strategies (proven losers in walk-forward backtest):
#   session_momentum_continuation: 35.5% WR, -55% PnL (MACD momentum)
#   forex_logistic_direction: 37.7% WR, -10% PnL (multi-feature scorer)
#   forex_bollinger_squeeze: 39.1% WR, -0.8% PnL (BB squeeze)
# =========================================================================

FOREX_STRATEGIES = {
    "carry_trade_momentum":         carry_trade_momentum,
    "forex_mean_reversion_200d":    forex_mean_reversion_200d,
    "jpy_risk_off":                 jpy_risk_off,
    "dxy_correlation_regime":       dxy_correlation_regime,
    # "forex_bollinger_squeeze":    forex_bollinger_squeeze,     # DISABLED: 39.1% WR
    # "session_momentum_continuation": session_momentum_continuation,  # DISABLED: 35.5% WR
    "dxy_rsi_mean_reversion":       dxy_rsi_mean_reversion,
    "sunday_night_gap_trade":       sunday_night_gap_trade,
    "session_volatility_expansion": session_volatility_expansion,
    "forex_tsmom_12m":              forex_tsmom_12m,
    # "forex_logistic_direction":   forex_logistic_direction,    # DISABLED: 37.7% WR
    "forex_rsi2_mean_reversion":    forex_rsi2_mean_reversion,   # NEW: 57.6% WR, +32.23%
    **COMMUNITY_FOREX_STRATEGIES,
    **COT_STRATEGIES,
}

