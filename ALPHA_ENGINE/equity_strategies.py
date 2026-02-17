"""
ALPHA_ENGINE — Equity Strategies (Stocks, Penny, Meme)
=======================================================
6 strategies covering large-cap stocks, penny stocks, and meme stocks.
Each has distinct risk profiles and signal characteristics.

Penny/meme stocks: wider stops, shorter hold, momentum-focused.
Large-cap stocks: tighter stops, longer hold, factor-based.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

from config import EQUITY_SYMBOLS, CATEGORY_RISK
from community_strategies import COMMUNITY_EQUITY_STRATEGIES
from indicators import (
    sma, ema, rsi, atr, adx, macd, bollinger_bands,
    volume_ratio, zscore, rolling_beta,
    detect_support_resistance,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_cat(symbol: str) -> str:
    return EQUITY_SYMBOLS.get(symbol, {}).get("cat", "stock")


# =========================================================================
# STRATEGY 1: 12-Month Momentum Factor (skip last month)
# =========================================================================
# Reference: Jegadeesh & Titman (1993), "Returns to Buying Winners and
# Selling Losers". One of the most replicated anomalies in finance.
# Buy top decile by 12-month return (skipping most recent month to
# avoid short-term reversal). Sharpe ~0.9-1.3.
# =========================================================================

def momentum_factor_12m(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy stocks with strongest 12-month momentum (skip last month)."""
    signals = []
    momentum_scores = []

    for symbol in EQUITY_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 260:
            continue

        close = df["Close"]
        # 12-month return, skipping last 21 trading days (1 month)
        ret_12m = float(close.iloc[-22] / close.iloc[-252] - 1)
        momentum_scores.append((symbol, ret_12m, df))

    if len(momentum_scores) < 5:
        return signals

    # Sort by momentum, take top quartile
    momentum_scores.sort(key=lambda x: x[1], reverse=True)
    top_n = max(3, len(momentum_scores) // 4)

    for symbol, mom, df in momentum_scores[:top_n]:
        if mom < 0.05:
            continue  # Need positive momentum

        close = df["Close"]
        current = float(close.iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])

        if rsi_val > 80:
            continue  # Overextended

        # Trend confirmation: above 50d SMA
        sma_50 = float(sma(close, 50).iloc[-1])
        if current < sma_50:
            continue

        cat = _get_cat(symbol)
        sl_pct, tp_pct, _ = CATEGORY_RISK.get(cat, (-0.06, 0.12, 10))
        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp = current + 3.0 * atr_val
        sl = current + 1.5 * atr_val * (-1)  # Below entry

        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.3:
            continue

        signals.append({
            "strategy": "momentum_factor_12m",
            "symbol": symbol, "category": cat,
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(min(0.80, 0.50 + mom * 0.5), 2),
            "risk_reward": round(rr, 2),
            "reason": (f"Top momentum (12m return={mom*100:.1f}%), "
                       f"above 50d SMA, RSI={rsi_val:.0f}"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"momentum_12m": round(mom, 4)},
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 2: Penny Stock Volume Breakout
# =========================================================================
# Penny stocks are driven by volume. When a penny stock breaks above
# its 20-day high with 5x average volume, it signals institutional
# or whale accumulation. Tight timeframe (5-7 days).
# Reference: Empirical — penny stock breakout patterns.
# =========================================================================

def penny_volume_breakout(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy penny stocks on volume breakout above 20d high."""
    signals = []
    penny_symbols = [s for s, info in EQUITY_SYMBOLS.items() if info.get("cat") == "penny"]

    for symbol in penny_symbols:
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high = df["High"]
        volume = df["Volume"]
        current = float(close.iloc[-1])

        # Breakout above 20d high
        high_20d = float(high.iloc[-21:-1].max())
        if current <= high_20d:
            continue

        # Volume spike: > 4x average
        vol_r = float(volume_ratio(volume).iloc[-1])
        if vol_r < 4.0:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])
        if rsi_val > 85:
            continue

        # Wider TP/SL for penny stocks
        atr_val = float(atr(high, df["Low"], close).iloc[-1])
        tp = current + 4.0 * atr_val
        sl = high_20d * 0.97  # SL just below breakout level

        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.5:
            continue

        signals.append({
            "strategy": "penny_volume_breakout",
            "symbol": symbol, "category": "penny",
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(min(0.70, 0.40 + vol_r * 0.03), 2),
            "risk_reward": round(rr, 2),
            "reason": (f"20d breakout ({high_20d:.2f}->{current:.2f}), "
                       f"vol spike {vol_r:.1f}x, RSI={rsi_val:.0f}"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "volume_ratio": round(vol_r, 2),
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 3: Meme Stock Social Velocity
# =========================================================================
# Meme stocks move on social sentiment and retail herd behavior.
# Proxy: extreme volume acceleration (5d vol trend increasing)
# + price breaking above 10d high + positive momentum.
# This catches the early phase of meme rallies.
# Reference: Behavioral finance — Barber & Odean (2008).
# =========================================================================

def meme_social_velocity(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy meme stocks on volume acceleration + breakout."""
    signals = []
    meme_symbols = [s for s, info in EQUITY_SYMBOLS.items() if info.get("cat") == "meme"]

    for symbol in meme_symbols:
        df = data.get(symbol)
        if df is None or len(df) < 15:
            continue

        close = df["Close"]
        volume = df["Volume"]
        current = float(close.iloc[-1])

        # Volume acceleration: today > yesterday > day before
        if len(volume) < 3:
            continue
        vol_accel = (float(volume.iloc[-1]) > float(volume.iloc[-2]) >
                     float(volume.iloc[-3]))
        if not vol_accel:
            continue

        # Volume spike
        vol_r = float(volume_ratio(volume).iloc[-1])
        if vol_r < 3.0:
            continue

        # Breakout above 10d high
        high_10d = float(df["High"].iloc[-11:-1].max())
        if current <= high_10d:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])

        # Meme stocks: very wide TP, moderate SL
        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp = current + 5.0 * atr_val  # Wide target for meme moves
        sl = current - 2.0 * atr_val

        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.3:
            continue

        signals.append({
            "strategy": "meme_social_velocity",
            "symbol": symbol, "category": "meme",
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(min(0.65, 0.35 + vol_r * 0.03), 2),
            "risk_reward": round(rr, 2),
            "reason": (f"Volume accelerating (3d consecutive increase), "
                       f"vol={vol_r:.1f}x, 10d breakout, RSI={rsi_val:.0f}"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "volume_ratio": round(vol_r, 2),
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 4: Quality + Value Composite
# =========================================================================
# Reference: Asness, Frazzini & Pedersen (2019), "Quality Minus Junk".
# High-quality companies at reasonable valuations outperform.
# Quality proxy: low volatility + high momentum + trend stability.
# Value proxy: below 52-week midpoint.
# =========================================================================

def quality_value_composite(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy high-quality stocks at reasonable valuations."""
    signals = []
    stock_symbols = [s for s, info in EQUITY_SYMBOLS.items() if info.get("cat") == "stock"]

    scores = []
    for symbol in stock_symbols:
        df = data.get(symbol)
        if df is None or len(df) < 252:
            continue

        close = df["Close"]
        returns = close.pct_change()
        current = float(close.iloc[-1])

        # Quality: inverse volatility (stability)
        vol_60d = float(returns.iloc[-60:].std())
        if vol_60d == 0:
            continue
        stability = 1.0 / vol_60d

        # Quality: trend consistency (R² approximation via correlation with time)
        x = np.arange(60)
        y = close.iloc[-60:].values
        if np.std(y) == 0:
            continue
        corr = np.corrcoef(x, y)[0, 1]
        trend_r2 = corr ** 2

        # Value: distance from 52-week high (closer to low = better value)
        high_52w = float(close.iloc[-252:].max())
        low_52w = float(close.iloc[-252:].min())
        value_score = 1.0 - (current - low_52w) / max(high_52w - low_52w, 0.01)

        # Composite
        composite = stability * 0.3 + trend_r2 * 0.4 + value_score * 0.3
        scores.append((symbol, composite, df))

    if len(scores) < 3:
        return signals

    scores.sort(key=lambda x: x[1], reverse=True)
    top_n = max(2, len(scores) // 4)

    for symbol, score, df in scores[:top_n]:
        close = df["Close"]
        current = float(close.iloc[-1])

        # Must be above 200d SMA (trend filter)
        sma_200 = sma(close, 200)
        sma_val = float(sma_200.iloc[-1])
        if pd.isna(sma_val) or current < sma_val:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])
        if rsi_val > 75:
            continue

        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp = current + 3.0 * atr_val
        sl = current - 1.5 * atr_val

        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.5:
            continue

        signals.append({
            "strategy": "quality_value_composite",
            "symbol": symbol, "category": "stock",
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(min(0.80, 0.45 + score * 0.1), 2),
            "risk_reward": round(rr, 2),
            "reason": (f"Quality-value composite score={score:.2f}, "
                       f"above 200d SMA, RSI={rsi_val:.0f}"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"composite_score": round(score, 4)},
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 5: Intermarket Risk-On Flow
# =========================================================================
# When SPY and QQQ both show positive momentum + declining VIX proxy
# + HYG (high yield bonds) outperforming TLT (treasuries) -> risk-on.
# In risk-on, buy high-beta tech names.
# Reference: Cross-asset momentum — Asness et al. (2013).
# =========================================================================

def intermarket_risk_on(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy high-beta stocks when intermarket signals confirm risk-on."""
    signals = []

    spy = data.get("SPY")
    qqq = data.get("QQQ")
    if spy is None or qqq is None or len(spy) < 30 or len(qqq) < 30:
        return signals

    spy_close = spy["Close"]
    qqq_close = qqq["Close"]

    # Both above 20d SMA
    spy_above = float(spy_close.iloc[-1]) > float(sma(spy_close, 20).iloc[-1])
    qqq_above = float(qqq_close.iloc[-1]) > float(sma(qqq_close, 20).iloc[-1])
    if not (spy_above and qqq_above):
        return signals

    # VIX proxy declining (SPY 20d vol decreasing)
    spy_returns = spy_close.pct_change()
    vol_recent = float(spy_returns.iloc[-10:].std())
    vol_prior = float(spy_returns.iloc[-20:-10].std())
    if vol_recent > vol_prior:
        return signals  # Vol expanding = not risk-on

    # Buy high-beta tech
    high_beta_targets = ["NVDA", "TSLA", "AMD", "COIN", "MSTR"]
    for symbol in high_beta_targets:
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])

        if rsi_val > 75:
            continue

        # Must be above 20d SMA
        if current < float(sma(close, 20).iloc[-1]):
            continue

        cat = _get_cat(symbol)
        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp = current + 3.5 * atr_val
        sl = current - 1.5 * atr_val

        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < 1.5:
            continue

        signals.append({
            "strategy": "intermarket_risk_on",
            "symbol": symbol, "category": cat,
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(0.65, 2),
            "risk_reward": round(rr, 2),
            "reason": (f"Risk-on confirmed (SPY+QQQ above 20d SMA, vol declining), "
                       f"RSI={rsi_val:.0f}"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# STRATEGY 6: Support/Resistance Bounce (universal)
# =========================================================================
# Price bouncing off historical support with volume confirmation.
# Works on all equity categories. Uses local min/max clustering
# to find key levels.
# Reference: Edwards & Magee (1948), classical charting.
# =========================================================================

def support_resistance_bounce(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy at support levels with volume confirmation."""
    signals = []
    for symbol in EQUITY_SYMBOLS:
        df = data.get(symbol)
        if df is None or len(df) < 65:
            continue

        close = df["Close"]
        current = float(close.iloc[-1])

        levels = detect_support_resistance(close, lookback=60, num_levels=3)
        if not levels["support"]:
            continue

        # Check if price is near a support level (within 2%)
        nearest_support = levels["support"][0]
        distance_pct = (current - nearest_support) / nearest_support

        if not (0.0 <= distance_pct <= 0.025):
            continue  # Not near support

        # Must show a bounce (today higher than yesterday)
        if close.iloc[-1] <= close.iloc[-2]:
            continue

        # Volume confirmation
        vol_r = float(volume_ratio(df["Volume"]).iloc[-1])
        if vol_r < 1.0:
            continue

        rsi_val = float(rsi(close, 14).iloc[-1])
        if rsi_val > 60:
            continue

        cat = _get_cat(symbol)
        atr_val = float(atr(df["High"], df["Low"], close).iloc[-1])
        tp_target = levels["resistance"][0] if levels["resistance"] else current + 3.0 * atr_val
        sl = nearest_support * 0.97

        rr = (tp_target - current) / (current - sl) if current > sl else 0
        if rr < 1.5:
            continue

        signals.append({
            "strategy": "support_resistance_bounce",
            "symbol": symbol, "category": cat,
            "signal_type": "BUY",
            "entry_price": round(current, 2),
            "take_profit": round(tp_target, 2),
            "stop_loss": round(sl, 2),
            "confidence": round(min(0.72, 0.50 + vol_r * 0.04), 2),
            "risk_reward": round(rr, 2),
            "reason": (f"Bouncing off support ({nearest_support:.2f}), "
                       f"distance={distance_pct*100:.1f}%, vol={vol_r:.1f}x"),
            "timeframe": "1d",
            "rsi_at_entry": round(rsi_val, 1),
            "volume_ratio": round(vol_r, 2),
            "extra": {"support": nearest_support, "resistance": levels["resistance"][:2]},
            "timestamp": _now_iso(),
        })
    return signals


# =========================================================================
# Registry — all equity strategies
# =========================================================================

EQUITY_STRATEGIES = {
    "momentum_factor_12m":         momentum_factor_12m,
    "penny_volume_breakout":       penny_volume_breakout,
    "meme_social_velocity":        meme_social_velocity,
    "quality_value_composite":     quality_value_composite,
    "intermarket_risk_on":         intermarket_risk_on,
    "support_resistance_bounce":   support_resistance_bounce,
    **COMMUNITY_EQUITY_STRATEGIES,
}

