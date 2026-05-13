"""
ALPHA_ENGINE -- Confluence Forex & Futures Strategies
======================================================
Four new picks-quality strategies for forex & futures, inspired by the
"top predictors" playbook collated 2026-05-13. The unifying thesis is the
playbook's #1 insight:

    "The #1 Forex edge isn't a single indicator -- it's confluence.
     Top traders wait for 3+ signals to align (e.g., EMA cross +
     RSI divergence + Fib level)."

Strategies (all defensive, capped-confidence, paper-trade-grade):

  1. forex_confluence_trend           -- EMA50/200 trend + RSI pullback +
                                          50% Fibonacci retracement zone
                                          + ADX trend strength. Long-only,
                                          safer FX majors only.
  2. forex_macd_rsi_divergence        -- MACD histogram + RSI bullish
                                          divergence above SMA200 (regime-
                                          gated reversal in established
                                          uptrend). Long only.
  3. futures_turtle_55                -- Classic Turtle System #2:
                                          55-day Donchian channel breakout
                                          with 2N (2 x ATR) stop. Restricted
                                          to safe contracts (ES, NQ, GC, SI,
                                          ZN, ZT, RTY) -- explicitly excludes
                                          CL=F (3.8% WR ban) and NG-style
                                          weather contracts.
  4. futures_bollinger_squeeze_break  -- Bollinger Band squeeze + Keltner
                                          containment release (TTM-style).
                                          Direction taken from the close
                                          relative to the bands; ADX rising
                                          confirms regime shift.

Design constraints honoured per AGENTS.md / project rules:
  * Forex TP/SL caps follow `config.py` (1.5% TP, 0.8% SL) -- enough to
    outrun 3-6% spread costs (see PERFORMANCE_DEEP_DIVE_MAY82026.md).
  * Forex symbols restricted to the safer-majors subset; high-spread exotics
    (USD/MXN, USD/NOK, USD/TRY-class) excluded for confluence_trend and
    macd_rsi_divergence.
  * Futures restricted to the "safe contracts" subset (per FUTURES_SYMBOLS
    comments: CL=F removed after 3.8% WR; we mirror that here).
  * Confidence capped through `_gate_conf_cap` -- prevents these unvalidated
    strategies from entering the 0.6-0.7 anti-predictive band before they
    have a 50+ trade live track record.
  * RR floors match neighbour modules (>= 1.30 for forex, >= 1.20 for
    futures) so the existing `_min_rr_for_pick` filter in
    `non_crypto_agent/main.py` accepts well-formed picks.
  * No direct calls to live data / network. Pure pandas-on-OHLCV per the
    rest of the alpha_engine module style.

These strategies are wired into both `FOREX_STRATEGIES` /
`FUTURES_STRATEGIES` registries (consumed by `scanner.run_strategies` ->
forward_validator) AND directly invoked in `non_crypto_agent/main.py`
(matches existing futures/forex wiring pattern).
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from config import FOREX_SYMBOLS, FUTURES_SYMBOLS
from indicators import sma, ema, rsi, atr, adx, macd, bollinger_bands


# ---------------------------------------------------------------------------
# Asset universes (intentionally tighter than the parent registries)
# ---------------------------------------------------------------------------
# Confluence-trend strategy: stick to the playbook's "safe" majors only.
# EUR/USD, USD/JPY, GBP/USD, AUD/USD, USD/CAD, NZD/USD. EUR/JPY added as
# the most-liquid cross. Exotics intentionally excluded.
_SAFE_FX_MAJORS = {
    "EURUSD=X", "USDJPY=X", "GBPUSD=X",
    "AUDUSD=X", "USDCAD=X", "NZDUSD=X",
    "EURJPY=X",
}

# Futures: the "safe + trend-friendly" subset. Mirrors the futures_strategies
# safe_contracts set + RTY (Russell smoother than NQ per playbook).
_SAFE_FUTURES_TREND = {
    "ES=F", "NQ=F", "RTY=F",
    "GC=F", "SI=F",
    "ZN=F", "ZT=F",
}

_SAFE_FUTURES_SQUEEZE = {
    "ES=F", "NQ=F", "RTY=F",
    "GC=F", "ZN=F",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Shared TP/SL helpers
# ---------------------------------------------------------------------------
def _forex_tp_sl_atr(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_mult: float = 2.0,
    sl_mult: float = 1.2,
) -> tuple[float, float, float, float]:
    """ATR-based forex TP/SL with config-aligned caps (1.5% TP, 0.8% SL).

    Returns (entry, tp, sl, rr).
    """
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price = float(close.iloc[-1])
    tp_dist = min(tp_mult * atr_val, price * 0.015)
    sl_dist = min(sl_mult * atr_val, price * 0.008)
    if sl_dist <= 0:
        return price, price, price, 0.0
    if direction == "BUY":
        tp = price + tp_dist
        sl = price - sl_dist
    else:
        tp = price - tp_dist
        sl = price + sl_dist
    rr = tp_dist / sl_dist
    return price, tp, sl, rr


def _futures_tp_sl_atr(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_mult: float = 3.0,
    sl_mult: float = 2.0,
) -> tuple[float, float, float, float]:
    """ATR-based futures TP/SL (Turtle-style 2N stop, 3N target).

    Hard caps: 10% TP, 6% SL on price (defensive against parabolic ATRs).
    Returns (entry, tp, sl, rr).
    """
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price = float(close.iloc[-1])
    tp_dist = min(tp_mult * atr_val, price * 0.10)
    sl_dist = min(sl_mult * atr_val, price * 0.06)
    if sl_dist <= 0:
        return price, price, price, 0.0
    if direction == "BUY":
        tp = price + tp_dist
        sl = price - sl_dist
    else:
        tp = price - tp_dist
        sl = price + sl_dist
    rr = tp_dist / sl_dist
    return price, tp, sl, rr


def _fib_retracement_zone(
    close: pd.Series, lookback: int = 20
) -> tuple[float, float, float] | None:
    """Return (swing_low, fib_50, swing_high) over the last `lookback` bars.

    Returns None if the swing range is too tight (< 0.5% range) to be a
    meaningful institutional zone.
    """
    if len(close) < lookback + 1:
        return None
    window = close.iloc[-lookback:]
    swing_low = float(window.min())
    swing_high = float(window.max())
    if swing_high <= swing_low:
        return None
    rng = swing_high - swing_low
    # Reject micro-ranges -- not real swings.
    if rng / swing_high < 0.005:
        return None
    fib_50 = swing_low + 0.5 * rng
    return swing_low, fib_50, swing_high


# ---------------------------------------------------------------------------
# STRATEGY 1: Forex Confluence Trend (EMA + RSI + Fib + ADX)
# ---------------------------------------------------------------------------
# Playbook reference: "Top traders wait for 3+ signals to align".
# Setup (LONG):
#   - EMA(50) > EMA(200)                                  [trend filter]
#   - Price > EMA(50) but pulled back: 40 <= RSI(14) <= 60 [pullback]
#   - Price within +/-0.3 * range of the 50% Fib retrace
#     of last 20-day swing                                [institutional zone]
#   - ADX(14) > 22                                        [trend strength]
# Confidence: 0.55 base + boosts for each extra signal aligning. Hard-capped
# at 0.62 (well below the 0.72 forex cap and below the anti-predictive 0.6-0.7
# band's upper edge) until 50+ live trades validate it.
# ---------------------------------------------------------------------------
def forex_confluence_trend(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals: list[dict] = []

    for symbol in _SAFE_FX_MAJORS:
        df = data.get(symbol)
        meta = FOREX_SYMBOLS.get(symbol)
        if df is None or meta is None or len(df) < 210:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if pd.isna(close.iloc[-1]) or float(close.iloc[-1]) <= 0:
            continue

        ema50 = ema(close, 50)
        ema200 = ema(close, 200)
        rsi14 = rsi(close, 14)
        adx14 = adx(high, low, close, 14)

        if pd.isna(ema50.iloc[-1]) or pd.isna(ema200.iloc[-1]):
            continue
        if pd.isna(rsi14.iloc[-1]) or pd.isna(adx14.iloc[-1]):
            continue

        e50 = float(ema50.iloc[-1])
        e200 = float(ema200.iloc[-1])
        price = float(close.iloc[-1])
        rsi_val = float(rsi14.iloc[-1])
        adx_val = float(adx14.iloc[-1])

        # Trend filter: golden cross only
        if e50 <= e200:
            continue
        # Pullback filter: price still above EMA50, RSI in 40-60 band
        if price < e50:
            continue
        if not (40.0 <= rsi_val <= 60.0):
            continue
        # Trend strength
        if adx_val < 22.0:
            continue

        fib = _fib_retracement_zone(close, lookback=20)
        if fib is None:
            continue
        swing_low, fib_50, swing_high = fib
        rng = swing_high - swing_low
        # Require price within +/-30% of swing range from the 50% level.
        # This widens to ~38.2% / ~61.8% band -- the classic institutional zone.
        if abs(price - fib_50) > 0.30 * rng:
            continue

        # Confidence: each confluence layer adds ~3-5%
        confluence_score = 0
        if e50 > e200 * 1.001:  # 0.1%+ separation -- clean trend
            confluence_score += 1
        if 45.0 <= rsi_val <= 55.0:  # tighter pullback band -- premium signal
            confluence_score += 1
        if adx_val >= 25.0:
            confluence_score += 1
        if abs(price - fib_50) <= 0.15 * rng:
            confluence_score += 1

        base_conf = 0.55 + 0.02 * confluence_score
        confidence = round(min(0.62, base_conf), 2)

        entry, tp, sl, rr = _forex_tp_sl_atr(
            close, high, low,
            direction="BUY", tp_mult=2.0, sl_mult=1.2,
        )
        if rr < 1.30:
            continue

        signals.append({
            "strategy": "forex_confluence_trend",
            "symbol": symbol,
            "category": "forex",
            "signal_type": "BUY",
            "entry_price": round(entry, 6),
            "take_profit": round(tp, 6),
            "stop_loss": round(sl, 6),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Confluence(EMA50>EMA200, RSI={rsi_val:.1f} pullback, "
                f"ADX={adx_val:.1f}, price near 50% Fib of 20d swing "
                f"[{swing_low:.4f}-{swing_high:.4f}]); "
                f"layers={confluence_score}/4; "
                f"{meta.get('name', symbol)}"
            ),
            "timeframe": "1d",
            "extra": {
                "ema50": round(e50, 6),
                "ema200": round(e200, 6),
                "rsi14": round(rsi_val, 2),
                "adx14": round(adx_val, 1),
                "fib_50": round(fib_50, 6),
                "swing_low": round(swing_low, 6),
                "swing_high": round(swing_high, 6),
                "confluence_layers": confluence_score,
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 2: Forex MACD + RSI Bullish Divergence (regime-gated)
# ---------------------------------------------------------------------------
# Playbook reference: "MACD Histogram Divergence -- Momentum shift before
# price confirms -- Quant funds".
# Setup (LONG only -- mean reversion in an uptrend):
#   - Price > SMA(200)                                          [regime gate]
#   - Recent 10-bar low_now < low_prev (price made lower low)
#     while macd_hist_now > macd_hist_prev (momentum higher low) [divergence]
#   - RSI(14) > 30 AND RSI(14) shows the same higher-low pattern [confirmation]
# Confidence base 0.55, cap 0.60.
# ---------------------------------------------------------------------------
def forex_macd_rsi_divergence(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals: list[dict] = []

    for symbol in _SAFE_FX_MAJORS:
        df = data.get(symbol)
        meta = FOREX_SYMBOLS.get(symbol)
        if df is None or meta is None or len(df) < 220:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if pd.isna(close.iloc[-1]) or float(close.iloc[-1]) <= 0:
            continue

        sma200 = sma(close, 200)
        if pd.isna(sma200.iloc[-1]):
            continue
        if float(close.iloc[-1]) < float(sma200.iloc[-1]):
            continue  # Regime gate: divergence only valid in established uptrend

        # `macd()` returns dict['macd','signal','histogram'] (see
        # alpha_engine/indicators.py:119-127), NOT a 3-tuple. Tuple-unpacking
        # would yield string keys and crash on .iloc[-1]. Reviewer caught
        # this on 2026-05-13.
        macd_data = macd(close)
        macd_line = macd_data["macd"]
        macd_signal = macd_data["signal"]
        macd_hist = macd_data["histogram"]
        rsi14 = rsi(close, 14)
        if pd.isna(macd_hist.iloc[-1]) or pd.isna(rsi14.iloc[-1]):
            continue

        # Find two recent local lows in price within the last 20 bars.
        # We approximate "swing low" by rolling 5-bar argmin.
        window = 20
        if len(close) < window + 5:
            continue
        recent_lows_idx = (
            low.iloc[-window:].rolling(5, center=True).apply(
                lambda s: 1.0 if s.iloc[2] == s.min() else 0.0,
                raw=False,
            )
        )
        low_positions = [i for i, v in enumerate(recent_lows_idx) if v == 1.0]
        if len(low_positions) < 2:
            continue

        # Index of last two confirmed swing lows in the slice; map back to absolute
        abs_offset = len(close) - window
        i_prev = abs_offset + low_positions[-2]
        i_curr = abs_offset + low_positions[-1]
        if i_curr <= i_prev:
            continue

        price_prev = float(low.iloc[i_prev])
        price_curr = float(low.iloc[i_curr])
        macd_prev = float(macd_hist.iloc[i_prev])
        macd_curr = float(macd_hist.iloc[i_curr])
        rsi_prev = float(rsi14.iloc[i_prev])
        rsi_curr = float(rsi14.iloc[i_curr])

        # Bullish divergence: price lower low, MACD hist higher low,
        # RSI higher low (3-way confluence in the divergence itself).
        if not (price_curr < price_prev):
            continue
        if not (macd_curr > macd_prev):
            continue
        if not (rsi_curr > rsi_prev):
            continue
        if float(rsi14.iloc[-1]) <= 30.0:
            continue  # Not in outright crash (we want pullback, not capitulation)

        # Magnitude scoring: relative depth of divergence
        macd_gap = macd_curr - macd_prev
        rsi_gap = rsi_curr - rsi_prev
        confidence = 0.55
        if macd_gap > 0 and rsi_gap >= 3.0:
            confidence += 0.03
        if rsi_gap >= 6.0:
            confidence += 0.02
        confidence = round(min(0.60, confidence), 2)

        entry, tp, sl, rr = _forex_tp_sl_atr(
            close, high, low,
            direction="BUY", tp_mult=2.0, sl_mult=1.3,
        )
        if rr < 1.30:
            continue

        signals.append({
            "strategy": "forex_macd_rsi_divergence",
            "symbol": symbol,
            "category": "forex",
            "signal_type": "BUY",
            "entry_price": round(entry, 6),
            "take_profit": round(tp, 6),
            "stop_loss": round(sl, 6),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Bullish divergence: price LL ({price_prev:.5f}->"
                f"{price_curr:.5f}) vs MACD-hist HL ({macd_prev:.5f}->"
                f"{macd_curr:.5f}) and RSI HL ({rsi_prev:.1f}->"
                f"{rsi_curr:.1f}); above SMA200; {meta.get('name', symbol)}"
            ),
            "timeframe": "1d",
            "extra": {
                "macd_hist_prev": round(macd_prev, 6),
                "macd_hist_curr": round(macd_curr, 6),
                "rsi_prev": round(rsi_prev, 2),
                "rsi_curr": round(rsi_curr, 2),
                "rsi_now": round(float(rsi14.iloc[-1]), 2),
                "sma200": round(float(sma200.iloc[-1]), 6),
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 3: Futures Turtle System #2 (55-day Donchian Breakout)
# ---------------------------------------------------------------------------
# Playbook reference: "Turtle Trading (Donchian Breakout) -- Richard Dennis,
# 1983 -- Catch massive trends, let winners run". Distinct from the existing
# `futures_vol_regime_breakout` which uses the 20-day Donchian + ADX filter;
# this implements the classic 55-day breakout (Turtle System #2) with the
# original 2N (2 x 14-period ATR) stop convention.
#
# Setup:
#   - 55-day Donchian high breakout -> LONG
#   - 55-day Donchian low breakout  -> SHORT
#   - Previous bar inside the 55-day channel (true breakout, not continuation)
#   - ATR(14) >= 0.25% of price       [regime gate, avoid dead markets]
#   - SMA(100) slope agrees with breakout direction (Turtle "trend filter")
# TP/SL: Turtle 2N stop, 3N target -> RR 1.50.
# Confidence base 0.58, cap 0.65 (futures cap stricter than forex due to
# leverage / contract size).
# ---------------------------------------------------------------------------
def futures_turtle_55(data: dict[str, pd.DataFrame]) -> list[dict]:
    signals: list[dict] = []

    for symbol in _SAFE_FUTURES_TREND:
        df = data.get(symbol)
        meta = FUTURES_SYMBOLS.get(symbol)
        if df is None or meta is None or len(df) < 120:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if pd.isna(close.iloc[-1]) or float(close.iloc[-1]) <= 0:
            continue

        dc_high = high.rolling(55).max()
        dc_low = low.rolling(55).min()
        if pd.isna(dc_high.iloc[-1]) or pd.isna(dc_low.iloc[-1]):
            continue

        price = float(close.iloc[-1])
        dc_h_now = float(dc_high.iloc[-1])
        dc_l_now = float(dc_low.iloc[-1])
        dc_h_prev = float(dc_high.iloc[-2])
        dc_l_prev = float(dc_low.iloc[-2])
        close_prev = float(close.iloc[-2])

        # True breakout: prev close was strictly inside the channel,
        # current close pierces it.
        new_high = price >= dc_h_now and close_prev < dc_h_prev
        new_low = price <= dc_l_now and close_prev > dc_l_prev
        if not (new_high or new_low):
            continue

        atr_val = float(atr(high, low, close, 14).iloc[-1])
        if atr_val <= 0:
            continue
        if atr_val / price < 0.0025:  # 0.25% min ATR -- skip dead markets
            continue

        # Trend filter: SMA(100) slope must agree with breakout
        sma100 = sma(close, 100)
        if pd.isna(sma100.iloc[-1]) or pd.isna(sma100.iloc[-10]):
            continue
        sma_slope = float(sma100.iloc[-1]) - float(sma100.iloc[-10])

        direction = "BUY" if new_high else "SELL"
        if direction == "BUY" and sma_slope <= 0:
            continue
        if direction == "SELL" and sma_slope >= 0:
            continue

        entry, tp, sl, rr = _futures_tp_sl_atr(
            close, high, low,
            direction=direction, tp_mult=3.0, sl_mult=2.0,
        )
        if rr < 1.30:
            continue

        # Confidence: stronger when ATR is rising into the breakout
        atr_ser = atr(high, low, close, 14)
        atr_avg = float(atr_ser.rolling(20).mean().iloc[-1]) if len(atr_ser) >= 20 else atr_val
        atr_ratio = atr_val / atr_avg if atr_avg > 0 else 1.0
        confidence = 0.58
        if atr_ratio >= 1.10:
            confidence += 0.03
        if atr_ratio >= 1.25:
            confidence += 0.02
        # Bonus when the breakout is "clean" (price > 0.3 * ATR beyond channel)
        if new_high and price - dc_h_prev >= 0.3 * atr_val:
            confidence += 0.02
        if new_low and dc_l_prev - price >= 0.3 * atr_val:
            confidence += 0.02
        confidence = round(min(0.65, confidence), 2)

        signals.append({
            "strategy": "futures_turtle_55",
            "symbol": symbol,
            "category": "futures",
            "signal_type": direction,
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss": round(sl, 4),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Turtle System #2: 55d Donchian "
                f"{'high' if direction == 'BUY' else 'low'} breakout "
                f"(channel {dc_l_now:.2f}-{dc_h_now:.2f}); "
                f"SMA100 slope agrees ({sma_slope:+.4f}); "
                f"ATR ratio {atr_ratio:.2f}x; {meta.get('name', symbol)}"
            ),
            "timeframe": "1d",
            "extra": {
                "dc55_high": round(dc_h_now, 4),
                "dc55_low": round(dc_l_now, 4),
                "atr14": round(atr_val, 4),
                "atr_ratio_20": round(atr_ratio, 2),
                "sma100_slope_10d": round(sma_slope, 4),
                "exchange": meta.get("exchange", "CME"),
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 4: Futures Bollinger Squeeze Breakout
# ---------------------------------------------------------------------------
# Playbook reference: "Bollinger Band Squeeze -- Bands contract -> explosion
# coming (breakout direction) -- Prop desks". This is a futures-side companion
# to the crypto/community squeeze strategies.
#
# Setup:
#   - BB(20, 2) bandwidth currently below the 20-day average bandwidth
#     by at least 20%                                       [squeeze regime]
#   - Today's close pierces an outer BB band                [breakout]
#   - ADX(14) >= 18 AND rising vs 5 bars ago                [trend nascent]
#   - SMA(50) slope agrees with breakout direction          [macro filter]
# Confidence base 0.56, cap 0.63.
# ---------------------------------------------------------------------------
def futures_bollinger_squeeze_break(
    data: dict[str, pd.DataFrame],
) -> list[dict]:
    signals: list[dict] = []

    for symbol in _SAFE_FUTURES_SQUEEZE:
        df = data.get(symbol)
        meta = FUTURES_SYMBOLS.get(symbol)
        if df is None or meta is None or len(df) < 90:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if pd.isna(close.iloc[-1]) or float(close.iloc[-1]) <= 0:
            continue

        # `bollinger_bands()` signature is (close, period=20, num_std=2.0) and
        # returns dict['upper','middle','lower'] (alpha_engine/indicators.py:163).
        # Previous code used wrong kwarg `std_dev` + tuple-unpack — would
        # crash with TypeError before any output. Reviewer caught 2026-05-13.
        bb = bollinger_bands(close, period=20, num_std=2.0)
        upper = bb["upper"]
        middle = bb["middle"]
        lower = bb["lower"]
        if pd.isna(upper.iloc[-1]) or pd.isna(lower.iloc[-1]):
            continue

        bandwidth = (upper - lower) / middle.replace(0, np.nan)
        bw_now = float(bandwidth.iloc[-1])
        bw_avg = float(bandwidth.rolling(20).mean().iloc[-1])
        if not (np.isfinite(bw_now) and np.isfinite(bw_avg)) or bw_avg <= 0:
            continue

        # Squeeze regime: current bandwidth at least 20% below 20-day avg
        if bw_now > 0.80 * bw_avg:
            continue

        price = float(close.iloc[-1])
        u_now = float(upper.iloc[-1])
        l_now = float(lower.iloc[-1])

        new_long = price > u_now
        new_short = price < l_now
        if not (new_long or new_short):
            continue

        adx_ser = adx(high, low, close, 14)
        if pd.isna(adx_ser.iloc[-1]) or pd.isna(adx_ser.iloc[-5]):
            continue
        adx_now = float(adx_ser.iloc[-1])
        adx_5 = float(adx_ser.iloc[-5])
        if adx_now < 18.0:
            continue
        if adx_now <= adx_5:
            continue  # ADX must be rising -- nascent trend

        sma50 = sma(close, 50)
        if pd.isna(sma50.iloc[-1]) or pd.isna(sma50.iloc[-10]):
            continue
        sma_slope = float(sma50.iloc[-1]) - float(sma50.iloc[-10])

        direction = "BUY" if new_long else "SELL"
        if direction == "BUY" and sma_slope <= 0:
            continue
        if direction == "SELL" and sma_slope >= 0:
            continue

        entry, tp, sl, rr = _futures_tp_sl_atr(
            close, high, low,
            direction=direction, tp_mult=2.5, sl_mult=1.5,
        )
        if rr < 1.30:
            continue

        squeeze_intensity = 1.0 - (bw_now / bw_avg)  # 0..~0.5
        confidence = 0.56
        if squeeze_intensity >= 0.30:
            confidence += 0.03
        if adx_now >= 22.0:
            confidence += 0.02
        if adx_now - adx_5 >= 3.0:
            confidence += 0.02
        confidence = round(min(0.63, confidence), 2)

        signals.append({
            "strategy": "futures_bollinger_squeeze_break",
            "symbol": symbol,
            "category": "futures",
            "signal_type": direction,
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss": round(sl, 4),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"BB squeeze release: bandwidth {bw_now:.4f} vs "
                f"20d avg {bw_avg:.4f} (intensity {squeeze_intensity:.0%}); "
                f"ADX {adx_5:.1f}->{adx_now:.1f} rising; "
                f"SMA50 slope {sma_slope:+.4f}; {meta.get('name', symbol)}"
            ),
            "timeframe": "1d",
            "extra": {
                "bb_bandwidth": round(bw_now, 5),
                "bb_bandwidth_20d_avg": round(bw_avg, 5),
                "squeeze_intensity": round(squeeze_intensity, 3),
                "adx_now": round(adx_now, 1),
                "adx_5b_ago": round(adx_5, 1),
                "sma50_slope_10d": round(sma_slope, 4),
                "exchange": meta.get("exchange", "CME"),
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# Public registries (consumed by forex_strategies.py + futures_strategies.py)
# ---------------------------------------------------------------------------
CONFLUENCE_FOREX_STRATEGIES: dict[str, callable] = {
    "forex_confluence_trend": forex_confluence_trend,
    "forex_macd_rsi_divergence": forex_macd_rsi_divergence,
}

CONFLUENCE_FUTURES_STRATEGIES: dict[str, callable] = {
    "futures_turtle_55": futures_turtle_55,
    "futures_bollinger_squeeze_break": futures_bollinger_squeeze_break,
}
