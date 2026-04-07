"""
Quality Gates for Audit Dashboard Picks

This module implements the filtering logic to ensure only high-quality,
tradeable picks appear on findtorontoevents.ca/audit

Usage:
    from audit_trail.quality_gates import (
        passes_active_gate,
        passes_smart_gate,
        evaluate_smart_gate_funnel,
        summarize_smart_gate_funnel,
    )

    if passes_active_gate(pick):
        active_picks.append(pick)

    if passes_smart_gate(pick):
        smart_picks.append(pick)

    # Diagnostics: first-failure code per row or histogram over actives
    ok, reason = evaluate_smart_gate_funnel(pick)
    hist = summarize_smart_gate_funnel(active_picks)
"""

import json
import logging
import os
import re
import sys
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timezone

# Mutation filter — enforce symbol-lock and direction-filter constraints
# for CANDIDATE strategies derived from banned parents
try:
    from alpha_engine.strategy_mutations import (
        check_mutation_filter,
        get_mutation_for_parent,
        ALL_MUTATIONS,
        SYMBOL_LOCKED_VARIANTS,
        DIRECTION_FILTERED_VARIANTS,
    )

    _MUTATIONS_AVAILABLE = True
except ImportError:
    _MUTATIONS_AVAILABLE = False
    ALL_MUTATIONS = {}
    SYMBOL_LOCKED_VARIANTS = {}
    DIRECTION_FILTERED_VARIANTS = {}

try:
    from audit_trail.hf_policy_thresholds import (
        decay_hard_gate_triggers,
        normalize_wr_percent,
    )
except ImportError:

    def decay_hard_gate_triggers(bt_wr, fwd_wr, n_closed, gap_pp=15.0, min_closed=20):
        return False

    def normalize_wr_percent(value):
        return None


try:
    from audit_trail.forward_degradation_tracker import _is_rehab_variant_strategy
except ImportError:

    def _is_rehab_variant_strategy(strategy_name: str) -> bool:
        return False


# DSR (Deflated Sharpe Ratio) — Harvey-Liu multiple-testing correction
# 25 strategies survive DSR, 27 are noise. Noise strategies get -15 penalty,
# validated strategies get +8 bonus.
try:
    from alpha_engine.dsr_pick_filter import (
        get_dsr_score_adjustment as _get_dsr_score_adjustment,
    )

    _DSR_AVAILABLE = True
except ImportError:
    _DSR_AVAILABLE = False

    def _get_dsr_score_adjustment(strategy_name: str):
        return (0, "")


# Anti-Overfit Gate — 8-check walk-forward validation (fail-closed).
# Strategies not in the registry get -20 penalty and are blocked from Smart Picks.
# This addresses the -0.91 backtest-forward correlation root cause.
try:
    from alpha_engine.anti_overfit_gate import (
        has_passed_anti_overfit as _has_passed_anti_overfit,
        get_anti_overfit_score_adjustment as _get_anti_overfit_score_adjustment,
    )

    _ANTI_OVERFIT_AVAILABLE = True
except ImportError:
    _ANTI_OVERFIT_AVAILABLE = False

    def _has_passed_anti_overfit(strategy_name: str):
        return True  # fail-open if module missing (graceful degradation)

    def _get_anti_overfit_score_adjustment(strategy_name: str):
        return (0, "")


logger = logging.getLogger(__name__)
_TECH_ALIGN_RE = re.compile(
    r"(?P<aligned>\d+)\s*/\s*(?P<total>\d+)\s*(?P<bias>BUY|SELL)", re.I
)
# ── SUPER STRATEGY: Multi-symbol robustness tiers (cached at module load) ──
# A strategy that profits across many symbols is more trustworthy than one
# that only works on a single symbol. This is the 'super strategy' concept:
#   ALL_SYMBOL (10+ profitable symbols) = highest trust
#   MULTI_SYMBOL (5-9) = high trust
#   FEW_SYMBOL (3-4) = moderate trust
#   SINGLE_SYMBOL = lowest trust (curve-fit risk)
_SYMBOL_STRENGTH_TIERS: Dict[str, Any] = {}


def _load_symbol_strength_tiers() -> Dict[str, Any]:
    """Load symbol_strength_tiers.json once at module level. Cached."""
    global _SYMBOL_STRENGTH_TIERS
    if _SYMBOL_STRENGTH_TIERS:
        return _SYMBOL_STRENGTH_TIERS
    _tiers_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "alpha_engine",
        "data",
        "ab_test_portfolios",
        "symbol_strength_tiers.json",
    )
    try:
        with open(_tiers_path, "r", encoding="utf-8") as f:
            _SYMBOL_STRENGTH_TIERS = json.load(f)
        logger.info(
            "Loaded symbol_strength_tiers.json: %d strategies",
            len(_SYMBOL_STRENGTH_TIERS.get("details", {})),
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not load symbol_strength_tiers.json: %s", exc)
        _SYMBOL_STRENGTH_TIERS = {}
    return _SYMBOL_STRENGTH_TIERS


# ── Q12 STREAK MOMENTUM: module-level cache of per-strategy win/loss streaks ──
_STREAK_CACHE: Dict[str, int] = {}  # strategy -> signed streak (+N wins, -N losses)


def _load_streak_cache() -> Dict[str, int]:
    """Load closed_picks.json, compute trailing win/loss streak per strategy."""
    cache: Dict[str, int] = {}
    _path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "alpha_engine",
        "data",
        "closed_picks.json",
    )
    try:
        with open(_path, "r", encoding="utf-8") as f:
            picks = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return cache
    from collections import defaultdict

    grouped: Dict[str, list] = defaultdict(list)
    for p in picks:
        strat = p.get("strategy") or ""
        ts = p.get("closed_at") or p.get("exit_time") or p.get("entry_time") or ""
        if strat and ts:
            grouped[strat].append((ts, p.get("pnl_pct", 0)))
    for strat, entries in grouped.items():
        entries.sort(key=lambda x: x[0], reverse=True)  # newest first
        streak = 0
        for _, pnl in entries:
            won = (pnl or 0) > 0
            if streak == 0:
                streak = 1 if won else -1
            elif won and streak > 0:
                streak += 1
            elif not won and streak < 0:
                streak -= 1
            else:
                break
        cache[strat] = streak
    return cache


_STREAK_CACHE = _load_streak_cache()


# ── DYNAMIC STRATEGY×SYMBOL WR REGISTRY (2026-04-06 ChatGPT enhancement) ──
# Computes per-(strategy, symbol) WR from closed picks at module load.
# This fills the gap that STRATEGY_SYMBOL_BONUSES only covers hardcoded pairs.
# Requires min_trades to avoid overfitting on small samples.
_STRAT_SYM_WR_CACHE: Dict[tuple, Dict[str, float]] = {}


def _load_strat_sym_wr_cache(min_trades: int = 8) -> Dict[tuple, Dict[str, float]]:
    """Build {(strategy, symbol): {'wr': float, 'n': int, 'avg_pnl': float}} from closed picks."""
    cache: Dict[tuple, Dict[str, float]] = {}
    _path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "alpha_engine",
        "data",
        "closed_picks.json",
    )
    try:
        with open(_path, "r", encoding="utf-8") as f:
            picks = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return cache
    from collections import defaultdict

    grouped: Dict[tuple, list] = defaultdict(list)
    for p in picks:
        strat = (p.get("strategy") or "").strip()
        sym = (p.get("symbol") or "").upper().strip()
        pnl = float(p.get("pnl_pct") or 0)
        if strat and sym:
            grouped[(strat, sym)].append(pnl)
    for key, pnls in grouped.items():
        n = len(pnls)
        if n >= min_trades:
            wins = sum(1 for x in pnls if x > 0)
            cache[key] = {
                "wr": wins / n,
                "n": n,
                "avg_pnl": sum(pnls) / n,
            }
    return cache


_STRAT_SYM_WR_CACHE = _load_strat_sym_wr_cache()


# ── FUNDING RATE SIGNALS: module-level cache (loaded once per scoring run) ──
_FUNDING_RATE_CACHE: Optional[Dict[str, Any]] = None


def _load_funding_rate_signals() -> Dict[str, Any]:
    """Load funding_rate_signals.json once. Returns signal dict keyed by symbol, or empty dict."""
    global _FUNDING_RATE_CACHE
    if _FUNDING_RATE_CACHE is not None:
        return _FUNDING_RATE_CACHE
    _fr_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "alpha_engine",
        "data",
        "funding_rate_signals.json",
    )
    try:
        with open(_fr_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw_signals = data.get("signals", {})
        # FIX 2026-04-06: funding_rate_signals.json may have "signals" as a list
        # instead of dict (AttributeError: 'list' object has no attribute 'get' at L2757).
        # Convert list to dict keyed by symbol if needed.
        if isinstance(raw_signals, list):
            _FUNDING_RATE_CACHE = {}
            for sig in raw_signals:
                if isinstance(sig, dict) and sig.get("symbol"):
                    _FUNDING_RATE_CACHE[sig["symbol"].upper()] = sig
        elif isinstance(raw_signals, dict):
            _FUNDING_RATE_CACHE = raw_signals
        else:
            _FUNDING_RATE_CACHE = {}
        logger.info(
            "Loaded funding_rate_signals.json: %d symbols", len(_FUNDING_RATE_CACHE)
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Could not load funding_rate_signals.json: %s", exc)
        _FUNDING_RATE_CACHE = {}
    return _FUNDING_RATE_CACHE


# ── CURSOR-COMPOSER STUB CACHES (loaded once per scoring run) ──
# These read JSON outputs from tools/data/*.json produced by cursor-composer stubs.
# All fail-open: if files are missing or malformed, scoring continues unaffected.

_BRIER_CACHE: Optional[Dict[str, Any]] = None
_DRIFT_CACHE: Optional[Dict[str, Any]] = None
_ALPHA_DECAY_CACHE: Optional[Dict[str, Any]] = None
_BMA_CACHE: Optional[Dict[str, Any]] = None


def _tools_data_path(filename: str) -> str:
    """Return absolute path to tools/data/<filename>."""
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "tools",
        "data",
        filename,
    )


def _load_brier_calibration() -> Dict[str, Any]:
    """Load Brier calibration report. Keys: brier_score, ece, calibration_alert."""
    global _BRIER_CACHE
    if _BRIER_CACHE is not None:
        return _BRIER_CACHE
    try:
        with open(
            _tools_data_path("brier_calibration_report.json"), "r", encoding="utf-8"
        ) as f:
            _BRIER_CACHE = json.load(f)
        logger.info(
            "Loaded brier_calibration_report.json: brier=%.3f ece=%.3f",
            _BRIER_CACHE.get("brier_score", 0),
            _BRIER_CACHE.get("ece", 0),
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Could not load brier_calibration_report.json: %s", exc)
        _BRIER_CACHE = {}
    return _BRIER_CACHE


def _load_concept_drift() -> Dict[str, Any]:
    """Load concept drift report. Keys: drift_alert_any, ks_two_sample.distribution_shift_alert."""
    global _DRIFT_CACHE
    if _DRIFT_CACHE is not None:
        return _DRIFT_CACHE
    try:
        with open(
            _tools_data_path("concept_drift_report.json"), "r", encoding="utf-8"
        ) as f:
            _DRIFT_CACHE = json.load(f)
        logger.info(
            "Loaded concept_drift_report.json: drift_alert=%s",
            _DRIFT_CACHE.get("drift_alert_any", False),
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Could not load concept_drift_report.json: %s", exc)
        _DRIFT_CACHE = {}
    return _DRIFT_CACHE


def _load_alpha_decay() -> Dict[str, Any]:
    """Load alpha decay report. Keys: decay_flagged_strategies (list of {strategy, ...})."""
    global _ALPHA_DECAY_CACHE
    if _ALPHA_DECAY_CACHE is not None:
        return _ALPHA_DECAY_CACHE
    try:
        with open(
            _tools_data_path("alpha_decay_report.json"), "r", encoding="utf-8"
        ) as f:
            data = json.load(f)
        # Build lookup: strategy_name -> decay info
        _ALPHA_DECAY_CACHE = {"_lookup": {}}
        flagged = data.get("decay_flagged_strategies", [])
        for entry in flagged:
            strat = str(entry.get("strategy", "")).lower()
            if strat:
                # Check last_three values: if ALL below threshold, mark DEAD; else DECAYING
                last_three = entry.get("last_three", [])
                threshold = entry.get("threshold", 0)
                all_below = len(last_three) >= 3 and all(
                    v < threshold for v in last_three
                )
                entry["_status"] = "DEAD" if all_below else "DECAYING"
                _ALPHA_DECAY_CACHE["_lookup"][strat] = entry
        logger.info(
            "Loaded alpha_decay_report.json: %d flagged strategies",
            len(_ALPHA_DECAY_CACHE["_lookup"]),
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Could not load alpha_decay_report.json: %s", exc)
        _ALPHA_DECAY_CACHE = {"_lookup": {}}
    return _ALPHA_DECAY_CACHE


def _load_bma_weights() -> Dict[str, Any]:
    """Load BMA ensemble weights. Keys: top_weights (list of {key, weight, ...})."""
    global _BMA_CACHE
    if _BMA_CACHE is not None:
        return _BMA_CACHE
    try:
        with open(
            _tools_data_path("bma_weights_report.json"), "r", encoding="utf-8"
        ) as f:
            data = json.load(f)
        # Build lookup: source_system -> weight
        _BMA_CACHE = {"_lookup": {}}
        for entry in data.get("top_weights", []):
            key = str(entry.get("key", "")).lower()
            weight = entry.get("weight", 0)
            if key:
                _BMA_CACHE["_lookup"][key] = weight
        logger.info(
            "Loaded bma_weights_report.json: %d source weights",
            len(_BMA_CACHE["_lookup"]),
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Could not load bma_weights_report.json: %s", exc)
        _BMA_CACHE = {"_lookup": {}}
    return _BMA_CACHE


# Quality thresholds
ACTIVE_PICKS_MIN_SCORE = 0  # REVERTED: let ALL picks through, sort by score. Hiding picks starves the dashboard.
SMART_PICKS_MIN_SCORE = 50  # RESTORED 70->60 (2026-04-05 v2, post-live-feedback):
# 5+ agent consensus (Kimi/Codex/claude-dash-fix/antigrav-scoring-review/me):
# At threshold=70, ZERO active picks qualify (max live score=60).
# At threshold=60, 1 pick qualifies; at 50, 7 qualify.
# Penalty stacking (Sunday -6, LONG_OVERCONF -25, direction_conflict -12
# applied to 65pct of picks) is destroying genuine signals.
# My earlier raise to 70 was based on closed-pick H1 vs H2 chrono-split,
# but LIVE book has different dynamics — score IS predictive, but
# current calibration floors most picks before they reach 70. Lowering to
# 60 until underlying scoring recalibration lands. Codex closed-pick
# analysis: score 60-69 = 62.7pct WR PF 12.90 (strong edge).
# v1 rationale (superseded): Chrono-split on 2662 closed crypto showed forward-decay
# floor=60 H1=81%WR -> H2=50%WR. Raised to 70, but scoring recalibration gaps
# prevented live picks from reaching 70. Lowering back until recalibration lands.
SMART_PICKS_MIN_SCORE_EQUITY = (
    50  # RAISED 30->50 (2026-04-05): EQUITY recent-third floor=50 gives 67%WR PF 3.28
)
# vs old floor=30 recent-third: 40%WR PF 1.06 (stale calibration).
# Chrono-stable: H1 67%WR PF 2.69 / H2 64%WR PF 2.91.
SMART_PICKS_MIN_SCORE_FOREX = 75  # MC sweep (n=367, 2026-04-05): FOREX WR=16% p=0.999 — catastrophic baseline, require much higher score bar
SMART_PICKS_MIN_SCORE_COMMODITY = 60  # RAISED 30->60 (2026-04-05 v2): SMART COMMODITY at floor=30 gave 12.5% WR PF 0.54
# (n=8 post-gate). Prior 47%WR PF 2.78 was on broader closed cohort pre-gate.
# Post-gate reality much worse. Aligning with CRYPTO floor=60.
SMART_PICKS_MIN_SCORE_BOND = (
    40  # NEW 2026-04-05: only 8 closed bonds — conservative default pending more data
)
SMART_PICKS_MIN_SCORE_FUTURES = 60  # NEW 2026-04-05: only 5 futures closed (4 losers + 1 phantom 100x-bug from e146c4da13 fix)
# Conservative floor until FUTURES-REVIVAL Phase 2 TSMOM strategy lands + 60-day validation
SMART_PICKS_MIN_SCORE_ETF = (
    40  # NEW 2026-04-05: only 4 closed ETFs (3 wins 1 loss) — moderate default
)
SMART_PICKS_MIN_CONFIDENCE = 0.60  # Raised slightly for quality

# ── THREE-TIER SYSTEM CLASSIFICATION (Kimi Agent Swarm adaptation, 2026-04-05) ──
# Classifies strategies into PROVEN / VALIDATING / SANDBOX based on forward metrics.
# Validated on our 976-strategy leaderboard: 5 PROVEN, 16 VALIDATING, 955 SANDBOX (97.8%).
# Capital allocation guidance: PROVEN 70%, VALIDATING 25%, SANDBOX 5% (paper-only).
# Kimi claimed "97 active picks ALL from sandbox" — confirmed: nearly all strategies lack
# the forward-test depth (n>=50, WR>=55%, PF>=1.3) to reach PROVEN tier.
# Kimi claimed "ml_score IC = -0.194 (anti-predictive)" — REFUTED on our data:
#   elite_score IC = +0.26 (Spearman rank, n=502, p<0.001) — score IS predictive.
#   Score 50-60 band = 59.7% WR; Score 0-30 = 21.9% WR. Clear monotonic signal.
SYSTEM_TIER_PROVEN = "PROVEN"
SYSTEM_TIER_VALIDATING = "VALIDATING"
SYSTEM_TIER_SANDBOX = "SANDBOX"

TIER_THRESHOLDS = {
    SYSTEM_TIER_PROVEN: {
        "min_fwd_trades": 50,
        "min_fwd_wr": 55.0,  # percent
        "min_fwd_pf": 1.3,
        "capital_alloc_pct": 0.70,
        "position_multiplier": 2.0,
        "paper_only": False,
    },
    SYSTEM_TIER_VALIDATING: {
        "min_fwd_trades": 20,
        "min_fwd_wr": 50.0,
        "min_fwd_pf": 1.1,
        "capital_alloc_pct": 0.25,
        "position_multiplier": 1.0,
        "paper_only": False,
    },
    SYSTEM_TIER_SANDBOX: {
        "min_fwd_trades": 0,
        "min_fwd_wr": 0.0,
        "min_fwd_pf": 0.0,
        "capital_alloc_pct": 0.05,
        "position_multiplier": 0.0,
        "paper_only": True,
    },
}

# Cache: strategy_name -> tier string, populated lazily from dashboard_payload leaderboard
_STRATEGY_TIER_CACHE: Dict[str, str] = {}


def _load_strategy_tiers() -> Dict[str, str]:
    """Classify each strategy into PROVEN/VALIDATING/SANDBOX from leaderboard forward metrics.

    Uses dashboard_payload.json leaderboard data. Cached at module level.
    Returns dict mapping strategy_name -> tier string.
    """
    global _STRATEGY_TIER_CACHE
    if _STRATEGY_TIER_CACHE:
        return _STRATEGY_TIER_CACHE

    _payload_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data", "dashboard_payload.json"
    )
    try:
        with open(_payload_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return _STRATEGY_TIER_CACHE

    for entry in payload.get("leaderboard", []):
        name = entry.get("strategy", "")
        if not name:
            continue
        fwd_n = entry.get("fwd_trades") or 0
        fwd_wr = entry.get("fwd_wr") or 0.0
        fwd_pf = entry.get("fwd_pf") or 0.0

        proven_t = TIER_THRESHOLDS[SYSTEM_TIER_PROVEN]
        if (
            fwd_n >= proven_t["min_fwd_trades"]
            and fwd_wr >= proven_t["min_fwd_wr"]
            and fwd_pf >= proven_t["min_fwd_pf"]
        ):
            _STRATEGY_TIER_CACHE[name] = SYSTEM_TIER_PROVEN
            continue

        val_t = TIER_THRESHOLDS[SYSTEM_TIER_VALIDATING]
        if (
            fwd_n >= val_t["min_fwd_trades"]
            and fwd_wr >= val_t["min_fwd_wr"]
            and fwd_pf >= val_t["min_fwd_pf"]
        ):
            _STRATEGY_TIER_CACHE[name] = SYSTEM_TIER_VALIDATING
            continue

        _STRATEGY_TIER_CACHE[name] = SYSTEM_TIER_SANDBOX

    logger.info(
        "System tier classification: %d PROVEN, %d VALIDATING, %d SANDBOX",
        sum(1 for v in _STRATEGY_TIER_CACHE.values() if v == SYSTEM_TIER_PROVEN),
        sum(1 for v in _STRATEGY_TIER_CACHE.values() if v == SYSTEM_TIER_VALIDATING),
        sum(1 for v in _STRATEGY_TIER_CACHE.values() if v == SYSTEM_TIER_SANDBOX),
    )
    return _STRATEGY_TIER_CACHE


def classify_strategy_tier(strategy_name: str) -> str:
    """Return the system tier for a strategy. Lazy-loads cache on first call."""
    tiers = _load_strategy_tiers()
    return tiers.get(strategy_name, SYSTEM_TIER_SANDBOX)


def get_tier_config(strategy_name: str) -> Dict[str, Any]:
    """Return the tier config dict (capital_alloc_pct, position_multiplier, paper_only)."""
    tier = classify_strategy_tier(strategy_name)
    return {"tier": tier, **TIER_THRESHOLDS[tier]}


# ── PREFERRED STRATEGY-SYMBOL PAIRS (HF-P0 §2.4, 2026-04-05 claude-noncrypto-drilldown) ──
# Whitelist of empirically vetted (asset_class, strategy, symbol, timeframe) combos from
# cross_asset_edge_finder.py scan (Sharpe>=1.8, WR>=60%, PF>=1.8, n>=13 trades, live yfinance data).
# Matching picks receive PREFERRED_PAIR_BONUS (+10) in _apply_score_penalties.
# Refresh cadence: regenerate cross_asset_edge_finder_results.json monthly OR after regime shift.
# Fail-safe: if file missing or malformed, returns empty dict — bonus silently not applied.
PREFERRED_PAIR_BONUS = 10
_PREFERRED_PAIRS_CACHE: Optional[Set[Tuple[str, str, str]]] = None


def _load_preferred_pairs() -> Set[Tuple[str, str, str]]:
    """Lazy-load cross-asset edge-finder recommended combos as (asset_class, strategy_fragment, symbol_root) set.

    Format in JSON: 'ASSET|STRATEGY|SYMBOL|TIMEFRAME' keys.
    We match fuzzy on symbol_root (GC=F -> GC, EURUSD=X -> EURUSD).
    Strategy matched as substring since strategy names vary across the pipeline.
    """
    global _PREFERRED_PAIRS_CACHE
    if _PREFERRED_PAIRS_CACHE is not None:
        return _PREFERRED_PAIRS_CACHE
    import json as _json
    from pathlib import Path as _Path

    result: Set[Tuple[str, str, str]] = set()
    try:
        _path = _Path(__file__).parent.parent / "cross_asset_edge_finder_results.json"
        if not _path.exists():
            _PREFERRED_PAIRS_CACHE = result
            return result
        with open(_path, "r", encoding="utf-8") as _f:
            _data = _json.load(_f)
        _rec = _data.get("recommended", {}) or {}
        for _key in _rec.keys():
            _parts = _key.split("|")
            if len(_parts) < 3:
                continue
            _asset = _parts[0].strip().upper()
            _strat = _parts[1].strip().upper()
            _sym = (
                _parts[2]
                .strip()
                .upper()
                .replace("=F", "")
                .replace("=X", "")
                .replace("^", "")
            )
            result.add((_asset, _strat, _sym))
    except (OSError, ValueError, KeyError):
        pass  # Fail-safe: empty whitelist
    _PREFERRED_PAIRS_CACHE = result
    return result


def _matches_preferred_pair(pick: Dict[str, Any]) -> bool:
    """Check if pick matches any whitelisted preferred pair (fuzzy match)."""
    pairs = _load_preferred_pairs()
    if not pairs:
        return False
    _ac = str(pick.get("asset_class", "") or "").upper()
    # Asset aliases: ETF_LEVERAGED -> ETF, INDEX -> FUTURES (per cursor-audit-quant convention)
    if _ac == "ETF_LEVERAGED":
        _ac = "ETF"
    elif _ac == "INDEX":
        _ac = "FUTURES"
    _strat = str(pick.get("strategy", "") or "").upper()
    _sym = (
        str(pick.get("symbol", "") or "")
        .upper()
        .replace("=F", "")
        .replace("=X", "")
        .replace("^", "")
    )
    # Also strip USDT/USD suffix for crypto-equivalent matching (BTCUSDT <-> BTC)
    _sym_stripped = _sym
    for suffix in ("USDT", "USDC", "BUSD", "USD"):
        if _sym_stripped.endswith(suffix) and len(_sym_stripped) > len(suffix):
            _sym_stripped = _sym_stripped[: -len(suffix)]
            break
    for _p_ac, _p_strat_frag, _p_sym in pairs:
        if _p_ac != _ac:
            continue
        if _p_sym not in (_sym, _sym_stripped):
            continue
        # Strategy substring match in either direction (pipeline names vary)
        _strat_key = _strat.replace("_", "").replace("-", "")
        _p_key = _p_strat_frag.replace("_", "").replace("-", "")
        if _p_key in _strat_key or _strat_key in _p_key:
            return True
        # Also allow fragment-level match (e.g., "SUPERTREND" in both)
        for _frag in _p_strat_frag.split("_"):
            if len(_frag) >= 5 and _frag in _strat_key:
                return True
    return False


# ── CROSS-ASSET CONFLUENCE BONUS (HF-§extra, 2026-04-05) ──
# Deferred follow-on from commit 30832eba08 (score floors) and 823d253a1e (preferred pairs).
# When the same underlying asset has aligned directional signals across 2+ DIFFERENT
# asset classes (e.g., BTCUSDT LONG in CRYPTO + BITO LONG in ETF + BTC1! LONG in FUTURES),
# that confluence is a strong institutional signal more robust than a single pipeline.
# Each matching pick receives CROSS_ASSET_CONFLUENCE_BONUS (+8) in _apply_score_penalties.
# Smaller than +10 preferred_pair bonus because confluence counting is noisier.
# Fail-safe: missing asset_class or normalization failure => no match, no bonus.
# Idempotent: _cross_asset_confluence field is set once per pick and checked before bonus.
CROSS_ASSET_CONFLUENCE_BONUS = 8

# ETF → underlying asset root mapping (so ETF picks can align with crypto/commodity/equity)
_ETF_UNDERLYING_MAP = {
    "BITO": "BTC",
    "BITI": "BTC",
    "BTF": "BTC",
    "GBTC": "BTC",
    "IBIT": "BTC",
    "FBTC": "BTC",
    "ETHE": "ETH",
    "ETHA": "ETH",
    "FETH": "ETH",
    "ETH": "ETH",
    "GLD": "GC",
    "IAU": "GC",
    "GLDM": "GC",
    "SLV": "SI",
    "SIVR": "SI",
    "USO": "CL",
    "UCO": "CL",
    "SCO": "CL",
    "UNG": "NG",
    "BOIL": "NG",
    "KOLD": "NG",
    "SPY": "ES",
    "VOO": "ES",
    "IVV": "ES",
    "QQQ": "NQ",
    "QQQM": "NQ",
    "DIA": "YM",
    "IWM": "RTY",
}


def _normalize_symbol_root(symbol: str, asset_class: str) -> Optional[str]:
    """Normalize a symbol to its underlying asset root for cross-class matching.

    Returns None if normalization fails or asset_class is unrecognized for cross-class linking.
    Equities are returned as-is (they generally don't link to other asset classes).
    """
    if not symbol:
        return None
    sym = str(symbol).upper().strip()
    ac = str(asset_class or "").upper().strip()
    if ac == "ETF_LEVERAGED":
        ac = "ETF"
    elif ac == "INDEX":
        ac = "FUTURES"
    try:
        if ac == "CRYPTO":
            # BTCUSDT -> BTC, ETHUSDC -> ETH
            for suffix in ("USDT", "USDC", "BUSD", "USD"):
                if sym.endswith(suffix) and len(sym) > len(suffix):
                    return sym[: -len(suffix)]
            return sym
        if ac == "FUTURES":
            # GC=F -> GC, BTC1! -> BTC, ES1! -> ES
            root = sym.replace("=F", "")
            # Strip trailing "!" month codes like 1!, 2!, !, etc.
            root = re.sub(r"\d*!$", "", root)
            return root or None
        if ac == "FOREX":
            # EURUSD=X -> EURUSD
            return sym.replace("=X", "")
        if ac == "COMMODITY":
            return sym.replace("=F", "")
        if ac == "ETF":
            return _ETF_UNDERLYING_MAP.get(sym, sym)
        if ac == "BOND":
            return sym.replace("=X", "").replace("=F", "")
        if ac in _EQUITY_LIKE_AC:
            # Equities don't generally link cross-class; keep as-is (will only match same class)
            return sym
        return sym or None
    except (AttributeError, TypeError):
        return None


def _normalize_direction(direction: str) -> Optional[str]:
    """Collapse direction variants to LONG/SHORT."""
    if not direction:
        return None
    d = str(direction).upper().strip()
    if d in ("LONG", "BUY", "BULLISH"):
        return "LONG"
    if d in ("SHORT", "SELL", "BEARISH"):
        return "SHORT"
    return None


def _compute_cross_asset_confluence(all_picks: List[Dict[str, Any]]) -> Dict[str, int]:
    """Compute cross-asset confluence counts across all picks.

    Groups picks by (normalized_root, direction) and counts the number of DISTINCT
    asset_class values present in each group. Returns a map of pick_id -> confluence_count
    where confluence_count is the number of distinct asset classes aligning on that
    root+direction (>=2 means cross-asset confluence exists).

    Side-effect: stamps each matching pick with pick["_cross_asset_confluence"] = count
    (idempotent: only set once, skipped if already present).

    Fail-safe: picks with missing symbol/direction/asset_class are silently skipped.
    """
    confluence_map: Dict[str, int] = {}
    if not all_picks:
        return confluence_map
    # Build groups: (root, direction) -> set of asset_classes and list of pick refs
    groups: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for pick in all_picks:
        try:
            ac_raw = str(pick.get("asset_class", "") or "").upper().strip()
            if not ac_raw:
                continue
            ac_norm = (
                "ETF"
                if ac_raw == "ETF_LEVERAGED"
                else ("FUTURES" if ac_raw == "INDEX" else ac_raw)
            )
            root = _normalize_symbol_root(pick.get("symbol", ""), ac_raw)
            direction = _normalize_direction(pick.get("direction", ""))
            if not root or not direction:
                continue
            key = (root, direction)
            entry = groups.setdefault(key, {"asset_classes": set(), "picks": []})
            entry["asset_classes"].add(ac_norm)
            entry["picks"].append(pick)
        except (AttributeError, TypeError, KeyError):
            continue  # Fail-safe: skip malformed picks
    # Assign counts
    for key, entry in groups.items():
        count = len(entry["asset_classes"])
        if count < 2:
            continue
        for pick in entry["picks"]:
            pid = str(pick.get("id", "") or "").strip()
            # Idempotency: only set if not already present
            if "_cross_asset_confluence" not in pick:
                pick["_cross_asset_confluence"] = count
            if pid:
                confluence_map[pid] = count
    return confluence_map


SMART_PICKS_MAX_CONFIDENCE = 0.95  # Cap overconfident picks
SMART_PICKS_OVERCONFIDENCE_TRAP = (
    0.90  # Closed-book review: 0.90+ confidence is toxic unless proven
)
ACTIVE_PICKS_MIN_RR = 1.0
SMART_PICKS_MIN_RR = 1.5
SMART_PICKS_MAX_RR = 3.5  # R:R ceiling — widened: docstring golden combo is R:R 2.0-3.0, old 1.75 was too narrow
SMART_PICKS_MIN_ML_SCORE = 0.0  # Disabled - ML scores not currently populated
SMART_PICKS_MIN_TRUST_SCORE = 5  # Exclude LOW/AVOID smart picks
ACTIVE_NON_CRYPTO_MIN_TRUST_SCORE = 5  # Keep weak non-crypto rows out of active
BLOCKED_ACTIVE_TRUST_LABELS = {"AVOID", "BANNED"}
# UNTRUSTED added: client-side already blocked BANNED+UNTRUSTED; server-side must match.
# 7 UNTRUSTED picks from kimi_riseoftheclaw were leaking through with score=120 (2026-04-04).
BLOCKED_ACTIVE_TRUST_TIERS = {"BANNED", "AVOID", "UNTRUSTED"}
AUDITED_PM_MIN_HISTORY_WR = 0.65
AUDITED_PM_MIN_HISTORY_TRADES = 20
AUDITED_PM_MIN_SOURCE_COUNT = 2
AUDITED_PM_SCORE_BONUS = 10
SMART_CONCENTRATION_MODERATE_PENALTY = 8
SMART_CONCENTRATION_HIGH_PENALTY = 15

# ── Symbol Concentration Caps (2026-04-05) ──────────────────────────────────
# Prevents single-symbol dominance (e.g. 153% of PnL from one symbol).
# BTCUSDT/ETHUSDT are exempt from the hard cap because they are the two
# most liquid assets and routinely carry 10+ concurrent strategies.
MAX_PICKS_PER_SYMBOL = 4  # hard cap: keep top-N scored
MAX_PNL_CONCENTRATION_PCT = 30.0  # warn/demote if >30% of PnL
SYMBOL_CAP_EXEMPT = {"BTCUSDT", "ETHUSDT"}  # liquid majors get 2x cap
SYMBOL_CAP_EXEMPT_MULTIPLIER = 2  # exempt symbols get N*multiplier

# Age limits (hours)
CRYPTO_MAX_AGE_HOURS = 168  # RELAXED: 7 days (was 72h)
NON_CRYPTO_MAX_AGE_HOURS = 240  # 10 days for forex/equity

# Full non-crypto set for active-display / staleness gates. STOCK aliases EQUITY —
# mysql_fetch_closed_non_crypto maps category stock/stocks -> asset_class STOCK;
# omitting STOCK caused crypto age penalties (-35 @48h) and skipped NC trust floors.
_NON_CRYPTO_AC = frozenset(
    {"FOREX", "EQUITY", "STOCK", "COMMODITY", "FUTURES", "ETF", "BOND"}
)
_EQUITY_LIKE_AC = frozenset({"EQUITY", "STOCK"})
# Softer age decay in _apply_score_penalties (legacy: ETF/BOND follow crypto branch)
_NON_CRYPTO_AGE_SOFT = frozenset({"FOREX", "EQUITY", "STOCK", "COMMODITY", "FUTURES"})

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
    # Rapid Fire now_picks.json banned strategies (2026-04-02 leak fix: 183/500 picks were from these)
    "macd_crossover",  # 25-31% WR LONG/SHORT, 139 leaked picks
    "rsi_overbought",  # 29% WR SHORT, -17.1% PnL, 44 leaked picks
    # 0% WR strategies ( bleeding capital, identified 2026-03-26)
    "stoch-rsi-crypto",  # 0% WR, -$4,000
    "keltner_compression_expansion_doge",  # 2.2% WR, -$57
    "keltner_compression_expansion_doge_v1",  # 0% WR baseline
    "macd-momentum",  # 0% WR, -$28,340
    # "MeanReversionBB",  # REHABBED 2026-04-05 claude-bus-setup: 77.8% WR +25.4% PnL n=18
    #   on closed picks, PF=4.17, bootstrap 95% CI [+0.88, +2.65]% avgPnL, perm p=0.002.
    #   Only LINK-USD loses (33% WR, -2.3%). See TESTING_PROTOCOL §Stage 1.
    #   Block added to BLOCKED_STRATEGY_SYMBOL_PAIRS.
    "battleground_vwap_1h_mut",  # 0% WR, -$24,000
    "vwap_deviation_reversion_doge",  # 0% WR
    "st_multi_day_momentum",  # 0% rolling WR
    "hh-hl-scout",  # 0% rolling WR
    # "claude_ml_moderate_mut",  # REHABBED 2026-04-05 claude-bus-setup: 52% WR +12.2% PnL n=25.
    #   Passes TESTING_PROTOCOL Stage 1: 2 qualifying symbols (SEI 100% WR n=5, JUP 60% WR n=5,
    #   both PF>=1.2). Loser symbols (IMX, TIA) added to BLOCKED_STRATEGY_SYMBOL_PAIRS.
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
    "kimi_lgbm_features",  # 0% WR, -$43,420
    "stocktwits:QuietZonePlayers",  # 0% WR, -$36,000
    # "ttm_squeeze",                              # REMOVED 2026-04-04: unfairly tested (3/5 grade-gated,
    #                                              # only 2 real trades). John Carter's BB-inside-KC squeeze
    #                                              # has documented 60-75% WR on equities. Needs 50+ trades
    #                                              # across equities/forex/crypto before kill decision.
    "irb_hoffman",  # 0% WR, -$35,500
    "corr_kama_adaptive",  # 0% WR, -$32,000
    "Meta Learner",  # 0% WR, -$32,000
    "multi_timeframe_ema_stack",  # 0% WR, -$29,040
    "GPX_Gen10_2a4b0b",  # 0% WR, -$24,000
    "lower_wick_absorption",  # 13% WR, -$24,000
    # Anti-predictive ML timeframes
    # (block all 15m models, keep 1h/4h/1d)
    # Portfolio optimization kills (2026-03-29 analysis)
    # Data: quan_engine_position 0% WR, 13/13 SL exits, TAOUSDT only
    # quan_engine_scalp: not permanently killed — dedicated -25 in _apply_score_penalties (2026-04-08)
    "quan_engine_position",  # 0% WR, -$995, 100% SL exits
    # Data: maplestax 12% WR, -4.98% avg PnL, score=1
    "maplestax_vwap_cbc_flip",  # 12% WR, avg score=1, -4.98% avg PnL
    # Data: flash-crash-reversal 0% WR on 6 active, -3.65% avg PnL
    "flash-crash-reversal",  # 0% WR active, -3.65% avg PnL
    # 2026-04-05: REMOVED from killed — consensus variants producing +2.2% to +4.6% winners on EQUITY class
    # (NFLX, ARM, GOOG, LIN, UNH, LLY, IBM, GOOGL, GS, PFE). Historical crypto WR was poor but EQUITY
    # application is working. Move to mutation/rehabilitation track per mutate-before-kill policy.
    # "goldmine_1x_consensus",  # was 24% crypto WR, now +3-4% EQUITY winners
    # "goldmine_2x_consensus",  # was 29% crypto WR, now +2.5% EQUITY winners
    # "goldmine_3x_consensus",  # was 12% crypto WR, now +2.2% EQUITY winners
    # 2026-04-02: Closed pick analysis — worst strategy+direction combos
    "st_rsi_momentum_confluence",  # 10% WR LONG (10W/95L, -296.5% PnL!) — WORST in entire system
    "crypto_roc_acceleration_trend_v1",  # 20% WR LONG (1W/4L)
    "crypto_drawdown_convexity_recovery_v1",  # 25% WR SHORT (2W/6L)
    "futures_ema_stack_momentum",  # 0/4=0% WR, 7 active zombie picks — killed 2026-04-02
    # 2026-04-04: MUTATION CANDIDATES — NOT killed, moved to inverse/symbol-lock pipeline
    # Per user policy: oppose killing strategies, prefer inverse/DNA mutation/symbol-lock/TP-SL tweak
    # "claude_gainer_1h",         # 14.3% WR LONG → inverse_claude_gainer_1h = 85.7% WR (VALIDATED)
    # "enhanced_ml_A_xgboost",   # 30.8% WR LONG → symbol-lock SEI/ALGO/JTO = 67%+ WR; drop TRX(0%)
    # "widened_tp_momentum_carry",# 22.2% WR → try tighter TP/SL or inverse
    # "Extreme Fear Contrarian Buy",# 20% WR → distinct from st_fear_greed_contrarian(87.7%!), try inverse
    # "crypto_adx_pullback_trendresume_v1", # 14.3% WR → try inverse or different symbols
    # 2026-04-04: ml_crypto_predictor LONG killed per copilot-quant-audit (responsible for -15238% cum PnL)
    # ONLY LONG direction killed — SHORT variants work (100% WR combos on FETUSDT, SUIUSDT already in _100WR_COMBOS)
    # Per mutate-before-kill: the SHORT signal has edge, LONG does not. Use ml_crypto_predictor_short_only mutation.
    "ml_crypto_predictor",  # LONG 0% WR, 41 trades, contributes -15238% — SHORT variants retained
}

# FIX: Case-insensitive kill check. Picks arrive as lowercase but kill list has mixed case.
# Codebuff audit found 33 active picks leaking through (24 from enhanced_ml_A_xgboost alone).
_KILLED_STRATEGIES_LOWER = {s.lower() for s in PERMANENTLY_KILLED_STRATEGIES}


# ── MULTI-LEVEL KILL SWITCHES ──
# Tiered circuit breakers: per-strategy, per-symbol, per-source, portfolio-wide.
# compute_kill_switch_status() reads closed picks and returns a dict of statuses.
# These statuses are consumed by _apply_score_penalties() to penalize picks.

# Kill switch status constants
KILL_STATUS_AUTO_KILL = "AUTO_KILL"  # Per-strategy: last 10 trades WR < 20% AND n >= 10
KILL_STATUS_SYMBOL_PAUSE = (
    "SYMBOL_PAUSE"  # Per-symbol: last 5 trades all losses (24h cooldown)
)
KILL_STATUS_SOURCE_PROBATION = (
    "SOURCE_PROBATION"  # Per-source: rolling 30-trade WR < 30%
)

# Portfolio-wide drawdown tiers (cumulative PnL from closed picks)
PORTFOLIO_DD_WARNING_5 = "DD_WARNING_5"  # 5% drawdown tier
PORTFOLIO_DD_WARNING_10 = "DD_WARNING_10"  # 10% drawdown tier
PORTFOLIO_DD_WARNING_15 = "DD_WARNING_15"  # 15% drawdown tier
PORTFOLIO_DD_HALT = "DD_HALT"  # 20% drawdown - full halt (existing)

# Symbol pause cooldown
SYMBOL_PAUSE_COOLDOWN_HOURS = 24

# Module-level cache for kill switch results (refreshed per scoring run)
_kill_switch_cache: Dict[str, Any] = {}


def compute_kill_switch_status(closed_picks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute multi-level kill switch statuses from closed picks.

    Checks four levels:
      1. Per-strategy: if last 10 trades WR < 20% AND n >= 10 -> AUTO_KILL
      2. Per-symbol: if last 5 trades on same symbol all losses -> SYMBOL_PAUSE (24h)
      3. Per-source: if source rolling 30-trade WR < 30% -> SOURCE_PROBATION
      4. Portfolio-wide: 5%/10%/15%/20% drawdown warning tiers

    Args:
        closed_picks: List of closed pick dicts with at least:
            strategy, symbol, source_system/source, pnl_pct, closed_at/timestamp

    Returns:
        {
            "strategies": {strategy_name: status_str, ...},
            "symbols": {symbol: {"status": status_str, "paused_until": iso_str}, ...},
            "sources": {source: status_str, ...},
            "portfolio": {"status": str, "drawdown_pct": float, "tiers_hit": [str]},
            "computed_at": iso_str
        }
    """
    global _kill_switch_cache
    from datetime import timedelta

    result: Dict[str, Any] = {
        "strategies": {},
        "symbols": {},
        "sources": {},
        "portfolio": {"status": "NORMAL", "drawdown_pct": 0.0, "tiers_hit": []},
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }

    if not closed_picks:
        _kill_switch_cache = result
        return result

    # ── 1. Per-Strategy Kill Switch ──
    # Group closed picks by strategy, check last 10 trades
    strategy_picks: Dict[str, list] = {}
    for p in closed_picks:
        strat = str(p.get("strategy", "") or "").lower().strip()
        if strat:
            strategy_picks.setdefault(strat, []).append(p)

    for strat, picks in strategy_picks.items():
        if len(picks) < 10:
            continue
        last_10 = picks[-10:]
        wins = sum(1 for t in last_10 if _float(t.get("pnl_pct", 0)) > 0)
        wr = wins / len(last_10)
        if wr < 0.20:
            result["strategies"][strat] = KILL_STATUS_AUTO_KILL

    # ── 2. Per-Symbol Pause ──
    # Group by symbol, check if last 5 trades are all losses
    symbol_picks: Dict[str, list] = {}
    for p in closed_picks:
        sym = str(p.get("symbol", "") or "").upper().strip()
        if sym:
            symbol_picks.setdefault(sym, []).append(p)

    now = datetime.now(timezone.utc)
    for sym, picks in symbol_picks.items():
        if len(picks) < 5:
            continue
        last_5 = picks[-5:]
        all_losses = all(_float(t.get("pnl_pct", 0)) <= 0 for t in last_5)
        if all_losses:
            # Check if the last trade was within cooldown window
            last_closed = last_5[-1].get("closed_at") or last_5[-1].get("timestamp")
            paused_until = now + timedelta(hours=SYMBOL_PAUSE_COOLDOWN_HOURS)
            if last_closed:
                try:
                    closed_dt = datetime.fromisoformat(
                        str(last_closed).replace("Z", "+00:00")
                    )
                    paused_until = closed_dt + timedelta(
                        hours=SYMBOL_PAUSE_COOLDOWN_HOURS
                    )
                except (ValueError, TypeError):
                    pass
            result["symbols"][sym] = {
                "status": KILL_STATUS_SYMBOL_PAUSE,
                "paused_until": paused_until.isoformat(),
            }

    # ── 3. Per-Source Probation ──
    # Group by source, check rolling 30-trade WR
    source_picks: Dict[str, list] = {}
    for p in closed_picks:
        src = str(p.get("source_system", p.get("source", "")) or "").lower().strip()
        if src:
            source_picks.setdefault(src, []).append(p)

    for src, picks in source_picks.items():
        if len(picks) < 30:
            continue
        last_30 = picks[-30:]
        wins = sum(1 for t in last_30 if _float(t.get("pnl_pct", 0)) > 0)
        wr = wins / len(last_30)
        if wr < 0.30:
            result["sources"][src] = KILL_STATUS_SOURCE_PROBATION

    # ── 4. Portfolio-Wide Drawdown Tiers ──
    pnls = [_float(p.get("pnl_pct", 0)) for p in closed_picks]
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for pnl in pnls:
        equity += pnl
        if equity > peak:
            peak = equity
        dd = peak - equity  # positive number = drawdown
        if dd > max_dd:
            max_dd = dd

    result["portfolio"]["drawdown_pct"] = round(max_dd, 2)
    tiers_hit = []
    if max_dd >= 20:
        tiers_hit.append(PORTFOLIO_DD_HALT)
        result["portfolio"]["status"] = PORTFOLIO_DD_HALT
    if max_dd >= 15:
        tiers_hit.append(PORTFOLIO_DD_WARNING_15)
        if result["portfolio"]["status"] == "NORMAL":
            result["portfolio"]["status"] = PORTFOLIO_DD_WARNING_15
    if max_dd >= 10:
        tiers_hit.append(PORTFOLIO_DD_WARNING_10)
        if result["portfolio"]["status"] == "NORMAL":
            result["portfolio"]["status"] = PORTFOLIO_DD_WARNING_10
    if max_dd >= 5:
        tiers_hit.append(PORTFOLIO_DD_WARNING_5)
        if result["portfolio"]["status"] == "NORMAL":
            result["portfolio"]["status"] = PORTFOLIO_DD_WARNING_5
    result["portfolio"]["tiers_hit"] = tiers_hit

    _kill_switch_cache = result
    return result


def get_kill_switch_cache() -> Dict[str, Any]:
    """Return the cached kill switch status (call compute_kill_switch_status first)."""
    return _kill_switch_cache


# Direction-specific penalties: strategies that lose in one direction but win in another
# Data: rsi_overbought SHORT = 29% WR (4W/10L) but overall 76% WR
# The strategy works for LONG but NOT for SHORT — penalize SHORT picks from it
DIRECTION_SPECIFIC_LOSERS = {
    ("rsi_overbought", "SHORT"): -15,  # 29% WR, -17.1% PnL on SHORTs
    ("macd_crossover", "LONG"): -15,  # 31% WR on LONGs
    ("macd_crossover", "SHORT"): -10,  # 25% WR on SHORTs
    ("luxalgo_confluence", "LONG"): -10,  # 35% WR on LONGs
    ("crypto_mtf_ema_slope_alignment_v1", "SHORT"): -12,  # 12% WR on SHORTs
}

# Energy stocks consistently lose — block from equity portfolios
EQUITY_BLOCKED_SYMBOLS = {"XLE", "CVX", "XOM"}  # 0W/4L combined, -18.8% PnL

# Asset-class-level blocks — temporarily disable entire classes with systemic issues
# FUTURES: was in BLOCKED_ASSET_CLASSES (-60), which zeroed scores and hid all =F actives
# despite a live futures_copytrader JSON feed. Replaced with soft ASSET_CLASS_BONUSES["FUTURES"].
BLOCKED_ASSET_CLASSES: Set[str] = set()

# Asset-class trust bonuses (data from 1,200 closed picks, 2026-04-04 attribution_tracker)
# EQUITY leads with 67.2% WR +105.7% PnL PF 2.17 — hedge-fund grade.
# Removed in b517808f0b by mistake; restored here with attribution data backing.
ASSET_CLASS_BONUSES = {
    "EQUITY": 8,  # 67.2% WR, +105.7% PnL, PF 2.17, 61 trades
    "STOCK": 8,  # same lane as EQUITY (MySQL category stock/stocks -> STOCK)
    "BOND": 5,  # 50.0% WR, PF 25.90, small sample (8 trades)
    "ETF": 5,  # 75.0% WR, small sample (4 trades)
    "FOREX": 4,  # 55.7% WR, +3.1% PnL, PF 2.12, 61 trades
    "CRYPTO": 0,  # 49.8% WR baseline, 1000 trades
    "COMMODITY": -3,  # 52.5% WR, -0.6% PnL, PF 0.97, 61 trades (break-even)
    # 2026-04-06: HARDENED from -12 to -30. Comprehensive audit confirms 0% WR on futures.
    # Still visible on /audit (not in BLOCKED_ASSET_CLASSES) but heavily penalized.
    "FUTURES": -30,
}

# Broken/delisted symbols generating phantom trades — HARD BLOCK (2026-04-03 data mining)
# NOTE: This set is referenced by both the penalty scorer AND the pick filter.
# There is NO separate BLOCKED_SYMBOLS below — all symbol blocks go HERE.
BLOCKED_SYMBOLS = {
    "MATICUSDT",  # 424 trades, 0% WR, -63.60% total PnL — delisted, phantom TIME_EXIT trades
    "UUSDT",  # 14 trades, 0% WR — broken symbol
    "XMR",  # 23 trades, 0% WR, -115% PnL — most destructive symbol (codebuff confirmed)
    "XMRUSDT",  # alias for XMR — same 0% WR, -115% PnL data
    "ENAUSDT",  # 8 trades, 12.5% WR, -15.6% PnL
    "IMXUSDT",  # 7 trades, 0% WR, -12.6% PnL
    "KASUSDT",  # 12% WR, 25 trades — P1 kill
    # Data quality / redenomination blocks (merged from second definition)
    "KATUSDT",  # Token redenomination: entry 0.0108 -> live 0.1408 (13x jump)
    "TRXUSDT",  # -10,064% PnL (103% of ALL negative crypto PnL). Blacklisted 2026-04-02.
    # 2026-04-06 Kimi liquidity audit: <$2M 24h volume — slippage risk
    "STRKUSDT",  # <$2M 24h volume — illiquid altcoin
    "APEUSDT",  # <$2M 24h volume — illiquid altcoin
    "INJUSDT",  # <$2M 24h volume — illiquid altcoin
    "DYDXUSDT",  # <$2M 24h volume — illiquid altcoin
    # 2026-04-06: Feedback portfolio serial killers — persistent LONG losers
    "JTOUSDT",  # 32.1% WR LONG, -3.3% avg PnL — serial killer across books
    "TAOUSDT",  # 32.1% WR LONG, -3.6% avg PnL — serial killer across books
}

# ── Dashboard Visibility Filters: Hard-rejects that suppress picks ──

# BLOCKED_SOURCE_SYSTEMS: Statistically proven losers (10+ trades, negative PnL, PF < 1.0)
# These systems are HARD-BLOCKED - their picks are completely hidden from all views.
# Sync with template.html's BLOCKED_SYSTEMS.
BLOCKED_SOURCE_SYSTEMS = {
    "mercury2_fast",  # 14 trades, 25% WR, -639% PnL, PF 0.02
    # 2026-04-05: RE-BLOCKED per user data verification (re-audit 2026-04-05):
    # stocks_competition: 33.5% WR, -304.2% cum PnL on n=281 closed - BLEEDING
    # fast_stocks_competition: 14.3% WR, -41.0% cum on n=21
    # Prior 2026-04-04 unblock was based on crypto-filtered stats that missed the
    # actual equity-side losses. Full-population data shows clear negative edge.
    "stocks_competition",
    "fast_stocks_competition",
    "kimi_signal_tracking",  # 22 trades, 18.2% WR, -126% PnL, PF 0.20
    "ml_bg_system_a",  # 19 trades, 10.5% WR, -50% PnL, PF 0.14
    "ml_bg_system_b",  # 19 trades, 5.6% WR, -55% PnL, PF 0.02
    "ml_crypto_pred_v12",  # 117 trades, 36.8% WR, -32% PnL, PF 0.55
    "crypto_winners",  # 48 trades, 39.6% WR, PF 0.30
    "ml_bg_system_c",  # 5 trades, 0% WR
    "ml_bg_ensemble",  # 8 trades, 0% WR, -33% PnL
    "signal_validation",  # 10 trades, 0% WR, -18.4% PnL
    "ml_bg_system_f",  # 7 trades, 0% WR, -37.8% PnL
    "rocket_scanner",  # 2026-04-05: 5 active picks, 0% WR, -0.81% avg — kimi + noncrypto-drilldown live audit
    # 2026-04-04: MUTATION CANDIDATES — NOT blocked, moved to inverse pipeline
    # "claude_gainer",        # 14.3% WR → inverse_claude_gainer = 85.7% WR (VALIDATED)
    # "aggregated_picks",     # 16.7% WR → needs confluence filter + symbol-lock mutation
}

# Rapid_fire score floor (raised from 10 to match quality floor)
RAPID_FIRE_MIN_SCORE = 50

# Entry price bounds (prevent broken entry-price outliers)
MAX_ENTRY_PRICE = 1_000_000.0

# Age-based staleness bounds: only reject if PnL is also low (winners can run)
# Sync with template.html's renderPicks filtering
# Hard cap for /audit active visibility: stale + flat PnL rows hidden (not booster age limits).
# 2026-04-05: 48h was starving the book (~110/149 actives failed passes_active_gate); 72h keeps
# Layer-0 hygiene while restoring breadth. Promotion / Smart Picks still use tighter gates.
CRYPTO_HARD_MAX_AGE_HOURS = 72
NON_CRYPTO_HARD_MAX_AGE_HOURS_VISIBLE = 336  # 14 days
STALENESS_PNL_LIMIT = 1.0

# Non-crypto Active display: require a minimum *raw* dashboard score (before penalties).
# Elite_score must not override this floor (see tests + _extract_final_score contract).
ACTIVE_DISPLAY_NON_CRYPTO_MIN_RAW_SCORE = 55
# TESTING_PROTOCOL §2.5 uses score>=40 for toxic-pool stats and >=60 for promotion — this is
# **audit default visibility only** for CRYPTO (rank-sort still applies). Floor 40 hid ~74%
# of post-boost actives while non-crypto kept stricter NC raw>=55 + trust rules.
ACTIVE_DISPLAY_CRYPTO_MIN_RAW_SCORE = 30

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
    # 2026-04-01: Degraded strategy inverses (0% WR originals)
    "inverse_quan_engine_scalp",
    "inverse_binance_smart_money",
    "inverse_cci_reversal_scout",
    "inverse_macd_momentum",
    "inverse_gainer_compression_relaxed",
    "inverse_mean_reversion_bb",
}

# SHORT strategy exemptions - these have proven profitable SHORT performance
# Based on analysis: 13 strategies with WR >= 50% and positive avg PnL
# See: analyze_short_strategies.py
PROFITABLE_SHORT_STRATEGIES = {
    "tsmom_strategy",  # 2026-04-05: KITE SHORT won on ALL 5 TV books (+2.24 to +8.6%).
    "tsmom_volscaled",  # Leveraged-inverse-alt SHORTs during weak-alt regime. Live-validated.
    "funding_momentum",  # 60.4% WR, +0.12% avg PnL, 106 trades
    # REMOVED: rolling 7d WR collapsed vs baseline on audit — no SHORT exemption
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

# Rolling 7d vs prior window: audit performance_alerts REDUCE strategies — extra sort penalty.
# Keys are canonical strategy names; lookup uses .lower(). See also performance_alerts suppression.
ROLLING_7D_DEGRADATION_STRATEGY_PENALTIES = {
    "crypto_bayesian_regime_transition_momentum_v1": -28,
    "ml_crypto_predictor": -28,
    "crypto_adx_pullback_trendresume_v1": -28,
    "enhanced_ml_a_xgboost": -32,
    "extreme fear contrarian buy": -28,
}
_ROLLING_7D_DEGRADE_LOWER = {
    k.lower(): v for k, v in ROLLING_7D_DEGRADATION_STRATEGY_PENALTIES.items()
}

# Per-symbol strategy blocks: specific (strategy, symbol) pairs with proven 0% WR
# Data: quan_engine_scalp on MATICUSDT = 0 wins / 239 losses = -35.85% PnL
BLOCKED_STRATEGY_SYMBOL_PAIRS = {
    ("quan_engine_scalp", "MATICUSDT"),  # 0/239 WR, -35.85% PnL
    ("quan_engine_scalp", "ADAUSDT"),  # 0/7 WR, -4.19% PnL
    ("quan_engine_scalp", "ICPUSDT"),  # 4/37 WR (10.8%), -16.40% PnL
    ("quan_engine_scalp", "SOLUSDT"),  # 3/20 WR (15%), -8.02% PnL
    # 2026-04-05 claude-bus-setup (bus task 3): enhanced_ml_A_xgboost per-symbol
    # audit on 104 closed picks. Strategy overall 32.7%WR PF=0.73. Winners kept
    # (SEI 100%, CHZ 86%, JTO 57%, ETC 100% — mutate-before-kill policy).
    # These specific symbol-pairs have proven 0-33% WR + negative PnL: hard-block.
    (
        "enhanced_ml_A_xgboost",
        "TRXUSDT",
    ),  # 0/38 WR, -76% PnL (worst) — already -20 penalty, now hard-block
    ("enhanced_ml_A_xgboost", "FILUSDT"),  # 2/9 WR (22%), -8% PnL
    ("enhanced_ml_A_xgboost", "TIAUSDT"),  # 0/3 WR, -6% PnL
    ("enhanced_ml_A_xgboost", "FETUSDT"),  # 0/2 WR, -4% PnL
    ("enhanced_ml_A_xgboost", "SOLUSDT"),  # 0/2 WR, -4% PnL
    ("enhanced_ml_A_xgboost", "WLDUSDT"),  # 1/3 WR (33%), -1% PnL
    # 2026-04-05 claude-bus-setup: REHAB BLOCKS (un-killed strategies, bad symbol pairs)
    # MeanReversionBB re-activated (77.8% WR overall, PF=4.17). Single blocker:
    ("MeanReversionBB", "LINK-USD"),  # 1/3 WR (33%), -2.3% PnL — only loser
    # claude_ml_moderate_mut re-activated (52% WR overall, 2 qualifying symbols).
    # Losers:
    ("claude_ml_moderate_mut", "IMXUSDT"),  # 1/7 WR (12%), -10.1% PnL — worst
    ("claude_ml_moderate_mut", "TIAUSDT"),  # 0/3 WR, -4.2% PnL
}

# Symbols with known data quality issues (token redenomination, bad price feeds)
# MERGED into BLOCKED_SYMBOLS above (line ~251) — do NOT redefine here.
# "KATUSDT" and "TRXUSDT" are now in the main BLOCKED_SYMBOLS set.

# PnL sanity bounds — if computed PnL is outside these bounds and entry/live math
# disagrees, the pick has a data quality issue and should be flagged.
PNL_SANITY_MAX = 200.0  # No single pick should show >200% PnL
PNL_SANITY_MIN = -50.0  # No active pick should be beyond -50% without SL firing

# Asset-aware blocks for systems/strategies that are dragging down low-WR
# non-crypto books. Keep this narrow so verified PM/pro-trader sources still flow.
BLOCKED_ASSET_SOURCE_PAIRS = {
    ("FOREX", "signal_validation"),
    # ("EQUITY", "stocks_competition"),  # UNBLOCKED 2026-04-04: stocks WR 48.3%, block was overkill
}

BLOCKED_ASSET_STRATEGY_PAIRS = {
    ("FOREX", "MomentumEMA"),
    ("FOREX", "volume_spike_breakout"),
    ("FOREX", "myfxbook_retail_contrarian"),
    ("EQUITY", "ML Ranker"),
}


def _non_crypto_active_raw_score_bypass(pick: Dict[str, Any]) -> bool:
    """Strong audited history can justify surfacing a low raw dashboard score."""
    ac = str(pick.get("asset_class", "CRYPTO")).upper()
    n = _int(pick.get("history_trades", 0))
    if ac in _NON_CRYPTO_AC:
        if n < 15:
            return False
        if _ratio(pick.get("history_wr_bayes", 0)) >= 0.55:
            return True
        if _ratio(pick.get("history_wr", 0)) >= 0.55:
            return True
        return False
    if n < 30:
        return False
    if _ratio(pick.get("history_wr_bayes", 0)) >= 0.88:
        return True
    if _ratio(pick.get("history_wr", 0)) >= 0.88 and n >= 40:
        return True
    return False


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


def _effective_forward_wr_ratio(pick: Dict[str, Any]) -> float:
    """Return the strongest available forward win rate as a 0-1 ratio."""
    return max(
        _ratio(pick.get("strat_fwd_wr")),
        _ratio(pick.get("strategy_fwd_wr")),
        _ratio(pick.get("forward_wr")),
        _ratio(pick.get("history_wr")),
        _ratio(pick.get("history_wr_bayes")),
    )


def _effective_forward_trades(pick: Dict[str, Any]) -> int:
    """Return the strongest available forward trade sample size."""
    return max(
        _int(pick.get("strat_fwd_trades")),
        _int(pick.get("strategy_fwd_trades")),
        _int(pick.get("forward_trades")),
        _int(pick.get("history_trades")),
    )


def _is_consensus_pick(pick: Dict[str, Any]) -> bool:
    """Return True for consensus/super-signal style picks."""
    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()
    return (
        "consensus" in strategy
        or strategy.startswith("super signal")
        or source == "super_signals"
    )


def _trade_bias(pick: Dict[str, Any]) -> str:
    """Return BUY/SELL based on the pick direction."""
    direction = str(pick.get("direction", pick.get("signal_type", "")) or "").upper()
    if direction in ("LONG", "BUY"):
        return "BUY"
    if direction in ("SHORT", "SELL"):
        return "SELL"
    return ""


def _technical_alignment_bucket(pick: Dict[str, Any]) -> str:
    """
    Return a direction-aware technical-alignment bucket.

    Values:
      full_support, strong_support, weak_support, no_support,
      strong_opposition, weak_opposition, unknown
    """
    expected_bias = _trade_bias(pick)
    if not expected_bias:
        return "unknown"

    tech_align = str(pick.get("technical_alignment_str", "") or "").upper().strip()
    match = _TECH_ALIGN_RE.search(tech_align)
    if match:
        aligned = _int(match.group("aligned"))
        reported_total = max(_int(match.group("total")), aligned)
        reported_bias = match.group("bias").upper()
        if reported_bias != expected_bias:
            if aligned >= 2:
                return "strong_opposition"
            if aligned == 1:
                return "weak_opposition"
            return "unknown"
        if aligned >= 3:
            return "full_support"
        if aligned >= 2:
            return "strong_support"
        if aligned == 1:
            return "weak_support"
        if reported_total > 0:
            return "no_support"
        return "unknown"

    buy_tfs = _int(pick.get("technical_buy_tfs", 0))
    sell_tfs = _int(pick.get("technical_sell_tfs", 0))
    supporting = buy_tfs if expected_bias == "BUY" else sell_tfs
    opposing = sell_tfs if expected_bias == "BUY" else buy_tfs
    total = max(supporting + opposing, supporting, opposing)

    if opposing >= 2:
        return "strong_opposition"
    if opposing == 1 and total >= 2 and supporting == 0:
        return "weak_opposition"
    if supporting >= 3:
        return "full_support"
    if supporting >= 2:
        return "strong_support"
    if supporting == 1:
        return "weak_support"
    if total > 0:
        return "no_support"
    return "unknown"


def _wf_verdict(pick: Dict[str, Any]) -> str:
    """Return normalized walk-forward verdict."""
    return str(pick.get("wf_verdict", "") or "").upper().strip()


def _has_direction_conflict(pick: Dict[str, Any]) -> bool:
    """Return True when the symbol has live opposite-direction picks."""
    return bool(pick.get("_direction_conflict") or pick.get("has_conflict"))


def _has_valid_trade_geometry(pick: Dict[str, Any]) -> bool:
    """Return True when entry/TP/SL form a valid directional trade."""
    asset_class = str(pick.get("asset_class", "CRYPTO") or "CRYPTO").upper()
    if asset_class != "CRYPTO":
        return True

    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()
    if source in {
        "prediction_market_consensus",
        "pm_kalshi_signals",
        "pm_whale_signals",
        "polymarket_signals",
    } or strategy.startswith("copy_pm_"):
        return True

    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    # Only reject if entry price is missing — TP/SL may not be populated yet
    if entry <= 0:
        return False
    # If TP and SL are both present, check directional consistency
    if tp > 0 and sl > 0:
        direction = str(
            pick.get("direction", pick.get("signal_type", "LONG")) or ""
        ).upper()
        if direction in ("LONG", "BUY"):
            return tp > entry > sl
        if direction in ("SHORT", "SELL"):
            return tp < entry < sl
        return False
    # If TP/SL missing, allow through — many valid picks lack TP/SL at emission time
    return True


def _trade_rr(pick: Dict[str, Any]) -> float:
    """Return normalized risk/reward for the pick."""
    rr = _float(pick.get("rr_ratio", 0))
    if rr > 0:
        return rr

    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    if entry <= 0 or tp <= 0 or sl <= 0 or entry == sl:
        return 0.0

    direction = str(
        pick.get("direction", pick.get("signal_type", "LONG")) or ""
    ).upper()
    if direction in ("LONG", "BUY"):
        return (tp - entry) / (entry - sl) if tp > entry > sl else 0.0
    if direction in ("SHORT", "SELL"):
        return (entry - tp) / (sl - entry) if tp < entry < sl else 0.0
    return 0.0


def _extract_final_score(pick: Dict[str, Any]) -> tuple[float, bool]:
    """Return (score_value, has_explicit_score_field).

    has_explicit_score_field=False means the pick has no meaningful score yet
    and _apply_score_penalties will apply the baseline of 50.
    Treat score=0 as 'unscored' — upstream scanners emit 0 as a sentinel for
    'not yet scored', not as a legitimate quality signal of zero.
    """
    # Prefer the final post-penalty score, then fall back through scoring fields
    for key in ("score", "elite_score", "smart_score", "ml_score"):
        raw = pick.get(key)
        if raw not in (None, ""):
            val = _float(raw)
            if val > 0:  # treat 0 as unscored (scanners emit 0 as sentinel)
                return val, True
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
        if "T" in timestamp_str:
            dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        else:
            # Try common formats
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]:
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
    if strategy.lower() in _KILLED_STRATEGIES_LOWER:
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


def _has_source_provenance(pick: Dict[str, Any]) -> bool:
    """Return True when a pick has an explicit, non-placeholder source."""
    source = (
        str(pick.get("source_system", pick.get("source", "")) or "").strip().lower()
    )
    return bool(source and source not in {"unknown", "none", "null", "nan"})


def _has_strong_audited_pm_history(pick: Dict[str, Any]) -> bool:
    """
    Allow audited PM consensus rows to survive a strict score floor if the
    attached history is both strong and multi-source.
    """
    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()
    if (
        source != "prediction_market_consensus"
        and strategy != "prediction_market_consensus"
    ):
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


def _apply_score_penalties(pick: Dict[str, Any]) -> None:
    """
    Apply score penalties/bonuses to a pick based on quality signals.

    Philosophy: ALL picks reach the dashboard. Quality signals adjust the
    score so weaker picks sort lower rather than being hidden entirely.
    Penalties are stored in pick["_penalties"] for transparency.
    """
    # Idempotency guard: passes_active_gate and passes_smart_gate both call this
    # function. The second call would re-apply all penalties to the already-penalized
    # score, causing picks to be double-penalized into the floor (e.g. 50->36->7).
    if pick.get("_penalties") is not None:
        return  # Already scored — skip second application

    penalties = []
    score, has_score = _extract_final_score(pick)
    if not has_score:
        score = 50.0  # Default baseline for unscored picks

    strategy = pick.get("strategy", "")

    # quan_engine SCALP — ~21% WR on large n; single -25 (not killed -40, not hard-blocked)
    _strat_l0 = str(strategy or "").lower()
    _src_l0 = str(pick.get("source_system", pick.get("source", "")) or "").lower()
    _mode_l0 = str(pick.get("mode", "") or "").upper()
    if _strat_l0 == "quan_engine_scalp" or (_src_l0 == "quan_engine" and _mode_l0 == "SCALP"):
        score -= 25
        penalties.append("quan_engine_scalp:-25")

    # Rehab child strategies (parent_* + rsi2/confluence/mtf/regime/...) — mutate-before-kill path
    if _is_rehab_variant_strategy(strategy):
        score += 8
        penalties.append("rehab_variant_confluence:+8")

    # DSR (Deflated Sharpe Ratio) — Harvey-Liu multiple-testing correction.
    # 25/52 strategies survive DSR; 27 are statistical noise destroying aggregate Sharpe.
    # VALIDATED: +8 bonus, NOISE: -15 penalty, UNSCORED: neutral (fail-open).
    _dsr_delta, _dsr_reason = _get_dsr_score_adjustment(strategy)
    if _dsr_delta != 0:
        score += _dsr_delta
        penalties.append(_dsr_reason)

    # Anti-Overfit Gate — 8-check walk-forward validation (fail-closed).
    # Unvalidated strategies get -20 penalty. Gold standard (DSR+FDR) get +5 bonus.
    # Keeps unvalidated picks in Active Picks (visible, scored low) but blocks Smart.
    _aof_delta, _aof_reason = _get_anti_overfit_score_adjustment(strategy)
    if _aof_delta != 0:
        score += _aof_delta
        penalties.append(_aof_reason)

    # BLOCKED SYMBOLS — phantom/delisted symbols that generate 0% WR trades
    _symbol = str(pick.get("symbol", "") or "").upper()
    if _symbol in BLOCKED_SYMBOLS:
        score -= 50
        penalties.append(f"blocked_symbol({_symbol}):-50")

    # BLOCKED ASSET CLASSES — temporarily disable entire classes with systemic issues
    _asset_class = str(pick.get("asset_class", "CRYPTO") or "CRYPTO").upper()
    if _asset_class in BLOCKED_ASSET_CLASSES:
        score -= 60
        penalties.append(f"blocked_asset_class({_asset_class}):-60")

    # CONFIDENCE TRAP — DATA 2026-04-03 (1952 closed picks):
    #   conf >= 0.65 AND elite_score < 40 = 581 trades at 9% WR
    #   These are high-confidence picks from low-quality strategies — deadly combo
    #   RECALIBRATED 2026-04-05: Reduced from -25 to -18 for 0.90-0.95 bucket
    _elite = _float(pick.get("elite_score", 0))
    _conf_raw = _float(pick.get("confidence", 0))
    if _conf_raw >= 0.65 and 0 < _elite < 40:
        # Tiered penalty based on confidence level
        if _conf_raw >= 0.90:
            score -= 18  # Reduced from -25: worst bucket is 0.90-0.95 (36% WR)
            penalties.append(
                f"confidence_trap(conf={_conf_raw:.2f},elite={_elite:.0f}):-18"
            )
        else:
            score -= 15
            penalties.append(
                f"confidence_trap(conf={_conf_raw:.2f},elite={_elite:.0f}):-15"
            )

    # Killed strategies get heavy penalty but still show (so user sees them flagged)
    if strategy.lower() in _KILLED_STRATEGIES_LOWER:
        score -= 40
        penalties.append("killed_strategy:-40")

    # ── MULTI-LEVEL KILL SWITCH PENALTIES ──
    # Applied from cached kill switch status (computed once per scoring run).
    _ks = _kill_switch_cache
    if _ks:
        _strat_lower_ks = strategy.lower()
        _sym_upper_ks = str(pick.get("symbol", "") or "").upper().strip()
        _src_lower_ks = (
            str(pick.get("source_system", pick.get("source", "")) or "").lower().strip()
        )

        # Per-strategy AUTO_KILL: -50 penalty
        if _ks.get("strategies", {}).get(_strat_lower_ks) == KILL_STATUS_AUTO_KILL:
            score -= 50
            penalties.append(f"kill_switch_AUTO_KILL({_strat_lower_ks[:25]}):-50")

        # Per-symbol SYMBOL_PAUSE: -30 penalty (only if pause still active)
        _sym_info = _ks.get("symbols", {}).get(_sym_upper_ks)
        if _sym_info and _sym_info.get("status") == KILL_STATUS_SYMBOL_PAUSE:
            try:
                _paused_until = datetime.fromisoformat(
                    _sym_info["paused_until"].replace("Z", "+00:00")
                )
                if datetime.now(timezone.utc) < _paused_until:
                    score -= 30
                    penalties.append(f"kill_switch_SYMBOL_PAUSE({_sym_upper_ks}):-30")
            except (ValueError, TypeError, KeyError):
                score -= 30
                penalties.append(f"kill_switch_SYMBOL_PAUSE({_sym_upper_ks}):-30")

        # Per-source SOURCE_PROBATION: -20 penalty
        if _ks.get("sources", {}).get(_src_lower_ks) == KILL_STATUS_SOURCE_PROBATION:
            score -= 20
            penalties.append(f"kill_switch_SOURCE_PROBATION({_src_lower_ks[:25]}):-20")

    # 2026-04-05: TOXIC COMBO blocks from antigrav-independent-review findings.
    # These strategy+direction combos have confirmed 0-17% WR with negative avg PnL:
    # - tsmom_volscaled+SHORT: 0% WR, -1.43% avg
    # - rocket_scanner+SHORT: 0% WR, -0.77% avg
    # - enhanced_ml_A_xgboost+LONG: 17% WR, -0.48% avg
    _strat_low = strategy.lower()
    _dir_up = (pick.get("direction") or pick.get("signal_type") or "").upper()
    _toxic = False
    if "tsmom_volscaled" in _strat_low and _dir_up in ("SHORT", "SELL"):
        _toxic = True
    elif "rocket_scanner" in _strat_low and _dir_up in ("SHORT", "SELL"):
        _toxic = True
    elif "enhanced_ml_a_xgboost" in _strat_low and _dir_up in ("LONG", "BUY"):
        _toxic = True
    if _toxic:
        score -= 25
        penalties.append(f"toxic_combo({_strat_low[:20]}/{_dir_up}):-25")

    # 2026-04-05: MASTERED PAIR boosts - strategy+symbol combos with 100% WR.
    # Per antigrav-independent-review: claude_gainer_st has mastered ARB/DOT/SOL/BNB/SUI/DOGE/ADA.
    # Also quan_engine+ETCUSDT, kimi+AVAXUSDT.
    _sym_up = str(pick.get("symbol", "") or "").upper()
    _mastered_pairs = {
        ("claude_gainer_st", "ARBUSDT"),
        ("claude_gainer_st", "DOTUSDT"),
        ("claude_gainer_st", "SOLUSDT"),
        ("claude_gainer_st", "BNBUSDT"),
        ("claude_gainer_st", "SUIUSDT"),
        ("claude_gainer_st", "DOGEUSDT"),
        ("claude_gainer_st", "ADAUSDT"),
        ("quan_engine", "ETCUSDT"),
        ("kimi_riseoftheclaw", "AVAXUSDT"),
    }
    for _ms, _msym in _mastered_pairs:
        if _ms in _strat_low and _sym_up.startswith(_msym):
            score += 10
            penalties.append(f"mastered_pair({_ms[:12]}+{_msym[:8]}):+10")
            break

    # 2026-04-05: SHARP TOOLS EDGE MAP - st_fear_greed_contrarian CROWN JEWEL.
    # Validated on 525 closed picks, overall 61.9% WR. Per-symbol LONG verified:
    # LTC 96% (n=25), BNB 93% (n=28), TRX 85% (n=13), XRP 82% (n=34), DOT 77% (n=35), LINK 75% (n=12).
    # Boost is LARGER than mastered_pair because WR>75% on all 6 pairs.
    _sharp_fear_greed = {
        "LTCUSDT",
        "BNBUSDT",
        "TRXUSDT",
        "XRPUSDT",
        "DOTUSDT",
        "LINKUSDT",
    }
    if (
        "fear_greed" in _strat_low
        and _dir_up in ("LONG", "BUY")
        and any(_sym_up.startswith(s) for s in _sharp_fear_greed)
    ):
        score += 12
        penalties.append(f"sharp_fear_greed+{_sym_up[:8]}:+12")

    # 2026-04-05: QUALITY FILTER BOOSTS (user-verified asset-class edges).
    # CRYPTO filter: trust>=3.5 AND strat_fwd_wr>=50% -> 60.3% WR (+16.8pp, n=2881)
    # EQUITY filter: strat_fwd_wr>=60% AND strat_fwd_pf>=1.5 -> 65% WR (+31.3pp, n=531)
    _ac_quality = str(pick.get("asset_class", "") or "").upper()
    _trust_val = _float(pick.get("trust_score") or 0)
    _sfwd_wr = _float(pick.get("strat_fwd_wr") or 0)
    if _sfwd_wr > 1.5:
        _sfwd_wr = _sfwd_wr / 100.0
    _sfwd_pf = _float(pick.get("strat_fwd_pf") or 0)
    if _ac_quality == "CRYPTO" and _trust_val >= 3.5 and _sfwd_wr >= 0.50:
        score += 7
        penalties.append(f"crypto_quality_filter(tr>=3.5,wr>=50):+7")
    elif _ac_quality in _EQUITY_LIKE_AC and _sfwd_wr >= 0.60 and _sfwd_pf >= 1.5:
        score += 10
        penalties.append(f"equity_quality_filter(wr>=60,pf>=1.5):+10")

    # 2026-04-05: Asset-class-specific rr_ratio gating (from factor deep-dive).
    # CRYPTO: rr_ratio>=2.0 -> 68.4% WR n=177 vs 43% baseline (massive edge cliff).
    # EQUITY: rr_ratio INVERTS - tight 1.6-1.9 is optimal, >2.0 drops WR to 24%.
    _rr = _float(pick.get("rr_ratio") or 0)
    if _ac_quality == "CRYPTO" and _rr >= 2.0:
        score += 8
        penalties.append(f"crypto_rr_sweetspot(rr={_rr:.1f}):+8")
    elif _ac_quality in _EQUITY_LIKE_AC and 1.6 <= _rr <= 1.9:
        score += 6
        penalties.append(f"equity_rr_sweetspot(rr={_rr:.1f}):+6")
    elif _ac_quality in _EQUITY_LIKE_AC and _rr > 2.0:
        score -= 5
        penalties.append(f"equity_rr_inverted(rr={_rr:.1f}):-5")

    # 2026-04-05: EQUITY tp_dist_pct>8% HARD BLOCK - 18% WR, -3.4% avg PnL n=89.
    # Greedy TPs are disaster on equities (factor deep-dive P3).
    _tp_dist = _float(pick.get("tp_dist_pct") or 0)
    if _tp_dist > 1.5:  # could be stored as 8.0 or 0.08
        _tp_dist = _tp_dist / 100.0
    if _ac_quality in _EQUITY_LIKE_AC and _tp_dist > 0.08:
        score -= 20
        penalties.append(f"equity_greedy_tp(tp_dist={_tp_dist * 100:.1f}pct):-20")

    # 2026-04-05: CRYPTO wf_p_value<0.01 - strongest statistical filter.
    # 63.2% WR n=552 vs 36% at p>0.224 (from factor deep-dive P4).
    _wf_p = _float(pick.get("wf_p_value") or 0)
    if _ac_quality == "CRYPTO" and 0 < _wf_p < 0.01:
        score += 8
        penalties.append(f"crypto_wf_significant(p={_wf_p:.4f}):+8")

    # 15m anti-predictive models
    if _is_15m_model(strategy) and not is_profitable_short_strategy(pick):
        score -= 30
        penalties.append("15m_model:-30")

    # Missing entry price / TP/SL — less actionable
    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    if entry <= 0:
        score -= 10
        penalties.append("no_entry:-10")
    if tp <= 0 or sl <= 0:
        score -= 10
        penalties.append("no_tp_sl:-10")
    if not _has_valid_trade_geometry(pick):
        score -= 35
        penalties.append("invalid_trade_geometry:-35")

    # R:R scoring — RECALIBRATED 2026-04-07 from 3500 dashboard closed picks:
    #   R:R < 1.0  = 25.0% WR (n=16)   — too tight, always hits SL
    #   R:R 1.0-1.2 = 45.2% WR (n=199) — marginal
    #   R:R 1.2-1.5 = 46.8% WR (n=509) — decent
    #   R:R 1.5-2.0 = 43.7% WR (n=1821) — break-even (largest bucket)
    #   R:R 2.0-2.5 = 52.0% WR (n=860) — BEST BUCKET (+0.259% avg)
    #   R:R 2.5+    = 17.9% WR (n=95)  — death zone, TP never hits
    # Previous calibration from 1868-pick sample was wrong: 1.0-1.5 is NOT best.
    # The 2.0-2.5 sweet spot makes sense: enough room for TP to hit, not too greedy.
    rr = _trade_rr(pick)
    if 0 < rr < 1.0:
        score -= 8
        penalties.append(f"rr_too_tight({rr:.1f}):-8")
    elif 1.0 <= rr < 1.5:
        score += 3
        penalties.append(f"rr_marginal({rr:.1f}):+3")
    elif 1.5 <= rr < 2.0:
        score += 5
        penalties.append(f"rr_decent({rr:.1f}):+5")
    elif 2.0 <= rr <= 2.5:
        # BEST bucket: 52.0% WR, +0.259% avg on 860 trades
        score += 10
        penalties.append(f"rr_sweet_spot({rr:.1f}):+10")
    elif 2.5 < rr <= 3.5:
        score -= 5
        penalties.append(f"rr_wide({rr:.1f}):-5")
    elif rr > 3.5:
        score -= 10
        penalties.append(f"rr_overwide({rr:.1f}):-10")

    # Confidence — RECALIBRATED 2026-04-05 on 3500 closed picks (bus task 2):
    #   <0.60 = 42.7% WR (n=911), 0.60-0.64 = 37.9% WR (DANGER, n=663),
    #   0.65-0.69 = 45.8% WR (n=411), 0.70-0.74 = 49.5% WR (n=276),
    #   0.75-0.79 = 58.8% WR (SWEET SPOT, n=974, +337% totalPnL),
    #   0.80-0.84 = 61.1% WR (PEAK, n=54, +1.70% avgPnL),
    #   0.85-0.89 = 50.0% WR (n=36), 0.90-0.94 = 36.1% WR (DANGER, -2.60% avgPnL),
    #   0.95-1.00 = 43.6% WR (n=78, -1.25% avgPnL).
    # Previous 2026-04-03 claim (87.4% sweet spot, 22.2% overconf) was from n=1000
    # older sample — revised down but pattern holds: 0.75-0.84 is best, 0.90+ worst.
    conf = _float(pick.get("confidence", 0))
    if conf >= 0.95:
        # 43.6% WR but -1.25% avgPnL = still losing money
        score -= 12
        penalties.append(f"conf_extreme_overconfident({conf:.2f}):-12")
    elif 0.90 <= conf < 0.95:
        # 36.1% WR, -2.60% avgPnL = WORST avg PnL bucket
        score -= 18
        penalties.append(f"conf_overconfident({conf:.2f}):-18")
    elif 0.85 <= conf < 0.90:
        # 2026-04-06: CHANGED from +2 to -5. Score Calibration Audit shows
        # conf>0.85 overall trends to overconfidence (47-51% WR declining).
        # 50% WR here is below the 0.75-0.84 sweet spot — slight penalty.
        score -= 5
        penalties.append(f"conf_overconfidence_onset({conf:.2f}):-5")
    elif 0.80 <= conf < 0.85:
        # 61.1% WR, +1.70% avgPnL = PEAK (small n=54, moderate bonus)
        score += 10
        penalties.append(f"conf_peak({conf:.2f}):+10")
    elif 0.75 <= conf < 0.80:
        # 58.8% WR, +0.35% avgPnL = SWEET SPOT (large n=974)
        score += 12
        penalties.append(f"conf_sweet_spot({conf:.2f}):+12")
    elif 0.70 <= conf < 0.75:
        # 49.5% WR = break-even
        score += 3
        penalties.append(f"conf_good({conf:.2f}):+3")
    elif 0.65 <= conf < 0.70:
        # 45.8% WR
        score -= 3
        penalties.append(f"conf_below_avg({conf:.2f}):-3")
    elif 0.60 <= conf < 0.65:
        # 37.9% WR, ~flat avgPnL = DANGER ZONE
        score -= 10
        penalties.append(f"conf_danger_zone({conf:.2f}):-10")
    elif conf < 0.60:
        # 42.7% WR, ~flat avgPnL
        score -= 3
        penalties.append(f"conf_low({conf:.2f}):-3")

    # 2026-04-06: ELITE SCORE OVERCONFIDENCE CAP (ChatGPT verified)
    # elite 71-80 = 60.8% WR (BEST bucket), elite 91-100 = 46.2% WR
    # Scores above 80 correlate with WORSE outcomes — overconfidence effect.
    _elite_sc = _float(pick.get("elite_score") or 0)
    if _elite_sc > 90:
        score -= 8
        penalties.append(f"elite_overconfidence({_elite_sc:.0f}):-8")
    elif _elite_sc > 80:
        score -= 4
        penalties.append(f"elite_high_cap({_elite_sc:.0f}):-4")

    edge_wr = _effective_forward_wr_ratio(pick)
    edge_trades = _effective_forward_trades(pick)
    if conf > SMART_PICKS_MAX_CONFIDENCE:
        if edge_trades == 0 and not _is_verified_pm_or_copy_pick(pick):
            score -= 30
            penalties.append(f"overconfident_no_history({conf:.2f}):-30")
        elif edge_trades >= 10 and edge_wr >= 0.60:
            penalties.append(f"overconfident_but_proven({conf:.2f}):+0")
        else:
            score -= 12
            penalties.append(f"overconfident_unproven({conf:.2f}):-12")

    # Technical alignment must be evaluated against trade direction.
    # 2026-04-06 RECALIBRATED (Score Calibration Audit, 3500 picks):
    # technical_alignment r=-0.014 (noise). Picks with heavy penalty (n=680)
    # have WR=50.7%, BETTER than neutral (42.0%). Opposition penalties were
    # destroying winning contrarian picks. Reduced all penalties significantly.
    tech_bucket = _technical_alignment_bucket(pick)
    if tech_bucket == "full_support":
        score += 8
        penalties.append("tech_full_support:+8")
    elif tech_bucket == "strong_support":
        score += 4
        penalties.append("tech_strong_support:+4")
    elif tech_bucket == "weak_support":
        score -= 1
        penalties.append("tech_weak_support:-1")
    elif tech_bucket == "no_support":
        score -= 3
        penalties.append("tech_no_support:-3")
    elif tech_bucket == "weak_opposition":
        score -= 3
        penalties.append("tech_weak_opposition:-3")
    elif tech_bucket == "strong_opposition":
        # Was -12 but picks getting this penalty WIN 50.7% — barely penalize
        score -= 4
        penalties.append("tech_strong_opposition:-4")

    wf_verdict = _wf_verdict(pick)
    # 2026-04-05: Rebalanced from 3500-pick forensic. wf_verdict is STRONGEST
    # discrete signal (Spearman -0.132 on p_value, r=+0.173 on forward_wr).
    # Data: ELITE=94% WR (n=16), STRONG=77% WR (n=64), VIABLE=56% WR (n=1132),
    # FAILING=39% WR (n=1736). Previous lumped ELITE+STRONG at +8 underweighted ELITE.
    if wf_verdict == "ELITE":
        score += 18  # 94% WR - preserve the 48pp edge over baseline
        penalties.append("wf_elite:+18")
    elif wf_verdict == "STRONG":
        score += 12  # 77% WR - 31pp edge
        penalties.append("wf_strong:+12")
    elif wf_verdict == "VIABLE":
        score += 4  # 56% WR - 10pp edge
        penalties.append("wf_viable:+4")
    elif wf_verdict in {"DECAYING", "WEAK", "WARNING"}:
        score -= 10
        penalties.append(f"wf_{wf_verdict.lower()}:-10")
    elif wf_verdict in {"FAILING", "REJECTED", "BROKEN"}:
        score -= 20
        penalties.append(f"wf_{wf_verdict.lower()}:-20")

    # 2026-04-06: direction_conflict REDUCED from -12 to -4.
    # Closed-pick data (n=1150): has_conflict=true WR=49.3% vs baseline 41.7%.
    # Conflicts are slightly POSITIVE, not negative. The old -12 was destroying
    # valid picks where multiple strategies disagreed on direction (which is
    # actually a sign of market uncertainty, not bad picks).
    if _has_direction_conflict(pick):
        score -= 4
        penalties.append("direction_conflict:-4")

    # Only trust the kill flag when other live evidence also looks bad.
    if pick.get("_killed_strategy") and wf_verdict in {"FAILING", "REJECTED", "BROKEN"}:
        score -= 10
        penalties.append("corroborated_killed_strategy:-10")

    # Health at entry: panic = 24% WR (889 trades), caution = 60% WR
    # v101: -8 was too soft — panic picks lose 76% of the time
    health = str(pick.get("health_at_entry", "") or "").lower()
    if health == "panic":
        score -= 30
        penalties.append("health_panic:-30")
    elif health == "caution":
        score += 5
        penalties.append("health_caution:+5")

    # Volume ratio: 1.5-2.0x is the only profitable bucket; spikes >2x are bad
    vol_ratio = _float(pick.get("volume_ratio", 0))
    if 1.5 <= vol_ratio <= 2.0:
        score += 5
        penalties.append(f"vol_sweetspot({vol_ratio:.1f}):+5")
    elif vol_ratio > 3.0:
        score -= 5
        penalties.append(f"vol_spike({vol_ratio:.1f}):-5")

    # Age penalty — DATA CORRECTED 2026-04-01:
    # Portfolio A lesson: stale picks LOSE. ADAUSDT SHORT from 12h+ old data hit SL.
    # Fresh picks (<6h) are dramatically better than stale ones.
    # Aggressive age penalty for crypto — prices move fast.
    created = (
        pick.get("created_at") or pick.get("timestamp") or pick.get("generated_at")
    )
    if created:
        age_hours = _calculate_age_hours(created)
        asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
        if asset_class in _NON_CRYPTO_AGE_SOFT:
            max_age = NON_CRYPTO_MAX_AGE_HOURS
            if age_hours > max_age:
                score -= 25
                penalties.append(f"stale({age_hours:.0f}h):-25")
            elif age_hours > max_age * 0.75:
                score -= 10
                penalties.append(f"aging({age_hours:.0f}h):-10")
        else:
            # Crypto: much more aggressive age penalty
            if age_hours > 48:
                score -= 35
                penalties.append(f"crypto_very_stale({age_hours:.0f}h):-35")
            elif age_hours > 24:
                score -= 25
                penalties.append(f"crypto_stale({age_hours:.0f}h):-25")
            elif age_hours > 12:
                score -= 15
                penalties.append(f"crypto_aging({age_hours:.0f}h):-15")
            elif age_hours > 6:
                score -= 8
                penalties.append(f"crypto_warming({age_hours:.0f}h):-8")
            elif age_hours < 2:
                score += 5
                penalties.append(f"crypto_fresh({age_hours:.0f}h):+5")

    # ASSET CLASS TRUST BONUS — DATA 2026-04-04 (attribution_tracker on 1200 closed picks):
    # EQUITY 67.2% WR, FOREX 55.7%, CRYPTO 49.8% — route picks toward proven classes.
    # Corrects under-allocation: 43 active CRYPTO vs 2 EQUITY despite EQUITY PF 2.17.
    _ac_bonus = ASSET_CLASS_BONUSES.get(_asset_class, 0)
    if _ac_bonus != 0:
        score += _ac_bonus
        penalties.append(f"asset_class({_asset_class}):{_ac_bonus:+d}")

    # Copy-trader staleness penalty (2026-04-04 antigrav-dash-integrity P1 request):
    # copy_trader_intel/highscore/clones ingestion dead 7 days (last_signal=2026-03-28).
    # Penalize picks where last_signal_at exceeds 72h threshold.
    _last_signal = pick.get("last_signal_at") or pick.get("last_signal")
    _source_sys = str(pick.get("source_system", pick.get("source", "")) or "").lower()
    if _last_signal and ("copy_trader" in _source_sys or "copytrader" in _source_sys):
        _signal_age_hrs = _calculate_age_hours(_last_signal)
        if _signal_age_hrs > 168:  # 7 days
            score -= 35
            penalties.append(f"copytrader_dead_signal({_signal_age_hrs:.0f}h):-35")
        elif _signal_age_hrs > 72:  # 3 days
            score -= 20
            penalties.append(f"copytrader_stale_signal({_signal_age_hrs:.0f}h):-20")

    # Trust penalties
    trust_label = str(pick.get("trust_label", "") or "").upper()
    if trust_label == "AVOID":
        score -= 20
        penalties.append("trust_AVOID:-20")
    elif trust_label == "LOW":
        score -= 10
        penalties.append("trust_LOW:-10")

    trust_tier = _trust_tier(pick)
    if trust_tier == "BANNED":
        score -= 25
        penalties.append("tier_BANNED:-25")
    elif trust_tier == "AVOID":
        score -= 15
        penalties.append("tier_AVOID:-15")

    # Blocked asset/strategy pairs get penalty
    asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
    source = pick.get("source_system", pick.get("source", ""))
    if (asset_class, str(source)) in BLOCKED_ASSET_SOURCE_PAIRS:
        score -= 20
        penalties.append("blocked_source:-20")
    if (asset_class, str(strategy)) in BLOCKED_ASSET_STRATEGY_PAIRS:
        score -= 20
        penalties.append("blocked_strategy:-20")

    # Concentration penalty
    # 2026-04-05: Exempt per-symbol ensemble stacks from the generic
    # concentration penalty. Strategies like ml_enhanced_APEUSDT_1d_B_ensemble_stack
    # are DESIGNED to be single-symbol by architecture — penalizing them
    # for concentration is triple-counting (they already carry their own
    # strategy_concentration_multiplier=0.25 in source score breakdown).
    _strat_lower = str(strategy or "").lower()
    _is_per_symbol_stack = "_ensemble_stack" in _strat_lower and (
        "ml_enhanced_" in _strat_lower or "per_symbol_" in _strat_lower
    )
    conc_penalty = 0 if _is_per_symbol_stack else _concentration_penalty(pick)
    if conc_penalty > 0:
        score -= conc_penalty
        penalties.append(f"concentration:-{conc_penalty:.0f}")
    elif _is_per_symbol_stack:
        penalties.append("per_symbol_stack_exempt(+0)")

    # ── DATA-DRIVEN SCORING (from closed-pick correlation analysis) ──

    # 1. SOURCE SYSTEM PERFORMANCE (strongest predictor: source determines WR)
    source = str(pick.get("source_system", pick.get("source", "")) or "").lower()
    source_bonus = _SOURCE_SYSTEM_SCORES.get(source, 0)
    # Avoid stacking quan_engine -15 with dedicated quan_engine_scalp -25
    if source == "quan_engine" and (
        str(pick.get("mode", "") or "").upper() == "SCALP"
        or str(pick.get("strategy", "") or "").lower() == "quan_engine_scalp"
    ):
        source_bonus = 0
    if source_bonus > 0:
        score += source_bonus
        penalties.append(f"proven_source({source}):+{source_bonus}")
    elif source_bonus < 0:
        score += source_bonus
        penalties.append(f"weak_source({source}):{source_bonus}")

    # 2. STRATEGY PERFORMANCE (second strongest predictor)
    strategy_l = str(strategy or "").lower()
    strat_bonus = _STRATEGY_SCORES.get(strategy_l, 0)
    if not strat_bonus:
        # Partial match for strategy families
        for pattern, bonus in _STRATEGY_FAMILY_SCORES.items():
            if pattern in strategy_l:
                strat_bonus = bonus
                break
    if strat_bonus > 0:
        score += strat_bonus
        penalties.append(f"proven_strat:+{strat_bonus}")
    elif strat_bonus < 0:
        score += strat_bonus
        penalties.append(f"weak_strat:{strat_bonus}")

    if strategy_l not in _KILLED_STRATEGIES_LOWER:
        _roll_d = _ROLLING_7D_DEGRADE_LOWER.get(strategy_l)
        if _roll_d:
            score += _roll_d
            penalties.append(f"rolling_7d_degrade({_roll_d:+d})")

    # 3. TRUST SCORE — RECALIBRATED 2026-04-06 (Score Calibration Audit, 3500 picks):
    #   Trust 0-2 = 37.4% WR (n=2365), Trust 5-6 = 68.3% WR (n=870),
    #   Trust 7-8 = 71.0% WR (n=31). trust>=5 is the single biggest WR predictor.
    #   Previous: trust 4-5 lumped together at max +10. Split trust 5+ for bigger bonus.
    #   2026-04-07: Trust algorithm is CRYPTO-BIASED (freshness/regime components don't
    #   apply to equities/forex). Proven non-crypto sources with trust_score=3 should not
    #   receive the -15 penalty — skip it for sources with proven non-crypto track records.
    _NC_PROVEN_TRUST_EXEMPT = frozenset({
        "goldmine_stocks", "stocks_competition", "fast_stocks_competition",
        "multi_asset_copytrader", "cta_replicator", "non_crypto_consensus",
        "non_crypto_enhanced", "smart_money", "proven_strategies",
    })
    _pick_ac = str(pick.get("asset_class", "CRYPTO") or "CRYPTO").upper()
    _is_nc_proven = (
        _pick_ac in ("EQUITY", "FOREX", "COMMODITY", "FUTURES", "ETF", "STOCK")
        and source in _NC_PROVEN_TRUST_EXEMPT
    )
    trust_score = _float(pick.get("trust_score", 0))
    if trust_score >= 7:
        score += 18
        penalties.append(f"trust_elite({trust_score:.0f}):+18")
    elif trust_score >= 6:
        score += 15
        penalties.append(f"trust_high({trust_score:.0f}):+15")
    elif trust_score >= 5:
        # 2026-04-06: trust>=5 = 68.3% WR (n=870) — deserves its own tier
        score += 12
        penalties.append(f"trust_strong({trust_score:.0f}):+12")
    elif trust_score >= 4:
        score += 6
        penalties.append(f"trust_mid({trust_score:.0f}):+6")
    elif trust_score > 0:
        if _is_nc_proven:
            # Proven non-crypto source: trust_score=3 reflects crypto-biased algorithm, not real quality.
            # Apply neutral (no bonus/penalty) rather than -15 to prevent double-penalizing good picks.
            penalties.append(f"trust_nc_exempt({trust_score:.0f}):+0")
        else:
            score -= 15
            penalties.append(f"trust_low({trust_score:.0f}):-15")

    # LONG + CONFIDENCE COMBO PENALTIES — DATA 2026-04-03 + codebuff analysis:
    #   LONG + conf 0.80-0.89 = 50% WR (fine, no penalty)
    #   LONG + conf 0.90+ = 19.5% WR (TOXIC — worse than coin flip)
    #   LONG + conf 0.60-0.69 = 31.3% WR on 182 picks (dead zone for LONGs)
    #   LONG + trust 0-3 = 36.2% WR on 506 picks (biggest volume loser)
    direction = str(pick.get("direction", "") or "").upper()
    if direction in ("LONG", "BUY") and conf >= 0.90:
        score -= 10  # 2026-04-06: reduced from -25 to -10; affinity boosts (+20-25) in sec6 were fully cancelled
        penalties.append(f"long_overconf_combo({conf:.2f}):-10")
    elif direction in ("LONG", "BUY") and 0.60 <= conf < 0.70:
        score -= 12
        penalties.append(f"long_deadzone_combo({conf:.2f}):-12")

    # LONG + LOW TRUST combo — 36.2% WR on 506 picks
    if direction in ("LONG", "BUY") and 0 < trust_score <= 3:
        score -= 10
        penalties.append(f"long_low_trust_combo(trust={trust_score:.0f}):-10")

    # 5. SYMBOL+DIRECTION EDGE — DATA 2026-04-03 (1000 closed picks):
    #    Certain symbols have strong directional bias (e.g., LTCUSDT LONG 92% WR,
    #    XMR LONG 0% WR). Apply bonuses/penalties based on proven track record.
    symbol = str(pick.get("symbol", "") or "").upper()
    sym_dir_key = (symbol, direction)
    sym_dir_bonus = SYMBOL_DIRECTION_BONUSES.get(sym_dir_key, 0)
    if sym_dir_bonus != 0:
        score += sym_dir_bonus
        penalties.append(f"sym_dir({symbol}_{direction}):{sym_dir_bonus:+d}")

    # 6. STRATEGY+SYMBOL COMBO EDGE — DATA 2026-04-03:
    #    Some strategies work brilliantly on specific symbols but fail on others.
    strat_sym_key = (strategy, symbol)
    strat_sym_bonus = STRATEGY_SYMBOL_BONUSES.get(strat_sym_key, 0)
    if strat_sym_bonus != 0:
        score += strat_sym_bonus
        penalties.append(f"strat_sym({strategy[:20]}_{symbol}):{strat_sym_bonus:+d}")

    # 6b. DYNAMIC STRATEGY×SYMBOL WR — 2026-04-06 (ChatGPT enhancement)
    # Fills the gap where STRATEGY_SYMBOL_BONUSES only covers ~25 hardcoded pairs.
    # Uses closed_picks.json to compute per-(strategy, symbol) WR dynamically.
    # Only fires if the hardcoded table didn't already score this pair.
    if strat_sym_bonus == 0 and _STRAT_SYM_WR_CACHE:
        _dyn = _STRAT_SYM_WR_CACHE.get(strat_sym_key)
        if _dyn and _dyn["n"] >= 8:
            _dyn_wr = _dyn["wr"]
            _dyn_n = _dyn["n"]
            if _dyn_wr >= 0.85 and _dyn_n >= 15:
                score += 20
                penalties.append(
                    f"dyn_strat_sym_gold({strategy[:15]}×{symbol},wr={_dyn_wr:.0%},n={_dyn_n}):+20"
                )
            elif _dyn_wr >= 0.70 and _dyn_n >= 10:
                score += 12
                penalties.append(
                    f"dyn_strat_sym_strong({strategy[:15]}×{symbol},wr={_dyn_wr:.0%},n={_dyn_n}):+12"
                )
            elif _dyn_wr >= 0.55:
                score += 5
                penalties.append(
                    f"dyn_strat_sym_decent({strategy[:15]}×{symbol},wr={_dyn_wr:.0%},n={_dyn_n}):+5"
                )
            elif _dyn_wr < 0.35:
                score -= 15
                penalties.append(
                    f"dyn_strat_sym_loser({strategy[:15]}×{symbol},wr={_dyn_wr:.0%},n={_dyn_n}):-15"
                )
            elif _dyn_wr < 0.45:
                score -= 8
                penalties.append(
                    f"dyn_strat_sym_weak({strategy[:15]}×{symbol},wr={_dyn_wr:.0%},n={_dyn_n}):-8"
                )

    # 7. REGIME DRIFT DETECTION — DATA 2026-04-04 (regime analysis):
    #    ml_enhanced_stack: BTC 14% WR vs ALT 51% WR (37pp gap) → block BTC
    #    ml_enhanced_lightgbm: LONG 49% vs SHORT 68% (19pp gap) → prefer SHORT
    #    ml_enhanced_lightgbm LONG: 71% → 42% decline (regime ended)
    strat_lower = str(strategy or "").lower()
    if "ml_enhanced_stack" in strat_lower and symbol == "BTCUSDT":
        score -= 25
        penalties.append("ml_stack_btc_regime_broken:-25")
    if "ml_enhanced_lightgbm" in strat_lower and direction in ("LONG", "BUY"):
        score -= 15
        penalties.append("ml_lightgbm_long_degraded:-15")
    if "ml_enhanced_lightgbm" in strat_lower and direction in ("SHORT", "SELL"):
        score += 10
        penalties.append("ml_lightgbm_short_edge:+10")

    # 7a. CONSENSUS PERCENTAGE — DATA 2026-04-03 (2109 closed picks):
    #   consensus_pct < 0.67 = 12.2% WR (589 picks) — death zone
    #   consensus_pct = 1.0 = 32.2% WR — better but still below average
    #   The specific strategy COMBINATION matters more than raw agreement count.
    _consensus_pct = _float(pick.get("consensus_pct", 0))
    if 0 < _consensus_pct < 0.67:
        score -= 10
        penalties.append(f"consensus_death_zone({_consensus_pct:.2f}):-10")

    # 7b. METHOD A GRADE — DATA 2026-04-03 (2109 closed picks):
    #   INVERTED relationship: Grade F = 76.5% WR, Grade D = 45.1%, Grade B = 14.3%
    #   This is because method_a penalizes contrarian strategies which actually win.
    #   Don't use method_a_grade for scoring since it's anti-predictive in this system.
    #   Instead, use method_a_score >= 80 as a positive signal (42.8% WR vs 20.4%)
    _method_a = _float(pick.get("method_a_score", 0))
    if _method_a >= 80:
        score += 8
        penalties.append(f"method_a_strong({_method_a:.0f}):+8")

    # 7c. TOXIC STRATEGY COMBINATIONS — DATA 2026-04-03 (2109 closed picks):
    #   Specific 3-strategy combos have extreme WR. The composition of strategies_agreed
    #   matters more than the count.
    _strats_agreed = str(pick.get("strategies_agreed", "") or "")
    if "proven_propfirm" in _strats_agreed and "proven_triple_ema" in _strats_agreed:
        # This combo = 1.7% WR on 481 picks — toxic
        score -= 15
        penalties.append("toxic_strat_combo(propfirm+triple_ema):-15")
    elif (
        "corr_hma_trend" in _strats_agreed and "fear_greed_contrarian" in _strats_agreed
    ):
        # This combo = 70.6% WR on 34 picks — golden
        score += 10
        penalties.append("golden_strat_combo(hma+fgc):+10")

    # FIX 2026-04-06: Strategy×Symbol affinity boost APPLIED AFTER ALL PENALTIES
    # This prevents penalty stacking from destroying proven high-WR combos
    _strat_lower = str(pick.get("strategy", "") or "").lower()
    _sym_up = str(pick.get("symbol", "") or "").upper()

    # PROVEN HIGH-WR COMBOS from DEFINITIVE_HEDGE_FUND_PIPELINE.md
    # Verified on 3500+ closed trades, 70-100% WR
    AFFINITY_BOOSTS = {
        # ── DECAY PENALTIES (specific key first, before generic overlaps) ──
        # 2026-04-07: rolling 7d WR dropped >20% below baseline — penalize hard
        (
            "keltner_compression_expansion_sol",
            "SOLUSDT",
        ): -18,  # 0% 7d WR vs 60% baseline
        ("bayesian_regime_transition", ""): -15,  # 35% 7d WR vs 55% baseline
        ("vwap_deviation_reversion_xrp", "XRPUSDT"): -15,  # 27% 7d WR vs 41% baseline
        ("rsi_overbought", ""): -14,  # 38% 7d WR vs 78% baseline
        # ── CROWN JEWEL: st_fear_greed_contrarian per-symbol WR ──
        ("fear_greed_contrarian", "DOTUSDT"): 25,  # 97.5% WR / 40 picks
        ("fear_greed_contrarian", "LTCUSDT"): 22,  # 100% WR / 23 picks
        ("fear_greed_contrarian", "XRPUSDT"): 20,  # 90.9% WR / 33 picks
        ("fear_greed_contrarian", "NEARUSDT"): 20,  # 91.7% WR / 12 picks
        ("fear_greed_contrarian", "SUIUSDT"): 22,  # 88.9% WR / 36 picks
        ("fear_greed_contrarian", "LINKUSDT"): 18,  # 100% WR / 9 picks
        ("fear_greed_contrarian", "SOLUSDT"): 16,  # 85.1% WR / 47 picks
        ("fear_greed_contrarian", "BNBUSDT"): 16,  # 92.6% WR / 27 picks
        ("fear_greed_contrarian", "ADAUSDT"): 16,  # 89.5% WR / 19 picks
        ("fear_greed_contrarian", "DOGEUSDT"): 16,  # 100% WR / 11 picks
        ("fear_greed_contrarian", "ATOMUSDT"): 18,  # 100% WR / 11 picks
        ("fear_greed_contrarian", "AVAXUSDT"): 14,  # 80.0% WR / 10 picks
        ("fear_greed_contrarian", "ETHUSDT"): 12,  # 75.0% WR / 8 picks
        ("fear_greed_contrarian", "BTCUSDT"): 12,  # 75.0% WR / 8 picks
        # ── BLUEPRINT Tier 1 forward-validated strategies (50-106 trades, 60-68% WR) ──
        (
            "rsi_whaleconfirmed",
            "BTCUSDT",
        ): 18,  # crypto_rsi_whaleconfirmed_v1: 67.9% WR / 106t
        (
            "multi_period_rsi",
            "ETHUSDT",
        ): 15,  # multi_period_rsi_confluence: 60-64% WR / 76t
        ("multi_period_rsi", "XRPUSDT"): 15,  # same — ETH+XRP asset lock
        ("drawdown_recovery_rsi", "ETHUSDT"): 14,  # 61.5% WR / 52 trades
        ("drawdown_recovery_rsi", "BTCUSDT"): 14,  # same
        (
            "soc_orderflow",
            "BTCUSDT",
        ): 13,  # crypto_soc_orderflow_absorption: 60.3% WR / 58t
        ("vwap_deviation_reversion_vol", "BTCUSDT"): 13,  # 62.1% WR / 58t BTC only
        # ── Other proven strategy×symbol edges ──
        ("obv_support_divergence", "ARBUSDT"): 18,  # 86.7% WR / 15 picks
        ("obv_support_divergence", "BTCUSDT"): 15,  # 100% WR / 10 picks
        ("keltner", "BTCUSDT"): 15,  # 72.9% WR / 96t BTC (BLUEPRINT Tier 1)
        ("rsi_vol_bounce", "UNIUSDT"): 18,  # 92.3% WR / 13 picks
    }

    # Apply affinity boost LAST, after ALL penalties have been applied
    for (strat_key, sym_key), boost in AFFINITY_BOOSTS.items():
        if strat_key in _strat_lower and _sym_up.startswith(sym_key):
            score += boost
            penalties.append(f"proven_edge_combo({strat_key}+{sym_key}):+{boost}")
            break

    # 4. MULTI-SOURCE CONSENSUS
    # Cross-run analysis shows raw agreement count is noisy by itself. Consensus
    # only deserves meaningful credit when the underlying strategy actually has
    # decent forward edge.
    agreement = _float(pick.get("agreement_count", 0))
    source_systems = pick.get("source_systems", [])
    if isinstance(source_systems, str):
        source_systems = [s.strip() for s in source_systems.split(",") if s.strip()]
    n_sources = max(len(source_systems), int(agreement))
    proven_edge = edge_trades >= 10 and edge_wr >= 0.55
    decent_edge = edge_trades >= 5 and edge_wr >= 0.50
    weak_edge = edge_trades >= 10 and 0 < edge_wr < 0.35
    if n_sources >= 5:
        if weak_edge:
            score -= 10
            penalties.append(
                f"crowded_consensus_weak_edge({n_sources}|{edge_wr:.0%}):-10"
            )
        elif proven_edge:
            score += 6
            penalties.append(f"crowded_consensus_proven({n_sources}):+6")
        else:
            score += 2
            penalties.append(f"crowded_consensus_unproven({n_sources}):+2")
    elif n_sources >= 3:
        if weak_edge:
            score -= 6
            penalties.append(f"multi_consensus_weak_edge({n_sources}|{edge_wr:.0%}):-6")
        elif decent_edge:
            score += 5
            penalties.append(f"multi_consensus_proven({n_sources}):+5")
        else:
            # v101: 2-4 strategy consensus WITHOUT proven edge is the WORST WR bucket (14.6%)
            # Data shows U-shaped curve: 0 strats (46.2% WR) and 5+ strats (44.7%) beat 3-4 strats (14.6%)
            score -= 5
            penalties.append(f"consensus_dead_zone({n_sources}):-5")

    # 4a. CONFLUENCE QUALITY GATE (2026-04-06 Grok audit: "only count whitelisted systems")
    # When confluence_count >= 5 but ALL agreeing systems are SANDBOX tier, the consensus
    # is noisy (unvalidated strategies agreeing ≠ signal). Penalize -10.
    # When confluence_count >= 3 with at least 2 PROVEN/VALIDATING systems, reward +5.
    if n_sources >= 3:
        _system_tiers = []
        for _ss in source_systems:
            _ss_clean = str(_ss).strip().lower()
            if _ss_clean:
                _system_tiers.append(classify_strategy_tier(_ss_clean))
        # Also check primary strategy tier
        if strategy:
            _system_tiers.append(classify_strategy_tier(strategy))
        _n_quality = sum(
            1
            for t in _system_tiers
            if t in (SYSTEM_TIER_PROVEN, SYSTEM_TIER_VALIDATING)
        )
        _n_sandbox = sum(1 for t in _system_tiers if t == SYSTEM_TIER_SANDBOX)
        if n_sources >= 5 and _n_quality == 0 and _n_sandbox >= 3:
            score -= 10
            penalties.append(
                f"noisy_consensus_all_sandbox({n_sources}s,{_n_sandbox}sb):-10"
            )
        elif n_sources >= 3 and _n_quality >= 2:
            score += 5
            penalties.append(f"quality_consensus({n_sources}s,{_n_quality}proven):{+5}")

    elif n_sources == 2:
        if weak_edge:
            score -= 3
            penalties.append(f"dual_source_weak_edge({edge_wr:.0%}):-3")
        elif decent_edge:
            score += 3
            penalties.append("dual_source_proven:+3")
        else:
            score += 1
            penalties.append("dual_source_unproven:+1")

    # 4b. NULL-ML + SINGLE-SOURCE PENALTY (2026-04-05 claude-bus-setup, P0-A fix)
    # Mirrors smart_picks_engine._compute_ml_composite fallback penalty at the
    # dashboard-aggregation path. Picks arriving from upstream aggregators
    # (alpha_engine, super_signals, ml_crypto_pred) bypass smart_picks_engine and
    # the ml_null penalty never fires. Result: 104/106 picks score=120 with
    # null ml_composite_score (observed on 2026-04-05 01:17Z payload).
    # Fix: apply score cap when BOTH ml_score is None AND single-source.
    # Multi-source picks are exempt — confluence IS their edge signal.
    _ml = pick.get("ml_score")
    _ml_comp = pick.get("ml_composite_score")
    if (_ml is None or _float(_ml) <= 0) and (
        _ml_comp is None or _float(_ml_comp) <= 0
    ):
        if n_sources < 2:
            score -= 20
            penalties.append(f"null_ml_solo_source({n_sources}):-20")
        elif n_sources < 3:
            # Dual-source with null ml gets a smaller demotion
            score -= 8
            penalties.append(f"null_ml_dual_source:-8")
        # n_sources >= 3 with null ml: confluence carries, no extra penalty

    # 4c. ML_SCORE DAMPENING — 2026-04-06 (ChatGPT + Score Calibration Audit)
    # ml_score r=-0.012 (noise) in quality_gates pipeline. ChatGPT delta analysis:
    # Winners avg ml_score=4.48 vs Losers avg=4.74 (Δ=-0.26 — anti-predictive).
    # elite_scorer.py gives ml_score 0-25 pts, which inflates composite scores
    # without adding predictive power. Apply a dampener: if ml_score contribution
    # is high (>= 15 pts in elite_scorer) but forward_wr is weak, penalize.
    # This doesn't zero ml_score (too risky) but clips its upside influence.
    _ml_raw = _float(pick.get("ml_score") or 0)
    _ml_comp_raw = _float(pick.get("ml_composite_score") or 0)
    _elite_raw = _float(pick.get("elite_score") or 0)
    if _ml_raw > 0 or _ml_comp_raw > 0:
        _best_ml = max(_ml_raw, _ml_comp_raw)
        # If ml is high but forward evidence is weak, clip the ml inflation
        if _best_ml >= 70 and strat_fwd_wr < 0.45 and strat_fwd_trades >= 5:
            score -= 8
            penalties.append(
                f"ml_overfit_damper(ml={_best_ml:.0f},fwd_wr={strat_fwd_wr:.0%}):-8"
            )
        elif _best_ml >= 80 and strat_fwd_wr < 0.50:
            score -= 5
            penalties.append(
                f"ml_mild_damper(ml={_best_ml:.0f},fwd_wr={strat_fwd_wr:.0%}):-5"
            )

    # 5. TECHNICAL BIAS ALIGNMENT (58.8% WR aligned vs 43.1% misaligned)
    direction = str(pick.get("direction", pick.get("signal_type", "")) or "").upper()
    tech_verdict = str(pick.get("technical_verdict", "") or "").upper()
    htf_bias = str(pick.get("htf_bias", "") or "").upper()
    bias = htf_bias or tech_verdict
    if bias and direction:
        bullish_bias = bias in ("BULL", "BULLISH", "BUY", "STRONG BUY", "STRONG_BUY")
        bearish_bias = bias in ("BEAR", "BEARISH", "SELL", "STRONG SELL", "STRONG_SELL")
        if (direction in ("LONG", "BUY") and bullish_bias) or (
            direction in ("SHORT", "SELL") and bearish_bias
        ):
            score += 8
            penalties.append("htf_aligned:+8")
        elif (direction in ("LONG", "BUY") and bearish_bias) or (
            direction in ("SHORT", "SELL") and bullish_bias
        ):
            score -= 8
            penalties.append("htf_misaligned:-8")

    # 5b. MULTI-TIMEFRAME GATE (1h/4h/daily agreement from mtf_gate.py)
    # Rewards 3/3 TF agreement with +10 pts, penalizes 0/3 with -25 pts.
    # Reduces whipsaws by ensuring signals align across timeframes.
    # mtf_agreement_ratio is set by score_booster → mtf_gate.check_mtf_alignment()
    _mtf_ratio = str(pick.get("mtf_agreement_ratio", "") or "")
    _MTF_SCORES = {
        "3/3": 10,
        "2/3": 0,
        "1/3": -10,
        "0/3": -25,
        "2/2": 10,
        "1/2": -10,
        "0/2": -25,
        "1/1": 0,
        "0/1": -10,
    }
    if _mtf_ratio in _MTF_SCORES:
        _mtf_adj = _MTF_SCORES[_mtf_ratio]
        score += _mtf_adj
        _sign = "+" if _mtf_adj >= 0 else ""
        penalties.append(f"mtf_gate({_mtf_ratio}):{_sign}{_mtf_adj}")
    elif _mtf_ratio and _mtf_ratio not in ("N/A", "SKIPPED", "ERROR", ""):
        # Unexpected ratio format like "X/Y" — try to parse
        try:
            _num, _den = _mtf_ratio.split("/")
            _frac = int(_num) / int(_den)
            if _frac >= 1.0:
                _mtf_adj = 10
            elif _frac >= 0.66:
                _mtf_adj = 0
            elif _frac >= 0.33:
                _mtf_adj = -10
            else:
                _mtf_adj = -25
            score += _mtf_adj
            _sign = "+" if _mtf_adj >= 0 else ""
            penalties.append(f"mtf_gate({_mtf_ratio}):{_sign}{_mtf_adj}")
        except (ValueError, ZeroDivisionError):
            pass  # Malformed — skip silently

    # 6. OVERFITTING PENALTY (forward_wr r=-0.49 with PnL — high backtest WR = worse live)
    fwd_wr = edge_wr
    fwd_trades = edge_trades
    if fwd_wr > 0.75 and fwd_trades < 20:
        score -= 10
        penalties.append(f"overfit_risk(wr={fwd_wr:.0%},n={fwd_trades:.0f}):-10")
    elif fwd_wr > 0 and fwd_trades >= 20 and fwd_wr >= 0.50:
        # Genuine track record with enough trades — small bonus
        score += 5
        penalties.append(f"proven_track(wr={fwd_wr:.0%},n={fwd_trades:.0f}):+5")

    # 6a. HF THRESHOLD A — BT vs forward decay (user-approved 2026-04-04)
    # Requires bt_win_rate on pick (dashboard join from strategy leaderboard /
    # survivor BT). Skips when missing — no penalty for unknown BT.
    _bt_win = pick.get("bt_win_rate")
    if decay_hard_gate_triggers(_bt_win, edge_wr, edge_trades):
        pick["_hf_threshold_a"] = True
        score -= 45
        _bt_disp = normalize_wr_percent(_bt_win)
        _fwd_disp = normalize_wr_percent(edge_wr)
        _bt_s = ("%.1f" % _bt_disp) if _bt_disp is not None else "?"
        _fwd_s = ("%.1f" % _fwd_disp) if _fwd_disp is not None else "?"
        penalties.append(
            "hf_decay_gate_A(bt=%s%%,fwd=%s%%,n=%d):-45" % (_bt_s, _fwd_s, edge_trades)
        )

    # 7. DIRECTION BIAS — DATA CORRECTED 2026-04-01:
    # Closed analysis: SHORT 50.3% WR (+0.19% avg) vs LONG 43.6% (+0.06% avg)
    # SHORT+highConf+tightRR = 80.0% WR (best combo). Remove SHORT penalty.
    if direction in ("SHORT", "SELL"):
        # SHORT outperforms LONG by 8pp (56.7% vs 48.7%) across ALL trust/conf buckets
        score += 5
        penalties.append("short_base_bonus:+5")
        # Extra boost if tight R:R + high confidence (golden combo: 80% WR)
        if rr <= 1.5 and rr > 0 and conf >= 0.70:
            score += 8
            penalties.append("short_golden_combo:+8")

    # 8. TRADE MODE — RECALIBRATED 2026-04-06 from 3486 closed picks:
    # SCALP: n=264, WR=45.8%, cum=+71.8% (was -40 penalty based on old data!)
    # SWING: n=1817, WR=41.7%, cum=-133.5% (was the "only profitable mode" — NO LONGER)
    # POSITION: n=124, WR=31.5% (still worst)
    # Old data was inverted. SCALP actually outperforms SWING on current data.
    mode = str(pick.get("mode", pick.get("trade_mode", "")) or "").upper()
    if mode == "SCALP":
        score -= 3  # Slight caution (still below 50% WR) but NOT killed
        penalties.append("scalp_caution:-3")
    elif mode == "POSITION":
        score -= 15  # Still worst mode but reduced from -30
        penalties.append("position_penalty:-15")
    elif mode == "SWING":
        score += 5
        penalties.append("swing_mode:+5")

    # 9. STRATEGY FORWARD WR — BOOSTED 2026-04-06 (Score Calibration Audit)
    # forward_wr is THE BEST predictor of actual PnL (r=+0.242, 1st of all components).
    # Previous max was +12 pts — audit recommends 0-55 pts range (+37%).
    # Data: fwd_wr>=50 = 69.7% WR (n=792), fwd_wr<20 = 13.9% WR (n=353).
    # Tiered bonuses to reward graduated forward performance.
    strat_fwd_wr = max(
        _ratio(pick.get("strat_fwd_wr")),
        _ratio(pick.get("strategy_fwd_wr")),
        _ratio(pick.get("forward_wr")),
    )
    strat_fwd_trades = max(
        _float(pick.get("strat_fwd_trades", 0)),
        _float(pick.get("strategy_fwd_trades", 0)),
        _float(pick.get("forward_trades", 0)),
    )
    if strat_fwd_wr >= 0.65 and strat_fwd_trades >= 20:
        # Elite forward performance — maximum boost
        score += 25
        penalties.append(
            f"strat_wr_elite({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):+25"
        )
    elif strat_fwd_wr >= 0.60 and strat_fwd_trades >= 10:
        score += 18
        penalties.append(
            f"strat_wr_proven({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):+18"
        )
    elif strat_fwd_wr >= 0.55 and strat_fwd_trades >= 10:
        score += 12
        penalties.append(
            f"strat_wr_strong({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):+12"
        )
    elif strat_fwd_wr >= 0.50 and strat_fwd_trades >= 5:
        score += 8
        penalties.append(
            f"strat_wr_decent({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):+8"
        )
    elif strat_fwd_wr >= 0.40 and strat_fwd_trades >= 5:
        score += 3
        penalties.append(
            f"strat_wr_marginal({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):+3"
        )
    elif strat_fwd_wr > 0 and strat_fwd_wr < 0.35 and strat_fwd_trades >= 10:
        score -= 15
        penalties.append(
            f"strat_wr_poor({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):-15"
        )
    elif strat_fwd_wr > 0 and strat_fwd_wr < 0.20 and strat_fwd_trades >= 5:
        score -= 20
        penalties.append(
            f"strat_wr_terrible({strat_fwd_wr:.0%}/{strat_fwd_trades:.0f}t):-20"
        )

    # 10. Multi-timeframe support breadth, made direction-aware.
    tech_buy_tfs = _int(pick.get("technical_buy_tfs", 0))
    tech_sell_tfs = _int(pick.get("technical_sell_tfs", 0))
    supporting_tfs = tech_buy_tfs if direction in ("LONG", "BUY") else tech_sell_tfs
    if supporting_tfs >= 3:
        score += 8
        penalties.append(f"multi_tf_support({supporting_tfs}tf):+8")
    elif supporting_tfs == 2:
        score += 4
        penalties.append("multi_tf_support(2tf):+4")
    elif supporting_tfs == 0 and tech_bucket in {"no_support", "strong_opposition"}:
        score -= 6
        penalties.append("multi_tf_support_missing:-6")

    # Legacy bonuses
    if _has_strong_audited_pm_history(pick):
        score += AUDITED_PM_SCORE_BONUS
        penalties.append(f"audited_pm:+{AUDITED_PM_SCORE_BONUS}")

    verified_bonus = _verified_pm_or_copy_bonus(pick)
    if verified_bonus:
        score += verified_bonus
        penalties.append(f"verified_source:+{verified_bonus}")

    if strategy in PROVEN_INVERSE_STRATEGIES:
        score += 10
        penalties.append("proven_inverse:+10")

    # Backtest-validated strategy bonus (970-run case study 2026-04-04)
    _bt_bonus = 0
    for _bt_key, _bt_val in BACKTEST_VALIDATED_STRATEGIES.items():
        if _bt_key in strategy_l:
            _bt_bonus = _bt_val
            break
    if _bt_bonus > 0:
        score += _bt_bonus
        penalties.append(f"backtest_validated({strategy_l[:25]}):+{_bt_bonus}")

    # Symbol-Aware Track Record (SAG) - MANDATORY FOR TRUST (2026-03-29 upgrade)
    sym_track_wr = pick.get("sym_track_wr")
    sym_track_total = _int(pick.get("sym_track_total", 0))
    if sym_track_wr is not None and sym_track_total >= 3:
        if sym_track_wr < 45:
            score -= 35  # Heavy penalty for proven losers on this symbol
            penalties.append(f"bad_sym_track({sym_track_wr}%):-35")
        elif sym_track_wr >= 45 and sym_track_wr < 55:
            score -= 10
            penalties.append(f"mediocre_sym_track({sym_track_wr}%):-10")
        elif sym_track_wr >= 65:
            score += 15
            penalties.append(
                f"proven_sym_track({sym_track_wr}%/n={sym_track_total}):+15"
            )

    # Mercury 2 quality flag penalty
    m2_flags = pick.get("quality_flags", [])
    if isinstance(m2_flags, list) and m2_flags:
        flag_penalty = min(len(m2_flags) * 5, 15)  # -5 per flag, max -15
        score -= flag_penalty
        penalties.append(f"m2_quality_flags:-{flag_penalty}")

    # Meta-labeler filter (Lopez de Prado): P(profitable) score from ML model
    # Picks with meta_label_score < 0.60 are predicted unprofitable by the secondary model
    meta_score = _float(pick.get("meta_label_score", 0))
    if meta_score > 0:
        if meta_score >= 0.75:
            score += 10  # High confidence from meta-labeler
            penalties.append(f"meta_label_high({meta_score:.2f}):+10")
        elif meta_score >= 0.60:
            score += 5
            penalties.append(f"meta_label_ok({meta_score:.2f}):+5")
        elif meta_score < 0.40:
            score -= 15  # Meta-labeler says this pick is likely unprofitable
            penalties.append(f"meta_label_reject({meta_score:.2f}):-15")

    # Track record bonus (98% NULL but +97% WR spread when populated)
    track_record = _float(
        pick.get("track_record", pick.get("sb_strategy_track_record", 0))
    )
    if track_record > 0:
        if track_record >= 80:
            score += 12
            penalties.append(f"track_record_elite({track_record:.0f}):+12")
        elif track_record >= 60:
            score += 8
            penalties.append(f"track_record_good({track_record:.0f}):+8")
        elif track_record < 30:
            score -= 10
            penalties.append(f"track_record_poor({track_record:.0f}):-10")

    # ── QUANT PLAN SCORING ENHANCEMENTS (Mar 31, 2026) ──
    # Based on 1886 closed pick DNA, inverse analysis, and statistical validation.
    # All picks stay visible — better picks get higher scores.

    # Q1. INVERSE STRATEGY DETECTION: strategies with <30% WR on LONGs
    # Data: quan_engine LONG 29% WR (387 trades), ml_crypto_predictor LONG 0% WR (41)
    # If a strategy is a known bad LONG predictor, heavily penalize LONG picks from it
    _INVERSE_LONG_PENALTIES = {
        "ml_crypto_predictor": -20,  # 0% WR on LONGs (41 trades)
        "quan_engine": -15,  # 29% WR on LONGs (387 trades)
        "atr_regime_rsi": -12,  # 23% WR on LONGs (26 trades)
        "ensemble": -10,  # 24% WR on LONGs (45 trades)
        "enhanced_ml_a_xgboost": -10,  # 29% WR on LONGs (24 trades)
        "macd_crossover": -10,  # 25% WR on LONGs (8 trades)
    }
    if direction in ("LONG", "BUY"):
        for inv_strat, inv_penalty in _INVERSE_LONG_PENALTIES.items():
            if inv_strat in strategy_l:
                score += inv_penalty
                penalties.append(f"inverse_long_trap({inv_strat}):{inv_penalty}")
                break

    # Q2. KELLY-INSPIRED CONFIDENCE BONUS: picks with optimal params get boosted
    # Data: confidence 70-80% = 64% WR (only profitable band)
    # Data: R:R 1.2-1.5 = 67% WR (best bracket)
    # Combined: if both in optimal range, big boost
    _conf = _float(pick.get("confidence", 0))
    if _conf > 1:
        _conf = _conf / 100  # normalize
    _rr = _float(pick.get("rr", pick.get("rr_ratio", pick.get("risk_reward", 0))))
    if 0.70 <= _conf <= 0.80 and 1.2 <= _rr <= 1.5:
        score += 15  # Golden combo: optimal confidence + optimal R:R
        penalties.append("kelly_golden_combo:+15")
    elif 0.70 <= _conf <= 0.80:
        score += 8  # Confidence in sweet spot
        penalties.append("conf_sweet_spot:+8")
    elif 1.2 <= _rr <= 1.5:
        score += 5  # R:R in sweet spot
        penalties.append("rr_sweet_spot:+5")

    # Q3. TRADE COUNT RELIABILITY BONUS (more data = more trustworthy)
    # Kelly fraction scales with trade count — reflect this in score
    _fwd_trades = max(
        _float(pick.get("strat_fwd_trades", 0)),
        _float(pick.get("strategy_fwd_trades", 0)),
        _float(pick.get("forward_trades", 0)),
    )
    if _fwd_trades >= 200:
        score += 10  # Half-Kelly territory — high trust
        penalties.append(f"trade_count_elite({_fwd_trades:.0f}):+10")
    elif _fwd_trades >= 100:
        score += 7
        penalties.append(f"trade_count_strong({_fwd_trades:.0f}):+7")
    elif _fwd_trades >= 50:
        score += 4
        penalties.append(f"trade_count_decent({_fwd_trades:.0f}):+4")
    elif _fwd_trades < 10 and _fwd_trades > 0:
        score -= 5  # Too few trades to trust
        penalties.append(f"trade_count_thin({_fwd_trades:.0f}):-5")

    # Q4. 100% WR PROVEN COMBO SUPER-BOOST
    # 15 combos with 100% WR across 141 picks — give massive boost when matched
    _100WR_COMBOS = {
        ("ml_crypto_predictor", "FETUSDT", "SHORT"): 25,
        # st_rsi_momentum_confluence combos REMOVED — strategy killed per PEER_INTEL 2026-04-02 (10% WR, -296% PnL)
        ("st_fear_greed_contrarian", "XRPUSDT", "LONG"): 15,
        ("ml_crypto_predictor", "SUIUSDT", "SHORT"): 20,
        ("st_fear_greed_contrarian", "TRXUSDT", "LONG"): 12,
        ("st_fear_greed_contrarian", "DOGEUSDT", "LONG"): 12,
    }
    _sym = str(pick.get("symbol", "") or "").upper()
    for (combo_strat, combo_sym, combo_dir), combo_boost in _100WR_COMBOS.items():
        if combo_strat in strategy_l and combo_sym == _sym and combo_dir == direction:
            score += combo_boost
            penalties.append(
                f"100pct_wr_combo({combo_strat[:20]}+{combo_sym}+{combo_dir}):+{combo_boost}"
            )
            break

    # Q5. REGIME-AWARE DIRECTION PREMIUM (from 1886 pick analysis)
    # SHORT = 68% WR overall, LONG = 36% in extreme fear
    # Scale the premium by how extreme the fear is (use FGI if available)
    _fgi = _float(pick.get("fear_greed", pick.get("fgi", 0)))
    _is_contrarian_strat = "contrarian" in strategy_l or "fear_greed" in strategy_l
    if _fgi > 0 and _fgi < 25:
        _fear_intensity = (25 - _fgi) / 25  # 1.0 at FGI=0, 0.0 at FGI=25
        if direction in ("SHORT", "SELL") and not _is_contrarian_strat:
            # 2026-04-06: CAPPED from 12→5 max. Score Calibration Audit shows
            # regime_bonus r=-0.115 (anti-predictive). High-regime-bonus picks
            # have 33.2% WR vs 50.2% for no-bonus. Keep directional signal but
            # prevent it from inflating scores beyond marginal edge.
            _regime_boost = int(5 * _fear_intensity)
            score += _regime_boost
            penalties.append(f"fear_short_premium(fgi={_fgi:.0f}):+{_regime_boost}")
        elif direction in ("LONG", "BUY") and _is_contrarian_strat:
            # Contrarian LONGs in extreme fear = 88.2% WR (best validated edge)
            # 2026-04-06: CAPPED from 15→5 (regime_bonus anti-predictive r=-0.115)
            _contrarian_boost = int(5 * _fear_intensity)
            score += _contrarian_boost
            penalties.append(
                f"fear_contrarian_long(fgi={_fgi:.0f}):+{_contrarian_boost}"
            )
        elif direction in ("LONG", "BUY"):
            # 2026-04-06: CAPPED from -8→-4 (regime_bonus anti-predictive r=-0.115)
            _regime_penalty = int(-4 * _fear_intensity)
            score += _regime_penalty
            penalties.append(f"fear_long_penalty(fgi={_fgi:.0f}):{_regime_penalty}")

    # Q5b. SHORT BIAS GATE — bear regime + extreme fear = 1.5x SHORT weight
    # Task from copilot-quant-audit (P1): when BTC<200MA AND FGI<30, weight SHORT picks
    # Rationale: both filters confirm bear regime; SHORT has +8pp edge system-wide, compounds in bear.
    _btc_regime = str(
        pick.get("btc_regime", pick.get("regime_at_entry", "")) or ""
    ).upper()
    _btc_below_200ma = (
        "BEAR" in _btc_regime
        or "DOWN" in _btc_regime
        or _btc_regime == "BEARISH"
        or pick.get("btc_below_200ma") is True
    )
    if _fgi > 0 and _fgi < 30 and _btc_below_200ma and direction in ("SHORT", "SELL"):
        # 2026-04-06: CAPPED from +12→+5 (regime_bonus anti-predictive r=-0.115)
        score += 5
        penalties.append(f"short_bias_gate(fgi={_fgi:.0f},btc_bear):+5")

    # Q5c. REGIME KILL-SWITCH — LONG picks from LONG-biased sources in confirmed BEAR
    # 2026-04-06 Grok audit: claude-paper-tv shipped -14 for alpha_engine LONG in BEAR,
    # "too permissive." Increase to -25/-20. Only fires when regime data is present.
    _LONG_BIASED_BEAR_PENALTIES = {
        "alpha_engine": -25,  # 36.4% WR LONG, -161K cum backtest — worst LONG-biased source
        "ml_crypto_pred": -20,  # 31.3% WR LONG, stale 76.2% historical is overfit
    }
    _regime_at_entry = str(
        pick.get("regime_at_entry", pick.get("market_regime", "")) or ""
    ).upper()
    _is_bear_regime = (
        "BEAR" in _regime_at_entry
        or "DISTRIBUTION" in _regime_at_entry
        or _regime_at_entry == "BEARISH"
    )
    if _is_bear_regime and direction in ("LONG", "BUY"):
        _regime_src_penalty = _LONG_BIASED_BEAR_PENALTIES.get(source, 0)
        if _regime_src_penalty:
            score += _regime_src_penalty
            penalties.append(
                f"regime_killswitch_bear_long({source}):{_regime_src_penalty}"
            )

    # Q5d. REGIME-DIRECTION GATE FOR MID-CAPS — 2026-04-06 (reconciliation feedback)
    # Dashboard+feedback reconciliation: mid-cap LONGs die in BEAR regime (10% WR, -3.19% avg)
    # but mid-cap SHORTs thrive (71% WR, +1.70%). Majors (BTC/ETH/SOL/BNB/XRP) still OK for LONG.
    # This gate fires on BEAR/WEAK regime data and penalizes mid-cap LONGs / boosts alt SHORTs.
    _MAJOR_SYMBOLS = {"BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"}
    _PROVEN_SHORT_ALTS = {"PEPEUSDT", "DOGEUSDT", "SHIBUSDT", "FETUSDT", "MANTAUSDT"}
    _is_weak_regime = (
        _is_bear_regime
        or "WEAK" in _regime_at_entry
        or "RANGING" in _regime_at_entry
        or "CHOP" in _regime_at_entry
    )
    if _is_weak_regime and _symbol not in _MAJOR_SYMBOLS:
        if direction in ("LONG", "BUY"):
            # Mid-cap LONGs in BEAR = 10% WR per feedback portfolio — heavy penalty
            score -= 18
            penalties.append(f"regime_midcap_long_block({_symbol},bear):-18")
        elif direction in ("SHORT", "SELL") and _symbol in _PROVEN_SHORT_ALTS:
            # Alt SHORTs work in BEAR regime: 71% WR per feedback
            score += 12
            penalties.append(f"regime_alt_short_proven({_symbol},bear):+12")
        elif direction in ("SHORT", "SELL"):
            # Other SHORTs in bear also get mild boost (general bear SHORT edge)
            score += 5
            penalties.append(f"regime_short_bear({_symbol}):+5")

    # Q6. MOMENTUM GAINER PATTERN BONUS (paradigm shift discovery 2026-04-01)
    # Peer analysis of 18 top crypto gainers revealed pumps are preceded by:
    #   RSI ~56 (neutral, NOT oversold), price near upper BB (67%), ATR < 3% (61%),
    #   ADX > 20 (89%), gradual volume increase (not spike).
    # This is the OPPOSITE of mean-reversion signals. Reward momentum/breakout
    # strategies that catch neutral-RSI setups with decent confidence.
    _MOMENTUM_KEYWORDS = ("momentum", "gainer", "breakout", "trend")
    _rsi = _float(pick.get("rsi", pick.get("rsi_14", 0)))
    _strat_lower = strategy.lower()
    if (
        40 <= _rsi <= 60
        and conf >= 0.60
        and direction in ("LONG", "BUY")
        and any(kw in _strat_lower for kw in _MOMENTUM_KEYWORDS)
    ):
        score += 8
        penalties.append(f"gainer_paradigm_bonus(rsi={_rsi:.1f}):+8")

    # Q7. TIME-OF-DAY EDGE (from 2,000 closed pick statistical analysis)
    # Night session 01-05 UTC: 61.1% WR vs 41.2% rest of day
    # Dead zones: 07-08 UTC (26% WR), 17-21 UTC (30% WR)
    # Autocorrelation lag-1 = +0.273 — wins cluster, time-of-day is a real edge.
    _ts_raw = (
        pick.get("created_at") or pick.get("timestamp") or pick.get("generated_at")
    )
    _pick_dt = None
    if _ts_raw:
        try:
            _pick_dt = datetime.fromisoformat(str(_ts_raw).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            _pick_dt = None
    if _pick_dt is not None:
        _utc_hour = _pick_dt.hour
        if 1 <= _utc_hour <= 5:
            score += 6
            penalties.append(f"night_session_edge(h={_utc_hour}):+6")
        elif _utc_hour == 23 or _utc_hour == 0:
            score += 3
            penalties.append(f"late_night_edge(h={_utc_hour}):+3")
        elif 7 <= _utc_hour <= 8:
            score -= 8
            penalties.append(f"dead_zone_morning(h={_utc_hour}):-8")
        elif 16 <= _utc_hour <= 17:
            # DATA 2026-04-03: 16:00=9.1% WR (77 trades), 17:00=16.1% WR (93 trades)
            score -= 15
            penalties.append(f"dead_zone_us_close(h={_utc_hour}):-15")
        elif 18 <= _utc_hour <= 21:
            score -= 6
            penalties.append(f"dead_zone_evening(h={_utc_hour}):-6")

        # Q7b. ASSET-CLASS SPECIFIC SAFETY WINDOWS (Audit 2026-04-05)
        # EQUITY: US Market Open (13-15 UTC) is the institutional edge for stocks.
        # FOREX: London/NY overlap (08-16 UTC) is the high-liquidity alpha peak.
        _ac_val = str(pick.get("asset_class", pick.get("mode", ""))).upper()
        if "EQUITY" in _ac_val or "STOCK" in _ac_val:
            if 13 <= _utc_hour <= 15:
                score += 12
                penalties.append(f"equity_us_open_bonus(h={_utc_hour}):+12")
        elif "FOREX" in _ac_val or "FX" in _ac_val:
            if 8 <= _utc_hour <= 16:
                score += 8
                penalties.append(f"forex_liquidity_bonus(h={_utc_hour}):+8")

        # Penalize "Morning Noise" (06-12 UTC) - Identified as -$125 PnL drain
        if 6 <= _utc_hour <= 12 and not ("EQUITY" in _ac_val or "STOCK" in _ac_val):
            score -= 5
            penalties.append(f"morning_noise_penalty(h={_utc_hour}):-5")

        # Q8. DAY-OF-WEEK EDGE — UPDATED 2026-04-06 (3486 closed picks):
        # Thursday: 63.9% WR, +242.6% cum (BEST DAY — by far)
        # Sunday: 59.1% WR, +490.7% cum (SECOND BEST — was penalized, now boosted!)
        # Wednesday: 27.0% WR, -344.5% cum (WORST DAY — catastrophic)
        # Monday: 34.6% WR, -90.8% cum (bad)
        # Friday: 39.4% WR, -96.0% cum (below average)
        # Saturday: 39.9% WR, -60.9% cum (below average)
        # Tuesday: 46.3% WR, -86.0% cum (neutral-bad)
        # FIX 2026-04-06 (claude-noncrypto-drilldown): Prior DoW calibration had WRONG
        # data (claimed Thursday=63.9% WR, actual=27.9% dashboard / 21.9% alpha_engine).
        # Recalibrated from BOTH datasets (3500 dashboard + 3223 alpha_engine closed picks).
        # Both agree: Thursday=worst, Tuesday/Wednesday=best.
        _dow = _pick_dt.weekday()  # 0=Monday ... 6=Sunday
        if _dow == 1:  # Tuesday (31.3% alpha / 53.6% dash — consistently above avg)
            score += 5
            penalties.append("tuesday_edge:+5")
        elif _dow == 3:  # Thursday (21.9% alpha / 27.9% dash — WORST in BOTH datasets)
            score -= 8
            penalties.append("thursday_penalty:worst_dow:-8")
        elif _dow == 6:  # Sunday (22.8% alpha / 41.3% dash — below avg, thin liquidity)
            score -= 2  # 2026-04-06: reduced from -5 to -2; thin liquidity still penalised but not burying elite picks
            penalties.append("sunday_penalty:thin_liquidity:-2")

    # Q9. MULTI-SYMBOL ROBUSTNESS BONUS — the "super strategy" concept
    # A strategy that profits across 10+ symbols (ALL_SYMBOL tier) is far more
    # trustworthy than one profitable on a single symbol (likely curve-fit).
    # Data: st_fear_greed_contrarian = 69.4% WR across 17/19 symbols (ALL_SYMBOL).
    # SINGLE_SYMBOL strategies with low robustness are unreliable — penalize them.
    _tiers_data = _load_symbol_strength_tiers()
    _tier_details = _tiers_data.get("details", {})
    # Normalize strategy name for lookup (try exact, then lowercase)
    _tier_info = _tier_details.get(strategy) or _tier_details.get(strategy_l) or {}
    _sym_tier = str(_tier_info.get("tier", "")).upper()
    _sym_robustness = _float(_tier_info.get("robustness", 0))
    if _sym_tier == "ALL_SYMBOL":
        score += 12
        penalties.append(f"super_strategy_all_symbol({_sym_robustness:.2f}):+12")
    elif _sym_tier == "MULTI_SYMBOL":
        score += 8
        penalties.append(f"super_strategy_multi_symbol({_sym_robustness:.2f}):+8")
    elif _sym_tier == "FEW_SYMBOL":
        score += 4
        penalties.append(f"super_strategy_few_symbol({_sym_robustness:.2f}):+4")
    elif _sym_tier == "SINGLE_SYMBOL" and _sym_robustness < 0.3:
        score -= 5
        penalties.append(f"single_symbol_fragile({_sym_robustness:.2f}):-5")

    # Q10. MOVE EXHAUSTION PENALTY — Mercury AI item #7
    # Rationale: Entering LONG after a >3% up move = chasing; the asset has already
    # priced in momentum and reversal risk is elevated.  Similarly, entering SHORT
    # after a >3% down move = chasing the dump.  Subtract 10 points to discourage
    # regime-blind entries that ignore recent price displacement.
    _price_chg_24h = _float(pick.get("price_change_24h"))
    if pick.get("price_change_24h") is not None:
        if _price_chg_24h > 3.0 and direction in ("LONG", "BUY"):
            score -= 10
            penalties.append(f"move_exhaustion_long(24h={_price_chg_24h:+.1f}%):-10")
        elif _price_chg_24h < -3.0 and direction in ("SHORT", "SELL"):
            score -= 10
            penalties.append(f"move_exhaustion_short(24h={_price_chg_24h:+.1f}%):-10")

    # Q11. VOLATILITY SPIKE PENALTY — Mercury AI item #7
    # Rationale: When short-term (20d) volatility exceeds 2x the longer-term (60d)
    # baseline, the regime is unstable — wider candles, more stop-loss hunting, and
    # higher probability of SL hits.  Subtract 8 points to reflect the elevated
    # regime risk until volatility normalises.
    _vol_20d = _float(pick.get("volatility_20d"))
    _vol_60d = _float(pick.get("volatility_60d"))
    if (
        pick.get("volatility_20d") is not None
        and pick.get("volatility_60d") is not None
        and _vol_60d > 0
    ):
        if _vol_20d > 2.0 * _vol_60d:
            score -= 8
            penalties.append(
                f"volatility_spike(20d={_vol_20d:.4f}>2x60d={_vol_60d:.4f}):-8"
            )

    # Q12. MERCURY 2 UNIFIED SCORE — FROZEN (p=0.76, pure noise)
    # 46 trades, 39.1% WR, CI includes zero — no statistical significance.
    # All scoring boosts set to 0 until Mercury2 proves edge on fresh data.
    # Original: +6 for score>0.70, -6 for score<0.40, -4 for regime mismatch.
    pass  # Mercury 2 frozen — no scoring impact

    # Q13. STREAK MOMENTUM FILTER — autocorrelation lag-1 = +0.273
    # Rationale: Wins cluster (2,000-pick analysis). After 2 consecutive wins
    # for a strategy, next-pick WR rises ~10pp. Reward hot streaks, penalise cold.
    _streak = _STREAK_CACHE.get(strategy, 0)
    if _streak >= 3:
        score += 12
        penalties.append("streak_momentum:3+_consec_wins:+12")
    elif _streak >= 2:
        score += 8
        penalties.append("streak_momentum:2_consec_wins:+8")
    elif _streak <= -3:
        score -= 8
        penalties.append("cold_streak:3+_consec_losses:-8")

    # Q14. DIRECTION-SPECIFIC LOSER PENALTY
    # Some strategies win in one direction but lose in the other.
    # Data: rsi_overbought is 76% WR overall but only 29% on SHORTs.
    _strat_l = str(pick.get("strategy", pick.get("source", "")) or "").lower()
    _dir_up = str(pick.get("direction", "") or "").upper()
    for (ds_strat, ds_dir), ds_penalty in DIRECTION_SPECIFIC_LOSERS.items():
        if ds_strat.lower() in _strat_l and ds_dir == _dir_up:
            score += ds_penalty
            penalties.append(f"dir_specific_loser({ds_strat}+{ds_dir}):{ds_penalty}")
            break

    # HARD CAP: verified kill+failing picks cannot reach smart gate threshold.
    # When _killed_strategy=True (set by dashboard_generator from core_whitelist.json)
    # AND walk-forward confirms the strategy is FAILING/REJECTED/BROKEN, the source/
    # strategy static bonuses (+18, +15) must not override the live failure evidence.
    # Cap at 59 so the pick stays in active display (floor=40) but never hits smart
    # picks (Smart min=60). This prevents the 120-cap exploit seen on enhanced_ml_A_xgboost.
    # Data: 16 picks scored 120 from kills+failing strategies in stale payload (2026-04-05).
    if pick.get("_killed_strategy") and wf_verdict in {"FAILING", "REJECTED", "BROKEN"}:
        if score > 59.0:
            penalties.append(
                f"killed_failing_cap(was_{score:.0f}->59):-{score - 59:.0f}"
            )
            score = 59.0

    # ── REALIZED OUTPERFORMANCE RECLAIM (2026-04-05) ──
    # A pick that is ACTUALLY making money deserves to be ranked by its
    # market evidence, not by pre-trade penalties that have been disproven
    # by live P&L. Example caught by user: APEUSDT SHORT at score=0 but
    # +6.02% PnL after 40h — triple-counted concentration + stale penalties
    # zeroed out the score despite the pick being correct.
    #
    # Gates:
    #   - age_hours >= 1.0 prevents new-pick luck inflation
    #   - pnl_pct >= 2.0 prevents noise
    # Scales +2% -> +10, +5% -> +20, +10% -> +30 (capped)
    # Symmetric penalty for realized underperformance at pnl <= -3.0%
    _age_h = _float(pick.get("age_hours") or 0)
    _pnl_pct = _float(pick.get("pnl_pct") or pick.get("unrealized_pnl_pct") or 0)
    if _age_h >= 1.0 and _pnl_pct >= 2.0:
        _reclaim = min(30, int(10 + (_pnl_pct - 2.0) * 2))
        score += _reclaim
        penalties.append(
            f"realized_outperformance(+{_pnl_pct:.1f}%/{_age_h:.0f}h):+{_reclaim}"
        )
    elif _age_h >= 1.0 and _pnl_pct <= -3.0:
        _drain = min(20, int(2 + abs(_pnl_pct + 3.0) * 1.5))
        score -= _drain
        penalties.append(f"realized_underperformance({_pnl_pct:.1f}%):-{_drain}")

    # ── PREFERRED PAIR BONUS (HF-P0 §2.4) ──
    # Whitelisted combos from cross_asset_edge_finder_results.json (Sharpe>=1.8).
    # Rewards empirically vetted (asset_class, strategy, symbol) combos without unbanning
    # whole strategies. +10 matches existing conf_peak/sweet_spot magnitude.
    if _matches_preferred_pair(pick):
        score += PREFERRED_PAIR_BONUS
        penalties.append(f"preferred_pair_edge:+{PREFERRED_PAIR_BONUS}")

    # ── CROSS-ASSET CONFLUENCE BONUS (HF-§extra) ──
    # When the same underlying asset has aligned directional signals from 2+ different
    # asset classes (e.g., BTCUSDT LONG + BITO LONG + BTC1! LONG), apply +8 bonus.
    # _cross_asset_confluence is stamped by _compute_cross_asset_confluence() upstream.
    # Idempotency guard: only apply bonus once per pick, tracked via _cross_asset_bonus_applied.
    _confluence_n = pick.get("_cross_asset_confluence")
    if (
        _confluence_n
        and int(_confluence_n) >= 2
        and not pick.get("_cross_asset_bonus_applied")
    ):
        score += CROSS_ASSET_CONFLUENCE_BONUS
        pick["_cross_asset_bonus_applied"] = True
        penalties.append(
            f"cross_asset_confluence(n={int(_confluence_n)}):+{CROSS_ASSET_CONFLUENCE_BONUS}"
        )

    # ── NON-CRYPTO ENHANCED STRATEGY SET (2026-04-06) ──
    # Tiers from multi_asset copy-trader + consensus + COT/CTA lanes; single best boost.
    try:
        from audit_trail.non_crypto_strategy_set import (
            compute_non_crypto_strategy_set_adjustment,
        )

        _nc_delta, _nc_tags = compute_non_crypto_strategy_set_adjustment(pick)
        if _nc_delta:
            score += _nc_delta
            penalties.extend(_nc_tags)
    except Exception as _nc_exc:
        logger.debug("non_crypto_strategy_set skip: %s", _nc_exc)

    # Clamp to 0-120 (scores above 100 = SUPER_PICK — rare, high-conviction)
    score = max(0.0, min(120.0, score))

    # ── SUPER_PICK QUALIFICATION GATE (2026-04-05) ──
    # Previously the 100+ threshold was advisory only. Ml_crypto_pred flood of 14 picks
    # at score=120 with trust=5 and conf=0.78 exposed the gap. Now enforcing a real cap:
    # only picks meeting ALL super criteria can hold scores above 100; others capped at 100.
    # Super requirements: trust>=6, proven strategy track record, conf in sweet spot (0.65-0.84).
    if score > 100:
        _trust_val = _float(pick.get("trust_score") or pick.get("trust") or 0)
        _strat_lower = (strategy or "").lower()
        _qualifies = (
            _trust_val >= 6.0
            and conf >= 0.65
            and conf < 0.85
            and strat_fwd_wr >= 0.55
            and strat_fwd_trades >= 15
        )
        if not _qualifies:
            _old = score
            score = 100.0
            _reasons = []
            if _trust_val < 6.0:
                _reasons.append(f"trust={_trust_val:.0f}<6")
            if conf < 0.65 or conf >= 0.85:
                _reasons.append(f"conf={conf:.2f}_outside_sweet_spot")
            if strat_fwd_wr < 0.55 or strat_fwd_trades < 15:
                _reasons.append(
                    f"unproven_wr={strat_fwd_wr:.0%}_n={strat_fwd_trades:.0f}"
                )
            penalties.append(
                f"super_cap(was_{_old:.0f}->100,{'/'.join(_reasons)}):-{_old - 100:.0f}"
            )

    # ── SUPER_PICK DESIGNATION ──
    # Scores above 100 are extremely rare — every signal must align.
    # These are "once in a blue moon" trades with the highest historical probability.
    # Requirements: score > 100 AND proven strategy AND tight R:R AND high confidence
    is_super = False
    if score > 100:
        is_super = True
        pick["super_pick"] = True
        pick["super_pick_score"] = round(score, 1)
        penalties.append(f"SUPER_PICK(score={score:.0f})")
    elif score >= 85:
        # Near-super: all signals aligned but just below threshold
        # Check if it hits the golden combo: SHORT + highConf + tightRR = 80% WR
        if (
            direction in ("SHORT", "SELL")
            and conf >= 0.70
            and 0 < rr <= 1.5
            and strat_fwd_wr >= 0.55
            and strat_fwd_trades >= 10
        ):
            is_super = True
            score = min(score + 10, 120.0)
            pick["super_pick"] = True
            pick["super_pick_score"] = round(score, 1)
            penalties.append("SUPER_PICK(golden_combo_boost)")

    # ── SAFETY TAG ──
    # Based on historical WR of this strategy+symbol+direction combo.
    # "SAFE" = strategy has >65% WR on this symbol in this direction on 5+ trades.
    # Displayed as a tooltip badge on the dashboard.
    _safety = "UNKNOWN"
    _safety_reason = ""
    _sym_track_wr_val = _float(sym_track_wr) if sym_track_wr is not None else 0
    _sym_track_n = sym_track_total

    if _sym_track_n >= 10 and _sym_track_wr_val >= 70:
        _safety = "SAFE"
        _safety_reason = (
            f"Strategy WR {_sym_track_wr_val:.0f}% on {_sym} over {_sym_track_n} trades"
        )
    elif _sym_track_n >= 5 and _sym_track_wr_val >= 65:
        _safety = "SAFE"
        _safety_reason = (
            f"Strategy WR {_sym_track_wr_val:.0f}% on {_sym} over {_sym_track_n} trades"
        )
    elif strat_fwd_wr >= 0.65 and strat_fwd_trades >= 15:
        _safety = "SAFE"
        _safety_reason = (
            f"Strategy overall WR {strat_fwd_wr:.0%} over {strat_fwd_trades:.0f} trades"
        )
    elif strat_fwd_wr >= 0.55 and strat_fwd_trades >= 20:
        _safety = "LIKELY"
        _safety_reason = (
            f"Strategy WR {strat_fwd_wr:.0%} over {strat_fwd_trades:.0f} trades"
        )
    elif _sym_track_n >= 5 and _sym_track_wr_val < 40:
        _safety = "RISKY"
        _safety_reason = (
            f"Strategy WR {_sym_track_wr_val:.0f}% on {_sym} — poor history"
        )
    elif strat_fwd_wr > 0 and strat_fwd_wr < 0.35 and strat_fwd_trades >= 10:
        _safety = "RISKY"
        _safety_reason = f"Strategy WR {strat_fwd_wr:.0%} overall — low confidence"

    pick["safety"] = _safety
    pick["safety_reason"] = _safety_reason
    if _safety == "SAFE":
        penalties.append(f"safety_SAFE:{_safety_reason[:40]}")
    elif _safety == "RISKY":
        penalties.append(f"safety_RISKY:{_safety_reason[:40]}")

    # Q_FR. FUNDING RATE + OPEN INTEREST CONTRARIAN SIGNAL (2026-04-06)
    # Professional crypto traders use funding rate extremes as a crowding indicator:
    #   - Extreme positive funding (>0.05%) = longs crowded, contrarian SHORT signal
    #   - Extreme negative funding (<-0.03%) = shorts crowded, contrarian LONG signal
    # If pick direction goes WITH the crowd -> penalty. Aligns with contrarian -> bonus.
    _fr_signals = _load_funding_rate_signals()
    if _fr_signals and _asset_class == "CRYPTO":
        _fr_sym = (
            str(pick.get("symbol", "") or "").upper().replace("-", "").replace("/", "")
        )
        _fr_data = _fr_signals.get(_fr_sym)
        if _fr_data:
            _fr_signal = _fr_data.get("funding_signal", "NEUTRAL")
            _fr_strength = _float(_fr_data.get("funding_strength", 0))
            _oi_trend = _fr_data.get("oi_trend", "NEUTRAL")

            if _fr_signal == "CONTRARIAN_SHORT":
                if direction in ("LONG", "BUY"):
                    _fr_pen = -5 if _fr_strength >= 0.5 else -3
                    score += _fr_pen
                    penalties.append(
                        f"funding_crowded_long(fr={_fr_data.get('funding_rate_pct', 0):.3f}%):{_fr_pen}"
                    )
                elif direction in ("SHORT", "SELL"):
                    _fr_bon = 5 if _fr_strength >= 0.5 else 3
                    score += _fr_bon
                    penalties.append(
                        f"funding_contrarian_short(fr={_fr_data.get('funding_rate_pct', 0):.3f}%):+{_fr_bon}"
                    )
            elif _fr_signal == "CONTRARIAN_LONG":
                if direction in ("SHORT", "SELL"):
                    _fr_pen = -5 if _fr_strength >= 0.5 else -3
                    score += _fr_pen
                    penalties.append(
                        f"funding_crowded_short(fr={_fr_data.get('funding_rate_pct', 0):.3f}%):{_fr_pen}"
                    )
                elif direction in ("LONG", "BUY"):
                    _fr_bon = 5 if _fr_strength >= 0.5 else 3
                    score += _fr_bon
                    penalties.append(
                        f"funding_contrarian_long(fr={_fr_data.get('funding_rate_pct', 0):.3f}%):+{_fr_bon}"
                    )

            if _oi_trend == "LONG_LIQUIDATION_RISK" and direction in ("LONG", "BUY"):
                score -= 4
                penalties.append("oi_long_liquidation_risk:-4")
            elif _oi_trend == "SHORT_SQUEEZE_RISK" and direction in ("SHORT", "SELL"):
                score -= 4
                penalties.append("oi_short_squeeze_risk:-4")
            elif _oi_trend == "BULLISH_CONTINUATION" and direction in ("LONG", "BUY"):
                score += 3
                penalties.append("oi_bullish_continuation:+3")
            elif _oi_trend == "BEARISH_CONTINUATION" and direction in ("SHORT", "SELL"):
                score += 3
                penalties.append("oi_bearish_continuation:+3")

    # ── CURSOR-COMPOSER STUB SCORING (2026-04-06) ──
    # Wire 4 cursor-composer tool outputs into production scoring.
    # All fail-open: missing/malformed JSON files produce no penalties.

    # CS1. BRIER CALIBRATION — poorly calibrated sources get penalized.
    # Global Brier score > 0.30 = system-wide calibration alert → -5 per pick.
    # ECE > 0.20 = expected calibration error too high → additional -3.
    _brier_data = _load_brier_calibration()
    if _brier_data:
        _brier_score = _brier_data.get("brier_score", 0)
        _ece_score = _brier_data.get("ece", 0)
        if isinstance(_brier_score, (int, float)) and _brier_score > 0.30:
            score -= 5
            penalties.append(f"brier_miscalibrated({_brier_score:.3f}>0.30):-5")
        if isinstance(_ece_score, (int, float)) and _ece_score > 0.20:
            score -= 3
            penalties.append(f"ece_high({_ece_score:.3f}>0.20):-3")

    # CS2. CONCEPT DRIFT — KS test detects distribution shift between early/late picks.
    # When drift_alert_any=true, the market regime has shifted and all models are suspect.
    # Apply -8 penalty to ALL picks (global regime warning).
    _drift_data = _load_concept_drift()
    if _drift_data and _drift_data.get("drift_alert_any") is True:
        _ks_info = _drift_data.get("ks_two_sample", {})
        _ks_d = _ks_info.get("D", 0)
        score -= 8
        penalties.append(f"concept_drift_alert(KS_D={_ks_d:.3f}):-8")

    # CS3. ALPHA DECAY — strategies with rolling Sharpe below 2-sigma threshold.
    # DECAYING (some recent windows below threshold) → -10.
    # DEAD (ALL last 3 windows below threshold) → -25 (same magnitude as killed).
    _decay_data = _load_alpha_decay()
    if _decay_data:
        _decay_lookup = _decay_data.get("_lookup", {})
        _decay_info = _decay_lookup.get(strategy.lower())
        if _decay_info:
            _decay_status = _decay_info.get("_status", "DECAYING")
            if _decay_status == "DEAD":
                score -= 25
                penalties.append(f"alpha_decay_DEAD({strategy[:25]}):-25")
            else:
                score -= 10
                penalties.append(f"alpha_decay_DECAYING({strategy[:25]}):-10")

    # CS4. BMA ENSEMBLE WEIGHTS — Bayesian model averaging posterior on source_system.
    # Sources with BMA weight > 0.10 are high-posterior (proven Bayesian edge) → +5.
    # Sources with BMA weight < 0.02 are low-confidence → -5.
    _bma_data = _load_bma_weights()
    if _bma_data:
        _bma_lookup = _bma_data.get("_lookup", {})
        _pick_source = (
            str(pick.get("source_system", pick.get("source", "")) or "").lower().strip()
        )
        _bma_w = _bma_lookup.get(_pick_source)
        if _bma_w is not None:
            if _bma_w > 0.10:
                score += 5
                penalties.append(
                    f"bma_high_posterior({_pick_source[:20]},w={_bma_w:.3f}):+5"
                )
            elif _bma_w < 0.02:
                score -= 5
                penalties.append(
                    f"bma_low_posterior({_pick_source[:20]},w={_bma_w:.3f}):-5"
                )

    # Write back
    pick["score"] = round(score, 1)
    pick["_penalties"] = penalties


# ── DATA-DRIVEN LOOKUP TABLES (from closed-pick analysis of 2,256 trades) ──

# Source systems ranked by historical WR and avg PnL
_SOURCE_SYSTEM_SCORES = {
    # Proven winners (>50% WR, positive PnL, 10+ trades)
    "revival_all": 20,  # 97.8% WR, +2.33% avg PnL
    "ml_crypto_pred": 5,  # DOWNGRADED 18->5 (2026-04-05): live audit 20% green, ejaguiar1 backtest
    # 31.3% WR on LONG. Historical 76.2% WR is stale/overfit.
    # Rolling 7d degradation -28 also applies = effectively negative.
    "kimi_signal_tracking": 12,  # 50.9% WR, +1.67% avg PnL
    "signal_validation": 10,  # 56.6% WR, +0.86% avg PnL
    "ml_crypto_pred_v12": -5,  # DOWNGRADED 5->-5: BLOCKED_SOURCE_SYSTEMS already bans it.
    # Multi-source / consensus
    "prediction_market_consensus": 14,  # UPGRADED 10->14 per claude-paper-tv (2/2 correct today, direct probability > derived)
    "polymarket_signals": 14,  # NEW: claude-paper-tv d252a77925 (2026-04-05)
    "pm_whale_signals": 10,  # NEW: per claude-paper-tv (PM whale intelligence)
    "cross_aggregation": 8,
    # 2026-04-05: Closed-pick analysis on 3017 trades reveals source skew
    "claude_gainer_st": 15,  # UPGRADED 10->15: W:L 2.05x, XRP 73% WR (35/48), drives 3 TV winners today
    "stocks_competition": 15,  # ELITE EQUITY (79.2% WR, PF 3.76, audit 2026-04-05)
    "multi_asset_copytrader": 5,  # ELITE FOREX (55.7% WR, PF 2.17, audit 2026-04-05)
    "goldmine_stocks": 12,  # +1.17% avg PnL, 67% WR on closed (per sector analysis)
    "alpha_engine": -8,  # INCREASED PENALTY -5->-8: 36.4% WR LONG (claude-paper-tv live validation),
    # ejaguiar1 backtest -161K cum. Only SHORT side has edge (66.7% WR n=9).
    # NEW SOURCES from today's TV winners (2026-04-05 lessons learned)
    "tsmom_strategy": 8,  # NEW: KITE SHORT won on ALL 5 books (+2.24 to +8.6%). tsmom_volscaled
    # produced leveraged-inverse-alt SHORTs that captured regime-driven decay.
    "battleground": 8,  # NEW: drove BTC+BNB LONGs (XRPUSDT LONG 80% WR per dashboard, BTC +3.59%)
    "contrarian_consensus": 8,  # NEW: BNBUSDT SHORT +3.96% (biggest single active winner, score was 0!)
    # 2026-04-07: Non-crypto consensus / proven sources (quant HF-grade fixes)
    "non_crypto_consensus": 15,   # Cross-system consensus picks — highest conviction non-crypto
    "non_crypto_enhanced": 12,    # Consensus + TA-validated non-crypto picks
    "smart_money": 10,            # Institutional analyst ratings (Goldman, MS, etc.)
    "proven_strategies": 12,      # Walk-forward validated non-crypto strategies
    "cta_replicator": 8,          # CTA-replicated commodity/futures picks
    # Underperformers / Drains (penalty)
    "claude_gainer": -50,  # THE CLAUDE TRAP (13.3% WR, -$162 PnL drain)
    "quan_engine": -15,  # SWING etc.; SCALP uses dedicated -25 in _apply_score_penalties (no source stack)
    "rocket_scanner": -30,  # 0% WR on 5 live picks. BLOCKED_SOURCE_SYSTEMS already bans it.
}

# Individual strategies with proven track records
_STRATEGY_SCORES = {
    "enhanced_ml_a_xgboost": -10,  # DOWNGRADED 15->-10 (2026-04-05): 30.2% WR closed, PF 0.65,
    # ejaguiar1 backtest -77K cum on ema9_pullback variant, live 20% green.
    # Rolling 7d degradation -32 also applies. Historical 70.5% WR is stale.
    "st_fear_greed_contrarian": 20,  # UPGRADED 12->20: CROWN JEWEL. 7 of 13 SHARP TOOLS, ejaguiar1 backtest
    # confirms across LTCUSDT(96%WR), BNBUSDT(93%), XRPUSDT(82%), DOTUSDT(77%).
    # Today's TV: drove AVAX+ADA+UNI wins. 524 closed trades, 62% WR.
    # BUG: currently scored at 5 due to score_booster regression (P0 open).
    "copy_hl_whale_24.5m": 12,  # 68.8% WR, +1.44% avg PnL, n=32
    "keltner_compression_expansion": 12,  # UPGRADED 10->12: ejaguiar1 backtest +1,196% cum (149 trades, 64% WR).
    # ETH variant 71% WR +571%. sol variant 58% WR +599%.
    "drawdown_recovery_rsi": 12,  # NEW: drove BTC+XRP+ETH LONG winners today. Dashboard 80% WR on XRP.
    # drawdown_recovery_rsi_eth 61% WR 137 trades +378% in ejaguiar1.
    "justin_breakout_volume_v2": 18,  # NEW: ejaguiar1 KING — 3,550 trades, 74% WR, +8,278% cumulative.
    # TRXUSDT SHORT 79% WR +6,221%. Multi-symbol consistent edge.
    "multi_period_rsi_confluence": 12,  # NEW: ejaguiar1 72% WR 173 trades +401% on BTCUSDT LONG.
    "tsmom_volscaled": 10,  # NEW: KITE SHORT winner on all 5 TV books today (+2-8% each).
    # Leveraged-inverse-alt SHORTs during weak-alt regime.
    "vwap_deviation_reversion": 10,  # NEW: ejaguiar1 62% WR +777% (volfilter variant).
    "st_rsi_vol_bounce": 10,  # NEW: UNIUSDT LONG 92% WR (n=13) per SHARP_TOOLS.
    "irb_hoffman": 8,  # NEW: ejaguiar1 45% WR but +6.04% avg PnL, +664% cum (high avg win).
    "autocorrelation_exploiter": 8,  # NEW: ejaguiar1 100% WR n=30, +12.19% avg. Small sample caveat.
    "momentumema": 8,  # 63.2% WR, +1.06% avg PnL
    "rsi2_bb_squeeze": 8,  # 52.4% WR, +0.010% (only profitable scalp)
    "meanreversionbb": 6,  # 54.4% WR, +0.80% avg PnL
}

# Backtest-validated strategy bonuses (from 970-run backtest case study 2026-04-04)
# These strategies survived rigorous backtesting across multiple symbols/timeframes.
# Bonus is additive on top of any _STRATEGY_SCORES or _STRATEGY_FAMILY_SCORES match.
BACKTEST_VALIDATED_STRATEGIES = {
    "supertrend_vwma_confluence": 15,  # Sharpe 3.55, PF 2.00, 133 trades
    "short_only_contrarian": 12,  # Sharpe 3.36, PF 5.74
    "triple_confirmation": 12,  # Sharpe 2.87, PF 2.01, 82 trades
    "keltner_rsi2_squeeze": 10,  # Sharpe 2.62, PF 5.27
    "simplified_kimi_rsi2": 10,  # PF 2.17, simplified > complex
    "supertrend_optimized": 10,  # PF 4.99 (optimized params)
    "vwma_momentum_trend": 8,  # Sharpe 2.22, PF 2.18 (matches function name in proven_edge_strategies.py)
    "vwma_momentum": 8,  # Alias for legacy naming
}

# Strategy family patterns (partial match)
_STRATEGY_FAMILY_SCORES = {
    "enhanced_ml_": 10,  # ML enhanced family generally strong
    "copy_hl_whale": 8,  # Copy trader whale family
    "revival_": 8,  # Revival systems strong
}

# Symbol+Direction bonuses/penalties (data: 1000 closed dashboard picks, 2026-04-03)
# Updated 2026-04-04: KAS flip (+10), BTC/SOL/DOGE LONG degraded from recent 200 picks
SYMBOL_DIRECTION_BONUSES: Dict[tuple, int] = {
    ("LTCUSDT", "LONG"): 14,  # 92% WR, 13 trades
    ("AVAXUSDT", "LONG"): 12,  # 89% WR, 18 trades
    ("SEIUSDT", "LONG"): 11,  # 83% WR, 12 trades
    (
        "KASUSDT",
        "LONG",
    ): 10,  # FLIPPED: was -19 (12% WR overall) -> recent 13 trades 85% WR
    ("APTUSDT", "LONG"): 8,  # 76% WR, 29 trades
    ("BNBUSDT", "LONG"): 7,  # 73% WR, 22 trades
    ("XRPUSDT", "LONG"): 7,  # 72% WR, 18 trades
    ("UNIUSDT", "LONG"): 7,  # 71% WR, 28 trades
    ("HYPEUSDT", "LONG"): 6,  # 71% WR, 17 trades
    ("BTCUSDT", "SHORT"): 5,  # 55% WR, 62 trades
    ("XMR", "LONG"): -20,  # 0% WR, 23 trades
    ("TRXUSDT", "LONG"): -20,  # 8% WR, 25 trades
    ("ICPUSDT", "LONG"): -16,  # 17% WR, 23 trades
    ("SOLUSDT", "LONG"): -15,  # NEW: recent 1/10=10% WR -- severe degradation
    ("ONDOUSDT", "LONG"): -13,  # 24% WR, 21 trades
    ("BTCUSDT", "LONG"): -12,  # DEGRADED: recent 2/11=18% WR (was -5 at 38% overall)
    ("DOGEUSDT", "LONG"): -10,  # FLIPPED: was +13 (91% overall) -> recent 1/7=14% WR
    # 2026-04-07: Non-crypto proven symbols from 643-pick backtest
    ("CVX", "LONG"): 15,       # 81.8% WR, 22 picks, +2.98% avg — energy WINNER
    ("XOM", "LONG"): 14,       # 73.1% WR, 26 picks, +2.63% avg — energy WINNER
    ("XLE", "LONG"): 12,       # 70.0% WR, 10 picks, +1.28% avg — energy ETF
    ("MRK", "LONG"): 10,       # 71.4% WR, 7 picks, +1.63% avg — pharma
    ("UUP", "LONG"): 10,       # 90.0% WR, 10 picks, +0.43% avg — USD bull ETF
    ("ETCUSDT", "LONG"): 12,   # 85.7% WR, 14 picks, +1.89% avg — crypto missing bonus
    ("CHZUSDT", "LONG"): 10,   # 75.0% WR, 12 picks, +1.75% avg — crypto missing bonus
    ("SEIUSDT", "LONG"): 10,   # 69.2% WR, 26 picks, +1.28% avg — crypto missing bonus
    # Non-crypto losers
    ("RIVN", "LONG"): -15,     # 0.0% WR, 5 picks, -5.24% avg
    ("PG", "LONG"): -15,       # 0.0% WR, 7 picks, -5.53% avg
    ("ACN", "LONG"): -12,      # 0.0% WR, 7 picks, -3.47% avg
    ("PLTR", "LONG"): -12,     # 9.1% WR, 11 picks, -3.61% avg
    ("ADBE", "LONG"): -12,     # 9.1% WR, 11 picks, -3.99% avg
    ("MARA", "LONG"): -12,     # 10.0% WR, 10 picks, -4.13% avg
    ("HD", "LONG"): -10,       # 11.1% WR, 9 picks, -3.56% avg
    ("NZDUSD=X", "LONG"): -10, # 0.0% WR, 9 picks, -1.09% avg
    ("GBPUSD=X", "LONG"): -10, # 10.0% WR, 10 picks, -0.41% avg
}

# Strategy+Symbol combos with extreme edge (5+ trades)
STRATEGY_SYMBOL_BONUSES: Dict[tuple, int] = {
    # ── st_fear_greed_contrarian: CROWN JEWEL per-symbol WR (ChatGPT verified 3500 picks) ──
    # GOLD MINE tier (WR >= 90%, n >= 10)
    ("st_fear_greed_contrarian", "DOTUSDT"): 25,  # 97.5% WR, n=40, +2.64% avg
    ("st_fear_greed_contrarian", "LTCUSDT"): 25,  # 100% WR, n=23, +1.70% avg
    ("st_fear_greed_contrarian", "NEARUSDT"): 25,  # 100% WR, n=12, +2.46% avg
    ("st_fear_greed_contrarian", "LINKUSDT"): 20,  # 100% WR, n=9, +2.39% avg (small n)
    ("st_fear_greed_contrarian", "ATOMUSDT"): 20,  # 100% WR, n=11, +2.20% avg
    ("st_fear_greed_contrarian", "DOGEUSDT"): 20,  # 100% WR, n=11, +1.58% avg
    ("st_fear_greed_contrarian", "XRPUSDT"): 20,  # 90.9% WR, n=33, +1.72% avg
    (
        "st_fear_greed_contrarian",
        "SUIUSDT",
    ): 18,  # 88.9% WR, n=36, +3.17% avg (best avg PnL!)
    ("st_fear_greed_contrarian", "BNBUSDT"): 15,  # 92.6% WR, n=27, +1.16% avg
    ("st_fear_greed_contrarian", "ADAUSDT"): 15,  # 89.5% WR, n=19, +1.45% avg
    ("st_fear_greed_contrarian", "AVAXUSDT"): 15,  # 100% WR, n=1 (small but perfect)
    ("st_fear_greed_contrarian", "SOLUSDT"): 10,  # 85.1% WR, n=47, +1.20% avg
    ("st_fear_greed_contrarian", "ETHUSDT"): 10,  # 100% WR, n=5, small sample
    ("st_fear_greed_contrarian", "BTCUSDT"): 8,  # 100% WR, n=6, small sample
    # MARGINAL/WEAK tier (WR < 65% or high drawdown)
    (
        "st_fear_greed_contrarian",
        "TRXUSDT",
    ): -3,  # 84.6% WR but only +0.67% avg — marginal
    ("st_fear_greed_contrarian", "OPUSDT"): -10,  # 61.9% WR, n=21 — below threshold
    (
        "st_fear_greed_contrarian",
        "APTUSDT",
    ): -12,  # 60.3% WR, n=58 — large sample, still weak
    ("st_fear_greed_contrarian", "UNIUSDT"): -20,  # 33.3% WR, n=45, -1.04% avg — BLOCK
    # ── Other strategy×symbol edges ──
    ("claude_gainer_1h", "XMR"): -25,
    ("enhanced_ml_A_xgboost", "TRXUSDT"): -20,
    ("quan_engine_scalp", "BTCUSDT"): -15,
    ("quan_engine_scalp", "KASUSDT"): -15,
    ("quan_engine_scalp", "ONDOUSDT"): -15,
    ("quan_engine_scalp", "ICPUSDT"): -15,
}


# ── Portfolio-level symbol concentration cap ─────────────────────────────────


def enforce_symbol_concentration_cap(
    picks: List[Dict[str, Any]],
    max_per_symbol: int = MAX_PICKS_PER_SYMBOL,
    max_pnl_pct: float = MAX_PNL_CONCENTRATION_PCT,
    exempt: Optional[Set[str]] = None,
    exempt_multiplier: int = SYMBOL_CAP_EXEMPT_MULTIPLIER,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Enforce per-symbol pick limits and PnL concentration warnings.

    Picks must be pre-sorted by score descending.  For each symbol beyond
    ``max_per_symbol`` (or ``max_per_symbol * exempt_multiplier`` for exempt
    symbols like BTC/ETH), only the highest-scored picks survive.

    Returns (capped_picks, report) where *report* contains counts and any
    PnL concentration warnings.
    """
    if exempt is None:
        exempt = SYMBOL_CAP_EXEMPT

    # --- 1. Hard cap: keep only top-N per symbol --------------------------
    symbol_buckets: Dict[str, List[Dict[str, Any]]] = {}
    for p in picks:
        sym = str(p.get("symbol", "")).upper()
        symbol_buckets.setdefault(sym, []).append(p)

    capped: List[Dict[str, Any]] = []
    removed_by_cap: Dict[str, int] = {}
    for sym, bucket in symbol_buckets.items():
        cap = max_per_symbol * exempt_multiplier if sym in exempt else max_per_symbol
        kept = bucket[:cap]  # already score-sorted
        excess = len(bucket) - len(kept)
        if excess > 0:
            removed_by_cap[sym] = excess
            for dropped in bucket[cap:]:
                dropped["_symbol_cap_removed"] = True
        capped.extend(kept)

    # Preserve the original score order across all symbols
    capped.sort(key=lambda x: _float(x.get("score", 0)), reverse=True)

    # --- 2. PnL concentration warning -------------------------------------
    pnl_warnings: Dict[str, float] = {}
    total_pnl = 0.0
    sym_pnl: Dict[str, float] = {}
    for p in capped:
        sym = str(p.get("symbol", "")).upper()
        pnl = _float(p.get("pnl_pct", 0))
        sym_pnl[sym] = sym_pnl.get(sym, 0.0) + pnl
        total_pnl += pnl

    if total_pnl > 0:
        for sym, pnl in sym_pnl.items():
            contrib_pct = (pnl / total_pnl) * 100.0
            if contrib_pct > max_pnl_pct:
                pnl_warnings[sym] = round(contrib_pct, 1)
                # Tag remaining picks for this symbol so UI can warn
                for p in capped:
                    if str(p.get("symbol", "")).upper() == sym:
                        p["_pnl_concentration_warning"] = True
                        p["_pnl_concentration_pct"] = round(contrib_pct, 1)

    report = {
        "max_per_symbol": max_per_symbol,
        "exempt_symbols": sorted(exempt),
        "removed_by_cap": removed_by_cap,
        "total_removed": sum(removed_by_cap.values()),
        "pnl_concentration_warnings": pnl_warnings,
    }

    if removed_by_cap:
        logger.info(
            "Symbol concentration cap removed %d picks: %s",
            report["total_removed"],
            removed_by_cap,
        )
    if pnl_warnings:
        logger.warning(
            "PnL concentration >%.0f%%: %s",
            max_pnl_pct,
            pnl_warnings,
        )

    return capped, report


def passes_active_gate(pick: Dict[str, Any]) -> bool:
    """
    Active Picks display gate (dashboard visibility).

    Crypto: permissive — quality is mostly score-based; only structural /
    catastrophic / stale-with-flat-PnL rows are hard-rejected.

    Non-crypto: stricter — blocked asset×strategy/source pairs, trust_score < 4,
    and raw dashboard score < 55 unless audited history bypass applies.
    """
    # Auto-generate ID if missing
    pick_id = str(pick.get("id", "") or "").strip()
    if not pick_id or pick_id.lower() in ("", "none", "null", "nan"):
        sym = pick.get("symbol", "UNK")
        strat = pick.get("strategy", "unk")
        ts = pick.get("created_at", pick.get("timestamp", ""))[:16]
        pick["id"] = f"{sym}_{strat}_{ts}".replace(" ", "_")

    # Must have a symbol
    symbol = str(pick.get("symbol", "") or "").strip()
    if not symbol:
        logger.debug("Pick rejected: no symbol")
        return False

    # Must not be closed/resolved
    status = str(pick.get("status", "")).upper().strip()
    if status and status not in {"OPEN", "ACTIVE", "PENDING", "LIVE", ""}:
        logger.debug(f"Pick rejected: closed status={status}")
        return False

    # Hard-block BANNED/AVOID trust tiers — catastrophic trust picks must never display
    _pick_trust_tier = str(pick.get("trust_tier", "") or "").upper()
    if _pick_trust_tier in BLOCKED_ACTIVE_TRUST_TIERS:
        logger.debug(f"Pick rejected: trust_tier={_pick_trust_tier} blocked ({symbol})")
        return False

    # GC=F Bad Data Protection (audit session 2026-04-05; revised post-diagnostic)
    # Total Active Futures Audit confirmed Gold (GC=F) entry ~4702.
    if symbol.upper() == "GC=F":
        entry = _float(pick.get("entry_price", 0))
        if entry > 0 and (entry < 800 or entry > 12000):
            logger.debug(f"Pick rejected: insane gold entry {entry}")
            return False

    # Block symbols with known data quality issues (redenomination, bad feeds)
    if symbol.upper() in BLOCKED_SYMBOLS:
        logger.debug(f"Pick rejected: blocked symbol {symbol} (data quality issue)")
        return False

    # Block specific strategy+symbol pairs with proven 0% WR
    strategy = str(pick.get("strategy", "") or "")
    # Raw dashboard score before penalties (elite_score must not satisfy min-score tests)
    raw_active_score = _float(pick.get("score", 0))
    if (strategy, symbol.upper()) in BLOCKED_STRATEGY_SYMBOL_PAIRS:
        logger.debug(
            f"Pick rejected: blocked strategy+symbol pair ({strategy}, {symbol})"
        )
        return False

    # ── Mutation filter: enforce symbol-lock / direction-filter for CANDIDATE mutations ──
    if _MUTATIONS_AVAILABLE and strategy in ALL_MUTATIONS:
        direction = str(pick.get("direction", "") or "").upper()
        allowed, mutation_reason = check_mutation_filter(strategy, symbol, direction)
        if not allowed:
            logger.debug(f"Pick rejected by mutation filter: {mutation_reason}")
            return False

    # ── Mutation re-attribution: if a BANNED parent strategy has a viable mutation,
    #    re-attribute the pick to the mutation variant instead of hard-blocking ──
    if _MUTATIONS_AVAILABLE and strategy.lower() in _KILLED_STRATEGIES_LOWER:
        direction = str(pick.get("direction", "") or "").upper()
        variant_id = get_mutation_for_parent(strategy, symbol, direction)
        if variant_id:
            logger.info(
                f"Pick re-attributed from banned {strategy} to mutation {variant_id} "
                f"(symbol={symbol}, direction={direction})"
            )
            pick["strategy"] = variant_id
            pick["_original_strategy"] = strategy
            pick["_mutation_applied"] = True
            strategy = variant_id  # update local var for downstream checks

    # PnL sanity check — flag picks with impossible PnL values
    _pnl = _float(pick.get("pnl_pct", 0))
    if _pnl < PNL_SANITY_MIN or _pnl > PNL_SANITY_MAX:
        logger.warning(
            f"Pick {symbol} has insane PnL={_pnl}% — likely data quality issue"
        )
        # Don't hard-reject but flag and penalize heavily
        pick["_pnl_anomaly"] = True
        current_score = _float(pick.get("score", 50))
        pick["score"] = max(0, current_score - 50)

    if not _has_valid_trade_geometry(pick):
        logger.debug("Pick rejected: invalid crypto trade geometry")
        return False

    # Apply score penalties (quality signals adjust score, not visibility)
    _apply_score_penalties(pick)

    asset_class = str(pick.get("asset_class", "CRYPTO")).upper()
    source_sys = str(pick.get("source_system", pick.get("source", "")) or "")

    # Hard-block toxic asset×strategy / asset×source combinations (penalties alone are not enough)
    if (asset_class, strategy) in BLOCKED_ASSET_STRATEGY_PAIRS:
        logger.debug("Pick rejected: blocked asset class + strategy")
        return False
    if (asset_class, source_sys) in BLOCKED_ASSET_SOURCE_PAIRS:
        logger.debug("Pick rejected: blocked asset class + source system")
        return False

    # Non-crypto: require moderate trust + minimum raw score (audited history can bypass)
    # Scanner-generated picks (multi_asset, stocks_competition, multi_asset_copytrader, etc.)
    # arrive without pre-computed scores — only apply the raw-score floor when the pick
    # has an EXPLICIT score field (raw_active_score > 0). Unscored picks are scored by
    # _apply_score_penalties and their quality is evaluated post-scoring.
    _NC_SCORE_EXEMPT_SOURCES = {
        "multi_asset",
        "multi_asset_institutional",
        "stocks_competition",
        "fast_stocks_competition",
        "stocks_forex_comp",
        "goldmine_stocks",
        # 2026-04-05: copy-trader sources arrive with raw_active_score 20-44 after
        # _apply_score_penalties and were hitting the >=55 non-crypto floor, dropping
        # 68/69 active copytrader picks from dashboard. They're scored via their own
        # pipeline (per claude-copytrader-merge investigation, docs/COPYTRADER_MERGE_BUG_20260405.md).
        "multi_asset_copytrader",
        "cta_replicator",
        # 2026-04-07: non-crypto consensus / smart-money picks use their own scoring
        # pipeline and don't arrive with pre-computed raw_active_scores in the 55+ range.
        "non_crypto_consensus",
        "non_crypto_enhanced",
        "smart_money",
        "proven_strategies",
    }
    if asset_class in _NON_CRYPTO_AC:
        trust_score = _float(pick.get("trust_score", 0))
        # 2026-04-07: Proven non-crypto sources (goldmine_stocks 67% WR, multi_asset_copytrader)
        # have trust_score=3 because the trust algorithm is crypto-biased (freshness, regime
        # alignment components don't apply to equities/forex). Lower the threshold for exempt
        # sources to trust_score >= 3 (from 4) to restore ~55 hidden non-crypto picks per day.
        _nc_trust_min = 3 if source_sys in _NC_SCORE_EXEMPT_SOURCES else 4
        if trust_score > 0 and trust_score < _nc_trust_min:
            logger.debug("Pick rejected: non-crypto trust_score < %d", _nc_trust_min)
            return False
        if source_sys not in _NC_SCORE_EXEMPT_SOURCES:
            # Only apply floor for picks that have an explicit pre-penalty score.
            # raw_active_score == 0 means unscored (no score field) — not bad score.
            if (
                raw_active_score > 0
                and raw_active_score < ACTIVE_DISPLAY_NON_CRYPTO_MIN_RAW_SCORE
                and not _non_crypto_active_raw_score_bypass(pick)
            ):
                logger.debug(
                    "Pick rejected: non-crypto raw score below active-display floor"
                )
                return False

    # ── Non-Crypto Quality Gate ──
    # Non-crypto gets softer gates — let picks through but penalize via score.
    # The previous hard-reject at score<70 for unproven pairs was too aggressive.
    if asset_class in ("FOREX", "EQUITY", "STOCK", "COMMODITY", "FUTURES"):
        sym_track_wr = pick.get("sym_track_wr")
        sym_track_total = _int(pick.get("sym_track_total", 0))
        # Only hard-reject: proven catastrophic failure (WR < 20% on 10+ trades)
        if sym_track_total >= 10 and (sym_track_wr or 0) < 20:
            logger.debug(
                f"Non-crypto reject: catastrophic symbol track ({sym_track_wr}%)"
            )
            return False

    # ── Crypto Active Display Gate ──
    # Philosophy: ALL crypto picks reach the dashboard. Quality is expressed
    # through score (sort order), not visibility. The previous 7-filter
    # hard-gate rejected 96% of picks (364 → 14), starving the dashboard.
    # Only hard-reject picks with proven catastrophic symbol-level failure.
    if asset_class == "CRYPTO":
        sym_track_wr = _float(pick.get("sym_track_wr", 0))
        sym_track_total = _int(pick.get("sym_track_total", 0))
        # Only hard-reject: proven 0% WR on this specific strategy+symbol with enough data
        if sym_track_total >= 10 and sym_track_wr < 20:
            return False

    # ── v101.1 Dashboard Visibility Sync: Hard-rejects from template.html ──

    # 1. Blocked source systems (proven losers)
    source_lower = str(pick.get("source_system", "") or "").lower().strip()
    if source_lower in BLOCKED_SOURCE_SYSTEMS:
        logger.debug(f"Pick rejected: blocked source system {source_lower}")
        return False

    # 2. Rapid_fire noise filter (score < 10)
    if source_lower == "rapid_fire":
        # Check initial score BEFORE penalties (it will get capped later)
        score_val, _ = _extract_final_score(pick)
        if score_val < RAPID_FIRE_MIN_SCORE:
            logger.debug("Pick rejected: rapid_fire noise (score < 10)")
            return False

    # 3. Entry price range (broken entries)
    entry_price = _float(pick.get("entry_price", 0))
    if entry_price <= 0:
        logger.debug("Pick rejected: missing entry price")
        return False
    if entry_price > MAX_ENTRY_PRICE:
        logger.debug(f"Pick rejected: insane entry price={entry_price}")
        return False

    # 4. Age-based staleness (if not winning)
    # Picks older than crypto/non-crypto hard max age with |PnL| < 1% are hidden
    created_ts = (
        pick.get("created_at") or pick.get("timestamp") or pick.get("generated_at")
    )
    if created_ts:
        age_hours = _calculate_age_hours(created_ts)
        pnl = _float(pick.get("pnl_pct") or pick.get("unrealized_pnl_pct", 0))

        is_nc = asset_class in _NON_CRYPTO_AC
        max_age_h = (
            NON_CRYPTO_HARD_MAX_AGE_HOURS_VISIBLE
            if is_nc
            else CRYPTO_HARD_MAX_AGE_HOURS
        )

        if age_hours > max_age_h and abs(pnl) < STALENESS_PNL_LIMIT:
            logger.debug(
                f"Pick rejected: stale pick (age={age_hours:.1f}h, pnl={pnl:.2f}%)"
            )
            return False

    # Score floor gate: score < 40 = 33.9% WR on 372 picks (TESTING_PROTOCOL §13)
    # Skip if score is 0/null — unscored picks are not yet evaluated.
    #
    # EXEMPT SOURCES (2026-04-04 claude-bus-setup): Sources that use synthetic
    # strategy names colliding with _KILLED_STRATEGIES get -40 penalty from
    # _apply_score_penalties, so a conf 0.74 pick becomes score 34 → rejected.
    # Exempt list covers sources where the strategy label is auto-generated
    # (e.g. goldmine_{N}x_consensus). Keep evaluation signal via source score.
    # Impact: restores ~12-15 goldmine_stocks picks/day + ~8-10 stocks_comp.
    _SCORE_FLOOR_EXEMPT_SOURCES = {
        "goldmine_stocks",
        "stocks_competition",
        "fast_stocks_competition",
        "stocks_forex_comp",
        # 2026-04-07: copy-trader / consensus non-crypto sources use their own score
        # pipeline and arrive with synthetic scores that collide with kill-list penalties.
        # Exempt to prevent the 40-point floor from dropping valid FUTURES/FOREX/COMMODITY picks.
        "multi_asset_copytrader",
        "cta_replicator",
        "non_crypto_consensus",
        "non_crypto_enhanced",
        "smart_money",
        "proven_strategies",
    }
    source_sys_fl = str(pick.get("source_system", "") or "").lower()
    if source_sys_fl in _SCORE_FLOOR_EXEMPT_SOURCES:
        return True  # exempt from universal 40 floor (synthetic strategy names collide with kill list)
    _raw_floor = ACTIVE_DISPLAY_CRYPTO_MIN_RAW_SCORE if asset_class == "CRYPTO" else 40
    if raw_active_score > 0 and raw_active_score < _raw_floor:
        logger.debug(
            f"Pick rejected: score={raw_active_score:.1f} below raw display floor {_raw_floor} ({symbol})"
        )
        return False

    return True


def _smart_gate_failure_reason(pick: Dict[str, Any]) -> Optional[str]:
    """First Smart-gate failure as a stable code, or None if the pick passes."""
    if not passes_active_gate(pick):
        return "active_gate"

    if is_fear_greed_blocked(pick):
        return "fear_greed_blocked"

    _strat = str(pick.get("strategy", "") or "").strip()
    _tier = classify_strategy_tier(_strat) if _strat else SYSTEM_TIER_SANDBOX
    pick["_system_tier"] = _tier

    if pick.get("_hf_threshold_a"):
        logger.debug("Smart gate: HF threshold A (BT/FWD decay)")
        return "hf_threshold_a"

    if _ANTI_OVERFIT_AVAILABLE and _strat and not _has_passed_anti_overfit(_strat):
        _fwd_trades = max(
            _float(pick.get("strat_fwd_trades", 0)),
            _float(pick.get("strategy_fwd_trades", 0)),
            _float(pick.get("forward_trades", 0)),
        )
        _fwd_wr_ao = max(
            _ratio(pick.get("strat_fwd_wr")),
            _ratio(pick.get("strategy_fwd_wr")),
            _ratio(pick.get("forward_wr")),
        )
        _has_forward_evidence = _fwd_trades >= 10 and _fwd_wr_ao >= 0.40
        if not _has_forward_evidence:
            logger.debug(
                "Smart gate: anti-overfit BLOCKED (strategy %s not in registry, no fwd evidence)",
                _strat,
            )
            return "anti_overfit"
        logger.debug(
            "Smart gate: anti-overfit BYPASSED via forward evidence (strategy %s, fwd_trades=%.0f, fwd_wr=%.2f)",
            _strat,
            _fwd_trades,
            _fwd_wr_ao,
        )

    if not _has_source_provenance(pick):
        logger.debug("Smart gate: missing source provenance")
        return "missing_provenance"

    score = _float(pick.get("score", 0))

    if not _is_verified_pm_or_copy_pick(pick):
        if _concentration_penalty(pick) >= 10:
            logger.debug(
                "Smart gate: concentration penalty too high for non-verified pick"
            )
            return "concentration_penalty"
        if _concentration_risk(pick) == "HIGH":
            logger.debug("Smart gate: HIGH concentration risk for non-verified pick")
            return "concentration_risk_high"

    _ac = str(pick.get("asset_class", "CRYPTO")).upper()
    if _ac in _EQUITY_LIKE_AC:
        _min_score = SMART_PICKS_MIN_SCORE_EQUITY
    elif _ac == "FOREX":
        _min_score = SMART_PICKS_MIN_SCORE_FOREX
    elif _ac == "COMMODITY" or _ac == "COMMODITIES":
        _min_score = SMART_PICKS_MIN_SCORE_COMMODITY
    elif _ac == "BOND" or _ac == "BONDS":
        _min_score = SMART_PICKS_MIN_SCORE_BOND
    elif _ac == "FUTURES":
        _min_score = SMART_PICKS_MIN_SCORE_FUTURES
    elif _ac == "ETF" or _ac == "ETFS":
        _min_score = SMART_PICKS_MIN_SCORE_ETF
    else:
        _min_score = SMART_PICKS_MIN_SCORE
    if _tier == SYSTEM_TIER_SANDBOX:
        _sandbox_floor = 75
        _src_l = str(pick.get("source_system", "") or "").lower()
        _strat_l = str(pick.get("strategy", "") or "").lower()
        if _ac in _NON_CRYPTO_AC and (
            _src_l in ("non_crypto_consensus", "non_crypto_enhanced")
            or _strat_l == "non_crypto_consensus"
            or pick.get("enhanced") is True
        ):
            _sandbox_floor = 62
        _min_score = max(_min_score, _sandbox_floor)
    elif _tier == SYSTEM_TIER_PROVEN:
        _min_score = max(0, _min_score - 10)

    if score < _min_score:
        return "score_floor"

    _fwd_wr = _float(pick.get("forward_wr") or pick.get("strat_fwd_wr") or 0)
    if _fwd_wr > 1.5:
        _fwd_wr = _fwd_wr / 100.0
    if _fwd_wr > 0 and _fwd_wr < 0.40:
        logger.debug("Smart gate: forward_wr %.1f%% < 40%% floor", _fwd_wr * 100)
        return "forward_wr_low"

    health = str(pick.get("health_at_entry", "") or "").lower()
    if health == "panic":
        return "panic_health"

    rr = _trade_rr(pick)
    if rr < SMART_PICKS_MIN_RR:
        return "rr_below_min"

    rr = _float(pick.get("rr", pick.get("rr_ratio", pick.get("risk_reward", 0))))
    if rr > SMART_PICKS_MAX_RR and rr > 0:
        logger.debug("Smart gate: R:R %s exceeds ceiling %s", rr, SMART_PICKS_MAX_RR)
        return "rr_above_max"

    conf = _float(pick.get("confidence", 0))
    edge_wr = _effective_forward_wr_ratio(pick)
    edge_trades = _effective_forward_trades(pick)
    _raw_trust_score = pick.get("trust_score")
    trust_score = _float(_raw_trust_score) if _raw_trust_score is not None else None
    trust_label = str(pick.get("trust_label", "") or "").upper()
    trust_tier = _trust_tier(pick)
    wf_verdict = _wf_verdict(pick)
    tech_bucket = _technical_alignment_bucket(pick)
    sym_track_wr = _float(pick.get("sym_track_wr", 0))
    sym_track_total = _int(pick.get("sym_track_total", 0))
    crypto_trust_ok = trust_tier == "PROVEN" or (
        trust_score is not None and trust_score >= SMART_PICKS_MIN_TRUST_SCORE
    )
    crypto_overconfidence_ok = trust_tier == "PROVEN" or (
        edge_trades >= 20 and edge_wr >= 0.60
    )

    if conf < SMART_PICKS_MIN_CONFIDENCE:
        return "confidence_low"
    if _ac == "CRYPTO" and _tier == SYSTEM_TIER_SANDBOX:
        logger.debug("Smart gate: crypto SANDBOX strategy blocked")
        return "crypto_sandbox"
    if _ac == "CRYPTO" and not crypto_trust_ok:
        logger.debug("Smart gate: crypto trust below floor or unrated")
        return "crypto_trust"
    if (
        _ac == "CRYPTO"
        and conf >= SMART_PICKS_OVERCONFIDENCE_TRAP
        and not crypto_overconfidence_ok
    ):
        logger.debug(
            "Smart gate: crypto confidence %.3f trapped without proven edge", conf
        )
        return "crypto_overconfidence_trap"
    if conf > SMART_PICKS_MAX_CONFIDENCE and not (
        edge_trades >= 10 and edge_wr >= 0.60
    ):
        return "confidence_high_narrow"
    if trust_score is not None and trust_score < SMART_PICKS_MIN_TRUST_SCORE:
        return "trust_score_low"
    if (
        trust_label in BLOCKED_ACTIVE_TRUST_LABELS
        or trust_tier in BLOCKED_ACTIVE_TRUST_TIERS
    ):
        return "trust_blocked"
    if _has_direction_conflict(pick):
        return "direction_conflict"
    if sym_track_total >= 3 and sym_track_wr < 45:
        return "sym_track_wr_low"
    if wf_verdict in {"REJECTED", "BROKEN"}:
        return "wf_rejected"
    if tech_bucket in {"strong_opposition", "weak_opposition"}:
        return "tech_opposition"
    if tech_bucket in {"no_support", "weak_support"}:
        proven_contrarian = (
            trust_score is not None
            and trust_score >= 7
            and (
                wf_verdict in {"VIABLE", "STRONG", "ELITE"}
                or (edge_trades >= 20 and edge_wr >= 0.55)
            )
        )
        if not proven_contrarian:
            return "tech_weak_support"

    strat_fwd_wr = max(
        _ratio(pick.get("strat_fwd_wr")),
        _ratio(pick.get("strategy_fwd_wr")),
        _ratio(pick.get("forward_wr")),
    )
    strat_fwd_trades = max(
        _float(pick.get("strat_fwd_trades", 0)),
        _float(pick.get("strategy_fwd_trades", 0)),
        _float(pick.get("forward_trades", 0)),
    )
    if strat_fwd_wr > 0 and strat_fwd_wr < 0.35 and strat_fwd_trades >= 10:
        return "strat_fwd_wr_low"

    if _is_consensus_pick(pick) and edge_trades >= 10 and edge_wr < 0.45:
        return "consensus_no_edge"
    if _ac == "CRYPTO" and _is_consensus_pick(pick):
        if trust_tier != "PROVEN" and not (
            trust_score is not None
            and trust_score >= SMART_PICKS_MIN_TRUST_SCORE
            and edge_trades >= 10
            and edge_wr >= 0.50
        ):
            logger.debug("Smart gate: crypto consensus lacks trusted edge")
            return "crypto_consensus_untrusted"

    try:
        from alpha_engine.conviction_stack import audit_smart_gate_institutional_fail

        _cstack_fail = audit_smart_gate_institutional_fail(pick)
        if _cstack_fail:
            logger.debug("Smart gate: conviction_stack (%s)", _cstack_fail)
            return "conviction_stack"
    except Exception:
        pass

    return None


def passes_smart_gate(pick: Dict[str, Any]) -> bool:
    """
    Smart Picks gate — selects high-conviction picks using the golden
    criteria derived from 2,256+ closed pick analysis.

    Golden combo (68.2% WR, +4.67% avg PnL):
      PROVEN trust + agreement 1-2 + score 40-69

    Additional qualifiers from cross-AI analysis:
      - No panic health (24% WR)
      - Strategy fwd WR >= 35% if known
      - Prefer SWING mode, HTF alignment, R:R 2.0-3.0
    """
    return _smart_gate_failure_reason(pick) is None


def evaluate_smart_gate_funnel(pick: Dict[str, Any]) -> Tuple[bool, str]:
    """Return (passed, reason_code). reason_code is ``passed`` when ok (for histograms)."""
    code = _smart_gate_failure_reason(pick)
    if code is None:
        return True, "passed"
    return False, code


def summarize_smart_gate_funnel(picks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Histogram of first-failure codes over a list of picks (e.g. dashboard actives)."""
    from collections import Counter

    ctr: Counter[str] = Counter()
    passed = 0
    for raw in picks:
        code = _smart_gate_failure_reason(raw)
        if code is None:
            passed += 1
            ctr["passed"] += 1
        else:
            ctr[code] += 1
    return {
        "active_count": len(picks),
        "passed": passed,
        "first_failure_counts": dict(ctr.most_common()),
    }


def _is_verified_pm_or_copy_pick(pick: Dict[str, Any]) -> bool:
    """Return True for audited PM / pro-trader style sources we want to surface."""
    return _verified_pm_or_copy_bonus(pick) > 0


def _verified_pm_or_copy_bonus(pick: Dict[str, Any]) -> int:
    """Ranking bonus for verified PM / auditable pro-trader sources."""
    source = str(pick.get("source_system", "") or "").lower()
    strategy = str(pick.get("strategy", "") or "").lower()

    if source == "prediction_market_consensus":
        return 16
    # 2026-04-05 what-if: Polymarket direct signals were 2/2 correct (BTC LONG + ETH SHORT)
    # while pm_whale BTC SHORT consensus FAILED (BTC drifted +0.30% today). Direct
    # Polymarket probability > whale-derived aggregates. Reweighting.
    if source == "polymarket_signals" and strategy.startswith("copy_pm_"):
        return 16  # was 14 - direct PM with copy strategy = highest non-consensus
    if source == "polymarket_signals":
        return 14  # was 10 - direct PM probability validated on 2026-04-05
    if source == "pm_kalshi_signals":
        return 12
    if source == "pm_whale_signals" and strategy.startswith("copy_pm_"):
        return 12  # was 15 - reduced relative to direct Polymarket
    if source == "pm_whale_signals":
        return 10  # was 12 - whale aggregates can miss actual resolution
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
    Calculate a 0-100 Smart Score for ranking Smart Picks.

    Weights derived from golden criteria analysis (2,256+ closed picks,
    cross-validated by Claude, ChatGPT-Codex, KiloCode, Copilot):

    Component weights (total = 100):
      Base score (penalty-adjusted)    30 pts  — already encodes 13 factors
      R:R quality                      15 pts  — 2.0-3.0 = 71.6% WR (strongest)
      Strategy track record            15 pts  — largest Q1-Q4 WR spread
      Trust tier                       12 pts  — Spearman r=0.21
      Confidence sweet spot            10 pts  — 0.7-0.8 = 61.8% WR
      Technical alignment              10 pts  — 2/3+ = 76-86% WR
      Multi-source consensus            8 pts  — 5 strats = 44.7% WR
    """
    if not _has_valid_trade_geometry(pick):
        return 0.0

    score = 0.0
    edge_wr = _effective_forward_wr_ratio(pick)
    edge_trades = _effective_forward_trades(pick)
    proven_edge = edge_trades >= 10 and edge_wr >= 0.60
    decent_edge = edge_trades >= 5 and edge_wr >= 0.50
    weak_edge = edge_trades >= 10 and 0 < edge_wr < 0.35

    # 1. Base score (0-30 pts) — already encodes source system, strategy,
    #    trust, consensus, HTF, mode, health, overfit, etc.
    base = _float(pick.get("score", 0))
    score += min(base * 0.3, 30)

    # 2. R:R quality (0-15 pts) — strongest single technical signal
    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    rr = _trade_rr(pick)
    if 2.0 <= rr <= 3.0:
        score += 15  # Sweet spot: 71.6% WR
    elif 1.5 <= rr < 2.0:
        score += 10
    elif 1.0 <= rr < 1.5:
        score += 6
    elif rr > 3.0:
        score += 8  # Good but not as reliable as 2-3x
    elif rr > 0:
        score += 2

    # 3. Strategy forward WR (0-15 pts) — largest Q1-Q4 spread
    strat_fwd_wr = edge_wr
    strat_fwd_trades = edge_trades
    if strat_fwd_wr >= 0.60 and strat_fwd_trades >= 10:
        score += 15
    elif strat_fwd_wr >= 0.50 and strat_fwd_trades >= 5:
        score += 10
    elif strat_fwd_wr >= 0.40 and strat_fwd_trades >= 5:
        score += 5
    elif strat_fwd_wr > 0 and strat_fwd_wr < 0.35:
        pass  # No bonus for poor track records

    # 4. Trust tier (0-15 pts) — strongest scalar correlate
    # 2026-04-05: Closed-pick analysis on 3017 trades shows PROVEN tier
    # is 2.00x over-represented in winners vs losers (31.6% vs 15.8%).
    # RELIABLE is 0.76x under-represented in winners (34.7% vs 45.9%)
    # so it gets no extra boost. Bumping PROVEN strong-edge bonus from
    # +12 to +15 to reflect the 2x winner over-representation.
    trust_score_val = _float(pick.get("trust_score", 0))
    trust_label = str(pick.get("trust_label", "") or "").upper()
    trust_tier_val = _trust_tier(pick)
    system_tier = str(
        pick.get("_system_tier")
        or classify_strategy_tier(str(pick.get("strategy", "") or "").strip())
    ).upper()
    if trust_tier_val == "PROVEN" or trust_label == "PROVEN":
        score += 5 if weak_edge else 15
    elif trust_score_val >= 7:
        score += 10
    elif trust_score_val >= 5:
        score += 6
    elif trust_tier_val in ("BANNED", "AVOID"):
        pass  # No bonus

    # 2026-04-05: SWING x RELIABLE biggest fixable bleed - 36.4% WR on n=1043.
    # Apply -8 penalty specifically to SWING timeframe picks from RELIABLE tier.
    _tf_upper = str(pick.get("trade_timeframe", "") or "").upper()
    if _tf_upper == "SWING" and (
        trust_tier_val == "RELIABLE" or trust_label == "RELIABLE"
    ):
        score -= 8
        # No append to penalties list here (not in that function scope)

    # 2026-04-05: Cursor factor-ranking confirms RELIABLE tier is TOXIC across
    # all timeframes: 36.1% WR on n=1377 CRYPTO closed (-7.3pp vs baseline).
    # Apply -5 general penalty on CRYPTO RELIABLE picks not already caught by SWING combo.
    _asset_cls = str(pick.get("asset_class", "") or "").upper()
    if (
        _asset_cls == "CRYPTO"
        and _tf_upper != "SWING"
        and (trust_tier_val == "RELIABLE" or trust_label == "RELIABLE")
    ):
        score -= 5

    # 2026-04-05: grade=A on CRYPTO = 70.2% WR on n=84 (+26.8pp) per Cursor data.
    # Strong signal, rare occurrence. Boost to capture edge.
    _pick_grade = str(pick.get("grade", "") or "").upper()
    if _pick_grade == "A" and _asset_cls in ("CRYPTO", "EQUITY"):
        score += 8

    # POSITION timeframe on CRYPTO = 31.5% WR (-12pp lift). Anti-signal.
    if _asset_cls == "CRYPTO" and _tf_upper == "POSITION":
        score -= 5

    # 5. Confidence sweet spot (0-10 pts) — 0.7-0.8 = 61.8% WR
    conf = _float(pick.get("confidence", 0))
    if 0.70 <= conf <= 0.80:
        score += 10  # Empirical sweet spot
    elif 0.55 <= conf < 0.70:
        score += 5
    elif 0.80 < conf < SMART_PICKS_OVERCONFIDENCE_TRAP:
        score += 6
    elif SMART_PICKS_OVERCONFIDENCE_TRAP <= conf <= SMART_PICKS_MAX_CONFIDENCE:
        if trust_tier_val == "PROVEN" or (edge_trades >= 20 and edge_wr >= 0.60):
            score -= 2
        else:
            score -= 10
    elif conf > SMART_PICKS_MAX_CONFIDENCE and not proven_edge:
        score -= 6
    # 0.6-0.7 is NOT penalized here (already done in base score)

    # 6. Technical alignment (0-10 pts) — 2/3+ alignment = 76-86% WR
    tech_bucket = _technical_alignment_bucket(pick)
    if tech_bucket == "full_support":
        score += 10
    elif tech_bucket == "strong_support":
        score += 8
    elif tech_bucket == "weak_support":
        score += 2
    elif tech_bucket == "no_support":
        score -= 6
    elif tech_bucket == "weak_opposition":
        score -= 8
    elif tech_bucket == "strong_opposition":
        score -= 12

    # 7. Multi-source consensus (0-8 pts)
    # Consensus only deserves a meaningful bonus when the track record supports it.
    agreement = _float(pick.get("agreement_count", 0))
    source_systems = pick.get("source_systems", [])
    if isinstance(source_systems, str):
        source_systems = [s.strip() for s in source_systems.split(",") if s.strip()]
    n_sources = max(len(source_systems), int(agreement))
    trusted_consensus = (
        trust_tier_val == "PROVEN" or trust_score_val >= SMART_PICKS_MIN_TRUST_SCORE
    )
    if n_sources >= 5:
        if system_tier == SYSTEM_TIER_SANDBOX:
            score -= 4
        elif trusted_consensus and proven_edge:
            score += 4
        elif trusted_consensus and decent_edge:
            score += 2
        elif weak_edge:
            score -= 4
    elif n_sources >= 3:
        if system_tier == SYSTEM_TIER_SANDBOX:
            score -= 3
        elif trusted_consensus and (proven_edge or decent_edge):
            score += 4
        elif weak_edge:
            score -= 3
    elif n_sources == 2:
        if system_tier == SYSTEM_TIER_SANDBOX:
            score -= 1
        elif trusted_consensus and (proven_edge or decent_edge):
            score += 3
        elif weak_edge:
            score -= 1

    # Bonuses for verified/proven sources
    verified_alpha_bonus = _verified_pm_or_copy_bonus(pick)
    if verified_alpha_bonus:
        score += min(verified_alpha_bonus * 0.5, 8)

    strategy = pick.get("strategy", "")
    if strategy in PROVEN_INVERSE_STRATEGIES:
        score += 5

    concentration_penalty = _concentration_penalty(pick)
    if concentration_penalty:
        score -= concentration_penalty

    wf_verdict = _wf_verdict(pick)
    if wf_verdict in {"ELITE", "STRONG"}:
        score += 6
    elif wf_verdict == "VIABLE":
        score += 3
    elif wf_verdict in {"DECAYING", "WEAK", "WARNING"}:
        score -= 5
    elif wf_verdict in {"FAILING", "REJECTED", "BROKEN"}:
        score -= 12

    if _has_direction_conflict(pick):
        score -= 10

    return round(max(0.0, min(score, 100)), 1)


def classify_pick_quality(pick: Dict[str, Any]) -> str:
    """
    Classify a pick's quality tier based on score.
    Returns: 'SMART', 'ACTIVE', or 'REJECTED'

    All valid picks pass through to the dashboard. Tier is determined
    by score (which includes all quality penalties/bonuses).
    """
    if not passes_active_gate(pick):
        return "REJECTED"
    score = _float(pick.get("score", 0))
    if score >= SMART_PICKS_MIN_SCORE:
        return "SMART"
    return "ACTIVE"


def get_pick_rationale(pick: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate human-readable rationale for why a pick passed/failed gates.
    """
    rationale = {
        "quality_tier": classify_pick_quality(pick),
        "smart_score": calculate_smart_score(pick),
        "checks": {},
        "passed_all": True,
    }

    # Active gate checks
    checks = {
        "has_valid_status": str(pick.get("status", "")).upper()
        in {"", "OPEN", "ACTIVE", "PENDING", "LIVE"},
        "has_entry_price": _float(pick.get("entry_price", 0)) > 0,
        "has_tp_sl": _float(pick.get("take_profit", 0)) > 0
        and _float(pick.get("stop_loss", 0)) > 0,
        "valid_trade_geometry": _has_valid_trade_geometry(pick),
        "not_killed": pick.get("strategy", "").lower() not in _KILLED_STRATEGIES_LOWER,
        "not_15m": not _is_15m_model(pick.get("strategy", "")),
        "fresh_enough": True,  # Would need timestamp check
        "allowed_tier": _get_strategy_tier(pick.get("strategy", ""))
        in ALLOWED_SOURCE_TIERS,
    }

    # Smart gate checks (if applicable)
    if all(checks.values()):
        score = _smart_floor_score(pick)
        conf = _float(pick.get("confidence", 0))
        ml = _float(pick.get("ml_score", 0))

        smart_checks = {
            "high_score": score >= SMART_PICKS_MIN_SCORE,
            "confidence_sweet_spot": SMART_PICKS_MIN_CONFIDENCE
            <= conf
            <= SMART_PICKS_MAX_CONFIDENCE,
            "ml_validated": ml >= SMART_PICKS_MIN_ML_SCORE,
            "trustworthy": (
                pick.get("trust_score") in (None, "")
                or _float(pick.get("trust_score")) >= SMART_PICKS_MIN_TRUST_SCORE
            )
            and str(pick.get("trust_label", "") or "").upper() not in {"LOW", "AVOID"}
            and _trust_tier(pick) not in BLOCKED_ACTIVE_TRUST_TIERS,
            "good_rr": True,  # Would need calculation
        }
        checks.update(smart_checks)
        rationale["passed_all_smart"] = all(smart_checks.values())

    rationale["checks"] = checks
    rationale["passed_all"] = all(checks.values())

    return rationale


# ── KELLY POSITION SIZING (2026-04-06 — biggest missing piece per ChatGPT audit) ──
# Wires dynamic_kelly_sizer math into the scoring pipeline.
# Picks get a recommended_position_pct field for TV paper trading.

# Fear-greed symbol gate: hard block (not just penalty) for proven losers
_FEAR_GREED_BLOCKED_SYMBOLS = {"UNIUSDT", "APTUSDT", "OPUSDT"}


def is_fear_greed_blocked(pick: Dict[str, Any]) -> bool:
    """Return True if this is a fear_greed pick on a blocked symbol — hard reject."""
    strat = (pick.get("strategy") or "").lower()
    sym = (pick.get("symbol") or "").upper()
    if "fear_greed" in strat and sym in _FEAR_GREED_BLOCKED_SYMBOLS:
        return True
    return False


def calculate_kelly_position_pct(
    pick: Dict[str, Any],
    portfolio_dd_pct: float = 0.0,
    kelly_fraction: float = 0.25,
) -> float:
    """Calculate recommended position size % using half/quarter-Kelly with conviction scaling.

    Returns a percentage of portfolio balance (e.g. 3.5 = 3.5%).

    Formula:
        kelly_raw = (p * b - q) / b
        where p = win_rate, q = 1-p, b = avg_win / avg_loss
        position = kelly_raw * kelly_fraction * conviction_mult * dd_mult

    Conviction multiplier (from final score):
        score >= 70: 1.0x (full size)
        score 50-69: 0.6x (moderate)
        score 30-49: 0.3x (small)
        score < 30:  0.0x (don't trade)

    Drawdown multiplier:
        DD < 5%:   1.0x
        DD 5-10%:  0.75x
        DD 10-15%: 0.50x
        DD > 15%:  0.25x (survival mode)
    """
    MIN_SIZE = 0.5  # Floor: 0.5% of portfolio
    MAX_SIZE = 10.0  # Ceiling: 10% of portfolio
    DEFAULT_SIZE = 2.0

    # Hard block
    if is_fear_greed_blocked(pick):
        return 0.0

    # Get strategy×symbol WR from dynamic registry or forward_wr
    strat = (pick.get("strategy") or "").strip()
    sym = (pick.get("symbol") or "").upper().strip()
    _dyn = _STRAT_SYM_WR_CACHE.get((strat, sym))

    if _dyn and _dyn["n"] >= 10:
        wr = _dyn["wr"]
        avg_pnl = _dyn["avg_pnl"]
    else:
        wr = _effective_forward_wr_ratio(pick)
        avg_pnl = 0.0  # Unknown, use default

    if wr <= 0 or wr >= 1.0:
        return DEFAULT_SIZE

    # Estimate avg_win and avg_loss from WR and avg_pnl
    # If we have strat×sym data with avg_pnl, use that for direction
    # Otherwise fall back to generic R:R ratio
    rr = _trade_rr(pick)
    if rr <= 0:
        rr = 1.5  # default

    # Kelly formula: f* = (p * b - q) / b
    p = wr
    q = 1.0 - p
    b = rr  # approximate avg_win/avg_loss ratio
    kelly_raw = (p * b - q) / b if b > 0 else 0.0

    if kelly_raw <= 0:
        return MIN_SIZE  # No edge detected — minimum position

    # Apply kelly fraction (quarter-Kelly = institutional standard)
    kelly_sized = kelly_raw * kelly_fraction * 100.0  # Convert to percentage

    # Conviction multiplier from final score
    score = _float(pick.get("score") or pick.get("elite_score") or 0)
    if score >= 70:
        conv_mult = 1.0
    elif score >= 50:
        conv_mult = 0.6
    elif score >= 30:
        conv_mult = 0.3
    else:
        return 0.0  # Don't trade low-conviction picks

    # Drawdown multiplier
    if portfolio_dd_pct < 5.0:
        dd_mult = 1.0
    elif portfolio_dd_pct < 10.0:
        dd_mult = 0.75
    elif portfolio_dd_pct < 15.0:
        dd_mult = 0.50
    else:
        dd_mult = 0.25

    position_pct = kelly_sized * conv_mult * dd_mult
    return max(MIN_SIZE, min(MAX_SIZE, round(position_pct, 2)))
