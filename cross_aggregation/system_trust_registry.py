"""
System Trust Registry — Single source of truth for system reliability.

Derived from historical PnL analysis (Mar 13 2026):
- Battleground DNA: 210 trades, 65.2% WR, +105.30% PnL
- Cross-Agg SUPER: 40 decided, 57.5% WR, +64.28% PnL
- Mega Mutation MACD_RSI: 7 trades, 83.3% WR, Sharpe 5-8
- System F: 59 trades, 52.5% WR, +41.01% PnL
- Mercury2: 46 trades, 39.1% WR, +3.10% PnL (stale since Mar 2)

Used by:
- aggregator.py (conflict resolution + scoring)
- fc_crypto_pro.py (conflict winner selection)
- super_signal.py (weighted votes)
- audit dashboard (conflict annotations)
- discord_notify.py (suppress LOSER-anchored picks)
- contested_pick_checker.py (lesson annotations)

See also: data/conflict_lessons_learned.json for full rule documentation.
"""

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
