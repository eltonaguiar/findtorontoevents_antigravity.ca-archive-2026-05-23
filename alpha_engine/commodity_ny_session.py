"""
ALPHA_ENGINE -- Commodity NY-Session Strategies
=================================================
Edge Rationale (EDGE_ANALYSIS_BY_ASSET_CLASS_2026-04-11):
  - COMMODITY baseline: 211 trades, 43.1% WR, PF 1.08 (barely break-even).
  - 16-20 UTC ONLY: 62 trades, 62.9% WR, PF 8.69, +40.8% PnL.
  - All other windows are net losers (04-08 UTC: 28.1% WR, PF 0.27 = disaster).
  - Hold <= 1h: 174 trades, 46.6% WR — only profitable duration.
  - CL=F (crude oil) excluded: 3.8% WR in prior analysis.
  - Best instruments: GC=F (gold), SI=F (silver), HG=F (copper), NG=F (nat gas),
    ZC=F (corn), ZS=F (soybeans).

Strategy Catalogue (5 strategies):
  1. commodity_ny_open_momentum     -- Pure price momentum in 16-20 UTC window.
  2. commodity_gold_vwap_scalp      -- Gold VWAP deviation scalp 16-20 UTC.
  3. commodity_rsi_extreme_scalp    -- RSI(2) extreme oversold bounce in window.
  4. commodity_bollinger_squeeze_ny -- Keltner/BB squeeze breakout in NY session.
  5. commodity_range_fade_ny        -- Fade intraday range extremes 16-20 UTC.

Constraints:
  - Time gate: ALL strategies HARD-BLOCKED outside 16-20 UTC.
  - Hold time: <= 12 bars (scalp only — longer holds lose).
  - CL=F is blocked (prior 3.8% WR).
  - Confidence <= 0.76 (small sample in each commodity).
  - Direction: both LONG and SHORT allowed (commodity edge is symmetrical).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


BLOCKED_SYMBOLS = {"CL=F", "CLUSD", "CRUDESDT"}  # Crude oil excluded per analysis
COMMODITY_WINDOW_HOURS = set(range(16, 20))  # 16:00-19:59 UTC


def _in_commodity_window() -> bool:
    """Returns True only if current UTC time is in the 16-20 UTC window."""
    return datetime.now(timezone.utc).hour in COMMODITY_WINDOW_HOURS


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


def _keltner(df: pd.DataFrame, ema_period: int = 20, atr_mult: float = 1.5) -> tuple:
    mid = _ema(df["close"], ema_period)
    atr = _atr(df, ema_period)
    return mid + atr * atr_mult, mid, mid - atr * atr_mult


def _make_commodity_signal(
    strategy: str,
    symbol: str,
    direction: str,
    entry: float,
    tp: float,
    sl: float,
    confidence: float,
    score: float,
    reason: str,
) -> Dict:
    return {
        "strategy": strategy,
        "symbol": symbol,
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "direction": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": min(confidence, 0.76),
        "score": round(score, 1),
        "reason": reason,
        "hold_bars": 6,   # scalp: target resolution in <= 6 bars
        "asset_class": "commodity",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Strategy 1: commodity_ny_open_momentum
# ---------------------------------------------------------------------------

NY_MOM_PARAMS = {
    "ema_fast": 5,
    "ema_med": 13,
    "volume_ma": 10,
    "volume_mult": 1.4,
    "atr_sl_mult": 0.8,
    "atr_tp_mult": 1.8,
    "confidence": 0.72,
}

def _ny_open_momentum(df: pd.DataFrame, symbol: str) -> List[Dict]:
    if not _in_commodity_window():
        return []
    p = NY_MOM_PARAMS
    if len(df) < 20:
        return []

    df = df.copy()
    df["ema_fast"] = _ema(df["close"], p["ema_fast"])
    df["ema_med"] = _ema(df["close"], p["ema_med"])
    df["vol_ma"] = df["volume"].rolling(p["volume_ma"]).mean()
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev = df.iloc[-2]

    vol_ok = c["volume"] > c["vol_ma"] * p["volume_mult"]

    # LONG: fast EMA crossed above med, with volume spike
    if c["ema_fast"] > c["ema_med"] and prev["ema_fast"] <= prev["ema_med"] and vol_ok:
        entry = c["close"]
        atr_val = c["atr"]
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr >= 1.8:
            return [_make_commodity_signal(
                "commodity_ny_open_momentum", symbol, "LONG", entry, tp, sl,
                p["confidence"], 67.0,
                f"NY-window EMA crossover LONG: vol {c['volume']/c['vol_ma']:.1f}x avg. RR={rr:.2f}.",
            )]

    # SHORT: fast EMA crossed below med, with volume spike
    elif c["ema_fast"] < c["ema_med"] and prev["ema_fast"] >= prev["ema_med"] and vol_ok:
        entry = c["close"]
        atr_val = c["atr"]
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr >= 1.8:
            return [_make_commodity_signal(
                "commodity_ny_open_momentum", symbol, "SHORT", entry, tp, sl,
                p["confidence"], 66.0,
                f"NY-window EMA crossover SHORT: vol {c['volume']/c['vol_ma']:.1f}x avg. RR={rr:.2f}.",
            )]

    return []


# ---------------------------------------------------------------------------
# Strategy 2: commodity_gold_vwap_scalp
# ---------------------------------------------------------------------------
# VWAP deviation scalp: price > 1% above/below VWAP = mean-reversion entry
# Best on GC=F (gold) and SI=F (silver) during NY session

VWAP_PARAMS = {
    "deviation_long": -0.008,    # 0.8% below VWAP = LONG
    "deviation_short": 0.008,    # 0.8% above VWAP = SHORT
    "rsi_period": 7,
    "rsi_oversold": 35,
    "rsi_overbought": 65,
    "atr_sl_mult": 0.6,
    "atr_tp_mult": 1.5,
    "confidence": 0.74,
}

def _vwap_scalp(df: pd.DataFrame, symbol: str) -> List[Dict]:
    if not _in_commodity_window():
        return []
    p = VWAP_PARAMS
    if len(df) < 15:
        return []

    df = df.copy()
    # Intraday VWAP approximation (rolling 20-bar)
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    cum_tpv = (typical_price * df["volume"]).rolling(20).sum()
    cum_vol = df["volume"].rolling(20).sum()
    df["vwap"] = cum_tpv / cum_vol.replace(0, np.nan)

    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    if np.isnan(c["vwap"]):
        return []

    deviation = (c["close"] - c["vwap"]) / c["vwap"]
    entry = c["close"]
    atr_val = c["atr"]

    if deviation <= p["deviation_long"] and c["rsi"] < p["rsi_oversold"]:
        # Deep below VWAP + oversold = mean reversion LONG
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_gold_vwap_scalp", symbol, "LONG", entry, tp, sl,
            p["confidence"], 70.0,
            f"VWAP scalp LONG: {deviation*100:.2f}% below VWAP, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
        )]

    elif deviation >= p["deviation_short"] and c["rsi"] > p["rsi_overbought"]:
        # Deep above VWAP + overbought = mean reversion SHORT
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_gold_vwap_scalp", symbol, "SHORT", entry, tp, sl,
            p["confidence"], 69.0,
            f"VWAP scalp SHORT: {deviation*100:.2f}% above VWAP, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
        )]

    return []


# ---------------------------------------------------------------------------
# Strategy 3: commodity_rsi_extreme_scalp
# ---------------------------------------------------------------------------

RSI_EXTREME_PARAMS = {
    "rsi2_oversold": 8,
    "rsi2_overbought": 92,
    "rsi14_filter_long_max": 45,  # RSI14 must be below this for LONG (not overbought)
    "rsi14_filter_short_min": 55, # RSI14 must be above for SHORT
    "atr_sl_mult": 0.7,
    "atr_tp_mult": 1.6,
    "confidence": 0.73,
}

def _rsi_extreme_scalp(df: pd.DataFrame, symbol: str) -> List[Dict]:
    if not _in_commodity_window():
        return []
    p = RSI_EXTREME_PARAMS
    if len(df) < 20:
        return []

    df = df.copy()
    df["rsi2"] = _rsi(df["close"], 2)
    df["rsi14"] = _rsi(df["close"], 14)
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    entry = c["close"]
    atr_val = c["atr"]

    if c["rsi2"] < p["rsi2_oversold"] and c["rsi14"] < p["rsi14_filter_long_max"]:
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_rsi_extreme_scalp", symbol, "LONG", entry, tp, sl,
            p["confidence"], 68.0,
            f"RSI(2) extreme scalp LONG: RSI2={c['rsi2']:.1f}, RSI14={c['rsi14']:.1f}. RR={rr:.2f}.",
        )]

    elif c["rsi2"] > p["rsi2_overbought"] and c["rsi14"] > p["rsi14_filter_short_min"]:
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_rsi_extreme_scalp", symbol, "SHORT", entry, tp, sl,
            p["confidence"], 67.0,
            f"RSI(2) extreme scalp SHORT: RSI2={c['rsi2']:.1f}, RSI14={c['rsi14']:.1f}. RR={rr:.2f}.",
        )]

    return []


# ---------------------------------------------------------------------------
# Strategy 4: commodity_bollinger_squeeze_ny
# ---------------------------------------------------------------------------

BOLL_SQ_PARAMS = {
    "bb_period": 20,
    "bb_std": 2.0,
    "kc_ema": 20,
    "kc_mult": 1.5,
    "squeeze_lookback": 5,
    "volume_ma": 20,
    "volume_mult": 1.5,
    "atr_sl_mult": 0.9,
    "atr_tp_mult": 2.0,
    "confidence": 0.71,
}

def _bollinger_squeeze_ny(df: pd.DataFrame, symbol: str) -> List[Dict]:
    if not _in_commodity_window():
        return []
    p = BOLL_SQ_PARAMS
    if len(df) < 25:
        return []

    df = df.copy()
    df["bb_mid"] = df["close"].rolling(p["bb_period"]).mean()
    df["bb_std_val"] = df["close"].rolling(p["bb_period"]).std()
    df["bb_up"] = df["bb_mid"] + p["bb_std"] * df["bb_std_val"]
    df["bb_lo"] = df["bb_mid"] - p["bb_std"] * df["bb_std_val"]
    kc_up, kc_mid, kc_lo = _keltner(df, p["kc_ema"], p["kc_mult"])
    df["kc_up"] = kc_up
    df["kc_lo"] = kc_lo
    df["vol_ma"] = df["volume"].rolling(p["volume_ma"]).mean()
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev = df.iloc[-2]

    # Squeeze: BB inside KC (low vol compression)
    was_squeezed = prev["bb_up"] < prev["kc_up"] and prev["bb_lo"] > prev["kc_lo"]
    # Breakout: BB now outside KC
    is_breaking_up = c["bb_up"] >= c["kc_up"] and c["close"] > c["bb_mid"]
    is_breaking_down = c["bb_lo"] <= c["kc_lo"] and c["close"] < c["bb_mid"]
    vol_ok = c["volume"] > c["vol_ma"] * p["volume_mult"]

    if not (was_squeezed and vol_ok):
        return []

    entry = c["close"]
    atr_val = c["atr"]

    if is_breaking_up:
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_bollinger_squeeze_ny", symbol, "LONG", entry, tp, sl,
            p["confidence"], 67.0,
            f"BB squeeze breakout LONG: expansion after compression. RR={rr:.2f}.",
        )]

    elif is_breaking_down:
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_bollinger_squeeze_ny", symbol, "SHORT", entry, tp, sl,
            p["confidence"], 66.0,
            f"BB squeeze breakout SHORT: expansion after compression. RR={rr:.2f}.",
        )]

    return []


# ---------------------------------------------------------------------------
# Strategy 5: commodity_range_fade_ny
# ---------------------------------------------------------------------------

RANGE_FADE_PARAMS = {
    "range_bars": 10,
    "fade_threshold": 0.85,    # Price at 85% of range = fade top, 15% = fade bottom
    "rsi_period": 14,
    "rsi_top": 70,
    "rsi_bottom": 30,
    "atr_sl_mult": 0.6,
    "atr_tp_mult": 1.4,
    "confidence": 0.70,
}

def _range_fade_ny(df: pd.DataFrame, symbol: str) -> List[Dict]:
    if not _in_commodity_window():
        return []
    p = RANGE_FADE_PARAMS
    if len(df) < p["range_bars"] + 5:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["atr"] = _atr(df)

    window = df.iloc[-p["range_bars"]:]
    range_high = window["high"].max()
    range_low = window["low"].min()
    range_size = range_high - range_low

    if range_size < 1e-6:
        return []

    c = df.iloc[-1]
    position_in_range = (c["close"] - range_low) / range_size
    entry = c["close"]
    atr_val = c["atr"]

    # Fade top of range: price near top + overbought RSI
    if position_in_range >= p["fade_threshold"] and c["rsi"] > p["rsi_top"]:
        sl = entry + atr_val * p["atr_sl_mult"]
        tp = entry - atr_val * p["atr_tp_mult"]
        rr = (entry - tp) / max(sl - entry, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_range_fade_ny", symbol, "SHORT", entry, tp, sl,
            p["confidence"], 65.0,
            f"Range fade SHORT: {position_in_range*100:.0f}% of range, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
        )]

    # Fade bottom of range: price near low + oversold RSI
    elif position_in_range <= (1 - p["fade_threshold"]) and c["rsi"] < p["rsi_bottom"]:
        sl = entry - atr_val * p["atr_sl_mult"]
        tp = entry + atr_val * p["atr_tp_mult"]
        rr = (tp - entry) / max(entry - sl, 1e-10)
        if rr < 1.8:
            return []
        return [_make_commodity_signal(
            "commodity_range_fade_ny", symbol, "LONG", entry, tp, sl,
            p["confidence"], 65.0,
            f"Range fade LONG: {position_in_range*100:.0f}% of range, RSI={c['rsi']:.1f}. RR={rr:.2f}.",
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
    Main entry point for commodity NY-session strategies.

    HARD GATE: Returns [] immediately if current UTC hour is NOT 16-19.
    CL=F is blocked (crude oil 3.8% WR).
    """
    if symbol.upper() in BLOCKED_SYMBOLS:
        return []

    # Master time gate (each fn also checks, but fail-fast here for efficiency)
    if not _in_commodity_window():
        return []

    if df is None or len(df) < 12:
        return []

    if current_price and len(df) > 0:
        df = df.copy()
        df.at[df.index[-1], "close"] = current_price

    signals: List[Dict] = []
    for fn in [_ny_open_momentum, _vwap_scalp, _rsi_extreme_scalp,
               _bollinger_squeeze_ny, _range_fade_ny]:
        try:
            signals.extend(fn(df, symbol))
        except Exception:
            continue

    return signals


if __name__ == "__main__":
    import numpy as np
    np.random.seed(3)
    n = 50
    prices = np.cumprod(1 + np.random.randn(n) * 0.003) * 1900  # GC-like price
    df_test = pd.DataFrame({
        "open": prices * 0.999,
        "high": prices * 1.002,
        "low": prices * 0.998,
        "close": prices,
        "volume": np.random.uniform(10000, 50000, n),
    })
    # Note: outside 16-20 UTC, all strategies return [] by design
    sigs = generate_signals(df_test, "GC=F")
    print(f"Commodity smoke test: {len(sigs)} signals (may be 0 outside 16-20 UTC)")
