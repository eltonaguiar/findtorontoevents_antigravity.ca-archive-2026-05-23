"""
ALPHA_ENGINE -- Crypto Golden Filter Strategies
=================================================
Edge Rationale (EDGE_ANALYSIS_BY_ASSET_CLASS_2026-04-11):
  - LONG + Score>=65 + 4-24h hold = 87.9% WR on 190 trades (best edge in system).
  - Top symbols: ARBUSDT 65.3% WR PF 3.90, DOTUSDT 58.1% PF 3.70,
    APTUSDT 68.9% PF 3.26, XRPUSDT 76.1% PF 3.84, TIAUSDT 83.3% PF 7.89.
  - Best entry window: 12-16 UTC (63.9% WR, PF 2.80, most PnL).
  - CRYPTO SHORT is a consistent loser (-126% total PnL, 35.4% WR). All strategies
    here are LONG-ONLY.
  - st_fear_greed_contrarian 86.1% WR PF 15.11 => max-allocation target.

Strategy Catalogue (5 strategies):
  1. crypto_elite_score_momentum   -- High-score momentum + FGI + volume, LONG only.
  2. crypto_12to16_sniper          -- Entries strictly within 12-16 UTC window.
  3. crypto_top_symbol_hunter      -- Targets ARBUSDT/DOTUSDT/APTUSDT/XRPUSDT/TIAUSDT.
  4. crypto_fear_greed_amplifier   -- Extends st_fear_greed_contrarian with additional
                                      confirmation (RSI + OBV divergence).
  5. crypto_hold_duration_optimiser-- Forces 4-24h hold window via TP/SL calibration.

Constraints (TESTING_PROTOCOL.MD §2.5 + §2.5 toxic-combo rules):
  - Direction: LONG only (SHORT hard-blocked).
  - Confidence: <= 0.78 until 30+ live trades accumulated.
  - LONG + Conf >= 0.90 = hard block (19.5% WR on 41 picks = toxic combo).
  - Dead zone Conf 0.60-0.69 = -12 score penalty (handled by caller).
  - Score gate: strategy only emits picks when internal score >= 65.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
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


def _obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff().fillna(0))
    return (direction * df["volume"]).cumsum()


def _score_signal(base_score: float, fgi: Optional[float]) -> float:
    """Internal scoring — maps signal quality to a 0-100 score."""
    score = base_score
    if fgi is not None:
        if fgi <= 20:
            score += 15  # extreme fear = contrarian LONG bonus
        elif fgi <= 35:
            score += 8
        elif fgi >= 80:
            score -= 10  # extreme greed = extra caution for LONG
    return min(score, 95)


# ---------------------------------------------------------------------------
# Strategy 1: crypto_elite_score_momentum
# ---------------------------------------------------------------------------
ELITE_PARAMS = {
    "score_threshold": 65,
    "rsi_entry_min": 35,
    "rsi_entry_max": 65,
    "ema_fast": 9,
    "ema_slow": 21,
    "ema_trend": 50,
    "volume_ma_period": 20,
    "volume_multiplier": 1.4,
    "atr_sl_mult": 1.2,
    "atr_tp_mult": 2.8,
    "max_hold_bars": 24,   # 4-24h sweet spot
    "min_hold_bars": 4,
    "confidence": 0.76,
}

def _elite_score_momentum(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = ELITE_PARAMS
    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"])
    df["ema_fast"] = _ema(df["close"], p["ema_fast"])
    df["ema_slow"] = _ema(df["close"], p["ema_slow"])
    df["ema_trend"] = _ema(df["close"], p["ema_trend"])
    df["vol_ma"] = df["volume"].rolling(p["volume_ma_period"]).mean()
    df["atr"] = _atr(df)

    c = df.iloc[-1]

    # Trend alignment: EMA fast > slow > trend
    trend_ok = c["ema_fast"] > c["ema_slow"] > c["ema_trend"]
    # Momentum: RSI in buy zone (not overbought)
    rsi_ok = p["rsi_entry_min"] < c["rsi"] < p["rsi_entry_max"]
    # Volume confirmation
    vol_ok = c["volume"] > c["vol_ma"] * p["volume_multiplier"]
    # Internal score gate
    internal_score = 60
    if trend_ok:
        internal_score += 10
    if rsi_ok:
        internal_score += 8
    if vol_ok:
        internal_score += 7

    if internal_score < p["score_threshold"] or not (trend_ok and rsi_ok):
        return []

    atr_val = c["atr"]
    entry = c["close"]
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score_final = _score_signal(internal_score, fgi)
    conf = min(p["confidence"], 0.78)  # cap per protocol

    return [{
        "strategy": "crypto_elite_score_momentum",
        "symbol": symbol,
        "signal_type": "BUY",
        "direction": "LONG",
        "entry_price": round(entry, 6),
        "take_profit": round(tp, 6),
        "stop_loss": round(sl, 6),
        "confidence": conf,
        "score": round(score_final, 1),
        "reason": (
            f"Elite score momentum: EMA trend aligned, RSI={c['rsi']:.1f}, "
            f"volume {c['volume']/c['vol_ma']:.1f}x avg, RR={rr:.2f}. "
            f"Targets 4-24h hold."
        ),
        "hold_bars": p["max_hold_bars"],
        "hold_min_bars": p["min_hold_bars"],
        "asset_class": "crypto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]


# ---------------------------------------------------------------------------
# Strategy 2: crypto_12to16_sniper
# ---------------------------------------------------------------------------
SNIPER_PARAMS = {
    "entry_utc_hours": list(range(12, 16)),  # 12:00-15:59 UTC
    "bb_period": 20,
    "bb_std": 2.0,
    "rsi_period": 14,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,
    "atr_sl_mult": 1.0,
    "atr_tp_mult": 2.5,
    "confidence": 0.74,
}

def _12to16_sniper(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = SNIPER_PARAMS
    # Strict UTC window gate (edge data shows 63.9% WR in this window)
    now_utc_hour = datetime.now(timezone.utc).hour
    if now_utc_hour not in p["entry_utc_hours"]:
        return []

    if len(df) < 30:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["bb_mid"] = df["close"].rolling(p["bb_period"]).mean()
    df["bb_std_val"] = df["close"].rolling(p["bb_period"]).std()
    df["bb_upper"] = df["bb_mid"] + p["bb_std"] * df["bb_std_val"]
    df["bb_lower"] = df["bb_mid"] - p["bb_std"] * df["bb_std_val"]

    exp1 = df["close"].ewm(span=p["macd_fast"], adjust=False).mean()
    exp2 = df["close"].ewm(span=p["macd_slow"], adjust=False).mean()
    df["macd"] = exp1 - exp2
    df["macd_signal"] = df["macd"].ewm(span=p["macd_signal"], adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]
    df["atr"] = _atr(df)

    c = df.iloc[-1]
    prev = df.iloc[-2]

    # LONG: price above BB mid, RSI 40-65, MACD histogram turning positive
    price_above_mid = c["close"] > c["bb_mid"]
    rsi_healthy = 40 <= c["rsi"] <= 65
    macd_turning_up = c["macd_hist"] > 0 and prev["macd_hist"] <= 0

    if not (price_above_mid and rsi_healthy and macd_turning_up):
        return []

    atr_val = c["atr"]
    entry = c["close"]
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score = _score_signal(68, fgi)
    conf = min(p["confidence"], 0.78)

    return [{
        "strategy": "crypto_12to16_sniper",
        "symbol": symbol,
        "signal_type": "BUY",
        "direction": "LONG",
        "entry_price": round(entry, 6),
        "take_profit": round(tp, 6),
        "stop_loss": round(sl, 6),
        "confidence": conf,
        "score": round(score, 1),
        "reason": (
            f"12-16 UTC sniper: MACD hist crossed positive, RSI={c['rsi']:.1f}, "
            f"price above BB mid. Highest-edge entry window. RR={rr:.2f}."
        ),
        "hold_bars": 16,
        "asset_class": "crypto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]


# ---------------------------------------------------------------------------
# Strategy 3: crypto_top_symbol_hunter
# ---------------------------------------------------------------------------
# Top symbols by PF: TIAUSDT 7.89, ATOMUSDT 7.16, XRPUSDT 3.84,
# ARBUSDT 3.90, DOTUSDT 3.70, APTUSDT 3.26

TOP_SYMBOLS = {"ARBUSDT", "DOTUSDT", "APTUSDT", "XRPUSDT", "TIAUSDT", "ATOMUSDT"}
BLACKLIST_SYMBOLS = {"TRXUSDT", "JTOUSDT", "SHIBUSDT", "ENAUSDT", "DYDXUSDT"}

HUNTER_PARAMS = {
    "rsi_oversold": 38,
    "rsi_midzone_max": 62,
    "ema_1": 20,
    "ema_2": 50,
    "volume_ma": 14,
    "volume_mult": 1.3,
    "atr_sl_mult": 1.3,
    "atr_tp_mult": 3.0,
    "confidence": 0.75,
}

def _top_symbol_hunter(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    if symbol.upper() not in TOP_SYMBOLS:
        return []
    if symbol.upper() in BLACKLIST_SYMBOLS:
        return []

    p = HUNTER_PARAMS
    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"])
    df["ema1"] = _ema(df["close"], p["ema_1"])
    df["ema2"] = _ema(df["close"], p["ema_2"])
    df["vol_ma"] = df["volume"].rolling(p["volume_ma"]).mean()
    df["atr"] = _atr(df)
    df["obv"] = _obv(df)

    c = df.iloc[-1]
    prev3 = df.iloc[-4] if len(df) >= 4 else df.iloc[0]

    # EMA trend: fast > slow
    trend_ok = c["ema1"] > c["ema2"]
    # RSI: not overbought, preferably recovering from dip
    rsi_ok = c["rsi"] < p["rsi_midzone_max"]
    # OBV rising (accumulation)
    obv_rising = c["obv"] > prev3["obv"]
    # Volume above average
    vol_ok = c["volume"] > c["vol_ma"] * p["volume_mult"]

    if not (trend_ok and rsi_ok and obv_rising):
        return []

    # Symbol-specific score bonus (better symbols get higher base score)
    symbol_bonus = {"TIAUSDT": 10, "ATOMUSDT": 8, "XRPUSDT": 7, "ARBUSDT": 7, "DOTUSDT": 5, "APTUSDT": 5}
    base_score = 63 + symbol_bonus.get(symbol.upper(), 0)
    score = _score_signal(base_score, fgi)

    atr_val = c["atr"]
    entry = c["close"]
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    conf = min(p["confidence"], 0.78)

    return [{
        "strategy": "crypto_top_symbol_hunter",
        "symbol": symbol,
        "signal_type": "BUY",
        "direction": "LONG",
        "entry_price": round(entry, 6),
        "take_profit": round(tp, 6),
        "stop_loss": round(sl, 6),
        "confidence": conf,
        "score": round(score, 1),
        "reason": (
            f"Top symbol hunter on {symbol}: EMA aligned, OBV accumulation, "
            f"RSI={c['rsi']:.1f}. Symbol PF historically elite. RR={rr:.2f}."
        ),
        "hold_bars": 20,
        "asset_class": "crypto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]


# ---------------------------------------------------------------------------
# Strategy 4: crypto_fear_greed_amplifier
# ---------------------------------------------------------------------------
# Extends st_fear_greed_contrarian (86.1% WR PF 15.11) with extra confirmation

FGA_PARAMS = {
    "fgi_extreme_fear_max": 25,   # entrance on extreme fear
    "fgi_fear_max": 40,           # softer fear threshold
    "rsi_period": 14,
    "rsi_oversold": 35,
    "rsi_recovering": 45,
    "ema_trend_period": 50,
    "obv_lookback": 5,
    "atr_sl_mult": 1.1,
    "atr_tp_mult": 3.5,
    "confidence_extreme_fear": 0.77,
    "confidence_fear": 0.72,
}

def _fear_greed_amplifier(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    if fgi is None:
        return []  # Strategy requires FGI data
    p = FGA_PARAMS

    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"], p["rsi_period"])
    df["ema_trend"] = _ema(df["close"], p["ema_trend_period"])
    df["atr"] = _atr(df)
    df["obv"] = _obv(df)

    c = df.iloc[-1]
    obv_lookback = df["obv"].iloc[-p["obv_lookback"]:]
    obv_trend_up = obv_lookback.iloc[-1] > obv_lookback.mean()

    rsi_recovering = c["rsi"] > p["rsi_oversold"]
    not_overbought = c["rsi"] < 65

    if not (rsi_recovering and not_overbought and obv_trend_up):
        return []

    # Determine signal tier
    if fgi <= p["fgi_extreme_fear_max"]:
        conf = p["confidence_extreme_fear"]
        score = _score_signal(75, fgi)
        fear_label = f"extreme fear FGI={fgi:.0f}"
    elif fgi <= p["fgi_fear_max"]:
        conf = p["confidence_fear"]
        score = _score_signal(68, fgi)
        fear_label = f"fear FGI={fgi:.0f}"
    else:
        return []  # Only fire in fear conditions

    conf = min(conf, 0.78)

    atr_val = c["atr"]
    entry = c["close"]
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.5:
        return []

    return [{
        "strategy": "crypto_fear_greed_amplifier",
        "symbol": symbol,
        "signal_type": "BUY",
        "direction": "LONG",
        "entry_price": round(entry, 6),
        "take_profit": round(tp, 6),
        "stop_loss": round(sl, 6),
        "confidence": conf,
        "score": round(score, 1),
        "reason": (
            f"Fear & Greed amplifier: {fear_label}. OBV accumulation, RSI={c['rsi']:.1f}. "
            f"Extends st_fear_greed_contrarian with OBV+RSI confirmation. RR={rr:.2f}."
        ),
        "hold_bars": 18,
        "asset_class": "crypto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]


# ---------------------------------------------------------------------------
# Strategy 5: crypto_hold_duration_optimiser
# ---------------------------------------------------------------------------
# Forces picks into the 4-24h hold window via ATR-calibrated TP/SL
# Sweet spot: 4-12h WR=61.8%, 12-24h WR=71.5% (from edge analysis)

DURATION_PARAMS = {
    "min_hold_h": 4,
    "max_hold_h": 24,
    "rsi_min": 42,
    "rsi_max": 58,         # Only enter when RSI near midpoint (not extended)
    "trend_ema": 50,
    "vol_ema": 10,
    "volume_mult": 1.2,
    "atr_period": 14,
    # TP/SL calibrated to hit in 4-24h: 1.5-2% move typical on good symbols
    "atr_sl_mult": 1.0,
    "atr_tp_mult": 2.5,
    "confidence": 0.73,
}

def _hold_duration_optimiser(df: pd.DataFrame, symbol: str, fgi: Optional[float]) -> List[Dict]:
    p = DURATION_PARAMS
    if len(df) < 55:
        return []

    df = df.copy()
    df["rsi"] = _rsi(df["close"])
    df["ema_trend"] = _ema(df["close"], p["trend_ema"])
    df["vol_ema"] = df["volume"].ewm(span=p["vol_ema"], adjust=False).mean()
    df["atr"] = _atr(df, p["atr_period"])

    c = df.iloc[-1]
    recent_atr = df["atr"].iloc[-5:].mean()

    # Enter when RSI mid-zone (has room to run), trend aligned, volume confirming
    rsi_mid = p["rsi_min"] <= c["rsi"] <= p["rsi_max"]
    trend_up = c["close"] > c["ema_trend"]
    vol_ok = c["volume"] > c["vol_ema"] * p["volume_mult"]

    if not (rsi_mid and trend_up):
        return []

    atr_val = recent_atr
    entry = c["close"]
    # Calibrate TP/SL so the trade is likely to resolve in 4-24h
    # (using recent ATR which reflects typical intraday move)
    sl = entry - atr_val * p["atr_sl_mult"]
    tp = entry + atr_val * p["atr_tp_mult"]
    rr = (tp - entry) / max(entry - sl, 1e-10)
    if rr < 2.0:
        return []

    score = _score_signal(65, fgi)
    conf = min(p["confidence"], 0.78)

    return [{
        "strategy": "crypto_hold_duration_optimiser",
        "symbol": symbol,
        "signal_type": "BUY",
        "direction": "LONG",
        "entry_price": round(entry, 6),
        "take_profit": round(tp, 6),
        "stop_loss": round(sl, 6),
        "confidence": conf,
        "score": round(score, 1),
        "reason": (
            f"Duration-optimised entry: RSI={c['rsi']:.1f} mid-zone, trend UP, "
            f"ATR-calibrated for 4-24h resolution. RR={rr:.2f}."
        ),
        "hold_bars": p["max_hold_h"],
        "hold_min_bars": p["min_hold_h"],
        "asset_class": "crypto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]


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
    Main entry point. Runs all 5 crypto golden filter strategies.
    Returns list of signal dicts (empty list = no signal).

    Hard rules enforced here:
      - Direction: LONG only (no SHORT signals ever returned).
      - Confidence: capped at 0.78 (toxic combo block: LONG+Conf>=0.90).
      - Blacklisted symbols (TRXUSDT etc.) are rejected before processing.
    """
    if symbol.upper() in BLACKLIST_SYMBOLS:
        return []

    if df is None or len(df) < 30:
        return []

    # Use provided current_price for entry if available
    if current_price and len(df) > 0:
        df = df.copy()
        df.at[df.index[-1], "close"] = current_price

    signals: List[Dict] = []

    for fn in [
        _elite_score_momentum,
        _12to16_sniper,
        _top_symbol_hunter,
        _fear_greed_amplifier,
        _hold_duration_optimiser,
    ]:
        try:
            sigs = fn(df, symbol, fgi_value)
            for s in sigs:
                # Enforce hard LONG-only rule and confidence cap
                if s.get("direction") != "LONG":
                    continue
                if s.get("confidence", 0) >= 0.90:
                    continue  # Toxic combo hard block
                signals.append(s)
        except Exception:
            continue

    return signals


if __name__ == "__main__":
    # Quick smoke test
    import random
    np.random.seed(42)
    n = 100
    prices = np.cumprod(1 + np.random.randn(n) * 0.01) * 100
    df_test = pd.DataFrame({
        "open": prices * 0.999,
        "high": prices * 1.005,
        "low": prices * 0.995,
        "close": prices,
        "volume": np.random.uniform(1000, 5000, n),
    })
    sigs = generate_signals(df_test, "ARBUSDT", fgi_value=18)
    print(f"Smoke test: {len(sigs)} signals generated")
    for s in sigs:
        print(f"  {s['strategy']}: {s['direction']} @ {s['entry_price']:.4f}, "
              f"TP={s['take_profit']:.4f}, SL={s['stop_loss']:.4f}, "
              f"conf={s['confidence']}, score={s['score']}")
