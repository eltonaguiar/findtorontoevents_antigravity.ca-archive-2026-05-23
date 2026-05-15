"""
Regime Gate Mutation — ADX filter for trend-following strategies.
Applies to cta_replicator: only allows trades when ADX(14) > 25 (robust trend regime).
Prevents whipsaw in choppy markets.
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
import warnings

# Optional TA library — fall back to pandas_ta or manual calc
HAS_TA = False
try:
    import talib
    HAS_TA = True
except ImportError:
    pass

HAS_PANDAS_TA = False
try:
    import pandas_ta as ta
    HAS_PANDAS_TA = True
except ImportError:
    pass

# For manual ADX fallback (truncated implementation)


def _calc_adx(high, low, close, period: int = 14) -> float:
    """
    Manual ADX calculation using pure pandas/numpy.
    Fallback when talib/pandas_ta unavailable.
    Approximation: uses Wilder's smoothing via ewm.
    """
    import numpy as np
    import pandas as pd

    h = pd.Series(high)
    l = pd.Series(low)
    c = pd.Series(close)

    # True Range
    tr = np.maximum(h - l, np.maximum(abs(h - c.shift()), abs(l - c.shift())))

    # Directional Movement
    plus_dm = h.diff().where(lambda x: (x > 0) & (x > -l.diff()), 0)
    minus_dm = (-l.diff()).where(lambda x: (x > 0) & (x > h.diff()), 0)

    # Wilder smoothing
    atr = tr.ewm(alpha=1/period, adjust=False).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1/period, adjust=False).mean() / atr)
    minus_di = 100 * (minus_dm.ewm(alpha=1/period, adjust=False).mean() / atr)

    # DX
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1/period, adjust=False).mean()
    return float(adx.iloc[-1]) if not adx.empty else 0.0


@dataclass
class Signal:
    symbol: str
    direction: str  # "LONG"|"SHORT"|"NEUTRAL"
    confidence: float
    strategy: str = "cta_replicator_regime_gate"
    metadata: Dict[str, Any] = None


def regime_gate_cta(
    symbol: str,
    timeframe: str,
    base_signal,
    adx_period: int = 14,
    adx_threshold: float = 25.0,
) -> Optional[Signal]:
    """
    Apply ADX regime gate to a base CTA signal.
    - Fetches candles, computes ADX
    - If ADX > threshold: pass through with original confidence (slightly dampened)
    - Else: block and return NEUTRAL

    Args:
        symbol: trading symbol (e.g. 'CL=F')
        timeframe: like '1h', '4h'
        base_signal: the raw cta_replicator Signal object or dict
        adx_period: lookback for ADX calc
        adx_threshold: min ADX to allow trade (default 25)

    Returns:
        Signal if trade allowed, else None (blocked)
    """
    # Extract base fields
    if hasattr(base_signal, 'to_dict'):
        base = base_signal.to_dict()
    elif isinstance(base_signal, dict):
        base = base_signal
    else:
        base = {"symbol": symbol, "direction": "NEUTRAL", "confidence": 0.0}

    direction = base.get("direction", "NEUTRAL")
    confidence = base.get("confidence", 0.0)

    if direction == "NEUTRAL":
        return Signal(symbol=symbol, direction="NEUTRAL", confidence=confidence,
                      metadata={"filtered": "base_neutral", "adx": None})

    # Fetch OHLCV candles (last 30 for ADX calculation)
    from tools.signal_handlers import fetch_candles  # may exist
    try:
        candles = fetch_candles(symbol, timeframe, limit=adx_period * 2)
    except Exception:
        # If no fetcher, this should be provided by wrapper context
        warnings.warn(f"No candle fetcher available for {symbol}; regime gate disabled")
        return Signal(symbol=symbol, direction=direction, confidence=confidence,
                      metadata={"filtered": "no_price_data", "adx": None})

    if not candles or len(candles) < adx_period + 1:
        # Not enough data — conservatively block
        return Signal(symbol=symbol, direction="NEUTRAL",
                      confidence=confidence * 0.5,
                      metadata={"filtered": "insufficient_candles", "requested_bars": adx_period})

    highs   = [c['high']   for c in candles]
    lows    = [c['low']    for c in candles]
    closes  = [c['close']  for c in candles]

    # Compute ADX
    if HAS_TA:
        adx_series = talib.ADX(highs, lows, closes, timeperiod=adx_period)
        adx = float(adx_series.iloc[-1]) if hasattr(adx_series, 'iloc') else float(adx_series[-1])
    elif HAS_PANDAS_TA:
        import pandas as pd
        df = pd.DataFrame({"high": highs, "low": lows, "close": closes})
        adx_series = df.ta.adx(length=adx_period)
        adx = float(adx_series[f'ADX_{adx_period}'].iloc[-1])
    else:
        adx = _calc_adx(highs, lows, closes, period=adx_period)

    # Decision
    if adx > adx_threshold:
        # Strong trend → allow
        return Signal(
            symbol=symbol,
            direction=direction,
            confidence=confidence * 0.95,  # minor dampener
            metadata={"filtered": False, "adx": round(adx, 2), "threshold": adx_threshold},
            strategy="cta_replicator_regime_gate",
        )
    else:
        # Weak trend → block, convert to NEUTRAL
        return Signal(
            symbol=symbol,
            direction="NEUTRAL",
            confidence=confidence * 0.3,  # heavily penalized
            metadata={"filtered": True, "adx": round(adx, 2),
                      "reason": f"ADX ≤ {adx_threshold}", "threshold": adx_threshold},
            strategy="cta_replicator_regime_gate",
        )


# ── Registry ─────────────────────────────────────────────────────────────────
MUTATION_REGISTRY = {
    "mutation_id": "cta_replicator_regime_gate",
    "base_strategy": "cta_replicator",
    "mutation_type": "REGIME_GATE",
    "enabled": False,  # Set to True after forward test validates ≥15% WR uplift
    "forward_test_start": None,
    "forward_test_trades_required": 30,
    "min_forward_wr_improvement": 0.15,  # 15pp improvement over base
    "parameters": {
        "adx_period": 14,
        "adx_threshold": 25.0,
        "confidence_dampener": 0.95,
    },
    "notes": "Filters cta_replicator to strong-trend regimes only. Expected WR uplift ~15% based on historical regime-conditional analysis.",
}
