#!/usr/bin/env python3
"""
ALPHA ENGINE -- Adaptive TP/SL Optimizer (MFE/MAE-driven)
==========================================================
Uses actual Maximum Favorable Excursion (MFE) and Maximum Adverse Excursion
(MAE) data from closed picks to set optimal take-profit and stop-loss levels.

Problem: Static TP/SL produces R:R 2.0+ which has only 28.4% WR because TPs
are unreachable. R:R 1.0-1.5 has 52.5% WR (best). This module sets data-driven
TP/SL per-strategy and per-symbol instead of static percentages.

Algorithm:
  - TP = 75th percentile of MFE for winning trades (where price actually goes)
  - SL = 90th percentile of MAE for losing trades (how far it drops before out)
  - If TP/SL ratio < 1.0, fall back to defaults (no edge)
  - Minimum 10 trades per bucket to compute adaptive levels
  - Per-symbol ATR normalization for volatility differences

Stdlib + json only -- no scipy/pandas. numpy allowed but not required.

Usage:
    from adaptive_tp_sl import get_optimal_tp_sl, refresh_adaptive_levels
    tp, sl = get_optimal_tp_sl("ema_crossover", "BTCUSDT", 87000.0)
    refresh_adaptive_levels()  # recompute from latest closed_picks.json
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
DATA_DIR = _THIS_DIR / "data"
CLOSED_PICKS_PATH = DATA_DIR / "closed_picks.json"
CANONICAL_PICKS_PATH = _REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUTPUT_PATH = DATA_DIR / "adaptive_tp_sl.json"

# Exit reasons that represent a real TP/SL hit (not a timeout or force-close).
# Match by uppercase prefix because the field is parameterized in production
# (e.g. "STOP_LOSS -2.4% (ATR stop=303.24)").
DEFINITIVE_EXIT_PREFIXES = ("TP", "TAKE", "SL", "STOP")

# Exit reasons that mean the pick was administratively closed without hitting
# TP or SL — must be excluded from MFE/MAE calibration because they don't
# reflect a real market outcome. Some come from auto-expiry sweeps, others
# from upstream filter/grade gates rejecting picks after they were opened.
NON_DEFINITIVE_EXIT_PREFIXES = (
    "TIME",          # TIME_EXIT, TIME_EXPIRY, TIME_EXIT (7D)
    "EXPIR",         # EXPIRED, EXPIRY
    "FORCE",         # FORCE_CLOSED_TOXIC, FORCED
    "AUTO_EXP",      # auto_expire_7d
    "MAX",           # MAX_HOLD_*, MAX_DRAWDOWN
    "GRADE_GATE",    # admin filter
    "PURGE",         # PURGE_FOREX_PENNY, etc
    "STRATEGY",      # STRATEGY_KILLED, STRATEGY_BLOCKED
    "PRICE_RESOLVED",  # admin re-pricing
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MIN_TRADES_STRATEGY = 50      # Minimum closed trades per strategy (raised
                              # from 10 after bootstrap CI revealed small-n
                              # calibrations were noise — e.g.
                              # volume_spike_breakout n=34 produced PF CI
                              # [0.25, 1.72] but the calibrator treated its
                              # outlier-driven R:R as edge. Strategies with
                              # fewer trades fall back to asset-class defaults.)
MIN_TRADES_SYMBOL = 20        # Minimum closed trades per symbol (raised from 8
                              # for the same reason)
MIN_TP_SL_RATIO = 1.0         # If adaptive TP/SL < 1.0, no edge -- use defaults

# Hard floors/caps (as fractions, e.g. 0.02 = 2%)
MIN_TP_PCT = 0.005            # 0.5% floor
MAX_TP_PCT = 0.15             # 15% cap
MIN_SL_PCT = 0.003            # 0.3% floor
MAX_SL_PCT = 0.10             # 10% cap

# Default TP/SL by asset class (fractions)
DEFAULTS = {
    "crypto":    {"tp_pct": 0.03,  "sl_pct": 0.02},   # 3% TP, 2% SL — R:R 1.5 sweet spot (52.5% WR vs 28.4% at R:R 2.0+)
    "forex":     {"tp_pct": 0.003, "sl_pct": 0.002},   # 0.3% TP, 0.2% SL
    "equity":    {"tp_pct": 0.03,  "sl_pct": 0.02},    # 3% TP, 2% SL
    "stock":     {"tp_pct": 0.03,  "sl_pct": 0.02},
    "commodity": {"tp_pct": 0.03,  "sl_pct": 0.02},
    "on-chain":  {"tp_pct": 0.03,  "sl_pct": 0.02},   # Tightened to R:R 1.5 sweet spot
}

# Default ATR % by category (for normalization fallback)
DEFAULT_ATR_PCT = {
    "crypto": 3.0, "forex": 0.3, "equity": 1.5, "stock": 1.5,
    "commodity": 2.0, "on-chain": 3.0,
}

# In-memory cache of adaptive levels (loaded from JSON or computed)
_CACHE: dict = {}
_CACHE_LOADED = False


# ---------------------------------------------------------------------------
# Math helpers (no numpy/scipy)
# ---------------------------------------------------------------------------

def _percentile(values: list, pct: float) -> float:
    """Compute pct-th percentile (0-100 scale) with linear interpolation."""
    if not values:
        return 0.0
    s = sorted(values)
    k = (pct / 100.0) * (len(s) - 1)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def _median(values: list) -> float:
    return _percentile(values, 50.0)


def _mean(values: list) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_closed_picks() -> list:
    """Load closed picks with merge-conflict handling."""
    if not CLOSED_PICKS_PATH.exists():
        return []
    try:
        with open(CLOSED_PICKS_PATH, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        # Strip git merge conflict markers
        clean_lines = []
        in_theirs = False
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("<<<<<<"):
                continue
            if stripped.startswith("======"):
                in_theirs = True
                continue
            if stripped.startswith(">>>>>>"):
                in_theirs = False
                continue
            if in_theirs:
                continue
            clean_lines.append(line)
        cleaned = "\n".join(clean_lines)
        data = json.loads(cleaned)
        if isinstance(data, list):
            return [p for p in data if isinstance(p, dict)]
        return []
    except (json.JSONDecodeError, OSError) as e:
        print(f"  [ADAPTIVE_TP_SL] Warning: could not load closed_picks.json: {e}")
        return []


def _normalize_category(cat: str) -> str:
    cat = (cat or "crypto").lower().strip()
    mapping = {"onchain": "crypto", "etf": "equity", "bond": "equity", "futures": "commodity"}
    return mapping.get(cat, cat)


def _pick_category(pick: dict) -> str:
    """Get a category for a pick, preferring `category` then `asset_class`.

    The canonical dashboard dataset only populates `asset_class` (100%) and
    leaves `category` blank for ~80% of picks, so we must fall back.
    """
    return _normalize_category(
        pick.get("category") or pick.get("asset_class") or "crypto"
    )


def _is_definitive_exit(pick: dict) -> bool:
    """True if the pick was closed by a real market outcome (TP/SL hit), not
    by a timeout, auto-expiry, or admin filter.

    Uses a denylist + status fallback because production exit_reason values
    are inconsistent: some say cause ("STOP_LOSS -2.4%"), some say outcome
    ("WON" / "LOST"), and some are admin labels ("GRADE_GATE", "EXPIRED").

    Logic:
      1. If exit_reason starts with a non-definitive prefix → False
      2. If status is WON/LOST and pick has non-zero pnl → True
      3. If exit_reason starts with TP/TAKE/SL/STOP → True
      4. Otherwise → False
    """
    er = str(pick.get("exit_reason") or "").upper().lstrip()
    if er.startswith(NON_DEFINITIVE_EXIT_PREFIXES):
        return False
    status = str(pick.get("status") or "").upper()
    if status in ("WON", "LOST"):
        pnl = pick.get("pnl_pct")
        if pnl is not None and pnl != 0:
            return True
    if er.startswith(DEFINITIVE_EXIT_PREFIXES):
        return True
    return False


def _load_canonical_picks() -> list:
    """Load closed picks from the canonical dashboard dataset.

    `audit_dashboard/data/dashboard_data.json:picks.recent_closed` is the
    authoritative record used by the audit dashboard. The legacy
    `closed_picks.json` has only ~22% pick overlap with this and is dominated
    by a single losing strategy (`quan_engine_scalp` at ~82%), which
    contaminated TP/SL calibration for every other strategy in the system.
    """
    if not CANONICAL_PICKS_PATH.exists():
        return []
    try:
        with open(CANONICAL_PICKS_PATH, "r", encoding="utf-8", errors="replace") as f:
            data = json.load(f)
        rc = data.get("picks", {}).get("recent_closed", [])
        return [p for p in rc if isinstance(p, dict)]
    except (json.JSONDecodeError, OSError) as e:
        print(f"  [ADAPTIVE_TP_SL] Warning: could not load canonical dataset: {e}")
        return []


def _load_picks_for_calibration() -> list:
    """Load picks for TP/SL calibration. Prefers canonical, falls back to legacy.

    Always filters to definitive exits (TP/SL hits) — timeouts and force-closes
    are excluded because they represent infrastructure decisions, not real
    market outcomes, and they pull MFE/MAE percentiles toward random.
    """
    canonical = _load_canonical_picks()
    if canonical:
        before = len(canonical)
        filtered = [p for p in canonical if _is_definitive_exit(p)]
        print(
            f"  [ADAPTIVE_TP_SL] canonical: {before} picks → "
            f"{len(filtered)} definitive ({100*len(filtered)/max(before,1):.1f}%)"
        )
        return filtered
    legacy = _load_closed_picks()
    before = len(legacy)
    filtered = [p for p in legacy if _is_definitive_exit(p)]
    print(
        f"  [ADAPTIVE_TP_SL] canonical missing; legacy fallback: "
        f"{before} → {len(filtered)} definitive "
        f"({100*len(filtered)/max(before,1):.1f}%)"
    )
    return filtered


def _infer_direction(pick: dict) -> str:
    d = (pick.get("direction") or "").upper()
    if d in ("LONG", "SHORT"):
        return d
    sig = (pick.get("signal_type") or "BUY").upper()
    return "SHORT" if sig == "SELL" else "LONG"


# ---------------------------------------------------------------------------
# MFE/MAE extraction per pick
# ---------------------------------------------------------------------------

def _extract_mfe_mae_pct(pick: dict) -> tuple:
    """
    Extract MFE and MAE as positive percentages (0-100 scale) from a closed pick.
    Returns (mfe_pct, mae_pct) or (None, None) if unusable.

    Priority:
      1. Explicit mfe_pct/mae_pct in extra_json
      2. Explicit mfe/mae fields on pick
      3. Derived from entry/exit/TP/SL/high_water_mark
      4. pnl_pct as last-resort proxy
    """
    entry = pick.get("entry_price", 0)
    if not entry or entry <= 0:
        return (None, None)

    direction = _infer_direction(pick)
    status = str(pick.get("status", "")).upper()
    exit_reason = str(pick.get("exit_reason", "")).upper()
    is_winner = status == "WON" or (pick.get("pnl_pct") or 0) > 0

    # --- Priority 1: extra_json fields ---
    extra = {}
    ej = pick.get("extra_json")
    if isinstance(ej, str):
        try:
            extra = json.loads(ej)
        except (json.JSONDecodeError, TypeError):
            pass
    elif isinstance(ej, dict):
        extra = ej

    for src in [extra, pick.get("extra") or {}, pick]:
        mfe_raw = src.get("mfe_pct") or src.get("mfe")
        mae_raw = src.get("mae_pct") or src.get("mae")
        if mfe_raw is not None and mae_raw is not None:
            try:
                mfe_v = abs(float(mfe_raw))
                mae_v = abs(float(mae_raw))
                # Convert to percentage if stored as fraction (< 1.0 likely fraction)
                if mfe_v < 1.0 and mfe_v > 0:
                    mfe_v *= 100.0
                if mae_v < 1.0 and mae_v > 0:
                    mae_v *= 100.0
                if mfe_v > 0 or mae_v > 0:
                    return (mfe_v, mae_v)
            except (TypeError, ValueError):
                pass

    # --- Priority 2: Derive from prices ---
    exit_price = pick.get("exit_price", 0)
    tp = pick.get("take_profit", 0)
    sl = pick.get("stop_loss", 0)
    hwm = pick.get("high_water_mark", 0)
    atr = pick.get("atr_at_entry", 0)
    hold_days = pick.get("hold_days", 0) or 0

    # ATR as pct for approximation
    if atr and atr > 0:
        atr_pct = (atr / entry) * 100.0
    else:
        norm_cat = _normalize_category(pick.get("category", "crypto"))
        atr_pct = DEFAULT_ATR_PCT.get(norm_cat, 3.0)

    if exit_price and exit_price > 0:
        realized_pct = abs(exit_price - entry) / entry * 100.0

        if is_winner:
            # MFE: at least the TP distance or realized gain
            if "TP" in exit_reason and tp and tp > 0:
                tp_dist_pct = abs(tp - entry) / entry * 100.0
                mfe_pct = max(tp_dist_pct, realized_pct)
            else:
                # Non-TP exit (trailing, time) -- MFE exceeded realized
                extra_move = atr_pct * max(hold_days, 0.5) * 0.2
                mfe_pct = realized_pct + extra_move

            # MAE for winners: small drawdown before recovery
            if hwm and hwm > 0 and hwm != entry:
                mae_pct = atr_pct * max(hold_days, 0.5) * 0.25
            else:
                mae_pct = atr_pct * max(hold_days, 0.5) * 0.3
            return (max(mfe_pct, 0.0), max(mae_pct, 0.0))

        else:
            # Loser: MAE >= SL distance or realized loss
            if "SL" in exit_reason and sl and sl > 0:
                sl_dist_pct = abs(sl - entry) / entry * 100.0
                mae_pct = max(sl_dist_pct, realized_pct)
            else:
                mae_pct = realized_pct

            # MFE for losers: some favorable move before reversal
            if hwm and hwm > 0 and abs(hwm - entry) > 0:
                mfe_pct = abs(hwm - entry) / entry * 100.0
            else:
                mfe_pct = atr_pct * max(hold_days, 0.5) * 0.2
            return (max(mfe_pct, 0.0), max(mae_pct, 0.0))

    # --- Priority 3: pnl_pct proxy ---
    pnl = pick.get("pnl_pct")
    if pnl is not None:
        pnl_f = abs(float(pnl)) * 100.0  # convert to pct
        if pnl_f > 0:
            if is_winner:
                return (pnl_f, pnl_f * 0.3)
            else:
                return (pnl_f * 0.2, pnl_f)

    return (None, None)


# ---------------------------------------------------------------------------
# Core computation: per-strategy and per-symbol optimal TP/SL
# ---------------------------------------------------------------------------

def _compute_strategy_levels(picks: list) -> dict:
    """
    Compute optimal TP/SL per strategy using MFE/MAE percentiles.

    TP = 75th percentile of MFE for winning trades
    SL = 90th percentile of MAE for losing trades
    """
    terminal = {"WON", "LOST", "CLOSED", "EXPIRED"}

    # Group by strategy
    by_strategy: dict = {}
    for p in picks:
        strat = p.get("strategy", "unknown")
        if str(p.get("status", "")).upper() not in terminal:
            continue
        by_strategy.setdefault(strat, []).append(p)

    results = {}
    for strat, strat_picks in by_strategy.items():
        if len(strat_picks) < MIN_TRADES_STRATEGY:
            continue

        winner_mfes = []
        winner_maes = []
        loser_maes = []
        loser_mfes = []
        all_mfes = []
        all_maes = []

        for p in strat_picks:
            mfe, mae = _extract_mfe_mae_pct(p)
            if mfe is None or mae is None:
                continue
            all_mfes.append(mfe)
            all_maes.append(mae)
            is_winner = str(p.get("status", "")).upper() == "WON" or (p.get("pnl_pct") or 0) > 0
            if is_winner:
                winner_mfes.append(mfe)
                winner_maes.append(mae)
            else:
                loser_maes.append(mae)
                loser_mfes.append(mfe)

        if len(all_mfes) < MIN_TRADES_STRATEGY:
            continue

        # TP = p75 of winner MFE (where price actually goes before reversing)
        # Fallback to p75 of all MFE if few winners
        if len(winner_mfes) >= 5:
            optimal_tp_pct = _percentile(winner_mfes, 75.0) / 100.0
        else:
            optimal_tp_pct = _percentile(all_mfes, 75.0) / 100.0

        # SL = p90 of loser MAE (how far price goes before stopping out)
        # Fallback to p90 of all MAE if few losers
        if len(loser_maes) >= 5:
            optimal_sl_pct = _percentile(loser_maes, 90.0) / 100.0
        else:
            optimal_sl_pct = _percentile(all_maes, 90.0) / 100.0

        # Clamp to floors/caps
        optimal_tp_pct = max(MIN_TP_PCT, min(optimal_tp_pct, MAX_TP_PCT))
        optimal_sl_pct = max(MIN_SL_PCT, min(optimal_sl_pct, MAX_SL_PCT))

        # Win rate (compute first so the edge gate can use it)
        wins = sum(1 for p in strat_picks if str(p.get("status", "")).upper() == "WON"
                   or (p.get("pnl_pct") or 0) > 0)
        win_rate = wins / len(strat_picks) if strat_picks else 0.0

        # Edge gate: must clear BOTH R:R >= 1.0 AND observed WR > breakeven WR.
        # Breakeven WR for a given R:R is 1/(1+R:R). Without the WR check, a
        # strategy can have R:R 1.5 but only hit TP 32% of the time and still
        # be flagged "has_edge" — which is how enhanced_ml_A_xgboost (PF CI
        # [0.49, 1.03] per bootstrap) was passing the old gate.
        tp_sl_ratio = optimal_tp_pct / optimal_sl_pct if optimal_sl_pct > 0 else 0.0
        breakeven_wr = 1.0 / (1.0 + tp_sl_ratio) if tp_sl_ratio > 0 else 1.0
        has_edge = (
            tp_sl_ratio >= MIN_TP_SL_RATIO
            and win_rate > breakeven_wr + 0.02  # 2pp safety margin
        )

        # Category for this strategy (majority vote, falling back to asset_class)
        cats = [_pick_category(p) for p in strat_picks]
        category = max(set(cats), key=cats.count) if cats else "crypto"

        results[strat] = {
            "optimal_tp_pct": round(optimal_tp_pct, 6),
            "optimal_sl_pct": round(optimal_sl_pct, 6),
            "tp_sl_ratio": round(tp_sl_ratio, 4),
            "has_edge": has_edge,
            "sample_size": len(all_mfes),
            "total_trades": len(strat_picks),
            "wins": wins,
            "win_rate": round(win_rate, 4),
            "category": category,
            "median_mfe_pct": round(_median(all_mfes), 4),
            "median_mae_pct": round(_median(all_maes), 4),
            "p75_winner_mfe_pct": round(_percentile(winner_mfes, 75.0), 4) if winner_mfes else None,
            "p90_loser_mae_pct": round(_percentile(loser_maes, 90.0), 4) if loser_maes else None,
            "edge_ratio": round(
                (_median(all_mfes) / _median(all_maes)) if _median(all_maes) > 0 else 0.0, 4
            ),
        }

    return results


def _compute_symbol_levels(picks: list) -> dict:
    """
    Compute per-symbol optimal TP/SL, ATR-normalized.

    Some symbols are far more volatile (micro-cap crypto vs EUR/USD),
    so per-symbol calibration captures this.
    """
    terminal = {"WON", "LOST", "CLOSED", "EXPIRED"}

    by_symbol: dict = {}
    for p in picks:
        sym = p.get("symbol", "UNKNOWN")
        if str(p.get("status", "")).upper() not in terminal:
            continue
        by_symbol.setdefault(sym, []).append(p)

    results = {}
    for sym, sym_picks in by_symbol.items():
        if len(sym_picks) < MIN_TRADES_SYMBOL:
            continue

        mfes = []
        maes = []
        atrs = []

        for p in sym_picks:
            mfe, mae = _extract_mfe_mae_pct(p)
            if mfe is not None and mae is not None:
                mfes.append(mfe)
                maes.append(mae)
            atr = p.get("atr_at_entry")
            entry = p.get("entry_price", 0)
            if atr and atr > 0 and entry and entry > 0:
                atrs.append((atr / entry) * 100.0)

        if len(mfes) < MIN_TRADES_SYMBOL:
            continue

        # Optimal levels
        optimal_tp_pct = _percentile(mfes, 75.0) / 100.0
        optimal_sl_pct = _percentile(maes, 90.0) / 100.0

        optimal_tp_pct = max(MIN_TP_PCT, min(optimal_tp_pct, MAX_TP_PCT))
        optimal_sl_pct = max(MIN_SL_PCT, min(optimal_sl_pct, MAX_SL_PCT))

        tp_sl_ratio = optimal_tp_pct / optimal_sl_pct if optimal_sl_pct > 0 else 0.0

        category = _pick_category(sym_picks[0])
        avg_atr_pct = _mean(atrs) if atrs else DEFAULT_ATR_PCT.get(category, 3.0)

        results[sym] = {
            "optimal_tp_pct": round(optimal_tp_pct, 6),
            "optimal_sl_pct": round(optimal_sl_pct, 6),
            "tp_sl_ratio": round(tp_sl_ratio, 4),
            "sample_size": len(mfes),
            "category": category,
            "avg_atr_pct": round(avg_atr_pct, 4),
            "median_mfe_pct": round(_median(mfes), 4),
            "median_mae_pct": round(_median(maes), 4),
        }

    return results


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def refresh_adaptive_levels(closed_picks: Optional[list] = None) -> dict:
    """
    Recompute adaptive TP/SL from closed picks and save to JSON.

    Args:
        closed_picks: Pre-loaded list, or None to load from disk.

    Returns:
        Full analysis dict with per_strategy, per_symbol, and metadata.
    """
    global _CACHE, _CACHE_LOADED

    if closed_picks is None:
        closed_picks = _load_picks_for_calibration()

    strategy_levels = _compute_strategy_levels(closed_picks)
    symbol_levels = _compute_symbol_levels(closed_picks)

    # Summary stats
    total_strategies = len(strategy_levels)
    strategies_with_edge = sum(1 for v in strategy_levels.values() if v["has_edge"])
    avg_tp = _mean([v["optimal_tp_pct"] for v in strategy_levels.values()]) if strategy_levels else 0.0
    avg_sl = _mean([v["optimal_sl_pct"] for v in strategy_levels.values()]) if strategy_levels else 0.0

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_closed_picks": len(closed_picks),
        "strategies_analyzed": total_strategies,
        "strategies_with_edge": strategies_with_edge,
        "symbols_analyzed": len(symbol_levels),
        "avg_optimal_tp_pct": round(avg_tp, 6),
        "avg_optimal_sl_pct": round(avg_sl, 6),
        "defaults": DEFAULTS,
        "per_strategy": strategy_levels,
        "per_symbol": symbol_levels,
    }

    # Save to disk
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        print(f"  [ADAPTIVE_TP_SL] Saved analysis to {OUTPUT_PATH.name}: "
              f"{total_strategies} strategies ({strategies_with_edge} with edge), "
              f"{len(symbol_levels)} symbols")
    except OSError as e:
        print(f"  [ADAPTIVE_TP_SL] Warning: could not save: {e}")

    _CACHE = result
    _CACHE_LOADED = True
    return result


def _ensure_cache() -> dict:
    """Load cache from disk if not yet loaded."""
    global _CACHE, _CACHE_LOADED
    if _CACHE_LOADED:
        return _CACHE

    # Try loading from saved JSON first (faster than recomputing)
    if OUTPUT_PATH.exists():
        try:
            with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
                _CACHE = json.load(f)
            _CACHE_LOADED = True
            return _CACHE
        except (json.JSONDecodeError, OSError):
            pass

    # Fall back to full recomputation
    return refresh_adaptive_levels()


def get_optimal_tp_sl(
    strategy: str,
    symbol: str,
    entry_price: float,
    category: str = "crypto",
    direction: str = "LONG",
) -> tuple:
    """
    Get optimal TP and SL prices for a new pick.

    Resolution order:
      1. Per-strategy level (if strategy has >= MIN_TRADES_STRATEGY and edge)
      2. Per-symbol level (if symbol has >= MIN_TRADES_SYMBOL)
      3. Asset-class defaults

    Args:
        strategy: Strategy name (e.g. "ema_crossover")
        symbol: Trading symbol (e.g. "BTCUSDT")
        entry_price: Entry price
        category: Asset category ("crypto", "forex", "equity", etc.)
        direction: "LONG" or "SHORT"

    Returns:
        (tp_price, sl_price) tuple
    """
    cache = _ensure_cache()
    norm_cat = _normalize_category(category)
    is_short = direction.upper() == "SHORT"

    tp_pct = None
    sl_pct = None
    source = "default"

    # 1. Per-strategy override
    strat_data = cache.get("per_strategy", {}).get(strategy)
    if strat_data and strat_data.get("has_edge") and strat_data.get("sample_size", 0) >= MIN_TRADES_STRATEGY:
        tp_pct = strat_data["optimal_tp_pct"]
        sl_pct = strat_data["optimal_sl_pct"]
        source = "strategy"

    # 2. Per-symbol override (blend with strategy if both available)
    sym_data = cache.get("per_symbol", {}).get(symbol)
    if sym_data and sym_data.get("sample_size", 0) >= MIN_TRADES_SYMBOL:
        sym_tp = sym_data["optimal_tp_pct"]
        sym_sl = sym_data["optimal_sl_pct"]

        if tp_pct is not None:
            # Blend: 60% strategy, 40% symbol (strategy is more specific)
            tp_pct = tp_pct * 0.6 + sym_tp * 0.4
            sl_pct = sl_pct * 0.6 + sym_sl * 0.4
            source = "strategy+symbol"
        else:
            tp_pct = sym_tp
            sl_pct = sym_sl
            source = "symbol"

    # 3. Defaults
    if tp_pct is None:
        defaults = DEFAULTS.get(norm_cat, DEFAULTS["crypto"])
        tp_pct = defaults["tp_pct"]
        sl_pct = defaults["sl_pct"]
        source = "default"

    # Final clamp
    tp_pct = max(MIN_TP_PCT, min(tp_pct, MAX_TP_PCT))
    sl_pct = max(MIN_SL_PCT, min(sl_pct, MAX_SL_PCT))

    # Convert to prices
    if is_short:
        tp_price = round(entry_price * (1.0 - tp_pct), 8)
        sl_price = round(entry_price * (1.0 + sl_pct), 8)
    else:
        tp_price = round(entry_price * (1.0 + tp_pct), 8)
        sl_price = round(entry_price * (1.0 - sl_pct), 8)

    return (tp_price, sl_price)


def get_adaptive_info(strategy: str, symbol: str) -> dict:
    """
    Get diagnostic info about what adaptive levels would be used for a pick.
    Useful for logging/debugging.
    """
    cache = _ensure_cache()
    strat_data = cache.get("per_strategy", {}).get(strategy, {})
    sym_data = cache.get("per_symbol", {}).get(symbol, {})

    source = "default"
    if strat_data and strat_data.get("has_edge"):
        source = "strategy"
        if sym_data and sym_data.get("sample_size", 0) >= MIN_TRADES_SYMBOL:
            source = "strategy+symbol"
    elif sym_data and sym_data.get("sample_size", 0) >= MIN_TRADES_SYMBOL:
        source = "symbol"

    return {
        "source": source,
        "strategy_data": strat_data if strat_data else None,
        "symbol_data": sym_data if sym_data else None,
    }


def apply_adaptive_tp_sl(picks: list, closed_picks: Optional[list] = None) -> list:
    """
    Apply adaptive TP/SL to a list of active picks (in-place mutation).

    This is the main integration point for production_scanner.py.
    Call after picks are generated but before quality gates.

    Args:
        picks: List of pick dicts with entry_price, take_profit, stop_loss.
        closed_picks: Pre-loaded closed picks, or None to use cached/disk data.

    Returns:
        Same list (mutated in place) with updated take_profit/stop_loss.
    """
    if closed_picks is not None:
        refresh_adaptive_levels(closed_picks)
    else:
        _ensure_cache()

    adapted = 0
    for pick in picks:
        entry = pick.get("entry_price", 0)
        if not entry or entry <= 0:
            continue

        strategy = pick.get("strategy", "unknown")
        symbol = pick.get("symbol", "UNKNOWN")
        category = pick.get("category", "crypto")
        direction = _infer_direction(pick)

        tp_price, sl_price = get_optimal_tp_sl(
            strategy=strategy,
            symbol=symbol,
            entry_price=entry,
            category=category,
            direction=direction,
        )

        info = get_adaptive_info(strategy, symbol)
        source = info["source"]

        # Only override if we have data-driven levels (not defaults)
        if source == "default":
            continue

        old_tp = pick.get("take_profit", 0) or 0
        old_sl = pick.get("stop_loss", 0) or 0

        pick["take_profit"] = tp_price
        pick["stop_loss"] = sl_price
        pick["_adaptive_tp_sl_source"] = source
        pick["_adaptive_tp_sl_old_tp"] = old_tp
        pick["_adaptive_tp_sl_old_sl"] = old_sl

        adapted += 1

    print(f"  [ADAPTIVE_TP_SL] Overrode TP/SL on {adapted}/{len(picks)} picks "
          f"(strategy/symbol data-driven)")

    return picks


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 70)
    print("ADAPTIVE TP/SL OPTIMIZER -- MFE/MAE-driven")
    print("=" * 70)

    picks = _load_closed_picks()
    print(f"Loaded {len(picks)} closed picks")

    result = refresh_adaptive_levels(picks)

    print(f"\nStrategies analyzed: {result['strategies_analyzed']}")
    print(f"Strategies with edge: {result['strategies_with_edge']}")
    print(f"Symbols analyzed: {result['symbols_analyzed']}")
    print(f"Avg optimal TP: {result['avg_optimal_tp_pct']*100:.2f}%")
    print(f"Avg optimal SL: {result['avg_optimal_sl_pct']*100:.2f}%")

    print("\n--- Per-Strategy Optimal Levels ---")
    for strat, data in sorted(result["per_strategy"].items(),
                               key=lambda x: x[1].get("win_rate", 0), reverse=True):
        edge_marker = "+" if data["has_edge"] else "-"
        print(f"  [{edge_marker}] {strat:40s} | "
              f"TP={data['optimal_tp_pct']*100:5.2f}% | "
              f"SL={data['optimal_sl_pct']*100:5.2f}% | "
              f"R:R={data['tp_sl_ratio']:4.2f} | "
              f"WR={data['win_rate']*100:5.1f}% | "
              f"n={data['sample_size']}")

    print("\n--- Per-Symbol Optimal Levels (top 20) ---")
    for sym, data in sorted(result["per_symbol"].items(),
                             key=lambda x: x[1].get("sample_size", 0), reverse=True)[:20]:
        print(f"  {sym:15s} | "
              f"TP={data['optimal_tp_pct']*100:5.2f}% | "
              f"SL={data['optimal_sl_pct']*100:5.2f}% | "
              f"R:R={data['tp_sl_ratio']:4.2f} | "
              f"ATR={data['avg_atr_pct']:5.2f}% | "
              f"n={data['sample_size']}")

    print(f"\nResults saved to: {OUTPUT_PATH}")
