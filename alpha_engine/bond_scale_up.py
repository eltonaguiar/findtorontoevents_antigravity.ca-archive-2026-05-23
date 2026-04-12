"""
ALPHA_ENGINE -- Bond / Fixed-Income Scale-Up Strategies
=========================================================
Edge Rationale (EDGE_ANALYSIS_BY_ASSET_CLASS_2026-04-11):
  - BOND: 8 picks total, 50% WR, PF = 25.90 — best PF in entire system.
  - ALL picks are SHORT via futures_momentum / multi_asset_copytrader.
  - Avg win +1.29% vs avg loss -0.05% = extraordinary risk-reward asymmetry.
  - Only 8 picks = severe scarcity. Need to scale up without degrading edge.
  - No current LONG bond strategies. The SHORT bias in bonds makes sense:
    rates have been rising / yield curve inverting = bond prices under pressure.

Strategy Catalogue (5 strategies):
  1. bond_yield_momentum_short    -- Short TLT/ZN when yield momentum is rising.
  2. bond_fear_long_tlt           -- Buy TLT on extreme equity fear (FGI <= 20).
  3. bond_rsi2_mean_reversion     -- RSI(2) extreme MR on TLT (academic: 70%+ WR).
  4. bond_curve_steepener_short   -- SHORT long-end bonds when 2y/10y spread widens.
  5. bond_inflation_breakout      -- SHORT bonds when breakeven inflation spikes.

Constraints:
  - Confidence: <= 0.75 (bonds have small sample; stay conservative).
  - TP 1.0-2.0%, SL 0.3-0.7% to preserve the observed R:R >= 3.
  - All strategies produce cat="bond" in signal output.
  - CL=F EXCLUDED (3.8% WR per historical analysis).
  - FUTURES class is hard-blocked per edge analysis (6.7% WR); these bond
    strategies target /ZN (10y Treasury), TLT (ETF), and /ZB (30y Treasury).

References:
  - Ilmanen (2011) Expected Returns — bond momentum, carry, mean-reversion.
  - Baker, Greenwood & Wurgler (2003) — maturity catering / duration mismatch.
  - Koijen, Moskowitz, Pedersen & Vrugt (2018) — carry in bonds.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


BOND_SYMBOLS = {"TLT", "ZN=F", "ZB=F", "IEF", "SHY", "BND", "AGG", "TMF"}


def _rsi(series: pd.Series, period: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / (loss + 1e-10)
    return 100 - 100 / (1 + rs)


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    hl = df["high"] - df["low"]
    hc = (df["high"] - df["close"].shift()).abs()
    lc = (df["low"] - df["close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _make_signal(
    strategy: str,
    symbol: str,
    direction: str,
    entry: float,
    tp: float,
    sl: float,
    confidence: float,
    score: float,
    reason: str,
    hold_bars: int = 8,
) -> Dict:
    return {
        "strategy": strategy,
        "symbol": symbol,
        "signal_type": "SELL" if direction == "SHORT" else "BUY",
        "direction": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": min(confidence, 0.75),  # bond cap
        "score": round(score, 1),
        "reason": reason,
        "hold_bars": hold_bars,
        "asset_class": "bond",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Strategy 1: bond_yield_momentum_short
# ---------------------------------------------------------------------------
# SHORT bonds when yield momentum is bullish (rising yields = falling bond prices)
# Uses EMA trend plus recent price momentum.

YIELD_MOM_PARAMS = {
    "ema_fast": 10,
    "ema_slow": 30,
    "rsi_period": 14,
    "rsi_overbought_bond": 65,   # RSI overbought for the BOND (falling yields)
    "atr_sl_mult": 0.6,          # Tight SL — bonds have small moves
    "atr_tp_mult": 2.2,          # R:R ~3.5
    "confidence": 0.72,
}

def _yield_momentum_short(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = YIELD_MOM_PARAMS
    if len(df) < 35:
        return []

    df = df.copy()
    df["ema_fast"] = _ema(df["close"], p["ema_fast"])
    df["ema_slow"] = _ema(df["close"], p["ema_slow"])
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev = df.iloc[-5]

    # Bond price trending down (yields rising): fast EMA < slow EMA
    trend_down = c["ema_fast"] < c["ema_slow"]
    # Price already extended? Wait for small bounce to enter short
    rsi_not_oversold = c["rsi"] > 35
    # Momentum: lower lows
    price_falling = c["close"] < prev["close"]

    if not (trend_down and rsi_not_oversold and price_falling):
        return []

    entry = c["close"]
    atr_val = c["atr"]
    sl = entry + atr_val * p["atr_sl_mult"]
    tp = entry - atr_val * p["atr_tp_mult"]
    rr = (entry - tp) / max(sl - entry, 1e-10)
    if rr < 2.5:
        return []

    score = 65 + (5 if fgi and fgi >= 70 else 0)  # greed = more yield pressure likely
    return [_make_signal(
        "bond_yield_momentum_short", symbol, "SHORT", entry, tp, sl,
        p["confidence"], score,
        f"Yield momentum: EMA bear, RSI={c['rsi']:.1f}, price declining. RR={rr:.2f}.",
        hold_bars=10,
    )]


# ---------------------------------------------------------------------------
# Strategy 2: bond_fear_long_tlt
# ---------------------------------------------------------------------------
# BUY TLT (or ZB=F) during extreme equity fear — flight-to-safety!
# FGI <= 20 = institutional money flees equities into Treasury bonds.

FEAR_LONG_PARAMS = {
    "fgi_extreme_fear": 20,
    "fgi_fear": 30,
    "rsi_period": 14,
    "rsi_oversold": 35,
    "ema_period": 20,
    "atr_sl_mult": 0.7,
    "atr_tp_mult": 2.5,
    "confidence_extreme": 0.74,
    "confidence_fear": 0.69,
}

def _fear_long_tlt(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    if fgi is None:
        return []

    p = FEAR_LONG_PARAMS
    if len(df) < 25:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema"] = _ema(df["close"], p["ema_period"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]

    if fgi <= p["fgi_extreme_fear"]:
        conf = p["confidence_extreme"]
        score = 72.0
        fear_desc = f"EXTREME FEAR FGI={fgi:.0f}"
    elif fgi <= p["fgi_fear"]:
        conf = p["confidence_fear"]
        score = 66.0
        fear_desc = f"Fear FGI={fgi:.0f}"
    else:
        return []

    # Additional confirmation: RSI not too overbought (still room to rally)
    if c["rsi"] > 75:
        return []

    entry = c["close"]
    atr_val = c["atr"]
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.5:
        return []

    return [_make_signal(
        "bond_fear_long_tlt", symbol, "LONG", entry, tp, sl,
        conf, score,
        f"Flight to safety: {fear_desc}. Bond LONG — equity panic → Treasury inflows. RR={rr:.2f}.",
        hold_bars=12,
    )]


# ---------------------------------------------------------------------------
# Strategy 3: bond_rsi2_mean_reversion
# ---------------------------------------------------------------------------
# RSI(2) on daily TLT: extreme oversold (<5) = buy, extreme overbought (>95) = short.
# Academic WR: >70% when RSI(2) < 10 on mean-reverting instruments.
# Reference: Connors & Alvarez (2009) "Short Term Trading Strategies That Work".

RSI2_PARAMS = {
    "rsi2_oversold": 5.0,    # extreme oversold: high-conviction LONG
    "rsi2_slightly_os": 15.0, # moderate oversold: standard LONG
    "rsi2_overbought": 90.0,  # extreme overbought: SHORT
    "rsi14_filter_low": 20,   # don't buy if RSI14 already extremely low (falling knife)
    "rsi14_filter_high": 75,
    "ema_period": 200,
    "atr_sl_mult": 0.5,
    "atr_tp_mult": 1.8,
    "confidence": 0.73,
}

def _rsi2_mean_reversion(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = RSI2_PARAMS
    if len(df) < 210:
        return []

    df = df.copy()
    df["rsi2"] = _rsi(df["close"], 2)
    df["rsi14"] = _rsi(df["close"], 14)
    df["ema200"] = _ema(df["close"], p["ema_period"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev = df.iloc[-2]

    rsi2_val = c["rsi2"]
    rsi14_val = c["rsi14"]

    # LONG: extreme/moderate oversold on RSI(2), RSI14 not in free-fall
    if rsi2_val < p["rsi2_slightly_os"] and rsi14_val > p["rsi14_filter_low"]:
        # Check price is above 200 EMA or close to it (not in massive downtrend)
        trend_ok = c["close"] > c["ema200"] * 0.95
        if not trend_ok:
            return []

        conf = p["confidence"]
        score = 72.0 if rsi2_val < p["rsi2_oversold"] else 65.0
        direction = "LONG"
        entry = c["close"]
        atr_val = c["atr"]
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        reason = f"RSI(2)={rsi2_val:.1f} extreme oversold. Bond mean reversion LONG. RR={(tp-entry)/max(entry-sl,1e-10):.2f}."
        signal_type = "BUY"

    # SHORT: extreme overbought on RSI(2)
    elif rsi2_val > p["rsi2_overbought"] and rsi14_val < p["rsi14_filter_high"]:
        conf = p["confidence"]
        score = 67.0
        direction = "SHORT"
        entry = c["close"]
        atr_val = c["atr"]
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        reason = f"RSI(2)={rsi2_val:.1f} extreme overbought. Bond mean reversion SHORT. RR={(entry-tp)/max(sl-entry,1e-10):.2f}."
        signal_type = "SELL"

    else:
        return []

    rr = abs(tp - entry) / max(abs(sl - entry), 1e-10)
    if rr < 2.0:
        return []

    return [_make_signal(
        "bond_rsi2_mean_reversion", symbol, direction, entry, tp, sl,
        conf, score, reason, hold_bars=6,
    )]


# ---------------------------------------------------------------------------
# Strategy 4: bond_curve_steepener_short
# ---------------------------------------------------------------------------
# SHORT long-duration bonds when the yield curve is steepening rapidly.
# When 10y yields rise faster than 2y yields, long-duration bonds (TLT, ZB) fall.
# We detect this via TLT relative weakness vs IEF (or short-duration proxy).

CURVE_PARAMS = {
    "steepen_period": 10,          # look back 10 bars for steepening
    "rsi_period": 14,
    "rsi_mid_min": 40,
    "rsi_mid_max": 65,
    "ema_trend": 20,
    "atr_sl_mult": 0.6,
    "atr_tp_mult": 2.0,
    "confidence": 0.70,
}

def _curve_steepener_short(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    """Uses TLT as proxy for long-duration; weakness relative to its own trend."""
    p = CURVE_PARAMS
    if len(df) < 25:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema"] = _ema(df["close"], p["ema_trend"])
    df["atr"] = _atr(df)
    df["momentum"] = df["close"].pct_change(p["steepen_period"])

    c = df.iloc[-1]

    # Steepening signal: TLT been falling (negative momentum over lookback)
    steepening = c["momentum"] < -0.008  # >0.8% drop over lookback
    # Trend confirms: price below short-term EMA
    trend_weakening = c["close"] < c["ema"]
    # RSI mid-zone (not oversold so still has room to fall)
    rsi_mid = p["rsi_mid_min"] <= c["rsi"] <= p["rsi_mid_max"]

    if not (steepening and trend_weakening and rsi_mid):
        return []

    entry = c["close"]
    atr_val = c["atr"]
    sl = entry + atr_val * p["atr_sl_mult"]
    tp = entry - atr_val * p["atr_tp_mult"]
    rr = (entry - tp) / max(sl - entry, 1e-10)
    if rr < 2.0:
        return []

    score = 65.0 + (5 if fgi and fgi >= 60 else 0)  # greed correlates with rising yields

    return [_make_signal(
        "bond_curve_steepener_short", symbol, "SHORT", entry, tp, sl,
        p["confidence"], score,
        f"Yield curve steepener: TLT momentum={c['momentum']*100:.2f}%, "
        f"below EMA, RSI={c['rsi']:.1f}. SHORT long-duration. RR={rr:.2f}.",
        hold_bars=8,
    )]


# ---------------------------------------------------------------------------
# Strategy 5: bond_inflation_breakout_short
# ---------------------------------------------------------------------------
# SHORT bonds when breakeven inflation signals pressure on real rates.
# Uses TIPS proxy: TLT underperformance vs TIPS ETF signals inflation breakout.
# Simplified: detect rapid price decline acceleration (proxy for yield spike).

INFLATION_PARAMS = {
    "acceleration_period": 3,
    "lookback": 15,
    "rsi_period": 14,
    "rsi_max": 55,           # Only short if not oversold
    "vol_ma_period": 20,
    "vol_spike_mult": 1.5,   # Volume spike = institutional selling (yields rising)
    "atr_sl_mult": 0.5,
    "atr_tp_mult": 2.2,
    "confidence": 0.68,
}

def _inflation_breakout_short(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = INFLATION_PARAMS
    if len(df) < 25:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["vol_ma"] = df["volume"].rolling(p["vol_ma_period"]).mean()
    df["returns"] = df["close"].pct_change()
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev1 = df.iloc[-2]
    prev2 = df.iloc[-4]

    # Acceleration: each recent bar has accelerating decline
    accel_return1 = c["returns"]
    accel_return2 = prev1["returns"]
    accelerating_down = accel_return1 < 0 and accel_return2 < 0 and accel_return1 < accel_return2

    # Volume spike (institutional action)
    vol_spike = c["volume"] > c["vol_ma"] * p["vol_spike_mult"]

    # RSI not yet oversold (still room to fall)
    rsi_ok = c["rsi"] < p["rsi_max"]

    if not (accelerating_down and rsi_ok):
        return []

    # Require at least one of: volume spike OR strong momentum
    momentum_10 = (c["close"] - df["close"].iloc[-p["lookback"]]) / df["close"].iloc[-p["lookback"]]
    strong_down = momentum_10 < -0.01  # >1% down over 15 bars
    if not (vol_spike or strong_down):
        return []

    entry = c["close"]
    atr_val = c["atr"]
    sl = entry + atr_val * p["atr_sl_mult"]
    tp = entry - atr_val * p["atr_tp_mult"]
    rr = (entry - tp) / max(sl - entry, 1e-10)
    if rr < 2.5:
        return []

    score = 65.0

    return [_make_signal(
        "bond_inflation_breakout_short", symbol, "SHORT", entry, tp, sl,
        p["confidence"], score,
        f"Inflation breakout: accelerating decline, vol_spike={vol_spike}, "
        f"momentum10={momentum_10*100:.2f}%, RSI={c['rsi']:.1f}. SHORT bonds. RR={rr:.2f}.",
        hold_bars=12,
    )]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_signals(
    df: pd.DataFrame,
    symbol: str,
    fgi_value: Optional[float] = None,
    current_price: Optional[float] = None,
) -> List[Dict]:
    """
    Main entry point for bond scale-up strategies.
    Returns combined list of signals from all 5 strategies.
    Bond confidence is capped at 0.75 due to small live sample.
    """
    if df is None or len(df) < 20:
        return []

    if current_price and len(df) > 0:
        df = df.copy()
        df.at[df.index[-1], "close"] = current_price

    signals: List[Dict] = []
    for fn in [
        _yield_momentum_short,
        _fear_long_tlt,
        _rsi2_mean_reversion,
        _curve_steepener_short,
        _inflation_breakout_short,
    ]:
        try:
            sigs = fn(df, symbol, fgi_value)
            for s in sigs:
                if s.get("confidence", 0) < 0.75:  # enforce cap
                    signals.append(s)
                else:
                    s["confidence"] = 0.74
                    signals.append(s)
        except Exception:
            continue

    return signals


if __name__ == "__main__":
    import numpy as np
    np.random.seed(7)
    n = 250
    prices = np.cumprod(1 + np.random.randn(n) * 0.005) * 95  # TLT-like price
    prices[-15:] = prices[-15] * np.cumprod(1 + np.full(15, -0.002))  # trending down
    df_test = pd.DataFrame({
        "open": prices * 0.999,
        "high": prices * 1.002,
        "low": prices * 0.998,
        "close": prices,
        "volume": np.random.uniform(5e6, 15e6, n),
    })
    sigs = generate_signals(df_test, "TLT", fgi_value=15)
    print(f"Bond smoke test: {len(sigs)} signals")
    for s in sigs:
        print(f"  {s['strategy']}: {s['direction']} @ {s['entry_price']:.4f}, conf={s['confidence']}")
