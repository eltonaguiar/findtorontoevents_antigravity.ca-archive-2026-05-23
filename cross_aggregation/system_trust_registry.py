"""
System Trust Registry — Single source of truth for system reliability.

Derived from historical PnL analysis (Mar 13 2026):
- Battleground DNA: 210 trades, 65.2% WR, +105.30% PnL
- Cross-Agg SUPER: 40 decided, 57.5% WR, +64.28% PnL
- Mega Mutation MACD_RSI: 7 trades, 83.3% WR, Sharpe 5-8
- System F: 59 trades, 52.5% WR, +41.01% PnL
- Mercury2: 46 trades, 39.1% WR, +3.10% PnL (stale since Mar 2)

Phase 1 — Dynamic Trust Tiers (Mar 16 2026):
- Loads performance data from strategy_performance.json + closed_picks
- Auto-computes tier from WR + closed trade count:
    BANNED:     WR < 50% AND 30+ trades (proven losers)
    UNTRUSTED:  WR < 50% AND 10-29 trades, or WR 50-55% AND 30+ trades
    WATCH:      < 10 trades (insufficient data) — 0.3x weight
    RELIABLE:   WR 55-65% AND 10+ trades — 1.0x weight
    PROVEN:     WR > 65% AND 30+ trades — 1.5x weight

Used by:
- aggregator.py (trust-weighted consensus + conflict resolution + scoring)
- fc_crypto_pro.py (conflict winner selection)
- super_signal.py (weighted votes)
- audit dashboard (conflict annotations)
- discord_notify.py (suppress LOSER-anchored picks)
- contested_pick_checker.py (lesson annotations)

See also: data/conflict_lessons_learned.json for full rule documentation.
"""

import json
import pathlib
from typing import Dict, Optional

# Trust tiers — higher = more trusted
TIER_PROVEN = "PROVEN"       # Forward-validated, profitable, statistically significant
TIER_RELIABLE = "RELIABLE"   # Positive PnL, decent WR, but fewer trades or stale
TIER_WATCH = "WATCH"         # Mixed results, needs more data
TIER_UNTRUSTED = "UNTRUSTED" # Losing money, low WR, or broken
TIER_BANNED = "BANNED"       # Catastrophically bad, exclude from all consensus

# Trust multipliers for scoring formulas
TIER_MULTIPLIERS = {
    TIER_PROVEN: 1.5,
    TIER_RELIABLE: 1.2,
    TIER_WATCH: 1.0,
    TIER_UNTRUSTED: 0.5,
    TIER_BANNED: 0.0,
}

# Vote weights for consensus counting (replaces raw "1 vote per system")
TIER_VOTE_WEIGHTS = {
    TIER_PROVEN: 2.0,
    TIER_RELIABLE: 1.5,
    TIER_WATCH: 1.0,
    TIER_UNTRUSTED: 0.3,
    TIER_BANNED: 0.0,
}

# Master registry — update as new performance data arrives
SYSTEM_TRUST = {
    # --- PROVEN (forward-validated, profitable) ---
    "battleground": {
        "tier": TIER_PROVEN,
        "forward_wr": 0.652,
        "total_pnl": 105.30,
        "closed_trades": 210,
        "notes": "Top performer. Statistically significant alpha on 4 strategies (p<0.05).",
        "significant_strategies": [
            "multi_period_rsi_confluence_eth",
            "drawdown_recovery_rsi_eth",
            "keltner_compression_expansion_sol_v1",
            "multi_timeframe_ema_stack",
        ],
    },
    "claws_of_doom": {
        "tier": TIER_PROVEN,
        "forward_wr": 0.525,
        "total_pnl": 41.01,
        "closed_trades": 59,
        "notes": "Fear Contrarian. Only works at initial F&G<15 bounce. Second bounce = no edge.",
    },

    # --- RELIABLE (positive or breakeven, decent data) ---
    "mercury2": {
        "tier": TIER_RELIABLE,
        "forward_wr": 0.391,
        "total_pnl": 3.10,
        "closed_trades": 46,
        "notes": "Stale since Mar 2. WR low but profitable due to R:R. Would drop to WATCH if still stale by Mar 20.",
    },
    "mega_mutation": {
        "tier": TIER_RELIABLE,
        "forward_wr": 0.833,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "Tournament-proven (Sharpe 4.79-8.38) but no live closures yet. MACD_RSI picks > EMA_CROSS picks.",
    },
    "cross_system_consensus": {
        "tier": TIER_RELIABLE,
        "forward_wr": 0.575,
        "total_pnl": 64.28,
        "closed_trades": 40,
        "notes": "SUPER tier (4+ systems) is reliable. STRONG/MODERATE tiers are 50/50.",
    },
    "luxalgo_filters": {
        "tier": TIER_RELIABLE,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "Fresh SELL signals valid 24-48h on large-caps when RSI>70. Not validated on altcoins vs Mega Mutation.",
    },
    "genome": {
        "tier": TIER_RELIABLE,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "Walk-forward validated in tournament. No live closures yet.",
    },

    # --- WATCH (mixed or insufficient data) ---
    "alpha_engine": {
        "tier": TIER_WATCH,
        "forward_wr": 0.451,
        "total_pnl": 0.37,
        "closed_trades": 51,
        "notes": "Breakeven overall. SHORT signals outperform LONGs. Hayes Liquidity = direction only, not entry.",
    },
    "kimi": {
        "tier": TIER_UNTRUSTED,
        "forward_wr": 0.367,
        "total_pnl": -219.0,
        "closed_trades": 270,
        "notes": "36.7% WR, 270 trades, -219% PnL standalone. CONFIRMER ONLY since 2026-03-15: solo picks blocked from consensus, still counts as weight when 2+ other systems agree.",
    },
    "crypto_signal_engine": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 1,
        "notes": "Hourly scans, mixed results. Too few closed trades to evaluate.",
    },
    "coinglass": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "3 active picks, no closures. Barely generating signals.",
    },
    "breakout_b": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "8 open picks, no closures yet.",
    },
    "ml_crypto_pred": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "28 open picks, 1857 model zoo. Never retrained. Theater until proven otherwise.",
    },
    "rapid_fire": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "New system, insufficient data.",
    },
    "quan_engine": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "3 picks only. Near-dead.",
    },
    "chatgpt_combined": {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "MavilimW + Range Filter + Cyberpunk + Volume. New, no closed trades. Watching.",
    },

    # --- UNTRUSTED (losing money) ---
    "crypto_ml_edge": {
        "tier": TIER_UNTRUSTED,
        "forward_wr": 0.333,
        "total_pnl": -9.08,
        "closed_trades": 21,
        "notes": "33.3% WR. Barely above coin flip.",
    },
    "paper_trading": {
        "tier": TIER_UNTRUSTED,
        "forward_wr": 0.382,
        "total_pnl": -124.45,
        "closed_trades": 34,
        "notes": "Heavy losses. Do not trust in conflicts.",
    },
    "claude_gainer_ml": {
        "tier": TIER_UNTRUSTED,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "AUC 0.537 (random). Useless.",
    },

    # --- BANNED (catastrophically bad, exclude from consensus) ---
    "ml_bg_a": {
        "tier": TIER_BANNED,
        "forward_wr": 0.053,
        "total_pnl": -62.49,
        "closed_trades": 19,
        "notes": "System A Filter. 5.3% WR. Fired SELL at F&G=11. Always wrong at extremes.",
    },
    "ml_bg_b": {
        "tier": TIER_BANNED,
        "forward_wr": 0.053,
        "total_pnl": -64.15,
        "closed_trades": 19,
        "notes": "System B Regime. 5.3% WR. Same catastrophic failure as System A.",
    },
    "ml_bg_c": {
        "tier": TIER_BANNED,
        "forward_wr": 0.0,
        "total_pnl": -5.89,
        "closed_trades": 5,
        "notes": "System C DeepLearn. 0% WR. seq_len bug (trained 200, inferred 60). Garbage outputs.",
    },
    "ml_bg_ensemble": {
        "tier": TIER_BANNED,
        "forward_wr": 0.0,
        "total_pnl": -36.98,
        "closed_trades": 8,
        "notes": "Ensemble of System A+B. Amplified both failures. 0% WR.",
    },
    "predictions": {
        "tier": TIER_BANNED,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": "324 stale picks from weeks ago. ADA -71%, LTC -46%, SOL -35%. Inflates consensus counts.",
    },

    # --- BANNED (added 2026-03-15 audit — proven losers polluting consensus) ---
    "multi_asset": {
        "tier": TIER_BANNED,
        "forward_wr": 0.258,
        "total_pnl": None,
        "closed_trades": 80,
        "notes": "25.8% WR, 80 trades, PF 0.28. Blocked 2026-03-15.",
    },
    "crypto_winners": {
        "tier": TIER_BANNED,
        "forward_wr": 0.396,
        "total_pnl": None,
        "closed_trades": 48,
        "notes": "39.6% WR, 48 trades, PF 0.30. Blocked 2026-03-15.",
    },
}

# Aliases for system name normalization
SYSTEM_ALIASES = {
    "system_f": "claws_of_doom",
    "system_f_clawsofdoom": "claws_of_doom",
    "ml_battleground_system_f": "claws_of_doom",
    "ml_bg_system_f": "claws_of_doom",
    "system_a": "ml_bg_a",
    "system_b": "ml_bg_b",
    "system_c": "ml_bg_c",
    "filter": "ml_bg_a",
    "regime": "ml_bg_b",
    "deeplearn": "ml_bg_c",
    "battleground_dna": "battleground",
    "battleground_arena": "battleground",
    "mega_mutation_master": "mega_mutation",
    "cross_aggregation": "cross_system_consensus",
    "fc_crypto_pro": "cross_system_consensus",
    "super_signals": "cross_system_consensus",
    "prop_firm": "predictions",
    "stocks_comp": "predictions",
    "kimi_riseoftheclaw": "kimi",
    "rise_of_the_claw": "kimi",
    "alpha_engine_fast": "alpha_engine",
    "signal_engine": "crypto_signal_engine",
    "chatgpt_combined_v1": "chatgpt_combined",
    "mavilimw_range_filter": "chatgpt_combined",
    "ml_bg_system_c": "ml_bg_c",
    "multi_asset_institutional": "multi_asset",
}


def normalize_system_name(name: str) -> str:
    """Normalize system name to canonical form."""
    key = name.lower().strip().replace(" ", "_").replace("-", "_")
    return SYSTEM_ALIASES.get(key, key)


def get_trust(system_name: str) -> dict:
    """Get trust info for a system. Returns WATCH tier for unknown systems."""
    canonical = normalize_system_name(system_name)
    return SYSTEM_TRUST.get(canonical, {
        "tier": TIER_WATCH,
        "forward_wr": None,
        "total_pnl": None,
        "closed_trades": 0,
        "notes": f"Unknown system '{system_name}'. Defaulting to WATCH.",
    })


def get_tier(system_name: str) -> str:
    """Get trust tier string for a system."""
    return get_trust(system_name)["tier"]


def get_multiplier(system_name: str) -> float:
    """Get scoring multiplier for a system."""
    tier = get_tier(system_name)
    return TIER_MULTIPLIERS.get(tier, 1.0)


def get_vote_weight(system_name: str) -> float:
    """Get consensus vote weight for a system."""
    tier = get_tier(system_name)
    return TIER_VOTE_WEIGHTS.get(tier, 1.0)


def resolve_conflict(systems_long: list[str], systems_short: list[str]) -> tuple[str, str, float]:
    """
    Resolve a symbol-level conflict between LONG and SHORT systems.

    Returns:
        (winning_direction, reason, confidence_delta)
    """
    long_weight = sum(get_vote_weight(s) for s in systems_long)
    short_weight = sum(get_vote_weight(s) for s in systems_short)

    # Get best system on each side
    best_long = max(systems_long, key=lambda s: get_multiplier(s)) if systems_long else None
    best_short = max(systems_short, key=lambda s: get_multiplier(s)) if systems_short else None

    best_long_tier = get_tier(best_long) if best_long else TIER_WATCH
    best_short_tier = get_tier(best_short) if best_short else TIER_WATCH

    total = long_weight + short_weight
    if total == 0:
        return "SKIP", "All systems banned", 0.0

    long_pct = long_weight / total
    short_pct = short_weight / total

    if long_weight > short_weight * 1.5:
        return "LONG", f"Trust-weighted {long_pct:.0%} LONG (anchored by {best_long} [{best_long_tier}])", long_pct - 0.5
    elif short_weight > long_weight * 1.5:
        return "SHORT", f"Trust-weighted {short_pct:.0%} SHORT (anchored by {best_short} [{best_short_tier}])", short_pct - 0.5
    else:
        return "CONTESTED", f"Split {long_pct:.0%}/{short_pct:.0%} — LONG anchor: {best_long} [{best_long_tier}], SHORT anchor: {best_short} [{best_short_tier}]", 0.0


def annotate_conflict_for_dashboard(symbol: str, long_systems: list[str], short_systems: list[str]) -> dict:
    """
    Generate a conflict annotation dict for the audit dashboard.
    Replaces the current binary has_conflict=True with actionable info.
    """
    direction, reason, confidence = resolve_conflict(long_systems, short_systems)

    return {
        "symbol": symbol,
        "has_conflict": True,
        "recommended_direction": direction,
        "resolution_reason": reason,
        "confidence_delta": round(confidence, 3),
        "long_systems": [{"name": s, "tier": get_tier(s), "weight": get_vote_weight(s)} for s in long_systems],
        "short_systems": [{"name": s, "tier": get_tier(s), "weight": get_vote_weight(s)} for s in short_systems],
    }


# ---------------------------------------------------------------------------
# Phase 1: Dynamic Trust Tier Computation (Mar 16 2026)
# ---------------------------------------------------------------------------
# Loads performance data from JSON files and computes trust tiers dynamically
# instead of relying solely on hardcoded SYSTEM_TRUST entries.

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

# Performance data sources (checked in order)
_PERF_SOURCES = [
    "alpha_engine/data/strategy_performance.json",
    "audit_trail/data/dashboard_payload.json",
]

# Closed picks paths for system-level WR computation
_SYSTEM_CLOSED_PICKS = {
    "mercury2":       "mercury2/data/closed_picks.json",
    "alpha_engine":   "alpha_engine/data/closed_picks.json",
    "battleground":   "battleground/data/closed_picks.json",
    "claws_of_doom":  "ml_battleground/system_f_clawsofdoom/data/closed_picks.json",
    "kimi":           "KIMI_RISEOFTHECLAW/data/closed_picks.json",
    "crypto_ml_edge": "crypto_ml_edge/data/closed_picks.json",
    "paper_trading":  "paper_trading/data/closed_picks.json",
    "ml_bg_a":        "ml_battleground/system_a_filter/data/closed_picks.json",
    "ml_bg_b":        "ml_battleground/system_b_regime/data/closed_picks.json",
    "ml_bg_c":        "ml_battleground/system_c_deeplearn/data/closed_picks.json",
    "coinglass_strategies": "coinglass_strategies/data/closed_picks.json",
    "genome":         "genome/data/closed_picks.json",
    "mega_mutation":  "genome/data/mega_mutation_closed.json",
}

# Cache for dynamic performance data (loaded once per aggregator run)
_dynamic_perf_cache: Optional[Dict] = None


def _compute_tier_from_stats(win_rate: float, closed_trades: int) -> str:
    """
    Compute trust tier from win rate and trade count.

    Thresholds (Phase 1 — Mar 16 2026):
      BANNED:     WR < 50% AND 30+ trades → 0.0x vote (blocked from consensus)
      UNTRUSTED:  WR < 50% AND 10-29 trades → 0.3x vote (demoted)
      UNTRUSTED:  WR 50-55% AND 30+ trades → 0.3x vote (marginal, demoted)
      WATCH:      < 10 trades → 1.0x vote (insufficient data)
      WATCH:      WR 50-55% AND 10-29 trades → 1.0x vote (could go either way)
      RELIABLE:   WR 55-65% AND 10+ trades → 1.5x vote (normal+)
      PROVEN:     WR > 65% AND 30+ trades → 2.0x vote (promoted)
    """
    if closed_trades < 10:
        return TIER_WATCH  # Insufficient data

    if win_rate < 0.50:
        if closed_trades >= 30:
            return TIER_BANNED    # Proven loser with statistical significance — zero weight
        return TIER_UNTRUSTED     # Likely loser, small sample — 0.3x weight

    if win_rate < 0.55:
        if closed_trades >= 30:
            return TIER_UNTRUSTED  # Marginal, demoted weight
        return TIER_WATCH          # Could go either way

    if win_rate < 0.65:
        return TIER_RELIABLE       # Decent performance

    # WR >= 65%
    if closed_trades >= 30:
        return TIER_PROVEN         # Statistically significant winner
    return TIER_RELIABLE           # Good WR but small sample


def load_dynamic_performance() -> Dict[str, Dict]:
    """
    Load performance data from all available sources.

    Returns dict of system_name -> {win_rate, closed_trades, total_pnl, computed_tier}.
    Merges strategy-level data (from alpha_engine) into system-level aggregates,
    and loads system-level closed_picks for direct WR computation.
    """
    global _dynamic_perf_cache
    if _dynamic_perf_cache is not None:
        return _dynamic_perf_cache

    perf: Dict[str, Dict] = {}

    # 1. Load strategy-level performance (alpha_engine strategies)
    for src in _PERF_SOURCES:
        src_path = _REPO_ROOT / src
        if not src_path.exists():
            continue
        try:
            data = json.loads(src_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for strat_name, stats in data.items():
                    if not isinstance(stats, dict):
                        continue
                    wr = stats.get("win_rate", stats.get("forward_wr"))
                    closed = stats.get("closed_picks", stats.get("closed_trades", 0))
                    if wr is not None and closed is not None:
                        perf[f"strategy:{strat_name}"] = {
                            "win_rate": float(wr),
                            "closed_trades": int(closed),
                            "total_pnl_pct": stats.get("total_pnl_pct", stats.get("total_pnl", 0)),
                            "source": src,
                        }
        except (json.JSONDecodeError, OSError):
            continue

    # 2. Load system-level closed picks for direct WR computation
    for sys_name, rel_path in _SYSTEM_CLOSED_PICKS.items():
        closed_path = _REPO_ROOT / rel_path
        if not closed_path.exists():
            continue
        try:
            closed_picks = json.loads(closed_path.read_text(encoding="utf-8"))
            if not isinstance(closed_picks, list) or len(closed_picks) < 1:
                continue
            total = len(closed_picks)
            wins = sum(
                1 for c in closed_picks
                if c.get("status", "").upper() in ("WON", "WIN", "CLOSED_TP")
                or c.get("exit_reason", "").lower() in ("take_profit", "tp_hit")
                or (c.get("pnl_pct", c.get("net_pnl_pct", 0)) or 0) > 0
            )
            wr = wins / total if total > 0 else 0
            total_pnl = sum(float(c.get("pnl_pct", c.get("net_pnl_pct", 0)) or 0) for c in closed_picks)
            perf[f"system:{sys_name}"] = {
                "win_rate": round(wr, 4),
                "closed_trades": total,
                "total_pnl_pct": round(total_pnl, 4),
                "source": rel_path,
            }
        except (json.JSONDecodeError, OSError):
            continue

    # 3. Compute dynamic tier for each entry
    for key, stats in perf.items():
        stats["computed_tier"] = _compute_tier_from_stats(
            stats["win_rate"], stats["closed_trades"]
        )

    _dynamic_perf_cache = perf
    return perf


def get_dynamic_system_tier(system_name: str) -> Dict:
    """
    Get the trust tier for a system, using dynamic performance data when available.

    Priority:
      1. Dynamic performance data (from closed_picks / strategy_performance.json)
      2. Static SYSTEM_TRUST registry (hardcoded from manual audits)
      3. Default WATCH tier for unknown systems

    Returns dict with: tier, vote_weight, multiplier, source, win_rate, closed_trades
    """
    canonical = normalize_system_name(system_name)
    perf = load_dynamic_performance()

    # Check dynamic system-level data first
    sys_key = f"system:{canonical}"
    if sys_key in perf:
        stats = perf[sys_key]
        computed_tier = stats["computed_tier"]

        # Static registry can ONLY upgrade a dynamic BANNED to UNTRUSTED if
        # there's a strong reason (e.g. profitable despite low WR due to R:R).
        # Never let static override a dynamic BANNED with PROVEN/RELIABLE.
        static = SYSTEM_TRUST.get(canonical)
        if static and computed_tier == TIER_BANNED:
            static_tier = static.get("tier", TIER_WATCH)
            # Allow mercury2-style systems: low WR but profitable
            if static_tier in (TIER_RELIABLE, TIER_PROVEN) and (static.get("total_pnl") or 0) > 0:
                computed_tier = TIER_UNTRUSTED  # Promote from BANNED to UNTRUSTED (still demoted)

        return {
            "tier": computed_tier,
            "vote_weight": TIER_VOTE_WEIGHTS.get(computed_tier, 1.0),
            "multiplier": TIER_MULTIPLIERS.get(computed_tier, 1.0),
            "source": "dynamic",
            "win_rate": stats["win_rate"],
            "closed_trades": stats["closed_trades"],
            "total_pnl_pct": stats.get("total_pnl_pct", 0),
        }

    # Fall back to static registry
    static = SYSTEM_TRUST.get(canonical)
    if static:
        tier = static["tier"]
        return {
            "tier": tier,
            "vote_weight": TIER_VOTE_WEIGHTS.get(tier, 1.0),
            "multiplier": TIER_MULTIPLIERS.get(tier, 1.0),
            "source": "static_registry",
            "win_rate": static.get("forward_wr"),
            "closed_trades": static.get("closed_trades", 0),
            "total_pnl_pct": static.get("total_pnl", 0),
        }

    # Unknown system: WATCH tier with low weight
    return {
        "tier": TIER_WATCH,
        "vote_weight": TIER_VOTE_WEIGHTS.get(TIER_WATCH, 1.0),
        "multiplier": TIER_MULTIPLIERS.get(TIER_WATCH, 1.0),
        "source": "unknown_default",
        "win_rate": None,
        "closed_trades": 0,
        "total_pnl_pct": 0,
    }


def get_dynamic_vote_weight(system_name: str) -> float:
    """Get consensus vote weight using dynamic performance data."""
    return get_dynamic_system_tier(system_name)["vote_weight"]


def is_system_blocked(system_name: str) -> bool:
    """Check if a system should be completely blocked from consensus."""
    info = get_dynamic_system_tier(system_name)
    return info["tier"] == TIER_BANNED


def get_all_system_tiers() -> Dict[str, Dict]:
    """
    Get trust tiers for ALL known systems (for logging/dashboard).
    Returns dict of system_name -> tier info.
    """
    all_systems = set(SYSTEM_TRUST.keys())
    perf = load_dynamic_performance()
    for key in perf:
        if key.startswith("system:"):
            all_systems.add(key.split(":", 1)[1])

    result = {}
    for sys_name in sorted(all_systems):
        result[sys_name] = get_dynamic_system_tier(sys_name)
    return result


def reset_dynamic_cache():
    """Reset the dynamic performance cache (call at start of each aggregator run)."""
    global _dynamic_perf_cache
    _dynamic_perf_cache = None
