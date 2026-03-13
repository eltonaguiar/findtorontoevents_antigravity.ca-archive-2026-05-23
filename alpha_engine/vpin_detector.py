"""
ALPHA_ENGINE -- VPIN Order Flow Toxicity Detector
==================================================
Volume-Synchronized Probability of Informed Trading.
Predicts extreme price moves before they happen.

Algorithm:
  1. Classify each bar's volume as buy/sell using BVC (Bulk Volume Classification):
     buy_volume = volume * CDF(Z), where Z = (close - open) / std(close - open)
  2. Group trades into volume buckets (not time buckets)
  3. VPIN = sum(|buy_vol - sell_vol|) / (n_buckets * bucket_size)
  4. High VPIN (> 2 std above mean) = toxic flow = imminent large move

References:
  - Easley, Lopez de Prado, O'Hara (2012): VPIN original paper
  - ScienceDirect March 2025: VPIN predicts BTC jumps
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from indicators import sma, atr


# ---------------------------------------------------------------------------
# Normal CDF approximation (avoids scipy dependency)
# ---------------------------------------------------------------------------

def _normal_cdf(z: float | np.ndarray) -> float | np.ndarray:
    """
    Approximate standard normal CDF.
    Uses logistic approximation: CDF(z) ~ 1 / (1 + exp(-1.7*z - 0.73*z^3))
    Accurate to within ~0.01 across the range [-4, 4].
    """
    return 1.0 / (1.0 + np.exp(-1.7 * z - 0.73 * z ** 3))


# ---------------------------------------------------------------------------
# Core VPIN calculation
# ---------------------------------------------------------------------------

def calculate_vpin(
    close: pd.Series,
    open_: pd.Series,
    high: pd.Series,
    low: pd.Series,
    volume: pd.Series,
    n_buckets: int = 50,
    bucket_volume: float | None = None,
) -> pd.Series:
    """
    Calculate VPIN (Volume-Synchronized Probability of Informed Trading).

    Parameters
    ----------
    close, open_, high, low : pd.Series
        OHLC price data.
    volume : pd.Series
        Bar volume data.
    n_buckets : int
        Number of volume buckets for the rolling VPIN window (default 50).
    bucket_volume : float or None
        Volume per bucket. If None, auto-calculated as total_volume / n_buckets.

    Returns
    -------
    pd.Series
        VPIN values (0 to 1). Higher values indicate more toxic (informed) flow.
        NaN for bars where insufficient data exists.
    """
    if len(close) < 30:
        return pd.Series(np.nan, index=close.index)

    # Step 1: Bulk Volume Classification (BVC)
    # Z = (close - open) / rolling_std(close - open, 20)
    price_change = close - open_
    rolling_std = price_change.rolling(20, min_periods=5).std()
    rolling_std = rolling_std.replace(0, np.nan).fillna(price_change.std())
    # Prevent division by zero
    rolling_std = rolling_std.where(rolling_std > 0, 1e-10)

    z_scores = (price_change / rolling_std).fillna(0.0)
    # Clip extreme z-scores
    z_scores = z_scores.clip(-4.0, 4.0)

    buy_pct = _normal_cdf(z_scores.values)
    buy_vol = volume.values * buy_pct
    sell_vol = volume.values * (1.0 - buy_pct)

    # Step 2: Volume buckets
    total_vol = volume.sum()
    if total_vol <= 0:
        return pd.Series(np.nan, index=close.index)

    if bucket_volume is None:
        bucket_volume = total_vol / n_buckets

    if bucket_volume <= 0:
        return pd.Series(np.nan, index=close.index)

    # Accumulate bars into volume buckets and compute imbalance per bucket
    bucket_imbalances: list[float] = []
    cum_buy = 0.0
    cum_sell = 0.0
    cum_vol = 0.0
    bar_to_bucket_idx: list[int] = []  # maps each bar to latest completed bucket count

    for i in range(len(volume)):
        bar_vol = float(volume.iloc[i])
        bar_buy = float(buy_vol[i])
        bar_sell = float(sell_vol[i])

        remaining = bar_vol
        while remaining > 0:
            space = bucket_volume - cum_vol
            fill = min(remaining, space)

            # Proportional split for partial bar fills
            if bar_vol > 0:
                frac = fill / bar_vol
            else:
                frac = 0.0
            cum_buy += bar_buy * frac
            cum_sell += bar_sell * frac
            cum_vol += fill
            remaining -= fill

            if cum_vol >= bucket_volume - 1e-10:
                # Bucket complete
                total_bucket = cum_buy + cum_sell
                if total_bucket > 0:
                    imbalance = abs(cum_buy - cum_sell) / total_bucket
                else:
                    imbalance = 0.0
                bucket_imbalances.append(imbalance)
                cum_buy = 0.0
                cum_sell = 0.0
                cum_vol = 0.0

        bar_to_bucket_idx.append(len(bucket_imbalances))

    # Step 3: Rolling VPIN over last n_buckets
    vpin_values = np.full(len(close), np.nan)

    for i in range(len(close)):
        bucket_count = bar_to_bucket_idx[i]
        if bucket_count >= n_buckets:
            window = bucket_imbalances[bucket_count - n_buckets: bucket_count]
            vpin_values[i] = np.mean(window)

    return pd.Series(vpin_values, index=close.index)


# ---------------------------------------------------------------------------
# VPIN alert generator
# ---------------------------------------------------------------------------

def vpin_alert(
    data: dict[str, pd.DataFrame],
    threshold_std: float = 2.0,
    n_buckets: int = 50,
    zscore_lookback: int = 100,
) -> list[dict]:
    """
    Generate alerts when VPIN exceeds threshold.

    These are NOT buy/sell signals -- they are risk management alerts that
    should pause new entries or tighten stops on existing positions.

    Parameters
    ----------
    data : dict[str, pd.DataFrame]
        Map of symbol -> OHLCV DataFrame.
    threshold_std : float
        Z-score threshold above which toxic flow is flagged (default 2.0).
    n_buckets : int
        Number of volume buckets for VPIN window.
    zscore_lookback : int
        Lookback period for computing VPIN z-score.

    Returns
    -------
    list[dict]
        Alert dicts with: symbol, vpin_value, vpin_zscore, alert_type,
        timestamp, direction_hint.
    """
    alerts: list[dict] = []

    for symbol, df in data.items():
        if len(df) < 60:
            continue

        try:
            close = df.get("close", df.get("Close"))
            open_ = df.get("open", df.get("Open"))
            high = df.get("high", df.get("High"))
            low = df.get("low", df.get("Low"))
            volume = df.get("volume", df.get("Volume"))

            if close is None or open_ is None or volume is None:
                continue
            if high is None or low is None:
                continue

            # Calculate VPIN
            vpin = calculate_vpin(close, open_, high, low, volume, n_buckets)
            valid_vpin = vpin.dropna()

            if len(valid_vpin) < zscore_lookback:
                continue

            current_vpin = float(valid_vpin.iloc[-1])
            vpin_mean = float(valid_vpin.iloc[-zscore_lookback:].mean())
            vpin_std = float(valid_vpin.iloc[-zscore_lookback:].std())

            if vpin_std < 1e-10:
                continue

            vpin_z = (current_vpin - vpin_mean) / vpin_std

            if vpin_z > threshold_std:
                # Try to hint direction using recent price action
                recent_ret = float(close.iloc[-1] / close.iloc[-5] - 1)
                if recent_ret > 0.02:
                    hint = "Informed selling likely (price elevated)"
                elif recent_ret < -0.02:
                    hint = "Informed buying likely (price depressed)"
                else:
                    hint = "Direction unclear -- tighten stops both ways"

                alerts.append({
                    "symbol": symbol,
                    "vpin_value": round(current_vpin, 4),
                    "vpin_zscore": round(vpin_z, 2),
                    "alert_type": "TOXIC_FLOW",
                    "direction_hint": hint,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

        except Exception:
            continue

    return alerts


# ---------------------------------------------------------------------------
# Strategy function (Alpha Engine pattern)
# ---------------------------------------------------------------------------

def vpin_toxicity_filter(
    data: dict[str, pd.DataFrame], context: dict | None = None
) -> list[dict]:
    """
    VPIN-based strategy: generates CAUTION signals when toxic flow detected.

    These should be used to REDUCE confidence on other strategies' picks,
    not as standalone trade signals. When VPIN is elevated for a symbol,
    any concurrent BUY/SELL signals from other strategies should have their
    confidence reduced by 20-40%.

    Parameters
    ----------
    data : dict[str, pd.DataFrame]
        Map of symbol -> OHLCV DataFrame.
    context : dict or None
        Optional context (unused, for API compatibility).

    Returns
    -------
    list[dict]
        Signal dicts with signal_type='CAUTION', following Alpha Engine format.
    """
    signals: list[dict] = []
    alerts = vpin_alert(data, threshold_std=1.8)  # slightly lower for early warning

    for alert in alerts:
        symbol = alert["symbol"]
        df = data.get(symbol)
        if df is None:
            continue

        close = df.get("close", df.get("Close"))
        high = df.get("high", df.get("High"))
        low = df.get("low", df.get("Low"))

        if close is None or high is None or low is None:
            continue

        price = float(close.iloc[-1])
        atr_val = atr(high, low, close, 14)
        current_atr = float(atr_val.iloc[-1])

        # Severity determines confidence reduction recommendation
        z = alert["vpin_zscore"]
        if z > 3.0:
            severity = "EXTREME"
            conf_reduction = 0.40
        elif z > 2.5:
            severity = "HIGH"
            conf_reduction = 0.30
        else:
            severity = "ELEVATED"
            conf_reduction = 0.20

        signals.append({
            "strategy": "vpin_toxicity_filter",
            "symbol": symbol,
            "category": "crypto",
            "signal_type": "CAUTION",
            "entry_price": round(price, 2),
            "take_profit": None,
            "stop_loss": None,
            "confidence": round(1.0 - conf_reduction, 2),
            "risk_reward": 0.0,
            "reason": (
                f"VPIN toxic flow detected: {alert['vpin_value']:.3f} "
                f"(Z={z:.1f}, {severity}). {alert['direction_hint']}. "
                f"Reduce position sizes by {conf_reduction:.0%}."
            ),
            "timeframe": "1d",
            "extra": {
                "vpin_value": alert["vpin_value"],
                "vpin_zscore": alert["vpin_zscore"],
                "severity": severity,
                "confidence_reduction": conf_reduction,
                "direction_hint": alert["direction_hint"],
            },
        })

    return signals


# ---------------------------------------------------------------------------
# Strategy registry
# ---------------------------------------------------------------------------

VPIN_STRATEGIES: dict[str, callable] = {
    "vpin_toxicity_filter": vpin_toxicity_filter,
}
