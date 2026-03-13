"""
ALPHA_ENGINE -- Regime-Adaptive Position Sizing
================================================
Adjusts position sizes based on market regime classification.
Instead of fixed sizing, scales exposure to match conviction.

Regime multipliers:
  BULL + EXPANSION:    1.0x (full size, trending with momentum)
  BULL + COMPRESSION:  0.7x (breakout anticipation, smaller until confirmed)
  BULL + NORMAL:       1.0x (standard trending)
  BEAR + EXPANSION:    0.3x (high risk, minimal exposure)
  BEAR + COMPRESSION:  0.5x (reversal watch, cautious)
  BEAR + NORMAL:       0.5x (mean reversion only, half size)
  NEUTRAL + EXPANSION: 0.6x (volatile chop, reduce)
  NEUTRAL + COMPRESSION: 0.5x (range trading, smaller)
  NEUTRAL + NORMAL:    0.3x (no edge, minimal)

References:
  - Kelly (1956): Optimal position sizing under uncertainty
  - MenthorQ: Regime-adaptive sizing improves Sharpe by 0.3-0.5
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from indicators import rsi, ema, sma, atr, adx, bollinger_bands


# ---------------------------------------------------------------------------
# Regime size multipliers (3x3 matrix)
# ---------------------------------------------------------------------------

REGIME_SIZE_MULTIPLIERS: dict[str, float] = {
    "BULL_EXPANSION": 1.0,
    "BULL_COMPRESSION": 0.7,
    "BULL_NORMAL": 1.0,
    "BEAR_EXPANSION": 0.3,
    "BEAR_COMPRESSION": 0.5,
    "BEAR_NORMAL": 0.5,
    "NEUTRAL_EXPANSION": 0.6,
    "NEUTRAL_COMPRESSION": 0.5,
    "NEUTRAL_NORMAL": 0.3,
}


# ---------------------------------------------------------------------------
# Simplified regime classification (avoids circular import with regime_router)
# ---------------------------------------------------------------------------

def _classify_trend_simple(close: pd.Series, high: pd.Series,
                           low: pd.Series, lookback: int = 100) -> str:
    """
    Classify trend state: BULL / BEAR / NEUTRAL.
    Simplified port of regime_router._classify_trend to avoid circular import.
    Uses EMA crossover, RSI momentum, and ADX gating.
    """
    if len(close) < lookback:
        return "NEUTRAL"

    # Smoothed log returns (14-bar average)
    log_ret = np.log(close / close.shift(1))
    smoothed_ret = log_ret.rolling(14, min_periods=1).mean()
    current_ret = float(smoothed_ret.iloc[-1]) if not np.isnan(smoothed_ret.iloc[-1]) else 0.0

    # EMA displacement: EMA9 vs EMA21 relative to ATR
    ema9 = ema(close, 9)
    ema21 = ema(close, 21)
    atr_val = atr(high, low, close, 14)
    atr_safe = max(float(atr_val.iloc[-1]), 1e-10)
    displacement = float(ema9.iloc[-1] - ema21.iloc[-1]) / atr_safe

    # RSI momentum
    rsi_val = rsi(close, 14)
    current_rsi = float(rsi_val.iloc[-1]) if not np.isnan(rsi_val.iloc[-1]) else 50.0

    # ADX for trend strength
    adx_val = adx(high, low, close, 14)
    current_adx = float(adx_val.iloc[-1]) if not np.isnan(adx_val.iloc[-1]) else 20.0

    # Scoring
    ret_score = np.clip(current_ret / 0.005, -1.0, 1.0)
    disp_score = np.clip(displacement / 2.0, -1.0, 1.0)
    rsi_score = (current_rsi - 50.0) / 50.0

    trend_score = ret_score * 0.30 + disp_score * 0.35 + rsi_score * 0.35

    # ADX gate: weak trends dampened
    if current_adx < 20:
        trend_score *= 0.5

    if trend_score > 0.15:
        return "BULL"
    elif trend_score < -0.15:
        return "BEAR"
    return "NEUTRAL"


def _classify_volatility_simple(close: pd.Series, high: pd.Series,
                                low: pd.Series, lookback: int = 100) -> str:
    """
    Classify volatility state: EXPANSION / COMPRESSION / NORMAL.
    Simplified port of regime_router._classify_volatility.
    Uses ATR percentile rank and Bollinger bandwidth expansion.
    """
    if len(close) < lookback:
        return "NORMAL"

    atr_series = atr(high, low, close, 14)
    atr_window = atr_series.iloc[-lookback:]
    current_atr = float(atr_series.iloc[-1])

    if np.isnan(current_atr) or atr_window.isna().all():
        return "NORMAL"

    pct_rank = float((atr_window < current_atr).sum()) / len(atr_window)

    # Bollinger bandwidth trend
    bb = bollinger_bands(close, 20)
    bw = bb["bandwidth"]
    bw_sma = sma(bw, 20)
    bw_expanding = False
    if not bw.empty and not bw_sma.empty:
        curr_bw = float(bw.iloc[-1]) if not np.isnan(bw.iloc[-1]) else 0
        avg_bw = float(bw_sma.iloc[-1]) if not np.isnan(bw_sma.iloc[-1]) else 0
        bw_expanding = curr_bw > avg_bw * 1.2

    if pct_rank < 0.25:
        return "COMPRESSION"
    elif pct_rank > 0.75 or bw_expanding:
        return "EXPANSION"
    return "NORMAL"


# ---------------------------------------------------------------------------
# PositionSizer
# ---------------------------------------------------------------------------

class PositionSizer:
    """
    Regime-adaptive position sizing.

    Adjusts position sizes based on the current market regime (trend x volatility).
    Instead of using a fixed percentage risk per trade, the sizer scales exposure
    up in high-conviction regimes (e.g. BULL_EXPANSION) and down in
    low-conviction or dangerous regimes (e.g. BEAR_EXPANSION, NEUTRAL_NORMAL).

    Usage:
        sizer = PositionSizer(base_risk_pct=2.0)
        sized_signals = sizer.size_signals(signals, data)
    """

    def __init__(self, base_risk_pct: float = 2.0, max_risk_pct: float = 5.0):
        """
        Parameters
        ----------
        base_risk_pct : float
            Base risk percentage per trade before regime adjustment (default 2%).
        max_risk_pct : float
            Hard cap on position size regardless of regime/confidence (default 5%).
        """
        self.base_risk_pct = base_risk_pct
        self.max_risk_pct = max_risk_pct

    def size_signals(
        self, signals: list[dict], data: dict[str, pd.DataFrame]
    ) -> list[dict]:
        """
        Add position_size_pct, regime_cell, and regime_multiplier to each signal.

        For each signal:
        1. Look up the symbol's OHLCV DataFrame from *data*.
        2. Classify the regime (trend x volatility).
        3. Apply regime multiplier and signal confidence to base_risk_pct.
        4. Cap at max_risk_pct.

        Parameters
        ----------
        signals : list[dict]
            Each dict must contain at minimum 'symbol' and 'confidence'.
        data : dict[str, pd.DataFrame]
            Map of symbol -> OHLCV DataFrame (columns: open/Open, high/High,
            low/Low, close/Close, volume/Volume).

        Returns
        -------
        list[dict]
            Same signals with added keys: position_size_pct, regime_cell,
            regime_multiplier.
        """
        regime_cache: dict[str, str] = {}
        sized: list[dict] = []

        for sig in signals:
            symbol = sig.get("symbol", "")
            out = dict(sig)

            # Classify regime (cached per symbol)
            if symbol not in regime_cache:
                regime_cache[symbol] = self._classify_regime(data.get(symbol))

            cell = regime_cache[symbol]
            sized_result = self._calculate_size(sig, cell)
            out.update(sized_result)
            sized.append(out)

        return sized

    def _classify_regime(self, df: pd.DataFrame | None) -> str:
        """
        Classify regime for a single symbol's DataFrame.

        Returns a regime cell string like 'BULL_EXPANSION'.
        Falls back to 'NEUTRAL_NORMAL' when data is insufficient.
        """
        if df is None or len(df) < 50:
            return "NEUTRAL_NORMAL"

        # Normalize column names (handle both 'close' and 'Close')
        close = df.get("close", df.get("Close"))
        high = df.get("high", df.get("High"))
        low = df.get("low", df.get("Low"))

        if close is None or high is None or low is None:
            return "NEUTRAL_NORMAL"

        trend = _classify_trend_simple(close, high, low)
        volatility = _classify_volatility_simple(close, high, low)
        return f"{trend}_{volatility}"

    def _calculate_size(self, signal: dict, regime_cell: str) -> dict:
        """
        Calculate position size based on regime and signal confidence.

        Formula:
            position_size = base_risk_pct * regime_multiplier * confidence_factor
            capped at max_risk_pct

        confidence_factor maps the signal's confidence (0-1 or 0-100) to a
        0.5-1.5 range so higher-confidence signals get larger positions.

        Returns dict with position_size_pct, regime_cell, regime_multiplier.
        """
        multiplier = REGIME_SIZE_MULTIPLIERS.get(regime_cell, 0.5)

        # Normalize confidence to [0, 1] range
        raw_conf = float(signal.get("confidence", 0.5))
        if raw_conf > 1.0:
            # Confidence is on 0-100 scale, normalize to 0-1
            raw_conf = raw_conf / 100.0
        raw_conf = max(0.0, min(1.0, raw_conf))

        # Map confidence to a 0.5-1.5 scaling factor
        # 0.0 confidence -> 0.5x, 0.5 confidence -> 1.0x, 1.0 confidence -> 1.5x
        confidence_factor = 0.5 + raw_conf

        # Final position size
        position_size = self.base_risk_pct * multiplier * confidence_factor
        position_size = round(min(position_size, self.max_risk_pct), 2)

        return {
            "position_size_pct": position_size,
            "regime_cell": regime_cell,
            "regime_multiplier": multiplier,
        }
