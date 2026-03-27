"""
Quality Gates for Audit Dashboard Picks

This module implements the filtering logic to ensure only high-quality,
tradeable picks appear on findtorontoevents.ca/audit

Usage:
    from audit_trail.quality_gates import passes_active_gate, passes_smart_gate
    
    if passes_active_gate(pick):
        active_picks.append(pick)
        
    if passes_smart_gate(pick):
        smart_picks.append(pick)
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Quality thresholds
ACTIVE_PICKS_MIN_SCORE = 35  # RELAXED: 35 captures median picks (was 50, median is 47)
SMART_PICKS_MIN_SCORE = 45   # RELAXED: 45 for premium tier (was 50)
SMART_PICKS_MIN_CONFIDENCE = 0.60  # Raised slightly for quality
SMART_PICKS_MAX_CONFIDENCE = 0.95  # Cap overconfident picks
ACTIVE_PICKS_MIN_RR = 1.0
SMART_PICKS_MIN_RR = 1.5
SMART_PICKS_MIN_ML_SCORE = 0.0  # Disabled - ML scores not currently populated
SMART_PICKS_MIN_TRUST_SCORE = 5  # Exclude LOW/AVOID smart picks
ACTIVE_NON_CRYPTO_MIN_TRUST_SCORE = 5  # Keep weak non-crypto rows out of active
BLOCKED_ACTIVE_TRUST_LABELS = {"LOW", "AVOID"}
BLOCKED_ACTIVE_TRUST_TIERS = {"BANNED", "AVOID"}
AUDITED_PM_MIN_HISTORY_WR = 0.65
AUDITED_PM_MIN_HISTORY_TRADES = 20
AUDITED_PM_MIN_SOURCE_COUNT = 2
AUDITED_PM_SCORE_BONUS = 10
SMART_CONCENTRATION_MODERATE_PENALTY = 8
SMART_CONCENTRATION_HIGH_PENALTY = 15

# Age limits (hours)
CRYPTO_MAX_AGE_HOURS = 168  # RELAXED: 7 days (was 72h)
NON_CRYPTO_MAX_AGE_HOURS = 240  # 10 days for forex/equity

# Source tiers that are allowed (exclude EXPERIMENTAL)
ALLOWED_SOURCE_TIERS = {"TOP_TIER", "PROVEN", "WATCH"}

# Permanently killed strategies (from TODO analysis)
PERMANENTLY_KILLED_STRATEGIES = {
    # Copy-trader sentiment (not real copy trading)
    "binance_smart_money",
    
    # Proven losers
    "hl_funding_fade",
    "cta_tsmom_blend",
    "yahoo_analyst_consensus",
    "winner_pattern_precursor",
    "inverse_winner_pattern_precursor",
    
    # 0% WR strategies ( bleeding capital, identified 2026-03-26)
    "stoch-rsi-crypto",                           # 0% WR, -$4,000
    "keltner_compression_expansion_doge",         # 2.2% WR, -$57
    "keltner_compression_expansion_doge_v1",      # 0% WR baseline
    "macd-momentum",                              # 0% WR, -$28,340
    "MeanReversionBB",                            # 0% rolling WR (killed by 5-loss rule)
    "battleground_vwap_1h_mut",                   # 0% WR, -$24,000
    "vwap_deviation_reversion_doge",              # 0% WR
    "st_multi_day_momentum",                      # 0% rolling WR
    "hh-hl-scout",                                # 0% rolling WR
    "claude_ml_moderate_mut",                     # 8% WR, -$24,000
    
    # crypto_soc family - extensive 0% WR bleeders
    "crypto_soc_delta_divergence_a03_v1",
    "crypto_soc_dynamic_risk_heat_a02_v1",
    "crypto_soc_dynamic_risk_heat_a03_v1",
    "crypto_soc_dynamic_risk_heat_a06_v1",
    "crypto_soc_dynamic_risk_heat_a07_v1",
    "crypto_soc_dynamic_risk_heat_a08_v1",
    "crypto_soc_dynamic_risk_heat_a09_v1",
    "crypto_soc_dynamic_risk_heat_a10_v1",
    "crypto_soc_mtf_orb_pivots_a02_v1",
    "crypto_soc_mtf_orb_pivots_a03_v1",
    "crypto_soc_mtf_orb_pivots_a04_v1",
    "crypto_soc_mtf_orb_pivots_a06_v1",
    "crypto_soc_mtf_orb_pivots_a07_v1",
    "crypto_soc_mtf_orb_pivots_a08_v1",
    "crypto_soc_mtf_orb_pivots_a09_v1",
    "crypto_soc_mtf_orb_pivots_a10_v1",
    "crypto_soc_proxy_decoupling_a03_v1",
    "crypto_soc_proxy_decoupling_a06_v1",
    "crypto_soc_regime_filters_a01_v1",
    "crypto_soc_regime_filters_a02_v1",
    "crypto_soc_regime_filters_a03_v1",
    "crypto_soc_regime_filters_a06_v1",
    "crypto_soc_regime_filters_a07_v1",
    "crypto_soc_regime_filters_a08_v1",
    "crypto_soc_regime_filters_a10_v1",
    "crypto_soc_vol_expansion_index_a08_v1",
    
    # Additional 0% WR strategies from kill list analysis
    "kimi_lgbm_features",                         # 0% WR, -$43,420
    "stocktwits:QuietZonePlayers",                # 0% WR, -$36,000
    "ttm_squeeze",                                # 0% WR, -$35,560
    "irb_hoffman",                                # 0% WR, -$35,500
    "corr_kama_adaptive",                         # 0% WR, -$32,000
    "Meta Learner",                               # 0% WR, -$32,000
    "multi_timeframe_ema_stack",                  # 0% WR, -$29,040
    "GPX_Gen10_2a4b0b",                           # 0% WR, -$24,000
    "lower_wick_absorption",                      # 13% WR, -$24,000
    
    # Anti-predictive ML timeframes
    # (block all 15m models, keep 1h/4h/1d)
}

# Low confidence strategies (0.4x multiplier)
LOW_CONFIDENCE_STRATEGIES = {
    "futures_bb_mean_reversion",
    "futures_ema_stack_momentum",
    "claude_gainer_ml",
    "claude_gainer_ml_perf",
}

# Inverse strategies with proven edge (78%+ WR)
PROVEN_INVERSE_STRATEGIES = {
    "st_multi_day_momentum",
    "claude_gainer_1h",
    "luxalgo_confluence",
    "crypto_rsi_whaleconfirmed_v1",
    "atr_regime_rsi",
    "winner_pattern_precursor_inverse",
}

# SHORT strategy exemptions - these have proven profitable SHORT performance
# Based on analysis: 13 strategies with WR >= 50% and positive avg PnL
# See: analyze_short_strategies.py
PROFITABLE_SHORT_STRATEGIES = {
    "funding_momentum",  # 60.4% WR, +0.12% avg PnL, 106 trades
    "crypto_bayesian_regime_transition_momentum_v1",  # 100% WR, +1.16% avg PnL, 10 trades
    "crypto_kalman_trend_residual_reversion_v1",  # 80% WR, +2.20% avg PnL, 5 trades
    "crypto_keltner_compression_expansion_v1",  # 75% WR, +0.66% avg PnL, 8 trades
    "vwap_deviation_reversion_xrp_v1",  # 66.7% WR, +0.73% avg PnL, 6 trades
    "crypto_soc_orderflow_absorption_a01_v1",  # 60% WR, +0.36% avg PnL, 10 trades
    "crypto_soc_delta_divergence_a01_v1",  # 66.7% WR, +0.52% avg PnL, 6 trades
    "crypto_soc_delta_divergence_a04_v1",  # 57.1% WR, +0.36% avg PnL, 7 trades
    "crypto_soc_proxy_decoupling_a04_v1",  # 60% WR, +0.50% avg PnL, 5 trades
    "crypto_soc_delta_divergence_a07_v1",  # 60% WR, +0.37% avg PnL, 5 trades
    "crypto_soc_orderflow_absorption_a10_v1",  # 57.1% WR, +0.21% avg PnL, 7 trades
    "crypto_soc_delta_divergence_a10_v1",  # 60% WR, +0.26% avg PnL, 5 trades
    "crypto_soc_orderflow_absorption_a05_v1",  # 60% WR, +0.05% avg PnL, 5 trades
}

# Asset-aware blocks for systems/strategies that are dragging down low-WR
# non-crypto books. Keep this narrow so verified PM/pro-trader sources still flow.
BLOCKED_ASSET_SOURCE_PAIRS = {
    ("FOREX", "signal_validation"),
    ("EQUITY", "stocks_competition"),
}

BLOCKED_ASSET_STRATEGY_PAIRS = {
    ("FOREX", "MomentumEMA"),
    ("FOREX", "volume_spike_breakout"),
    ("FOREX", "myfxbook_retail_contrarian"),
    ("EQUITY", "ML Ranker"),
}


def _float(value: Any) -> float:
    """Safely convert to float."""
    if value is None:
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def _ratio(value: Any) -> float:
    """Normalize win-rate style fields to a 0-1 ratio."""
    val = _float(value)
    if val > 1:
        return val / 100.0
    return val


def _int(value: Any) -> int:
    """Safely convert to int."""
    return int(round(_float(value)))


def _as_list(value: Any) -> list[str]:
    """Normalize CSV/list-like fields into a list of strings."""
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _extract_final_score(pick: Dict[str, Any]) -> tuple[float, bool]:
    """Return (score_value, has_explicit_score_field)."""
    # Prefer the final post-penalty score, then fall back through scoring fields
    for key in ("score", "elite_score", "smart_score", "ml_score"):
        raw = pick.get(key)
        if raw not in (None, ""):
            return _float(raw), True
    # Confidence (0-1 scale) → map to 0-100 scale
    conf = pick.get("confidence")
    if conf not in (None, ""):
        val = _float(conf)
        if 0 < val <= 1:
            return val * 100, True
        elif val > 1:
            return val, True
    return 0.0, False


def _calculate_age_hours(timestamp_str: Optional[str]) -> float:
    """Calculate age in hours from timestamp string."""
    if not timestamp_str:
        return 0.0
    
    try:
        # Try ISO format
        if 'T' in timestamp_str:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        else:
            # Try common formats
            for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d']:
                try:
                    dt = datetime.strptime(timestamp_str, fmt)
                    dt = dt.replace(tzinfo=timezone.utc)
                    break
                except ValueError:
                    continue
            else:
                return 0.0
        
        now = datetime.now(timezone.utc)
        age = now - dt
        return age.total_seconds() / 3600
    except Exception as e:
        logger.warning(f"Failed to parse timestamp {timestamp_str}: {e}")
        return 0.0


def _get_strategy_tier(strategy: str) -> str:
    """Get tier for a strategy."""
    if strategy in PROVEN_INVERSE_STRATEGIES:
        return "TOP_TIER"
    if strategy in LOW_CONFIDENCE_STRATEGIES:
        return "UNDERPERFORMING"
    if strategy in PERMANENTLY_KILLED_STRATEGIES:
        return "TOXIC"
    return "WATCH"  # Default


def _is_15m_model(strategy: str) -> bool:
    """Check if strategy uses anti-predictive 15m timeframe."""
    return "_15m_" in strategy or strategy.endswith("_15m")


def _concentration_risk(pick: Dict[str, Any]) -> str:
    """Return the normalized concentration-risk label."""
    return str(
        pick.get("strategy_concentration_risk")
        or pick.get("strat_concentration_level")
        or pick.get("strat_concentration_risk")
        or ""
    ).upper()


def _concentration_penalty(pick: Dict[str, Any]) -> float:
    """Return an extra penalty for concentrated strategy track records."""
    penalty = max(
        _float(pick.get("strat_concentration_penalty")),
        _float(pick.get("strategy_concentration_penalty")),
    )
    risk = _concentration_risk(pick)
    if risk == "HIGH":
        penalty = max(penalty, SMART_CONCENTRATION_HIGH_PENALTY)
    elif risk == "MODERATE":
        penalty = max(penalty, SMART_CONCENTRATION_MODERATE_PENALTY)

    top_symbol_pnl = max(
        _float(pick.get("strat_top_symbol_pnl_pct")),
        _float(pick.get("strategy_top_symbol_pnl_pct")),
    )
    if top_symbol_pnl >= 150:
        penalty = max(penalty, SMART_CONCENTRATION_HIGH_PENALTY)
    elif top_symbol_pnl >= 100:
        penalty = max(penalty, SMART_CONCENTRATION_MODERATE_PENALTY)

    return penalty


def _trust_tier(pick: Dict[str, Any]) -> str:
    """Return normalized trust tier."""
    return str(pick.get("trust_tier", "") or "").upper()


def _has_strong_audited_pm_history(pick: Dict[str, Any]) -> bool:
    """
    Allow audited PM consensus rows to survive a strict score floor if the
    attached history is both strong and multi-source.
    """
    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()
    if source != "prediction_market_consensus" and strategy != "prediction_market_consensus":
        return False

    history_wr = max(
        _ratio(pick.get("history_wr_bayes")),
        _ratio(pick.get("profile_crypto_wr_bayes")),
        _ratio(pick.get("history_wr")),
        _ratio(pick.get("profile_crypto_wr")),
    )
    history_trades = max(
        _int(pick.get("history_trades")),
        _int(pick.get("profile_crypto_trades")),
    )
    pm_source_systems = _as_list(pick.get("pm_source_systems"))
    source_count = max(
        _int(pick.get("source_count")),
        _int(pick.get("agreement_count")),
        len(pm_source_systems),
    )

    return (
        history_wr >= AUDITED_PM_MIN_HISTORY_WR
        and history_trades >= AUDITED_PM_MIN_HISTORY_TRADES
        and source_count >= AUDITED_PM_MIN_SOURCE_COUNT
    )


def _active_floor_score(pick: Dict[str, Any]) -> float:
    """Return score used for the active-feed quality floor."""
    score, _ = _extract_final_score(pick)
    if _has_strong_audited_pm_history(pick):
        score += AUDITED_PM_SCORE_BONUS
    return score


def _smart_floor_score(pick: Dict[str, Any]) -> float:
    """Return score used for the Smart Picks quality floor."""
    return _active_floor_score(pick) - _concentration_penalty(pick)


def is_profitable_short_strategy(pick: Dict[str, Any]) -> bool:
    """
    Check if a SHORT pick is from a proven profitable short strategy.
    These strategies are exempt from blanket SHORT penalties.
    """
    direction = pick.get("direction", "LONG").upper()
    if direction != "SHORT":
        return False
    
    strategy = pick.get("strategy", "")
    return strategy in PROFITABLE_SHORT_STRATEGIES


def passes_active_gate(pick: Dict[str, Any]) -> bool:
    """
    Quality gate for Active Picks display.
    Ensures only tradeable, vetted picks appear.
    
    Returns True if pick should be shown in Active Picks.
    
    NOTE: Profitable SHORT strategies (PROFITABLE_SHORT_STRATEGIES) are exempt
    from SHORT-specific penalties based on empirical performance data.
    """
    # 0. Must have a valid pick ID (for tracking and deduplication)
    # Auto-generate if missing to avoid rejecting otherwise valid picks
    pick_id = str(pick.get("id", "") or "").strip()
    if not pick_id or pick_id.lower() in ("", "none", "null", "nan"):
        sym = pick.get("symbol", "UNK")
        strat = pick.get("strategy", "unk")
        ts = pick.get("created_at", pick.get("timestamp", ""))[:16]
        pick["id"] = f"{sym}_{strat}_{ts}".replace(" ", "_")
        pick_id = pick["id"]
    
    # 1. Must have valid status (OPEN, ACTIVE, PENDING, or empty)
    status = str(pick.get("status", "")).upper().strip()
    if status and status not in {"OPEN", "ACTIVE", "PENDING", "LIVE"}:
        # SL_HIT, TP_HIT, CLOSED, EXPIRED, etc. should not be in active
        logger.debug(f"Pick rejected: status={status}")
        return False
    
    # 1b. Check for profitable SHORT strategy exemption
    is_exempt_short = is_profitable_short_strategy(pick)
    if is_exempt_short:
        logger.debug(f"Pick exempted: profitable SHORT strategy={pick.get('strategy')}")
    
    # 2. Must be tradeable (has entry price) UNLESS exempt
    is_exempt_hygiene = (
        pick.get("regime") is not None and pick.get("signal") in ["LONG", "SHORT", "NEUTRAL"]
        or pick.get("source_system") == "aggregated_picks"
        or pick.get("strategy") == "SignalAggregator"
        or "KIMI_CLAW" in str(pick.get("source_file", ""))
        or pick.get("paper_only") is True
        or "pm_" in str(pick.get("source_system", "")).lower()
        or "kalshi" in str(pick.get("strategy", "")).lower()
        or "polymarket" in str(pick.get("strategy", "")).lower()
        or "prediction_market" in str(pick.get("source_system", "")).lower()
        or "prediction_market_consensus" in str(pick.get("strategy", "")).lower()
    )

    entry = _float(pick.get("entry_price", 0))
    if entry <= 0 and not is_exempt_hygiene:
        logger.debug(f"Pick rejected: entry_price={entry}")
        return False
    
    # 3. Must have TP/SL defined (UNLESS exempt)
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    if (tp <= 0 or sl <= 0) and not is_exempt_hygiene:
        logger.debug(f"Pick rejected: TP={tp}, SL={sl}")
        return False

    # 3b. Basic R:R floor for anything shown as actionable on the active feed.
    # Profitable SHORT strategies get relaxed R:R threshold
    rr = _float(pick.get("rr_ratio", 0))
    if rr <= 0 and entry > 0 and tp > 0 and sl > 0 and entry != sl:
        if pick.get("direction", "LONG").upper() == "LONG":
            rr = (tp - entry) / (entry - sl) if entry > sl else 0
        else:
            rr = (entry - tp) / (sl - entry) if sl > entry else 0
    
    min_rr = 0.8 if is_exempt_short else ACTIVE_PICKS_MIN_RR  # Relaxed for exempt shorts
    if rr > 0 and rr < min_rr:
        logger.debug(f"Pick rejected: rr_ratio={rr:.2f} < {min_rr}")
        return False

    # 4. Must not be killed strategy
    strategy = pick.get("strategy", "")
    strategy_l = str(strategy or "").lower()
    if strategy in PERMANENTLY_KILLED_STRATEGIES:
        logger.debug(f"Pick rejected: killed strategy={strategy}")
        return False

    if strategy_l.startswith("myfxbook_fade_"):
        logger.debug("Pick rejected: myfxbook community fade is not an auditable pro-trader source")
        return False
    
    # 5. Block anti-predictive 15m ML models (except profitable SHORTs)
    if _is_15m_model(strategy) and not is_exempt_short:
        logger.debug(f"Pick rejected: 15m model={strategy}")
        return False
    
    # 6. Age check (prevent stale zombies)
    created = pick.get("created_at") or pick.get("timestamp") or pick.get("generated_at")
    if created:
        age_hours = _calculate_age_hours(created)
        asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
        max_age = NON_CRYPTO_MAX_AGE_HOURS if asset_class in {"FOREX", "EQUITY", "COMMODITY", "FUTURES"} else CRYPTO_MAX_AGE_HOURS
        
        if age_hours > max_age:
            logger.debug(f"Pick rejected: age={age_hours}h > max={max_age}h")
            return False
    
    # 7. Source tier check (RELAXED)
    source = pick.get("source_system", pick.get("source", ""))
    tier = pick.get("source_tier") or _get_strategy_tier(strategy)
    # Allow all tiers through - just log for transparency
    if tier not in ALLOWED_SOURCE_TIERS:
        logger.debug(f"Pick allowed with non-standard tier: {tier}")

    asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
    if (asset_class, str(source)) in BLOCKED_ASSET_SOURCE_PAIRS:
        logger.debug("Pick rejected: blocked source=%s for asset_class=%s", source, asset_class)
        return False
    if (asset_class, str(strategy)) in BLOCKED_ASSET_STRATEGY_PAIRS:
        logger.debug("Pick rejected: blocked strategy=%s for asset_class=%s", strategy, asset_class)
        return False
    
    # 8. Final score floor.
    score, has_explicit_score = _extract_final_score(pick)
    if not has_explicit_score:
        logger.debug("Pick rejected: missing final score")
        return False
    if has_explicit_score and score <= 0:
        logger.debug("Pick rejected: explicit score=0 after scoring/penalties")
        return False
    active_floor_score = _active_floor_score(pick)
    if active_floor_score < ACTIVE_PICKS_MIN_SCORE:
        logger.debug(
            "Pick rejected: active_floor_score=%.1f < %s",
            active_floor_score,
            ACTIVE_PICKS_MIN_SCORE,
        )
        return False
    
    # 9. Trust-quality check.
    trust_label = str(pick.get("trust_label", "") or "").upper()
    if trust_label in BLOCKED_ACTIVE_TRUST_LABELS:
        logger.debug(f"Pick rejected: trust_label={trust_label}")
        return False

    trust_tier = _trust_tier(pick)
    if trust_tier in BLOCKED_ACTIVE_TRUST_TIERS:
        logger.debug("Pick rejected: trust_tier=%s", trust_tier)
        return False

    # Non-crypto assets have stricter trust score requirements
    if asset_class in {"FOREX", "EQUITY", "COMMODITY", "FUTURES", "ETF", "BOND", "STOCK"}:
        trust_score_raw = pick.get("trust_score")
        if trust_score_raw not in (None, "") and _float(trust_score_raw) < ACTIVE_NON_CRYPTO_MIN_TRUST_SCORE:
            logger.debug(
                "Pick rejected: non-crypto trust_score=%s < %s",
                trust_score_raw,
                ACTIVE_NON_CRYPTO_MIN_TRUST_SCORE,
            )
            return False
    
    return True


def passes_smart_gate(pick: Dict[str, Any]) -> bool:
    """
    Premium quality gate for Smart Picks.
    Only top-quartile, high-conviction picks pass.
    
    Returns True if pick should be shown in Smart Picks.
    """
    # 1. Must pass active gate first
    if not passes_active_gate(pick):
        return False
    
    # 2. Elite score floor (top quartile), with an audited PM exception and
    # concentration-aware penalties so "smart" rows stay meaningfully premium.
    smart_floor_score = _smart_floor_score(pick)
    if smart_floor_score < SMART_PICKS_MIN_SCORE:
        logger.debug(
            "Smart pick rejected: smart_floor_score=%.1f < %s",
            smart_floor_score,
            SMART_PICKS_MIN_SCORE,
        )
        return False

    # 3. Confidence sweet spot check
    # Data shows: 0.60-0.70 = 87% WR, 0.90-1.0 = 44% WR (overconfident)
    conf = _float(pick.get("confidence", 0))
    if conf == 0 and pick.get("confidence") is not None:
        # Try to parse from string
        try:
            conf = float(str(pick.get("confidence")).replace('%', '')) / 100
        except:
            conf = 0
    
    if conf < SMART_PICKS_MIN_CONFIDENCE:
        logger.debug(f"Smart pick rejected: confidence={conf} < {SMART_PICKS_MIN_CONFIDENCE}")
        return False
    
    if conf > SMART_PICKS_MAX_CONFIDENCE:
        logger.debug(f"Smart pick rejected: overconfident={conf} > {SMART_PICKS_MAX_CONFIDENCE}")
        return False
    
    # 4. R:R ratio check
    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    
    if entry > 0 and tp > 0 and sl > 0 and entry != sl:
        if pick.get("direction", "LONG").upper() == "LONG":
            rr = (tp - entry) / (entry - sl) if entry > sl else 0
        else:
            rr = (entry - tp) / (sl - entry) if sl > entry else 0
        
        if rr < SMART_PICKS_MIN_RR:
            logger.debug(f"Smart pick rejected: R:R={rr:.2f} < {SMART_PICKS_MIN_RR}")
            return False
    
    # 5. ML score (optional - boosts score but not required)
    # Note: ML scores are not currently populated in the pipeline
    # When they are available, they'll provide a boost via calculate_smart_score()
    ml_score = pick.get("ml_score")
    has_ml_score = ml_score is not None and ml_score > 0
    
    # If ML score IS populated, it should meet minimum threshold
    if has_ml_score and _float(ml_score) < SMART_PICKS_MIN_ML_SCORE:
        logger.debug(f"Smart pick rejected: ml_score={ml_score} < {SMART_PICKS_MIN_ML_SCORE}")
        return False

    # 5b. Trust-quality check.
    # Many feeds already attach trust_score / trust_label after enrichment.
    # Smart Picks should not surface rows that are explicitly tagged LOW/AVOID.
    trust_score_raw = pick.get("trust_score")
    trust_label = str(pick.get("trust_label", "") or "").upper()
    if trust_score_raw not in (None, "") and _float(trust_score_raw) < SMART_PICKS_MIN_TRUST_SCORE:
        logger.debug(
            "Smart pick rejected: trust_score=%s < %s",
            trust_score_raw,
            SMART_PICKS_MIN_TRUST_SCORE,
        )
        return False
    if trust_label in {"LOW", "AVOID"}:
        logger.debug(f"Smart pick rejected: trust_label={trust_label}")
        return False

    concentration_risk = _concentration_risk(pick)
    if concentration_risk == "HIGH" and not _is_verified_pm_or_copy_pick(pick):
        logger.debug(
            "Smart pick rejected: non-verified high concentration risk=%s",
            concentration_risk,
        )
        return False
    
    # 6. Strategy tier check (must be TOP_TIER or PROVEN)
    strategy = pick.get("strategy", "")
    tier = pick.get("source_tier") or _get_strategy_tier(strategy)
    
    if tier == "UNDERPERFORMING":
        # Can still pass if it's a proven inverse strategy
        if strategy not in PROVEN_INVERSE_STRATEGIES:
            logger.debug(f"Smart pick rejected: underperforming strategy={strategy}")
            return False
    
    if tier == "TOXIC":
        logger.debug(f"Smart pick rejected: toxic strategy={strategy}")
        return False
    
    # 7. For crypto: prefer multi-source consensus (relaxed)
    asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
    if asset_class == "CRYPTO":
        source_systems = pick.get("source_systems", [])
        if isinstance(source_systems, str):
            source_systems = [s.strip() for s in source_systems.split(',')]
        
        # Single source picks need extra validation (forward WR >= 50%)
        if len(source_systems) < 2:
            forward_wr = _float(pick.get("forward_wr", 0))
            if forward_wr > 0 and forward_wr < 0.50:  # Has forward data but poor WR
                logger.debug(f"Smart pick rejected: single source, poor forward_wr={forward_wr}")
                return False
            # If no forward data (forward_wr=0), allow through if other criteria met
    
    return True


def _is_verified_pm_or_copy_pick(pick: Dict[str, Any]) -> bool:
    """Return True for audited PM / pro-trader style sources we want to surface."""
    return _verified_pm_or_copy_bonus(pick) > 0


def _verified_pm_or_copy_bonus(pick: Dict[str, Any]) -> int:
    """Ranking bonus for verified PM / auditable pro-trader sources."""
    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()

    if source == "prediction_market_consensus":
        return 16
    if source == "pm_kalshi_signals":
        return 12
    if source == "pm_whale_signals" and strategy.startswith("copy_pm_"):
        return 15
    if source == "pm_whale_signals":
        return 12
    if source == "polymarket_signals" and strategy.startswith("copy_pm_"):
        return 14
    if source == "polymarket_signals":
        return 10
    if strategy.startswith("copy_pm_"):
        return 12
    if source == "multi_asset_copytrader" and strategy in {
        "forex_rsi2_mean_reversion",
        "stocks_rsi2_pullback",
        "cftc_cot_commercial_signal",
    }:
        return 10
    return 0


def calculate_smart_score(pick: Dict[str, Any]) -> float:
    """
    Calculate a 0-100 Smart Score for ranking picks.
    Higher score = better quality pick.
    
    NOTE: Weights adjusted because ML scores are not currently populated.
    When ML pipeline is fixed, increase ML weight and reduce others.
    """
    score = 0.0
    
    # ML Score component (0-20 pts if available) - best predictor per decile test
    ml = _float(pick.get("ml_score", 0))
    if ml > 0:
        score += min(ml * 30, 20)  # Reduced since most picks don't have ML scores
    
    # Base score from the final post-penalty score (0-30 pts).
    final_score, _ = _extract_final_score(pick)
    score += min(final_score * 0.5, 30)  # Scale 0-100 score to 0-30
    
    # Confidence sweet spot (0-25 pts)
    # 0.60-0.70 = 87% WR (optimal), 0.90+ = 44% WR (overconfident)
    conf = _float(pick.get("confidence", 0))
    if 0.60 <= conf <= 0.70:
        score += 25
    elif 0.55 <= conf < 0.60:
        score += 20
    elif 0.70 < conf <= 0.80:
        score += 18
    elif 0.50 <= conf < 0.55:
        score += 12
    elif conf > 0.80:
        # Overconfident band - reduce score
        score += max(5, 25 - (conf - 0.80) * 50)
    else:
        score += max(0, 10 - abs(conf - 0.65) * 20)
    
    # Forward WR component (0-15 pts)
    fwd = _float(pick.get("forward_wr", 0))
    if fwd > 0:
        score += min(fwd * 20, 15)
    
    # R:R component (0-10 pts)
    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    if entry > 0 and tp > 0 and sl > 0 and entry != sl:
        if pick.get("direction", "LONG").upper() == "LONG":
            rr = (tp - entry) / (entry - sl) if entry > sl else 0
        else:
            rr = (entry - tp) / (sl - entry) if sl > entry else 0
        score += min(rr * 6, 10)
    
    # Consensus bonus (0-10 pts)
    source_systems = pick.get("source_systems", [])
    if isinstance(source_systems, str):
        source_systems = [s.strip() for s in source_systems.split(',')]
    score += min(len(source_systems) * 3, 10)
    
    # Inverse strategy bonus (proven edge)
    strategy = pick.get("strategy", "")
    if strategy in PROVEN_INVERSE_STRATEGIES:
        score *= 1.15  # 15% boost

    # Verified PM / pro-trader copy sources should rank ahead of generic feeds
    # when all else is comparable.
    verified_alpha_bonus = _verified_pm_or_copy_bonus(pick)
    if verified_alpha_bonus:
        score += verified_alpha_bonus

    concentration_penalty = _concentration_penalty(pick)
    if concentration_penalty:
        score -= concentration_penalty
    
    return round(max(0.0, min(score, 100)), 1)


def classify_pick_quality(pick: Dict[str, Any]) -> str:
    """
    Classify a pick's quality tier.
    Returns: 'SMART', 'ACTIVE', or 'REJECTED'
    """
    if passes_smart_gate(pick):
        return "SMART"
    elif passes_active_gate(pick):
        return "ACTIVE"
    else:
        return "REJECTED"


def get_pick_rationale(pick: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate human-readable rationale for why a pick passed/failed gates.
    """
    rationale = {
        "quality_tier": classify_pick_quality(pick),
        "smart_score": calculate_smart_score(pick),
        "checks": {},
        "passed_all": True
    }
    
    # Active gate checks
    checks = {
        "has_valid_status": str(pick.get("status", "")).upper() in {"", "OPEN", "ACTIVE", "PENDING", "LIVE"},
        "has_entry_price": _float(pick.get("entry_price", 0)) > 0,
        "has_tp_sl": _float(pick.get("take_profit", 0)) > 0 and _float(pick.get("stop_loss", 0)) > 0,
        "not_killed": pick.get("strategy", "") not in PERMANENTLY_KILLED_STRATEGIES,
        "not_15m": not _is_15m_model(pick.get("strategy", "")),
        "fresh_enough": True,  # Would need timestamp check
        "allowed_tier": _get_strategy_tier(pick.get("strategy", "")) in ALLOWED_SOURCE_TIERS,
    }
    
    # Smart gate checks (if applicable)
    if all(checks.values()):
        score = _smart_floor_score(pick)
        conf = _float(pick.get("confidence", 0))
        ml = _float(pick.get("ml_score", 0))
        
        smart_checks = {
            "high_score": score >= SMART_PICKS_MIN_SCORE,
            "confidence_sweet_spot": SMART_PICKS_MIN_CONFIDENCE <= conf <= SMART_PICKS_MAX_CONFIDENCE,
            "ml_validated": ml >= SMART_PICKS_MIN_ML_SCORE,
            "trustworthy": (
                pick.get("trust_score") in (None, "")
                or _float(pick.get("trust_score")) >= SMART_PICKS_MIN_TRUST_SCORE
            ) and str(pick.get("trust_label", "") or "").upper() not in {"LOW", "AVOID"}
            and _trust_tier(pick) not in BLOCKED_ACTIVE_TRUST_TIERS,
            "good_rr": True,  # Would need calculation
        }
        checks.update(smart_checks)
        rationale["passed_all_smart"] = all(smart_checks.values())
    
    rationale["checks"] = checks
    rationale["passed_all"] = all(checks.values())
    
    return rationale
