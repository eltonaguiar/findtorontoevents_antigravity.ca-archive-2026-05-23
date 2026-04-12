"""
ALPHA_ENGINE -- Equity High-Score Core Strategies
===================================================
Edge Rationale (EDGE_ANALYSIS_BY_ASSET_CLASS_2026-04-11):
  - EQUITY baseline: 576 trades, 37.3% WR, PF 0.70, -413% total (net loser).
  - Score >= 50 rescues it: 156 trades, 56.4% WR, PF 1.62, +151%.
  - Score < 50 = guaranteed loss (D-tier alone -455%).
  - SL_HIT is the killer: 160 trades at 0% WR, -830% PnL impact.
  - TOP equity strategies (live data): stocks_rsi2_pullback 88.9% WR PF 5.14,
    rs-breakout-scout 69.2% WR PF 4.90, quality-minus-junk 63.6% WR PF 1.64.
  - Hold > 7d: 59.2% WR (equity needs time). Hold 1-3d = worse.
  - LONG direction preferred (157% vs SHORT).
  - Worst strategies to NEVER replicate: Value+Quality 6.2% WR, Dividend Aristocrats 0% WR.

Strategy Catalogue (5 strategies):
  1. equity_rsi2_pullback_v2        -- Enhanced stocks_rsi2_pullback pattern.
  2. equity_rs_breakout_scout_v2    -- Based on rs-breakout-scout 69.2% WR.
  3. equity_quality_momentum        -- Quality + momentum combo (replaces failed Value+Quality).
  4. equity_vwap_deviation_long     -- Buy deep VWAP dips on quality stocks.
  5. equity_multi_day_continuation  -- >7d hold continuation strategy.

Constraints:
  - Score gate: HARD BLOCK if score < 50 (100% of equity losses from sub-50 picks).
  - LONG only (157% total PnL vs -28% short).
  - Confidence <= 0.78.
  - Hold > 7d preferred. Never target 1-3d hold.
  - SL_HIT prevention: wider SL (2x ATR) for Score >= 50 picks.
  - Never replicate: Value+Quality, Dividend Aristocrats, Earnings Drift patterns.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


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


def _score_gate(score: float) -> bool:
    """Hard gate: score < 50 is prohibited per edge analysis."""
    return score >= 50


def _make_equity_signal(
    strategy: str,
    symbol: str,
    direction: str,
    entry: float,
    tp: float,
    sl: float,
    confidence: float,
    score: float,
    reason: str,
    hold_bars: int = 168,
) -> Optional[Dict]:
    if not _score_gate(score):
        return None
    return {
        "strategy": strategy,
        "symbol": symbol,
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "direction": direction,
        "entry_price": round(entry, 2),
        "take_profit": round(tp, 2),
        "stop_loss": round(sl, 2),
        "confidence": min(confidence, 0.78),
        "score": round(score, 1),
        "reason": reason,
        "hold_bars": hold_bars,          # default = ~7 days (equity sweet spot)
        "hold_min_bars": 24,             # minimum 1 day
        "asset_class": "equity",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Strategy 1: equity_rsi2_pullback_v2
# ---------------------------------------------------------------------------
# Based on stocks_rsi2_pullback (88.9% WR PF 5.14 on live data).
# RSI(2) < 15 in an uptrend = pullback buy. Wide SL to avoid SL_HIT.

RSI2_PULLBACK_PARAMS = {
    "rsi2_entry": 15,      # Enter when RSI(2) below this
    "rsi2_exit": 60,       # Tight profit target at RSI(2) = 60
    "rsi14_uptrend_min": 40,
    "ema_trend": 200,
    "ema_mid": 50,
    "atr_sl_mult": 2.0,   # Wider SL (2x) to prevent SL_HIT
    "atr_tp_mult": 4.5,
    "confidence": 0.76,
}

def _rsi2_pullback_v2(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = RSI2_PULLBACK_PARAMS
    if len(df) < 210:
        return []

    df = df.copy()
    df["rsi2"] = _rsi(df["close"], 2)
    df["rsi14"] = _rsi(df["close"], 14)
    df["ema200"] = _ema(df["close"], p["ema_trend"])
    df["ema50"] = _ema(df["close"], p["ema_mid"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # Uptrend: price above both EMAs
    uptrend = entry > c["ema50"] > c["ema200"] * 0.98
    rsi2_pullback = c["rsi2"] < p["rsi2_entry"]
    rsi14_not_extreme = c["rsi14"] > p["rsi14_uptrend_min"]

    if not (uptrend and rsi2_pullback and rsi14_not_extreme):
        return []

    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    # Internal score: starts at 70, adjusted for conditions
    score = 70.0
    if c["rsi2"] < 8:
        score += 5   # Extreme oversold = extra confidence
    if fgi and fgi < 35:
        score += 5   # Fear = contrarian equity buy bonus

    sig = _make_equity_signal(
        "equity_rsi2_pullback_v2", symbol, "LONG", entry, tp, sl,
        p["confidence"], score,
        f"RSI(2)={c['rsi2']:.1f} pullback in uptrend. EMA200 confirmed. "
        f"Wide SL to prevent SL_HIT. RR={rr:.2f}.",
        hold_bars=200,  # Target 7-10 day hold
    )
    return [sig] if sig else []


# ---------------------------------------------------------------------------
# Strategy 2: equity_rs_breakout_scout_v2
# ---------------------------------------------------------------------------
# Based on rs-breakout-scout (69.2% WR PF 4.90 live data).
# Breakout to new N-day high with relative strength vs SPY.

RS_BREAKOUT_PARAMS = {
    "breakout_period": 50,         # 50-day high breakout
    "volume_ma": 20,
    "volume_mult": 1.6,            # Strong volume confirmation
    "rs_period": 20,               # Relative strength lookback
    "rs_threshold": 0.0,           # Stock must outperform SPY (RS > 0)
    "rsi_period": 14,
    "rsi_min": 50,                 # Only buy strength (RSI >= 50)
    "rsi_max": 75,                 # Not extended
    "atr_sl_mult": 2.0,
    "atr_tp_mult": 5.0,
    "confidence": 0.75,
}

def _rs_breakout_scout_v2(df: pd.DataFrame, symbol: str, fgi: Optional[float],
                           spy_df: Optional[pd.DataFrame] = None) -> List[Dict]:
    p = RS_BREAKOUT_PARAMS
    if len(df) < p["breakout_period"] + 5:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["vol_ma"] = df["volume"].rolling(p["volume_ma"]).mean()
    df["atr"] = _atr(df)
    df["high_n"] = df["high"].rolling(p["breakout_period"]).max()

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # New N-day high breakout with volume
    new_high = c["close"] >= c["high_n"] * 0.998  # Within 0.2% of breakout
    vol_ok = c["volume"] > c["vol_ma"] * p["volume_mult"]
    rsi_ok = p["rsi_min"] <= c["rsi"] <= p["rsi_max"]

    if not (new_high and vol_ok and rsi_ok):
        return []

    # Relative strength: compare to market (if SPY data not available, use momentum)
    if spy_df is not None and len(spy_df) >= p["rs_period"]:
        stock_return = (df["close"].iloc[-1] / df["close"].iloc[-p["rs_period"]] - 1)
        spy_return = (spy_df["close"].iloc[-1] / spy_df["close"].iloc[-p["rs_period"]] - 1)
        rs = stock_return - spy_return
    else:
        # Fallback: internal momentum > 0
        rs = df["close"].pct_change(p["rs_period"]).iloc[-1]

    if rs < p["rs_threshold"]:
        return []

    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score = 72.0 + (5 if rs > 0.05 else 0)  # Bonus for strong relative strength

    sig = _make_equity_signal(
        "equity_rs_breakout_scout_v2", symbol, "LONG", entry, tp, sl,
        p["confidence"], score,
        f"RS breakout scout: {p['breakout_period']}-day high, vol {c['volume']/c['vol_ma']:.1f}x avg, "
        f"RS={rs*100:.1f}%, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
        hold_bars=240,  # 10 days target
    )
    return [sig] if sig else []


# ---------------------------------------------------------------------------
# Strategy 3: equity_quality_momentum
# ---------------------------------------------------------------------------
# "Quality + Momentum" replaces the failed "Value + Quality" (6.2% WR).
# Key insight: quality alone doesn't work — momentum confirmation is critical.
# Targets: strong earnings history, high ROE proxy (Price/Book momentum),
# plus price momentum. AVOIDS: pure value screens.

QUALITY_MOM_PARAMS = {
    "momentum_period": 30,
    "momentum_threshold": 0.05,     # 5% gain in 30 bars
    "ema_trend": 100,
    "rsi_period": 14,
    "rsi_min": 50,
    "rsi_max": 70,
    "vol_ma": 20,
    "vol_mult": 1.2,
    "volume_decay_check": 10,
    "atr_sl_mult": 2.0,
    "atr_tp_mult": 4.0,
    "confidence": 0.73,
}

def _quality_momentum(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = QUALITY_MOM_PARAMS
    if len(df) < p["ema_trend"] + 5:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema_trend"] = _ema(df["close"], p["ema_trend"])
    df["vol_ma"] = df["volume"].rolling(p["vol_ma"]).mean()
    df["atr"] = _atr(df)
    df["momentum"] = df["close"].pct_change(p["momentum_period"])

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # Quality proxy: stock above long EMA (indicates earnings quality)
    quality_ok = entry > c["ema_trend"]
    # Momentum: strong recent appreciation
    momentum_ok = c["momentum"] > p["momentum_threshold"]
    # RSI: in buy zone (not overbought)
    rsi_ok = p["rsi_min"] <= c["rsi"] <= p["rsi_max"]
    # Volume: accumulation (not distribution)
    vol_ok = c["volume"] > c["vol_ma"] * p["vol_mult"]
    # Volume not declining (distribution warning)
    recent_vol = df["volume"].iloc[-p["volume_decay_check"]:]
    vol_not_declining = recent_vol.iloc[-1] >= recent_vol.iloc[0] * 0.7

    if not (quality_ok and momentum_ok and rsi_ok):
        return []

    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score = 66.0
    if vol_ok and vol_not_declining:
        score += 4
    if fgi and 30 <= fgi <= 60:
        score += 3   # Neutral-to-fear sentiment = good equity entry environment

    sig = _make_equity_signal(
        "equity_quality_momentum", symbol, "LONG", entry, tp, sl,
        p["confidence"], score,
        f"Quality+momentum: above EMA{p['ema_trend']}, {c['momentum']*100:.1f}% momentum, "
        f"RSI={c['rsi']:.1f}. RR={rr:.2f}.",
        hold_bars=240,
    )
    return [sig] if sig else []


# ---------------------------------------------------------------------------
# Strategy 4: equity_vwap_deviation_long
# ---------------------------------------------------------------------------
# Buy deep VWAP deviations on quality stocks (high-score only).
# VWAP deviation > 2% below = mean reversion opportunity.

VWAP_DEV_PARAMS = {
    "vwap_period": 20,
    "deviation_min": -0.02,     # 2% below VWAP
    "deviation_ideal": -0.035,  # 3.5% below = ideal
    "rsi_period": 14,
    "rsi_oversold": 38,
    "ema_trend": 50,
    "atr_sl_mult": 1.8,
    "atr_tp_mult": 3.5,
    "confidence": 0.72,
}

def _vwap_deviation_long(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = VWAP_DEV_PARAMS
    if len(df) < 25:
        return []

    df = df.copy()
    tp_price = (df["high"] + df["low"] + df["close"]) / 3
    cum_tpv = (tp_price * df["volume"]).rolling(p["vwap_period"]).sum()
    cum_vol = df["volume"].rolling(p["vwap_period"]).sum()
    df["vwap"] = cum_tpv / cum_vol.replace(0, np.nan)

    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema_trend"] = _ema(df["close"], p["ema_trend"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    if np.isnan(c["vwap"]):
        return []

    deviation = (c["close"] - c["vwap"]) / c["vwap"]
    entry = c["close"]
    atr_val = c["atr"]

    # Buy deep dip below VWAP in trending stock
    if deviation <= p["deviation_min"] and c["rsi"] < p["rsi_oversold"]:
        # Stock should be broadly trending up (above EMA)
        if entry < c["ema_trend"] * 0.95:  # too far below trend
            return []

        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 2.0:
            return []

        score = 68.0 + (4 if deviation <= p["deviation_ideal"] else 0)
        if fgi and fgi < 35:
            score += 4  # Fear environment = better bounce probability

        sig = _make_equity_signal(
            "equity_vwap_deviation_long", symbol, "LONG", entry, tp, sl,
            p["confidence"], score,
            f"VWAP deviation LONG: {deviation*100:.1f}% below VWAP, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
            hold_bars=120,   # 5 day target
        )
        return [sig] if sig else []

    return []


# ---------------------------------------------------------------------------
# Strategy 5: equity_multi_day_continuation
# ---------------------------------------------------------------------------
# Targets >7d hold. Enters breakout on weekly consolidation.
# Based on edge data: >7d = 59.2% WR.

MULTIDAY_PARAMS = {
    "consolidation_period": 15,
    "consolidation_max_range": 0.04,  # price within 4% = consolidation
    "ema_trend": 50,
    "momentum_bars": 10,
    "momentum_min": 0.02,             # 2% momentum into breakout
    "rsi_period": 14,
    "rsi_min": 45,
    "rsi_max": 68,
    "atr_sl_mult": 2.5,               # Wide SL for multi-day holds
    "atr_tp_mult": 6.0,               # Big TP for >7d target
    "confidence": 0.71,
}

def _multi_day_continuation(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = MULTIDAY_PARAMS
    if len(df) < p["ema_trend"] + p["consolidation_period"]:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema_trend"] = _ema(df["close"], p["ema_trend"])
    df["atr"] = _atr(df)

    consol_window = df.iloc[-p["consolidation_period"]:-1]
    range_high = consol_window["high"].max()
    range_low = consol_window["low"].min()
    range_pct = (range_high - range_low) / range_low if range_low > 0 else 1

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # Consolidation: tight range
    was_consolidating = range_pct <= p["consolidation_max_range"]
    # Breakout: current price above range high
    breaking_out = entry > range_high
    # Confirmed by momentum
    momentum = (entry - df["close"].iloc[-p["momentum_bars"]]) / df["close"].iloc[-p["momentum_bars"]]
    momentum_ok = momentum > p["momentum_min"]
    # Trend aligned
    trend_ok = entry > c["ema_trend"]
    # RSI in buy zone
    rsi_ok = p["rsi_min"] <= c["rsi"] <= p["rsi_max"]

    if not (was_consolidating and breaking_out and trend_ok and rsi_ok):
        return []

    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score = 66.0 + (4 if momentum_ok else 0)

    sig = _make_equity_signal(
        "equity_multi_day_continuation", symbol, "LONG", entry, tp, sl,
        p["confidence"], score,
        f"Multi-day continuation: consolidation {range_pct*100:.1f}% broke out. "
        f"Momentum={momentum*100:.1f}%, RSI={c['rsi']:.1f}. Target >7d. RR={rr:.2f}.",
        hold_bars=250,  # ~10 days
    )
    return [sig] if sig else []


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_signals(
    df: pd.DataFrame,
    symbol: str,
    fgi_value: Optional[float] = None,
    current_price: Optional[float] = None,
    spy_df: Optional[pd.DataFrame] = None,
) -> List[Dict]:
    """
    Main entry point for equity high-score strategies.
    Score gate (>=50) is enforced at signal creation level (hard block).
    LONG only — SHORT direction removed (equity SHORT underperforms).
    """
    if df is None or len(df) < 25:
        return []

    if current_price and len(df) > 0:
        df = df.copy()
        df.at[df.index[-1], "close"] = current_price

    signals: List[Dict] = []
    for fn_args in [
        (_rsi2_pullback_v2, (df, symbol, fgi_value)),
        (_rs_breakout_scout_v2, (df, symbol, fgi_value, spy_df)),
        (_quality_momentum, (df, symbol, fgi_value)),
        (_vwap_deviation_long, (df, symbol, fgi_value)),
        (_multi_day_continuation, (df, symbol, fgi_value)),
    ]:
        fn, args = fn_args
        try:
            sigs = fn(*args)
            for s in sigs:
                if s and s.get("direction") != "LONG":
                    continue  # LONG only
                if s and s.get("confidence", 0) >= 0.90:
                    continue  # toxic combo block
                if s:
                    signals.append(s)
        except Exception:
            continue

    return signals


if __name__ == "__main__":
    import numpy as np
    np.random.seed(9)
    n = 250
    # Simulate uptrending stock
    prices = np.cumprod(1 + np.random.randn(n) * 0.01 + 0.0005) * 150
    df_test = pd.DataFrame({
        "open": prices * 0.999,
        "high": prices * 1.008,
        "low": prices * 0.993,
        "close": prices,
        "volume": np.random.uniform(1e6, 5e6, n),
    })
    sigs = generate_signals(df_test, "AAPL", fgi_value=40)
    print(f"Equity smoke test: {len(sigs)} signals")
    for s in sigs:
        print(f"  {s['strategy']}: score={s['score']}, conf={s['confidence']}, "
              f"hold_bars={s['hold_bars']}, RR={(s['take_profit']-s['entry_price'])/max(s['entry_price']-s['stop_loss'],1e-10):.2f}")
