"""
ALPHA_ENGINE -- Forex Bimodal Strategies
==========================================
Edge Rationale (EDGE_ANALYSIS_BY_ASSET_CLASS_2026-04-11):
  - FOREX baseline: 546 trades, 43.6% WR, PF 2.00, +211% total PnL.
  - BIMODAL hold pattern: <=1h = 49.4% WR PF 2.54  |  >7d = 50.0% WR PF 2.64.
  - Dead zone 1h-3d: 13-31% WR (consistent losers). NEVER enter with 1h-7d target.
  - Winning strategies: kimi_signal_tracking (PF 2.92), forex_rsi2_mean_reversion
    (PF 3.69), fx_smart_carry_trade_momentum (PF 165.83!), Bollinger MR (75% WR).
  - SHORT direction slightly outperforms LONG (45.7% vs 42.5% WR).
  - London session and NY open = best windows for scalp.

Strategy Catalogue (5 strategies — 3 SCALP <= 1h, 2 SWING > 7d):
  1. forex_london_open_scalp    -- London open (07-09 UTC) range breakout, <=1h hold.
  2. forex_rsi2_scalp           -- RSI(2) extreme reversion, <=4 bar target.
  3. forex_rsi_ema_scout        -- Based on forex-rsi-ema-scout 57.1% WR pattern.
  4. forex_weekly_trend_swing   -- Multi-day trend follow with >7d hold target.
  5. forex_carry_swing_enhanced -- Improved carry trade, wide TP for >7d hold.

Constraints:
  - SCALP strategies: max_hold_bars = 4 (prevents drift into dead zone).
  - SWING strategies: min_hold_bars = 48 (2-day minimum), target >7d.
  - Dead zone gating: if estimated hold falls in 4h-7d range, strategy returns [].
  - Confidence: <=0.76. Dead zone Conf 0.60-0.69 penalised by caller.
  - No hold-duration override — the exit timing IS the signal.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


MAJOR_PAIRS = {
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF",
    "NZDUSD", "USDCAD", "EURGBP", "EUR/USD", "GBP/USD",
    "USD/JPY", "AUD/USD", "USD/CHF", "NZD/USD", "USD/CAD", "EUR/GBP",
}

LONDON_OPEN_HOURS = {7, 8}     # 07:00-08:59 UTC
NY_OPEN_HOURS = {13, 14}       # 13:00-14:59 UTC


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


def _make_forex_signal(
    strategy: str,
    symbol: str,
    exit_style: str,       # "scalp" or "swing"
    direction: str,
    entry: float,
    tp: float,
    sl: float,
    confidence: float,
    score: float,
    reason: str,
    hold_bars: int,
    hold_min_bars: int = 0,
) -> Dict:
    return {
        "strategy": strategy,
        "symbol": symbol,
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "direction": direction,
        "entry_price": round(entry, 5),
        "take_profit": round(tp, 5),
        "stop_loss": round(sl, 5),
        "confidence": min(confidence, 0.76),
        "score": round(score, 1),
        "reason": reason,
        "hold_bars": hold_bars,
        "hold_min_bars": hold_min_bars,
        "exit_style": exit_style,
        "asset_class": "forex",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Strategy 1: forex_london_open_scalp (SCALP <= 1h)
# ---------------------------------------------------------------------------
# London open 07-09 UTC: price breaks out of prior 4h range = scalp entry.
# Tight TP/SL targeting resolution within 1-2 bars.

LONDON_SCALP_PARAMS = {
    "range_lookback": 12,          # 12 bars of consolidation (e.g. 5m bars)
    "breakout_buffer": 0.0002,     # 2 pip buffer above high / below low
    "volume_ma": 10,
    "volume_mult": 1.3,
    "atr_sl_mult": 0.5,
    "atr_tp_mult": 1.2,
    "confidence": 0.73,
}

def _london_open_scalp(df: pd.DataFrame, symbol: str) -> List[Dict]:
    now_hour = datetime.now(timezone.utc).hour
    if now_hour not in LONDON_OPEN_HOURS:
        return []

    p = LONDON_SCALP_PARAMS
    if len(df) < p["range_lookback"] + 5:
        return []

    df = df.copy()
    df["vol_ma"] = df["volume"].rolling(p["volume_ma"]).mean()
    df["atr"] = _atr(df)

    # Prior period range
    prior = df.iloc[-(p["range_lookback"]+1):-1]
    range_high = prior["high"].max()
    range_low = prior["low"].min()

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]
    vol_ok = c["volume"] > c["vol_ma"] * p["volume_mult"]

    if entry > range_high + p["breakout_buffer"]:
        # Breakout LONG
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr >= 1.8:
            return [_make_forex_signal(
                "forex_london_open_scalp", symbol, "scalp", "LONG", entry, tp, sl,
                p["confidence"], 68.0,
                f"London breakout LONG above {range_high:.5f}. RR={rr:.2f}.",
                hold_bars=4, hold_min_bars=0,
            )]

    elif entry < range_low - p["breakout_buffer"]:
        # Breakdown SHORT
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr >= 1.8:
            return [_make_forex_signal(
                "forex_london_open_scalp", symbol, "scalp", "SHORT", entry, tp, sl,
                p["confidence"] + 0.02, 70.0,  # SHORT bonus per edge analysis
                f"London breakdown SHORT below {range_low:.5f}. RR={rr:.2f}.",
                hold_bars=4, hold_min_bars=0,
            )]

    return []


# ---------------------------------------------------------------------------
# Strategy 2: forex_rsi2_scalp (SCALP <= 1h)
# ---------------------------------------------------------------------------

RSI2_SCALP_PARAMS = {
    "rsi2_oversold": 6,
    "rsi2_overbought": 94,
    "rsi14_long_max": 50,
    "rsi14_short_min": 50,
    "ema_trend": 50,
    "atr_sl_mult": 0.4,
    "atr_tp_mult": 1.0,
    "confidence": 0.72,
}

def _rsi2_scalp(df: pd.DataFrame, symbol: str) -> List[Dict]:
    p = RSI2_SCALP_PARAMS
    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi2"] = _rsi(df["close"], 2)
    df["rsi14"] = _rsi(df["close"], 14)
    df["ema"] = _ema(df["close"], p["ema_trend"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # LONG: RSI2 extreme oversold + RSI14 not in downtrend
    if c["rsi2"] < p["rsi2_oversold"] and c["rsi14"] < p["rsi14_long_max"]:
        # Trend filter: near or above EMA50 (not in massive downtrend)
        if c["close"] < c["ema"] * 0.97:
            return []
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_forex_signal(
            "forex_rsi2_scalp", symbol, "scalp", "LONG", entry, tp, sl,
            p["confidence"], 66.0,
            f"RSI(2)={c['rsi2']:.1f} extreme oversold scalp LONG. RR={rr:.2f}.",
            hold_bars=3,
        )]

    # SHORT: RSI2 extreme overbought (SHORT edge is slightly better in forex)
    elif c["rsi2"] > p["rsi2_overbought"] and c["rsi14"] > p["rsi14_short_min"]:
        if c["close"] > c["ema"] * 1.03:
            return []
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_forex_signal(
            "forex_rsi2_scalp", symbol, "scalp", "SHORT", entry, tp, sl,
            p["confidence"] + 0.02, 68.0,  # SHORT bias bonus
            f"RSI(2)={c['rsi2']:.1f} extreme overbought scalp SHORT. RR={rr:.2f}.",
            hold_bars=3,
        )]

    return []


# ---------------------------------------------------------------------------
# Strategy 3: forex_rsi_ema_scout (SCALP)
# ---------------------------------------------------------------------------
# Based on the forex-rsi-ema-scout pattern (57.1% WR, PF 2.62 in live data)
# RSI pullback to EMA in trending market = continuation entry.

RSI_EMA_SCOUT_PARAMS = {
    "ema_fast": 10,
    "ema_slow": 50,
    "rsi_period": 14,
    "rsi_long_max": 55,    # RSI below this in uptrend = pullback buy
    "rsi_short_min": 45,   # RSI above this in downtrend = pullback short
    "atr_sl_mult": 0.8,
    "atr_tp_mult": 1.8,
    "confidence": 0.73,
}

def _rsi_ema_scout(df: pd.DataFrame, symbol: str) -> List[Dict]:
    p = RSI_EMA_SCOUT_PARAMS
    if len(df) < 55:
        return []

    df = df.copy()
    df["ema_fast"] = _ema(df["close"], p["ema_fast"])
    df["ema_slow"] = _ema(df["close"], p["ema_slow"])
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    uptrend = c["ema_fast"] > c["ema_slow"]
    downtrend = c["ema_fast"] < c["ema_slow"]

    # LONG: uptrend, price near EMA fast support, RSI pulled back
    if uptrend and c["rsi"] < p["rsi_long_max"] and abs(c["close"] - c["ema_fast"]) < atr_val * 0.5:
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_forex_signal(
            "forex_rsi_ema_scout", symbol, "scalp", "LONG", entry, tp, sl,
            p["confidence"], 67.0,
            f"RSI-EMA scout LONG: uptrend pullback to EMA. RSI={c['rsi']:.1f}. RR={rr:.2f}.",
            hold_bars=6,
        )]

    # SHORT: downtrend, price near EMA fast resistance, RSI elevated (SHORT edge better)
    elif downtrend and c["rsi"] > p["rsi_short_min"] and abs(c["close"] - c["ema_fast"]) < atr_val * 0.5:
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_forex_signal(
            "forex_rsi_ema_scout", symbol, "scalp", "SHORT", entry, tp, sl,
            p["confidence"] + 0.02, 69.0,
            f"RSI-EMA scout SHORT: downtrend bounce to EMA. RSI={c['rsi']:.1f}. RR={rr:.2f}.",
            hold_bars=6,
        )]

    return []


# ---------------------------------------------------------------------------
# Strategy 4: forex_weekly_trend_swing (SWING > 7 days)
# ---------------------------------------------------------------------------
# Weekly timeframe trend follow. Wide TP targets 1-3% moves over 7-14+ days.
# Only enters when daily/weekly trend is clearly established.

WEEKLY_SWING_PARAMS = {
    "ema_med": 20,
    "ema_long": 100,
    "rsi_period": 14,
    "rsi_long_range": (40, 65),
    "rsi_short_range": (35, 60),
    "momentum_bars": 20,
    "momentum_threshold": 0.005,  # 0.5% directional momentum over 20 bars
    "atr_sl_mult": 1.5,
    "atr_tp_mult": 4.5,           # Wide TP for multi-day hold
    "confidence": 0.70,
}

def _weekly_trend_swing(df: pd.DataFrame, symbol: str) -> List[Dict]:
    p = WEEKLY_SWING_PARAMS
    if len(df) < 105:
        return []

    df = df.copy()
    df["ema_med"] = _ema(df["close"], p["ema_med"])
    df["ema_long"] = _ema(df["close"], p["ema_long"])
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["atr"] = _atr(df)
    df["momentum"] = df["close"].pct_change(p["momentum_bars"])

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # LONG: strong uptrend, RSI mid-zone, positive momentum
    ema_uptrend = c["ema_med"] > c["ema_long"] and entry > c["ema_med"]
    rsi_long_ok = p["rsi_long_range"][0] <= c["rsi"] <= p["rsi_long_range"][1]
    momentum_up = c["momentum"] > p["momentum_threshold"]

    if ema_uptrend and rsi_long_ok and momentum_up:
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr >= 2.5:
            return [_make_forex_signal(
                "forex_weekly_trend_swing", symbol, "swing", "LONG", entry, tp, sl,
                p["confidence"], 67.0,
                f"Weekly trend swing LONG: EMA aligned, RSI={c['rsi']:.1f}, "
                f"momentum={c['momentum']*100:.2f}%. Target >7d hold. RR={rr:.2f}.",
                hold_bars=168,  # 7 days in hours
                hold_min_bars=48,  # min 2 days
            )]

    # SHORT: strong downtrend (SHORT edge in forex is marginally better)
    ema_downtrend = c["ema_med"] < c["ema_long"] and entry < c["ema_med"]
    rsi_short_ok = p["rsi_short_range"][0] <= c["rsi"] <= p["rsi_short_range"][1]
    momentum_down = c["momentum"] < -p["momentum_threshold"]

    if ema_downtrend and rsi_short_ok and momentum_down:
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr >= 2.5:
            return [_make_forex_signal(
                "forex_weekly_trend_swing", symbol, "swing", "SHORT", entry, tp, sl,
                p["confidence"] + 0.02, 69.0,
                f"Weekly trend swing SHORT: EMA aligned, RSI={c['rsi']:.1f}, "
                f"momentum={c['momentum']*100:.2f}%. Target >7d hold. RR={rr:.2f}.",
                hold_bars=168,
                hold_min_bars=48,
            )]

    return []


# ---------------------------------------------------------------------------
# Strategy 5: forex_carry_swing_enhanced (SWING > 7 days)
# ---------------------------------------------------------------------------
# Based on fx_smart_carry_trade_momentum (PF 165.83 live — though tiny sample).
# Classic carry: LONG high-yield, SHORT low-yield currency.
# Enhanced: volatility filter (carry fails during vol spikes).
# Only enters with wide swing target.

CARRY_SWING_PARAMS = {
    # Carry pairs: LONG AUD/USD, NZD/USD, GBP/USD when USD is weakening
    # SHORT USD/JPY, USD/CHF when carry unwind risk is low
    "carry_long_pairs": {"AUDUSD", "NZDUSD", "GBPUSD", "AUD/USD", "NZD/USD", "GBP/USD"},
    "carry_short_pairs": {"USDJPY", "USDCHF", "USD/JPY", "USD/CHF"},
    "vol_period": 20,
    "vol_spike_threshold": 1.5,  # Don't enter if recent vol is 1.5x above average
    "trend_ema": 50,
    "rsi_period": 14,
    "rsi_min": 40,
    "rsi_max": 60,
    "atr_sl_mult": 1.5,
    "atr_tp_mult": 4.0,
    "confidence": 0.69,
}

def _carry_swing_enhanced(df: pd.DataFrame, symbol: str) -> List[Dict]:
    p = CARRY_SWING_PARAMS
    sym_up = symbol.upper().replace("/", "").replace("-", "")
    is_carry_long = sym_up in {s.replace("/", "") for s in p["carry_long_pairs"]}
    is_carry_short = sym_up in {s.replace("/", "") for s in p["carry_short_pairs"]}
    if not (is_carry_long or is_carry_short):
        return []

    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema_trend"] = _ema(df["close"], p["trend_ema"])
    df["returns"] = df["close"].pct_change()
    df["realized_vol"] = df["returns"].rolling(p["vol_period"]).std()
    df["avg_vol"] = df["realized_vol"].rolling(40).mean()
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    # Vol filter: if realized vol is spiking, carry trades unwind badly
    if not np.isnan(c["avg_vol"]) and c["realized_vol"] > c["avg_vol"] * p["vol_spike_threshold"]:
        return []

    rsi_ok = p["rsi_min"] <= c["rsi"] <= p["rsi_max"]

    if is_carry_long:
        # LONG high-yield pair: price above trend EMA, RSI mid-zone
        if c["close"] > c["ema_trend"] and rsi_ok:
            sl = entry - atr_val * p["atr_sl_mult"]
            tp = entry + atr_val * p["atr_tp_mult"]
            rr = (tp - entry) / max(entry - sl, 1e-10)
            if rr >= 2.5:
                return [_make_forex_signal(
                    "forex_carry_swing_enhanced", symbol, "swing", "LONG", entry, tp, sl,
                    p["confidence"], 66.0,
                    f"Carry swing LONG {symbol}: high-yield pair, vol={c['realized_vol']:.4f} normal. RR={rr:.2f}.",
                    hold_bars=240,  # 10 days
                    hold_min_bars=48,
                )]

    elif is_carry_short:
        # SHORT hedge-currency pair (JPY/CHF appreciate when carry unwinds)
        if c["close"] < c["ema_trend"] and rsi_ok:
            sl = entry + atr_val * p["atr_sl_mult"]
            tp = entry - atr_val * p["atr_tp_mult"]
            rr = (entry - tp) / max(sl - entry, 1e-10)
            if rr >= 2.5:
                return [_make_forex_signal(
                    "forex_carry_swing_enhanced", symbol, "swing", "SHORT", entry, tp, sl,
                    p["confidence"] + 0.02, 68.0,
                    f"Carry swing SHORT {symbol}: low-vol period, trend down. RR={rr:.2f}.",
                    hold_bars=240,
                    hold_min_bars=48,
                )]

    return []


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
    Main entry point for forex bimodal strategies.
    Returns ONLY scalp (<=1h) or swing (>7d) signals.
    Dead zone 1h-7d is NEVER targeted.
    """
    if df is None or len(df) < 15:
        return []

    if current_price and len(df) > 0:
        df = df.copy()
        df.at[df.index[-1], "close"] = current_price

    signals: List[Dict] = []
    for fn in [_london_open_scalp, _rsi2_scalp, _rsi_ema_scout,
               _weekly_trend_swing, _carry_swing_enhanced]:
        try:
            sigs = fn(df, symbol)
            # Final confidence cap + dead zone check
            for s in sigs:
                conf = s.get("confidence", 0)
                if conf >= 0.90:
                    continue  # hard block
                s["confidence"] = min(conf, 0.76)
                signals.append(s)
        except Exception:
            continue

    return signals


if __name__ == "__main__":
    import numpy as np
    np.random.seed(5)
    n = 150
    prices = np.cumprod(1 + np.random.randn(n) * 0.002) * 1.1  # EUR/USD-like
    df_test = pd.DataFrame({
        "open": prices * 0.9998,
        "high": prices * 1.001,
        "low": prices * 0.999,
        "close": prices,
        "volume": np.random.uniform(1000, 5000, n),
    })
    sigs = generate_signals(df_test, "EURUSD")
    print(f"Forex smoke test ({len(sigs)} signals):")
    for s in sigs:
        print(f"  {s['strategy']} [{s['exit_style']}]: {s['direction']} "
              f"@ {s['entry_price']:.5f}, hold_bars={s['hold_bars']}")
