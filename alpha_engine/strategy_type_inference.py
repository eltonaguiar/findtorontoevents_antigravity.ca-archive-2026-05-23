"""Infer regime-router strategy_type from dynamic strategy names.

The 2D RegimeRouter (alpha_engine/regime_router.py) ships a hand-curated
STRATEGY_TYPES dict that covers ~65 strategies. The live system generates
hundreds of dynamic strategy names (ml_enhanced_*, quan_engine_*, etc.)
that are not in the dict, so the router has 0% coverage of the live
universe.

This module adds a regex-based inference layer that maps dynamic names
to one of the same strategy types the router already understands:
  trend_following, momentum, mean_reversion, breakout, smart_money,
  bottom_detection, ml_classification, regime, on_chain, carry

Usage:
    from alpha_engine.strategy_type_inference import infer_strategy_type
    stype = infer_strategy_type("ml_enhanced_BTCUSDT_4h_D_ensemble_stack")
    # -> "ml_classification"
"""
from __future__ import annotations
import re

try:
    from alpha_engine.regime_router import STRATEGY_TYPES as _ROUTER_TYPES
except Exception:
    _ROUTER_TYPES = {}

# Patterns are checked in order; first match wins.
_PATTERNS: list[tuple[re.Pattern, str]] = [
    # ML / Classification (always check before more general patterns)
    (re.compile(r"^ml_enhanced_", re.I), "ml_classification"),
    (re.compile(r"^crypto_ml_pred", re.I), "ml_classification"),
    (re.compile(r"_lightgbm$|_xgboost$|_ensemble", re.I), "ml_classification"),
    (re.compile(r"lorentzian", re.I), "ml_classification"),
    # Regime / always-allowed
    (re.compile(r"^hmm_|regime_filter|regime_terminal|regime_router", re.I), "regime"),
    (re.compile(r"^fear_greed|sentiment_extreme", re.I), "sentiment"),
    # Momentum
    (re.compile(r"_scalp$|scalper|rapid_fire", re.I), "momentum"),
    (re.compile(r"momentum|trending_up|tsmom", re.I), "momentum"),
    (re.compile(r"breakout_b|breakout_c|gainer|claude_gainer", re.I), "momentum"),
    # Trend following
    (re.compile(r"_swing$|swing_trade|trend_follow|supertrend", re.I), "trend_following"),
    (re.compile(r"alphatrend|alpha_trend|hoffman", re.I), "trend_following"),
    (re.compile(r"ema_|kalman|ichimoku", re.I), "trend_following"),
    # Breakout
    (re.compile(r"breakout|squeeze|range_break|consolidation", re.I), "breakout"),
    (re.compile(r"volume_spike|volume_break", re.I), "breakout"),
    # Mean reversion
    (re.compile(r"mean_reversion|reversion|pullback|reversal", re.I), "mean_reversion"),
    (re.compile(r"connors_rsi|rsi2|bollinger_band|bb_bounce", re.I), "mean_reversion"),
    (re.compile(r"vwap_dev|vwap_reversion|stoch_oversold|stoch_smi", re.I), "mean_reversion"),
    (re.compile(r"contrarian|fade_|inverse_", re.I), "mean_reversion"),
    # Bottom detection
    (re.compile(r"capitulation|bottom_|williams_vix|vix_spike", re.I), "bottom_detection"),
    (re.compile(r"deep_drawdown|dca_|buy_the_blood", re.I), "bottom_detection"),
    # Smart money / structure
    (re.compile(r"smart_money|smc_|order_block|fair_value_gap|liquidity_sweep", re.I), "smart_money"),
    (re.compile(r"binance_smart_money|whale_|institutional", re.I), "smart_money"),
    (re.compile(r"copy_trader|clone_", re.I), "smart_money"),
    # Carry
    (re.compile(r"funding_rate|carry|basis_arb", re.I), "carry"),
    # On-chain
    (re.compile(r"^on_chain|exchange_reserve|hash_rate|active_addresses|whale_", re.I), "on_chain"),
    # Confluence / multi-signal
    (re.compile(r"confluence|consensus|multi_signal", re.I), "trend_following"),
    # quan_engine generic (heavy in closed picks)
    (re.compile(r"^quan_engine", re.I), "momentum"),
]


def infer_strategy_type(name: str) -> str:
    """Return regime-router strategy type for a (possibly dynamic) strategy name.

    Resolution order:
        1. Exact match in router's hand-curated STRATEGY_TYPES dict.
        2. First matching regex pattern.
        3. Fallback "unknown".
    """
    if not name:
        return "unknown"
    if name in _ROUTER_TYPES:
        return _ROUTER_TYPES[name]
    for pat, stype in _PATTERNS:
        if pat.search(name):
            return stype
    return "unknown"


def coverage_report(strategy_names: list[str]) -> dict:
    """Return coverage stats for a list of strategy names.

    Useful for sanity-checking the inference dict against a real corpus.
    """
    by_type: dict[str, int] = {}
    unknown: list[str] = []
    for n in strategy_names:
        t = infer_strategy_type(n)
        by_type[t] = by_type.get(t, 0) + 1
        if t == "unknown":
            unknown.append(n)
    total = len(strategy_names)
    covered = total - len(unknown)
    return {
        "total": total,
        "covered": covered,
        "unknown_count": len(unknown),
        "coverage_pct": round(covered / total * 100, 2) if total else 0.0,
        "by_type": by_type,
        "sample_unknown": unknown[:20],
    }
