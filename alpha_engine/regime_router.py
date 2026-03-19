"""
ALPHA_ENGINE -- 2D Regime Routing Matrix
========================================
Classifies market state on two dimensions (trend + volatility) and routes
signals to the optimal strategy type for the current regime.

Dimension 1 - Trend State:  BULL | BEAR | NEUTRAL
Dimension 2 - Volatility:   EXPANSION | COMPRESSION | NORMAL

The 3x3 matrix produces 9 regime cells, each mapping to recommended
strategy types with confidence modifiers.

References:
  - Hamilton (1989): Markov-switching models for regime detection
  - Ang & Bekaert (2002): Regime switches in interest rates
  - Bollinger (2001): Squeeze detection via BB inside Keltner
  - Wilder (1978): ATR-based volatility measurement
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from indicators import (
    rsi, ema, sma, atr, adx, bollinger_bands, keltner_channels,
    bollinger_squeeze, macd,
)


# ---------------------------------------------------------------------------
# Strategy type classification
# ---------------------------------------------------------------------------

STRATEGY_TYPES: dict[str, str] = {
    # Trend following
    "alpha_trend": "trend_following",
    "multi_timeframe_ema_stack": "trend_following",
    "adaptive_supertrend": "trend_following",
    "pentoshi_htf_structure": "trend_following",

    # Momentum
    "wavetrend_oscillator": "momentum",
    "true_strength_index": "momentum",
    "rsi_macd_confluence": "momentum",
    "cross_sectional_momentum": "momentum",

    # Mean reversion
    "nadaraya_watson_envelope": "mean_reversion",
    "vwap_sd_mean_reversion": "mean_reversion",
    "stochastic_momentum_index": "mean_reversion",
    "connors_rsi2": "mean_reversion",

    # Bottom detection
    "williams_vix_fix": "bottom_detection",
    "liquidation_cascade_bottom": "bottom_detection",
    "fear_greed_extreme_dca": "bottom_detection",
    "cryptopanic_news_sentiment": "bottom_detection",
    "sopr_dip_buy_proxy": "bottom_detection",

    # Breakout
    "ttm_squeeze": "breakout",
    "entropy_regime_breakout": "breakout",
    "atr_volatility_breakout": "breakout",

    # Smart money
    "smc_confluence_score": "smart_money",
    "ict_three_chain": "smart_money",
    "volume_delta_divergence": "smart_money",
    "swing_failure_pattern": "smart_money",
    "break_of_structure": "smart_money",
    "whale_accumulation_detector": "smart_money",

    # On-chain
    "mvrv_sma_proxy": "on_chain",
    "hash_ribbon_buy": "on_chain",
    "nvt_overvaluation": "on_chain",
    "onchain_composite_score": "on_chain",
    "hayes_liquidity_index": "on_chain",

    # ML / Classification
    "lorentzian_classification": "ml_classification",

    # Regime (self-referential -- always allowed)
    "hmm_regime_filter": "regime",

    # Carry / Arbitrage
    "funding_rate_carry": "carry",
    "funding_rate_arbitrage": "carry",
    "cross_exchange_basis_carry": "carry",
    "oi_funding_squeeze": "carry",

    # Cointegration Pairs (mean reversion on spread)
    "cointegration_pair_zscore": "mean_reversion",
    "cointegration_half_life_trade": "mean_reversion",

    # Candlestick Patterns (reversal detection)
    "hammer_reversal": "mean_reversion",
    "engulfing_reversal": "mean_reversion",
    "doji_reversal": "mean_reversion",
    "morning_evening_star": "bottom_detection",
    "three_white_soldiers_black_crows": "momentum",

    # Hoffman Strategy (trend following)
    "hoffman_inventory_retracement": "trend_following",
    "hoffman_continuation": "trend_following",

    # Session Breakout (intraday momentum)
    "london_session_breakout": "breakout",
    "ny_session_breakout": "breakout",
    "asian_session_breakout": "breakout",

    # Range Breakout (consolidation breakout)
    "consolidation_range_breakout": "breakout",
    "volatility_contraction_breakout": "breakout",
    "opening_range_breakout": "breakout",

    # Hybrid Confluence (multi-indicator confluence)
    "hurst_volume_profile_confluence": "mean_reversion",
    "adaptive_hurst_markov_gated": "mean_reversion",
    "multi_sigma_ema_stack": "mean_reversion",
    "cross_system_regime_arbitrage": "momentum",
    "widened_tp_momentum_carry": "momentum",
    "vwap_rsi_confluence": "mean_reversion",
    "hoffman_keltner_expansion": "trend_following",
    "ai_ema_pullback": "trend_following",
    # Antigravity (Google Gemini) strategies
    "ag_vwap_rsi_institutional": "mean_reversion",
    "ag_liquidation_cascade_contrarian": "momentum",
    "ag_regime_sentinel_composite": "regime_filter",
    "ag_rsi_pairs_arbitrage": "mean_reversion",

    # Cross-Sectional Reversal (contrarian -- profits when momentum fails)
    "cross_sectional_reversal": "mean_reversion",
}

# Which strategy types work best in each regime cell
REGIME_STRATEGY_MAP: dict[str, list[str]] = {
    "BULL_EXPANSION":    ["trend_following", "momentum"],
    "BULL_COMPRESSION":  ["breakout"],
    "BULL_NORMAL":       ["trend_following", "momentum", "smart_money"],
    "BEAR_EXPANSION":    ["momentum"],          # overbought sells / short setups
    "BEAR_COMPRESSION":  ["bottom_detection", "mean_reversion"],
    "BEAR_NORMAL":       ["mean_reversion", "smart_money"],
    "NEUTRAL_EXPANSION": ["breakout"],
    "NEUTRAL_COMPRESSION": ["mean_reversion"],
    "NEUTRAL_NORMAL":    [],                    # low-conviction -- reduce exposure
}

# Human-readable descriptions for each regime cell
REGIME_DESCRIPTIONS: dict[str, str] = {
    "BULL_EXPANSION":    "Aggressive trending with expanding volatility -- ride momentum",
    "BULL_COMPRESSION":  "Bullish squeeze building -- anticipate breakout continuation",
    "BULL_NORMAL":       "Steady uptrend with normal volatility -- classic trend following",
    "BEAR_EXPANSION":    "High-volatility selloff -- caution, short setups only",
    "BEAR_COMPRESSION":  "Bearish compression -- watch for capitulation reversal",
    "BEAR_NORMAL":       "Grinding downtrend -- mean reversion and SMC opportunities",
    "NEUTRAL_EXPANSION": "Directionless but volatile -- breakout plays only",
    "NEUTRAL_COMPRESSION": "Dead market -- tight range, mean reversion scalps",
    "NEUTRAL_NORMAL":    "Low-conviction chop -- reduce position size or skip",
}

# Confidence modifiers
_BOOST_ALIGNED = 1.15       # strategy type matches recommended: +15%
_PENALTY_COUNTER = 0.75     # strategy type counter to regime: -25%
_PENALTY_NEUTRAL = 0.85     # NEUTRAL_NORMAL blanket penalty: -15%

# Types that are always allowed regardless of regime
_ALWAYS_ALLOWED = {"regime", "on_chain", "carry"}


# ---------------------------------------------------------------------------
# Trend classification
# ---------------------------------------------------------------------------

def _classify_trend(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    lookback: int = 100,
) -> str:
    """
    Classify trend state using smoothed returns, EMA displacement, momentum.

    Returns: 'BULL', 'BEAR', or 'NEUTRAL'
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
    # Returns score: positive = bullish, negative = bearish
    ret_score = np.clip(current_ret / 0.005, -1.0, 1.0)  # normalize to ~[-1,1]

    # Displacement score
    disp_score = np.clip(displacement / 2.0, -1.0, 1.0)

    # RSI score: map [0,100] to [-1,1]
    rsi_score = (current_rsi - 50.0) / 50.0

    # Composite trend score [-1, 1]
    trend_score = ret_score * 0.30 + disp_score * 0.35 + rsi_score * 0.35

    # ADX gate: if ADX < 20, trend is weak regardless of direction
    if current_adx < 20:
        trend_score *= 0.5  # dampen weak trends

    # Classification thresholds
    if trend_score > 0.15:
        return "BULL"
    elif trend_score < -0.15:
        return "BEAR"
    else:
        return "NEUTRAL"


# ---------------------------------------------------------------------------
# Volatility classification
# ---------------------------------------------------------------------------

def _classify_volatility(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    atr_lookback: int = 100,
    atr_period: int = 14,
) -> str:
    """
    Classify volatility state using ATR percentile rank and Bollinger Squeeze.

    Returns: 'EXPANSION', 'COMPRESSION', or 'NORMAL'
    """
    if len(close) < atr_lookback:
        return "NORMAL"

    # ATR percentile over lookback window
    atr_series = atr(high, low, close, atr_period)
    atr_window = atr_series.iloc[-atr_lookback:]
    current_atr = float(atr_series.iloc[-1])

    if np.isnan(current_atr) or atr_window.isna().all():
        return "NORMAL"

    pct_rank = float((atr_window < current_atr).sum()) / len(atr_window)

    # Bollinger Squeeze detection (BB inside Keltner)
    squeeze = bollinger_squeeze(close, high, low)
    is_squeezed = bool(squeeze.iloc[-1]) if not squeeze.empty else False

    # Bollinger bandwidth trend
    bb = bollinger_bands(close, 20)
    bw = bb["bandwidth"]
    bw_sma = sma(bw, 20)
    bw_expanding = False
    if not bw.empty and not bw_sma.empty:
        curr_bw = float(bw.iloc[-1]) if not np.isnan(bw.iloc[-1]) else 0
        avg_bw = float(bw_sma.iloc[-1]) if not np.isnan(bw_sma.iloc[-1]) else 0
        bw_expanding = curr_bw > avg_bw * 1.2

    # Classification
    if is_squeezed or pct_rank < 0.25:
        return "COMPRESSION"
    elif pct_rank > 0.75 or bw_expanding:
        return "EXPANSION"
    else:
        return "NORMAL"


# ---------------------------------------------------------------------------
# RegimeRouter
# ---------------------------------------------------------------------------

class RegimeRouter:
    """
    2D market regime classifier that routes signals to optimal strategy types.

    Classifies the market on two independent axes:
      - Trend:      BULL / BEAR / NEUTRAL
      - Volatility: EXPANSION / COMPRESSION / NORMAL

    The 3x3 matrix maps each cell to recommended strategy types, with
    confidence modifiers applied to incoming signals.

    Usage:
        router = RegimeRouter()
        regime = router.classify(df)  # Returns regime dict

        # Filter signals by regime
        filtered = router.filter_by_regime(signals, data)

        # Get recommended strategy types
        recommended = router.get_recommended_strategies(df)
    """

    def __init__(
        self,
        trend_lookback: int = 100,
        vol_lookback: int = 100,
        atr_period: int = 14,
        boost_aligned: float = _BOOST_ALIGNED,
        penalty_counter: float = _PENALTY_COUNTER,
        penalty_neutral: float = _PENALTY_NEUTRAL,
    ):
        self.trend_lookback = trend_lookback
        self.vol_lookback = vol_lookback
        self.atr_period = atr_period
        self.boost_aligned = boost_aligned
        self.penalty_counter = penalty_counter
        self.penalty_neutral = penalty_neutral

    # ----- Core classification -----

    def classify(self, df: pd.DataFrame) -> dict:
        """
        Classify market into 2D regime.

        Parameters
        ----------
        df : pd.DataFrame
            OHLCV DataFrame with columns: open, high, low, close, volume.

        Returns
        -------
        dict with keys:
            trend: str              -- 'BULL', 'BEAR', or 'NEUTRAL'
            volatility: str         -- 'EXPANSION', 'COMPRESSION', or 'NORMAL'
            cell: str               -- combined key e.g. 'BULL_EXPANSION'
            recommended_types: list -- strategy types suited for this regime
            confidence_modifier: float -- default modifier for aligned signals
            description: str        -- human-readable regime summary
        """
        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        trend = _classify_trend(close, high, low, self.trend_lookback)
        volatility = _classify_volatility(
            close, high, low, self.vol_lookback, self.atr_period
        )

        cell = f"{trend}_{volatility}"
        recommended = REGIME_STRATEGY_MAP.get(cell, [])

        # Default confidence modifier for the cell
        if cell == "NEUTRAL_NORMAL":
            conf_mod = self.penalty_neutral
        elif recommended:
            conf_mod = self.boost_aligned
        else:
            conf_mod = 1.0

        return {
            "trend": trend,
            "volatility": volatility,
            "cell": cell,
            "recommended_types": recommended,
            "confidence_modifier": conf_mod,
            "description": REGIME_DESCRIPTIONS.get(cell, "Unknown regime"),
        }

    # ----- Signal filtering -----

    def filter_by_regime(
        self,
        signals: list[dict],
        data: dict[str, pd.DataFrame],
    ) -> list[dict]:
        """
        Adjust signal confidence based on regime alignment.

        For each signal, classifies the regime of its symbol's data, then:
        - Signals with strategy type matching recommended types: boost confidence
        - Signals with strategy type not in recommended: reduce confidence
        - NEUTRAL_NORMAL regime: blanket reduction on all signals
        - 'regime', 'on_chain', 'carry' types are always allowed (no penalty)

        Parameters
        ----------
        signals : list[dict]
            Each signal dict must have at minimum:
                'strategy': str  -- strategy name
                'confidence': float  -- base confidence (0-100)
                'symbol': str  -- trading symbol
        data : dict[str, pd.DataFrame]
            Map of symbol -> OHLCV DataFrame

        Returns
        -------
        list[dict]
            Signals with adjusted 'confidence' and added 'regime_cell',
            'regime_modifier' fields.
        """
        # Cache regime per symbol to avoid recomputation
        regime_cache: dict[str, dict] = {}
        filtered: list[dict] = []

        for sig in signals:
            symbol = sig.get("symbol", "")
            strategy_name = sig.get("strategy", "")
            base_confidence = float(sig.get("confidence", 50))

            # Get or compute regime for this symbol
            if symbol not in regime_cache:
                df = data.get(symbol)
                if df is not None and len(df) >= 50:
                    regime_cache[symbol] = self.classify(df)
                else:
                    # Not enough data -- neutral assumption
                    regime_cache[symbol] = {
                        "trend": "NEUTRAL",
                        "volatility": "NORMAL",
                        "cell": "NEUTRAL_NORMAL",
                        "recommended_types": [],
                        "confidence_modifier": self.penalty_neutral,
                        "description": REGIME_DESCRIPTIONS["NEUTRAL_NORMAL"],
                    }

            regime = regime_cache[symbol]
            cell = regime["cell"]
            recommended = regime["recommended_types"]
            strategy_type = STRATEGY_TYPES.get(strategy_name, "unknown")

            # Determine confidence modifier
            if strategy_type in _ALWAYS_ALLOWED:
                modifier = 1.0
            elif cell == "NEUTRAL_NORMAL":
                # Blanket penalty for low-conviction environment
                modifier = self.penalty_neutral
            elif strategy_type in recommended:
                modifier = self.boost_aligned
            elif recommended:
                # Recommended types exist but this strategy is not one of them
                modifier = self.penalty_counter
            else:
                modifier = 1.0

            adjusted_confidence = round(
                min(100.0, max(0.0, base_confidence * modifier)), 1
            )

            out = dict(sig)
            out["confidence"] = adjusted_confidence
            out["regime_cell"] = cell
            out["regime_modifier"] = modifier
            out["regime_description"] = regime["description"]
            filtered.append(out)

        return filtered

    # ----- Strategy recommendations -----

    def get_recommended_strategies(self, df: pd.DataFrame) -> list[str]:
        """
        Return list of strategy names best suited for the current regime.

        Parameters
        ----------
        df : pd.DataFrame
            OHLCV DataFrame

        Returns
        -------
        list[str]
            Concrete strategy names (not types) that match the current regime.
        """
        regime = self.classify(df)
        recommended_types = set(regime["recommended_types"])

        if not recommended_types:
            return []

        return [
            name
            for name, stype in STRATEGY_TYPES.items()
            if stype in recommended_types
        ]

    # ----- Utility -----

    def classify_multi(
        self, data: dict[str, pd.DataFrame]
    ) -> dict[str, dict]:
        """
        Classify regimes for multiple symbols at once.

        Parameters
        ----------
        data : dict[str, pd.DataFrame]
            Map of symbol -> OHLCV DataFrame

        Returns
        -------
        dict[str, dict]
            Map of symbol -> regime classification dict
        """
        results: dict[str, dict] = {}
        for symbol, df in data.items():
            if len(df) >= 50:
                results[symbol] = self.classify(df)
            else:
                results[symbol] = {
                    "trend": "NEUTRAL",
                    "volatility": "NORMAL",
                    "cell": "NEUTRAL_NORMAL",
                    "recommended_types": [],
                    "confidence_modifier": self.penalty_neutral,
                    "description": REGIME_DESCRIPTIONS["NEUTRAL_NORMAL"],
                }
        return results

    def summarize(self, df: pd.DataFrame) -> str:
        """One-line regime summary for logging/dashboards."""
        r = self.classify(df)
        types = ", ".join(r["recommended_types"]) if r["recommended_types"] else "none"
        return (
            f"Regime: {r['cell']} (mod={r['confidence_modifier']:.2f}) "
            f"| Recommended: {types} | {r['description']}"
        )
