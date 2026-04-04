"""
Proven Edge Strategies — Wave 22

Three new strategies based on statistically validated edges from
1,000-2,000 closed pick deep analysis (2026-04-04):

1. night_session_scalper: Trades only 22:00-05:00 UTC (38-52% WR vs 9-21% day)
2. fear_greed_short_contrarian: SHORT during extreme greed (FGI > 75)
3. high_trust_momentum: Confluence of 3+ factors, targets conf 0.75-0.79 sweet spot

All strategies use ATR-based TP/SL and target multiple non-correlated symbols.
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
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()

def _bb_width(close: pd.Series, n: int = 20, mult: float = 2.0):
    mid = _sma(close, n)
    std = close.rolling(n).std()
    upper = mid + mult * std
    lower = mid - mult * std
    width = (upper - lower) / mid
    return mid, upper, lower, width

def _macd(close: pd.Series, fast: int = 12, slow: int = 26, sig: int = 9):
    ema_f = _ema(close, fast)
    ema_s = _ema(close, slow)
    line = ema_f - ema_s
    signal = _ema(line, sig)
    hist = line - signal
    return line, signal, hist


# ── PRIMARY SYMBOLS (proven edges from closed pick analysis) ──
NIGHT_PRIMARY = ["AVAXUSDT", "TRXUSDT", "XRPUSDT", "ETCUSDT"]
NIGHT_SECONDARY = ["SOLUSDT", "BNBUSDT", "LINKUSDT", "ADAUSDT"]

SHORT_CONTRARIAN_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "AVAXUSDT", "LINKUSDT",
    "LTCUSDT", "DOGEUSDT", "ADAUSDT", "DOTUSDT", "XRPUSDT",
    "BNBUSDT", "APTUSDT", "NEARUSDT", "UNIUSDT", "SUIUSDT",
    "HYPEUSDT", "RENDERUSDT", "SEIUSDT", "INJUSDT", "TONUSDT",
]

MOMENTUM_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "AVAXUSDT", "LINKUSDT", "ADAUSDT", "DOTUSDT", "NEARUSDT",
    "LTCUSDT", "UNIUSDT", "APTUSDT", "SUIUSDT", "DOGEUSDT",
    "SEIUSDT", "HYPEUSDT", "RENDERUSDT", "ALGOUSDT", "DYDXUSDT",
]


def night_session_scalper(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Strategy 130: Night Session Scalper

    Only trades during 22:00-05:00 UTC (proven 38-52% WR vs 9-21% day).
    Avoids Sunday (14.2% WR). Boosts confidence on Tuesday (50.5% WR).
    Uses EMA 9/21 alignment for direction, ATR-based TP/SL.
    """
    signals: List[Dict[str, Any]] = []

    now = datetime.now(timezone.utc)
    utc_hour = now.hour
    dow = now.weekday()  # 0=Mon, 6=Sun

    # Time gate: only 22:00-05:00 UTC
    if not (utc_hour >= 22 or utc_hour <= 5):
        return signals

    # Avoid Sunday (14.2% WR)
    if dow == 6:
        return signals

    all_symbols = NIGHT_PRIMARY + NIGHT_SECONDARY

    for symbol in all_symbols:
        sym_key = symbol.replace("USDT", "-USD")
        df = data.get(sym_key) or data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df.get("Volume", pd.Series([0] * len(df)))

        ema9 = _ema(close, 9)
        ema21 = _ema(close, 21)
        rsi_val = float(_rsi(close, 14).iloc[-1])
        atr_val = float(_atr(high, low, close, 14).iloc[-1])
        current = float(close.iloc[-1])
        vol_avg = float(volume.rolling(20).mean().iloc[-1]) if len(volume) > 20 else 0
        vol_now = float(volume.iloc[-1]) if len(volume) > 0 else 0

        if pd.isna(atr_val) or atr_val <= 0 or current <= 0:
            continue

        ema9_val = float(ema9.iloc[-1])
        ema21_val = float(ema21.iloc[-1])

        # Direction from EMA alignment
        if ema9_val > ema21_val:
            direction = "BUY"
            tp = current + 2.0 * atr_val
            sl = current - 1.5 * atr_val
        elif ema9_val < ema21_val:
            direction = "SELL"
            tp = current - 2.0 * atr_val
            sl = current + 1.5 * atr_val
        else:
            continue

        # Base confidence
        conf = 0.62

        # Primary symbol boost
        if symbol in NIGHT_PRIMARY:
            conf += 0.08

        # Tuesday boost (50.5% WR)
        if dow == 1:
            conf += 0.05

        # Volume surge boost
        if vol_avg > 0 and vol_now > 1.5 * vol_avg:
            conf += 0.05

        # RSI sweet spot (not extreme)
        if 35 <= rsi_val <= 65:
            conf += 0.03

        # Cap confidence to 0.82 (avoid overconfident zone)
        conf = min(conf, 0.82)

        signals.append({
            "symbol": symbol,
            "direction": direction,
            "confidence": round(conf, 4),
            "entry_price": current,
            "take_profit": round(tp, 6),
            "stop_loss": round(sl, 6),
            "strategy": "night_session_scalper",
            "source_system": "proven_edge",
            "rationale": f"Night session ({utc_hour}:00 UTC), EMA9/21 {direction}, RSI {rsi_val:.0f}",
        })

    return signals


def fear_greed_short_contrarian(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Strategy 131: Fear & Greed Short Contrarian

    Mirrors st_fear_greed_contrarian but for SHORTs during extreme greed (FGI > 75).
    Requires RSI > 65 (overbought) + price near upper BB + above 50d SMA.
    SHORT outperforms LONG by 8pp across all confidence buckets.
    """
    signals: List[Dict[str, Any]] = []

    if fear_greed is None or fear_greed <= 75:
        return signals  # Only act on extreme greed

    for symbol in SHORT_CONTRARIAN_SYMBOLS:
        sym_key = symbol.replace("USDT", "-USD")
        df = data.get(sym_key) or data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        sma_50 = float(_sma(close, 50).iloc[-1])
        rsi_val = float(_rsi(close, 14).iloc[-1])
        atr_val = float(_atr(high, low, close, 14).iloc[-1])

        if pd.isna(sma_50) or pd.isna(atr_val) or atr_val <= 0:
            continue

        # Must be above 50d SMA (not in downtrend already)
        if current < sma_50:
            continue

        # RSI must be overbought (> 65)
        if rsi_val < 65:
            continue

        # Bollinger Band check — price near/above upper band
        _, bb_upper, _, _ = _bb_width(close, 20, 2.0)
        bb_up = float(bb_upper.iloc[-1])
        if pd.isna(bb_up):
            continue
        if current < bb_up * 0.97:  # Within 3% of upper BB
            continue

        # SHORT signal
        tp = current - 3.0 * atr_val
        sl = current + 2.25 * atr_val

        # Confidence scales with FGI value
        conf = 0.58 + (fear_greed - 75) * 0.01  # 0.58 at FGI=75, 0.83 at FGI=100
        conf = min(conf, 0.83)

        # RSI extremity boost
        if rsi_val > 75:
            conf += 0.05
        conf = min(conf, 0.85)

        signals.append({
            "symbol": symbol,
            "direction": "SELL",
            "confidence": round(conf, 4),
            "entry_price": current,
            "take_profit": round(tp, 6),
            "stop_loss": round(sl, 6),
            "strategy": "fear_greed_short_contrarian",
            "source_system": "proven_edge",
            "rationale": f"FGI={fear_greed} (extreme greed), RSI={rsi_val:.0f}, near upper BB",
        })

    return signals


def high_trust_momentum(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Strategy 132: High Trust Momentum

    Requires 3+ confluence factors: EMA 9/21 cross, RSI sweet spot,
    volume >= 1.2x, 200 SMA alignment, MACD confirmation.
    Confidence tuned to land in 0.75-0.79 range (86.5% WR bucket).
    """
    signals: List[Dict[str, Any]] = []

    now = datetime.now(timezone.utc)
    dow = now.weekday()
    utc_hour = now.hour

    # Avoid Sunday (14.2% WR)
    if dow == 6:
        return signals

    for symbol in MOMENTUM_SYMBOLS:
        sym_key = symbol.replace("USDT", "-USD")
        df = data.get(sym_key) or data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df.get("Volume", pd.Series([0] * len(df)))
        current = float(close.iloc[-1])

        ema9 = float(_ema(close, 9).iloc[-1])
        ema21 = float(_ema(close, 21).iloc[-1])
        sma200 = float(_sma(close, 200).iloc[-1])
        rsi_val = float(_rsi(close, 14).iloc[-1])
        atr_val = float(_atr(high, low, close, 14).iloc[-1])
        _, _, macd_hist = _macd(close)
        macd_h = float(macd_hist.iloc[-1]) if not macd_hist.empty else 0

        vol_avg = float(volume.rolling(20).mean().iloc[-1]) if len(volume) > 20 else 0
        vol_now = float(volume.iloc[-1]) if len(volume) > 0 else 0

        if pd.isna(sma200) or pd.isna(atr_val) or atr_val <= 0:
            continue

        # Count confluence factors
        factors = 0
        direction = None

        # Factor 1: EMA 9/21 alignment
        if ema9 > ema21:
            factors += 1
            direction = "BUY"
        elif ema9 < ema21:
            factors += 1
            direction = "SELL"

        if direction is None:
            continue

        # Factor 2: RSI in sweet spot
        if direction == "BUY" and 40 <= rsi_val <= 65:
            factors += 1
        elif direction == "SELL" and 35 <= rsi_val <= 60:
            factors += 1

        # Factor 3: Volume confirmation
        if vol_avg > 0 and vol_now >= 1.2 * vol_avg:
            factors += 1

        # Factor 4: 200 SMA alignment
        if direction == "BUY" and current > sma200:
            factors += 1
        elif direction == "SELL" and current < sma200:
            factors += 1

        # Factor 5: MACD confirmation
        if direction == "BUY" and macd_h > 0:
            factors += 1
        elif direction == "SELL" and macd_h < 0:
            factors += 1

        # Require 3+ factors
        if factors < 3:
            continue

        # TP/SL
        if direction == "BUY":
            tp = current + 3.0 * atr_val
            sl = current - 2.0 * atr_val
        else:
            tp = current - 3.0 * atr_val
            sl = current + 2.0 * atr_val

        # Confidence — target 0.75-0.79 sweet spot (86.5% WR)
        conf = 0.72 + (factors - 3) * 0.02  # 0.72 at 3 factors, 0.76 at 5

        # Night session bonus
        if utc_hour >= 22 or utc_hour <= 5:
            conf += 0.02

        # Tuesday bonus
        if dow == 1:
            conf += 0.02

        conf = max(0.72, min(conf, 0.79))

        signals.append({
            "symbol": symbol,
            "direction": direction,
            "confidence": round(conf, 4),
            "entry_price": current,
            "take_profit": round(tp, 6),
            "stop_loss": round(sl, 6),
            "strategy": "high_trust_momentum",
            "source_system": "proven_edge",
            "rationale": f"{factors}/5 confluence, EMA {direction}, RSI {rsi_val:.0f}, MACD {'+'if macd_h>0 else '-'}",
        })

    return signals


# ── Convenience runner ──

def run_proven_edge_strategies(
    data: Dict[str, pd.DataFrame],
    fear_greed: Optional[int] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """Run all proven edge strategies and return combined signals."""
    signals = []
    signals.extend(night_session_scalper(data, fear_greed, **kwargs))
    signals.extend(fear_greed_short_contrarian(data, fear_greed, **kwargs))
    signals.extend(high_trust_momentum(data, fear_greed, **kwargs))
    return signals
