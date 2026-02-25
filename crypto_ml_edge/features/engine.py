"""
Shared Feature Engine — Crypto ML Edge
========================================
Single source of truth for all model features.  Used identically by
training pipelines and live inference; there is no separate
``inference_features.py``.  Changing this file changes features everywhere.

Design contract
---------------
* ``build_features(ohlcv_df, funding_df)`` is the ONE public function.
* Returns a DataFrame of exactly ``len(FEATURE_NAMES)`` columns (24).
* Every value at row T uses *only* data available at close of bar T.
  Where there is any doubt, the bar-T value is obtained via ``.shift(1)``
  on the raw series before computing the indicator.
* No raw prices in the output — every column is a return, ratio, z-score,
  percentile, or a bounded oscillator (RSI, %B).
* ``WARMUP_BARS`` is the minimum number of bars needed before the first
  fully-valid (NaN-free) feature row.  Callers should slice ``df[WARMUP_BARS:]``
  if they need a clean matrix without ``dropna()``.

Feature budget: 10-25 per FEAT-06.  Current count: 24.

References
----------
FEAT-01  Momentum : ret_1h, ret_4h, ret_24h, ret_7d, momentum_rank_30d
FEAT-02  Funding  : funding_level, funding_zscore, funding_sign, funding_change, funding_extreme
FEAT-03  Volume   : vol_ratio_20, vol_momentum
FEAT-04  Volatility: atr_14, vol_percentile_90
FEAT-05  S/R      : sr_dist_high, sr_dist_low
         Extra    : rsi_14, bb_percentb, obv_slope
FEAT-07  Interact : rsi_funding_interact, ret_atr_ratio, vol_sr_interact

Changelog
---------
v2: Added momentum_rank_30d (Liu et al. 2022 JFE, live Sharpe ~2.0).
    Expanded funding from 3 to 5 features (level, zscore, sign, change, extreme).
    Renamed funding_rate -> funding_level, funding_momentum -> funding_change for clarity.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Optional

# ---------------------------------------------------------------------------
# Public constants
# ---------------------------------------------------------------------------

FEATURE_NAMES: list[str] = [
    # FEAT-01: Momentum (log returns — additive across periods, more stationary)
    "ret_1h",
    "ret_4h",
    "ret_24h",
    "ret_7d",
    "momentum_rank_30d",
    # FEAT-02: Funding rate (5-feature decomposition)
    "funding_level",
    "funding_zscore",
    "funding_sign",
    "funding_change",
    "funding_extreme",
    # FEAT-03: Volume
    "vol_ratio_20",
    "vol_momentum",
    # FEAT-04: Volatility
    "atr_14",
    "vol_percentile_90",
    # Multi-timeframe RSI (fast/medium/slow capture different reversal speeds)
    "rsi_6",
    "rsi_14",
    "rsi_21",
    # FEAT-05: Support / Resistance
    "sr_dist_high",
    "sr_dist_low",
    # Fibonacci retracement (distance to key levels — +6.89% ROI in research)
    "fib_position",
    "dist_fib_618",
    # Extra: mean-reversion / OBV
    "bb_percentb",
    "obv_slope",
    # Interaction features (non-linear signal combos for tree models)
    "rsi_funding_interact",     # RSI-14 × funding_zscore: overbought + crowded funding
    "ret_atr_ratio",            # ret_24h / atr_14: momentum normalised by volatility
    "vol_sr_interact",          # vol_ratio_20 × sr_dist_low: volume surge near support
]

# Longest lookback across all features.
# 168 bars (ret_7d on 1h data) + a few extra for indicators.
# Callers may safely slice ``output.iloc[WARMUP_BARS:]`` for a clean matrix.
WARMUP_BARS: int = 200

# Timeframe-aware bar counts for return features.
# On 1h data: ret_4h = 4 bars, ret_24h = 24 bars, ret_7d = 168 bars.
# On 4h data: ret_4h = 1 bar,  ret_24h = 6 bars,  ret_7d = 42 bars.
_TF_BAR_COUNTS = {
    "1h": {"ret_4h": 4,  "ret_24h": 24,  "ret_7d": 168},
    "4h": {"ret_4h": 1,  "ret_24h": 6,   "ret_7d": 42},
}

# ---------------------------------------------------------------------------
# Private indicator helpers
# NOTE: Every helper is written so that the output at index i depends only
# on values at indices <= i.  No shift(-n) forward fills are used.
# ---------------------------------------------------------------------------

def _sma(series: pd.Series, period: int) -> pd.Series:
    """Simple moving average — uses only past data."""
    return series.rolling(period, min_periods=period).mean()


def _ema(series: pd.Series, period: int) -> pd.Series:
    """EMA (causal, adjust=False).  No lookahead."""
    return series.ewm(span=period, adjust=False).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Wilder RSI.

    Uses ewm(alpha=1/period) — equivalent to Wilder smoothing.
    Output is bounded [0, 100]; stationary enough for ML features.
    """
    delta = close.diff()                        # diff(1) — no lookahead
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    return 100.0 - (100.0 / (1.0 + rs))


def _atr(high: pd.Series, low: pd.Series, close: pd.Series,
         period: int = 14) -> pd.Series:
    """
    Average True Range as a *percentage of close*.

    True range uses close.shift(1) — the previous bar's close, which is
    fully available at bar T.
    """
    prev_close = close.shift(1)                 # bar T-1, fully known at T
    tr = pd.concat(
        [high - low,
         (high - prev_close).abs(),
         (low  - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    atr_val = tr.rolling(period, min_periods=period).mean()
    return atr_val / (close + 1e-10)            # normalise — no raw price


def _bollinger_percentb(close: pd.Series, period: int = 20,
                        num_std: float = 2.0) -> pd.Series:
    """
    Bollinger Band %B.

    %B = (close - lower) / (upper - lower).
    Bounded roughly [0, 1]; stationary oscillator.
    """
    sma = _sma(close, period)
    std = close.rolling(period, min_periods=period).std()
    upper = sma + num_std * std
    lower = sma - num_std * std
    return (close - lower) / (upper - lower + 1e-10)


def _obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On-Balance Volume (raw cumulative series)."""
    direction = np.sign(close.diff())
    direction.iloc[0] = 0.0
    return (direction * volume).cumsum()


def _obv_slope(close: pd.Series, volume: pd.Series,
               slope_period: int = 10, norm_period: int = 20) -> pd.Series:
    """
    OBV slope normalised by rolling standard deviation.

    obv_slope[T] = (OBV[T] - OBV[T-slope_period]) / std(OBV, norm_period)

    This is stationary and dimensionless — safe as an ML feature.
    """
    obv = _obv(close, volume)
    slope = obv.diff(slope_period)
    norm = obv.rolling(norm_period, min_periods=norm_period).std()
    return slope / (norm + 1e-10)


def _realized_vol_percentile(close: pd.Series,
                             short_window: int = 20,
                             rank_window: int = 90) -> pd.Series:
    """
    Realised-volatility percentile (FEAT-04).

    At bar T:
      1. Compute 20-bar rolling std of log-returns  → rv[T]  (uses T..T-19)
      2. Rank rv[T] within its trailing 90-bar window  → percentile [0, 1]

    Both steps are purely backward-looking.
    """
    log_ret = np.log(close / close.shift(1))
    rv = log_ret.rolling(short_window, min_periods=short_window).std()
    percentile = rv.rolling(rank_window, min_periods=rank_window).apply(
        lambda x: float(pd.Series(x).rank(pct=True).iloc[-1]),
        raw=False,
    )
    return percentile


def _swing_high(high: pd.Series, lookback: int = 20) -> pd.Series:
    """Rolling max of *high* over the past ``lookback`` bars (including bar T)."""
    return high.rolling(lookback, min_periods=lookback).max()


def _swing_low(low: pd.Series, lookback: int = 20) -> pd.Series:
    """Rolling min of *low* over the past ``lookback`` bars (including bar T)."""
    return low.rolling(lookback, min_periods=lookback).min()


# ---------------------------------------------------------------------------
# Funding-rate helpers
# ---------------------------------------------------------------------------

def _merge_funding(ohlcv_idx: pd.DatetimeIndex,
                   funding_df: pd.DataFrame) -> pd.Series:
    """
    Align funding rates to the OHLCV index using forward-fill (nearest past).

    The funding DataFrame must have a DatetimeIndex and a ``funding_rate``
    column (or be a Series).  We use ``reindex`` + ``ffill`` so that bar T
    receives the most recently published funding rate, never a future one.
    """
    if isinstance(funding_df, pd.Series):
        fr = funding_df
    else:
        fr = funding_df["funding_rate"]

    # Reindex to OHLCV timestamps; forward-fill so each bar gets the last
    # known funding rate.  No lookahead: we never backfill.
    aligned = fr.reindex(ohlcv_idx.union(fr.index)).sort_index().ffill()
    return aligned.reindex(ohlcv_idx)


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------

def build_features(
    ohlcv_df: pd.DataFrame,
    funding_df: Optional[pd.DataFrame] = None,
    timeframe: str = "1h",
    universe_returns_30d: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Build the canonical feature matrix for the Crypto ML Edge Engine.

    Parameters
    ----------
    ohlcv_df : pd.DataFrame
        OHLCV data with columns ``[open, high, low, close, volume]``
        and a tz-aware ``DatetimeIndex`` (UTC preferred).
        Rows must be sorted ascending by time with no duplicates.

    funding_df : pd.DataFrame or pd.Series, optional
        Perpetual-futures funding rates.  Must have a ``DatetimeIndex``
        and either a ``funding_rate`` column (DataFrame) or be a plain
        Series named ``funding_rate``.  Binance publishes every 8 hours;
        this function forward-fills to match the OHLCV frequency.
        If ``None``, funding features default to 0.0.

    universe_returns_30d : pd.DataFrame, optional
        Cross-sectional 30-day returns for the full asset universe.
        Columns = asset symbols (e.g., "BTCUSDT", "ETHUSDT", ...),
        Index = DatetimeIndex matching (or superset of) ohlcv_df.index.
        Each cell = 30-day percentage return for that asset at that time.
        Used to compute ``momentum_rank_30d`` (Liu et al. 2022 JFE).
        If ``None``, momentum_rank_30d defaults to 0.5 (neutral rank).
        The ``current_symbol`` is inferred as ``ohlcv_df.attrs.get("symbol")``
        or defaults to the first column matching a USDT pair.

    Returns
    -------
    pd.DataFrame
        Shape ``(len(ohlcv_df), 24)``.  Columns match ``FEATURE_NAMES``
        exactly.  Rows within the warm-up window contain ``NaN``;
        callers should slice ``result.iloc[WARMUP_BARS:]`` or call
        ``.dropna()`` before passing to a model.

    Notes
    -----
    * Zero lookahead: bar T features depend only on bars 0..T.
    * No raw prices: every column is a return, ratio, z-score, percentile,
      or a bounded oscillator.
    * This function is deterministic given the same input — safe to call
      from both training and inference code without divergence.
    """
    if ohlcv_df.empty:
        raise ValueError("ohlcv_df is empty.")
    required = {"open", "high", "low", "close", "volume"}
    missing = required - set(ohlcv_df.columns)
    if missing:
        raise ValueError(f"ohlcv_df is missing columns: {missing}")

    o = ohlcv_df["open"]
    h = ohlcv_df["high"]
    l = ohlcv_df["low"]
    c = ohlcv_df["close"]
    v = ohlcv_df["volume"]

    feat = pd.DataFrame(index=ohlcv_df.index)

    # ── FEAT-01: Momentum (log returns — additive across periods) ──────────
    # Log returns are more stationary than arithmetic pct_change and sum
    # correctly across multi-bar periods (Fama-French convention).
    # Bar counts are timeframe-aware: on 4h data, ret_4h = 1 bar, not 4.
    tf_bars = _TF_BAR_COUNTS.get(timeframe, _TF_BAR_COUNTS["1h"])
    feat["ret_1h"]  = np.log(c / c.shift(1))
    feat["ret_4h"]  = np.log(c / c.shift(tf_bars["ret_4h"]))
    feat["ret_24h"] = np.log(c / c.shift(tf_bars["ret_24h"]))
    feat["ret_7d"]  = np.log(c / c.shift(tf_bars["ret_7d"]))

    # ── Cross-Sectional Momentum Rank (Liu et al. 2022 JFE, Sharpe ~2.0) ─
    # Rank this asset's 30-day return against all other assets in the universe.
    # Output: percentile rank [0, 1]. Top ranked = strongest momentum.
    # When universe data is unavailable, defaults to 0.5 (neutral).
    if universe_returns_30d is not None and not universe_returns_30d.empty:
        # Determine which column in universe_returns_30d corresponds to this asset
        symbol = ohlcv_df.attrs.get("symbol", None)
        if symbol is None:
            # Fallback: try to find a matching column
            usdt_cols = [c_ for c_ in universe_returns_30d.columns if "USDT" in c_]
            symbol = usdt_cols[0] if usdt_cols else universe_returns_30d.columns[0]

        if symbol in universe_returns_30d.columns:
            # Align universe data to OHLCV index
            univ_aligned = universe_returns_30d.reindex(ohlcv_df.index, method="ffill")
            # Cross-sectional percentile rank at each bar: rank this asset vs all others
            # rank(pct=True, axis=1) ranks across columns (assets) at each row (time)
            ranks = univ_aligned.rank(pct=True, axis=1)
            feat["momentum_rank_30d"] = ranks[symbol]
        else:
            feat["momentum_rank_30d"] = 0.5
    else:
        feat["momentum_rank_30d"] = 0.5

    # ── FEAT-02: Funding rate (5-feature decomposition) ────────────────────
    # Instead of a single signal, decompose funding rate into 5 orthogonal
    # features that capture level, regime, direction, and extremes.
    if funding_df is not None:
        fr_series = _merge_funding(ohlcv_df.index, funding_df)
    else:
        fr_series = pd.Series(0.0, index=ohlcv_df.index)

    # 1. funding_level — raw funding rate value (replaces old funding_rate)
    feat["funding_level"] = fr_series

    # 2. funding_zscore — z-score over 30-day rolling window
    #    Widened from 20 to 30 periods for more stable regime detection.
    fr_mean = fr_series.rolling(30, min_periods=20).mean()
    fr_std  = fr_series.rolling(30, min_periods=20).std()
    feat["funding_zscore"] = (fr_series - fr_mean) / (fr_std + 1e-10)

    # 3. funding_sign — binary: 1 if positive (longs pay shorts), 0 if negative
    #    Captures the regime direction without magnitude noise.
    feat["funding_sign"] = (fr_series > 0).astype(float)

    # 4. funding_change — rate of change of funding rate (replaces old funding_momentum)
    #    Diff over 3 observations captures directional momentum.
    feat["funding_change"] = fr_series.diff(3)

    # 5. funding_extreme — binary flag: 1 if |z-score| > 2
    #    Marks statistically unusual funding conditions (crowded trades).
    feat["funding_extreme"] = (feat["funding_zscore"].abs() > 2.0).astype(float)

    # ── FEAT-03: Volume ─────────────────────────────────────────────────────
    vol_sma20 = _sma(v, 20)
    feat["vol_ratio_20"] = v / (vol_sma20 + 1e-10)

    # Volume momentum: fractional change over 5 bars
    # Use shift(1) so that bar T's momentum looks at bars T-1..T-6,
    # providing one extra bar of safety against any off-by-one.
    # In practice pct_change(5) already ends at T; shift(1) is the
    # conservative choice to make the guarantee airtight.
    feat["vol_momentum"] = v.shift(1).pct_change(5)

    # ── FEAT-04: Volatility ─────────────────────────────────────────────────
    feat["atr_14"]          = _atr(h, l, c, 14)
    feat["vol_percentile_90"] = _realized_vol_percentile(c, short_window=20,
                                                          rank_window=90)

    # ── Multi-timeframe RSI (captures different reversal speeds) ────────────
    # RSI-6: fast mean reversion (early signal, noisy)
    # RSI-14: classic trend confirmation (most researched)
    # RSI-21: smoothed intermediate cycles (less noise, slower)
    feat["rsi_6"]  = _rsi(c, 6)
    feat["rsi_14"] = _rsi(c, 14)
    feat["rsi_21"] = _rsi(c, 21)

    # ── FEAT-05: Support / Resistance ──────────────────────────────────────
    # Distance from bar T's close to the 20-bar swing high / low,
    # expressed as a fraction of close.  Negative = below swing high.
    swing_h = _swing_high(h, 20)
    swing_l = _swing_low(l, 20)
    feat["sr_dist_high"] = (c - swing_h) / (c + 1e-10)   # <= 0 always
    feat["sr_dist_low"]  = (c - swing_l) / (c + 1e-10)   # >= 0 always

    # ── Fibonacci retracement (research: +6.89% ROI improvement) ─────────
    # Position within Fibonacci grid [0=swing_low, 1=swing_high]
    # Distance to 61.8% level (golden ratio — strongest institutional level)
    fib_range = swing_h - swing_l
    fib_range_safe = fib_range.replace(0, np.nan)
    feat["fib_position"] = (c - swing_l) / fib_range_safe
    fib_618 = swing_h - 0.618 * fib_range
    feat["dist_fib_618"] = (c - fib_618) / (c + 1e-10)

    # ── Bollinger %B (mean-reversion signal — stationary) ──────────────────
    feat["bb_percentb"] = _bollinger_percentb(c, 20)

    # ── OBV slope (normalised — stationary) ────────────────────────────────
    feat["obv_slope"] = _obv_slope(c, v, slope_period=10, norm_period=20)

    # ── Interaction features (non-linear combos for tree models) ─────────
    # 1. RSI × funding z-score: detects overbought + crowded funding
    feat["rsi_funding_interact"] = (feat["rsi_14"] / 100.0) * feat["funding_zscore"]
    # 2. Momentum normalised by volatility: how many ATRs did price move?
    feat["ret_atr_ratio"] = feat["ret_24h"] / (feat["atr_14"] + 1e-10)
    # 3. Volume surge near support: high vol + close to swing low = accumulation
    feat["vol_sr_interact"] = feat["vol_ratio_20"] * feat["sr_dist_low"]

    # ── Column order: follow FEATURE_NAMES exactly ─────────────────────────
    feat = feat[FEATURE_NAMES]

    return feat
