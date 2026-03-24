#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Strategy Priority Tier System
================================================
Cross-AI consensus: "Your system is fighting itself. 5 uncorrelated strategies max."

We can't literally reduce to 5 strategies, but we CAN prioritize ruthlessly.

Tiers:
  ELITE (top 5):        3x position sizing, relaxed gates (confidence >= 0.65)
  PROVEN (next 10):     1x position sizing, all gates apply
  EXPERIMENTAL (rest):  0.5x position sizing, stricter gates (confidence >= 0.80)

Auto-kill: Any strategy with 20+ trades and WR < 30% -> HARD_DISABLED

"Don't trade" states (ChatGPT):
  - Fewer than 3 strategies generate signals -> output 0 picks (market unclear)
  - Overall active portfolio losing >5% unrealized -> halve all new position sizes

Usage:
  from strategy_priority import (
      get_strategy_tier, get_position_multiplier,
      get_auto_kill_list, should_trade_now,
      apply_tier_gates, compute_portfolio_stress_multiplier,
  )
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Minimum closed trades to be evaluated for tier placement
MIN_TRADES_FOR_TIER = 10

# Minimum trades for auto-kill evaluation
MIN_TRADES_FOR_KILL = 20

# Auto-kill WR threshold (20+ trades below this -> HARD_DISABLED)
AUTO_KILL_WR_THRESHOLD = 0.30

# Tier sizes
ELITE_SIZE = 5
PROVEN_SIZE = 10

# Tier confidence gates
ELITE_MIN_CONFIDENCE = 0.65
PROVEN_MIN_CONFIDENCE = 0.70   # same as current QUALITY_GATE_MIN_CONFIDENCE
EXPERIMENTAL_MIN_CONFIDENCE = 0.80

# Tier position multipliers
ELITE_MULTIPLIER = 3.0
PROVEN_MULTIPLIER = 1.0
EXPERIMENTAL_MULTIPLIER = 0.5

# "Don't trade" thresholds
MIN_STRATEGIES_FOR_TRADE = 3   # fewer unique strategies -> 0 picks
PORTFOLIO_STRESS_THRESHOLD = -0.05  # -5% unrealized -> halve new positions

# Composite score weights: WR, PF_norm, avg_pnl_norm
W_WR = 0.4
W_PF = 0.3
W_PNL = 0.3

# Kill list output path
KILL_LIST_PATH = DATA_DIR / "strategy_kill_list.json"
TIER_REPORT_PATH = DATA_DIR / "strategy_tiers.json"


# ---------------------------------------------------------------------------
# Core: Analyze closed picks and build tier rankings
# ---------------------------------------------------------------------------

def _load_closed_picks() -> list[dict]:
    """Load closed_picks.json."""
    path = DATA_DIR / "closed_picks.json"
    if not path.exists():
        return []
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def _compute_strategy_stats(closed_picks: list[dict]) -> dict[str, dict]:
    """Compute per-strategy stats from closed picks.

    Returns dict of strategy_name -> {
        trades, wins, losses, wr, pf, avg_pnl, sharpe_proxy,
        total_pnl, composite_score
    }
    """
    # Group by strategy
    by_strategy: dict[str, list[dict]] = {}
    for pick in closed_picks:
        strat = pick.get("strategy", "unknown")
        by_strategy.setdefault(strat, []).append(pick)

    stats = {}
    for strat, picks in by_strategy.items():
        pnls = []
        wins = 0
        losses = 0
        gross_wins = 0.0
        gross_losses = 0.0

        for p in picks:
            pnl = p.get("pnl_pct")
            if pnl is None:
                continue
            # Handle both fractional (0.03) and percentage (3.0) formats
            # Closed picks use fractional format based on data inspection
            pnl_val = float(pnl)
            pnls.append(pnl_val)

            if p.get("status") == "WON":
                wins += 1
                gross_wins += abs(pnl_val)
            else:
                losses += 1
                gross_losses += abs(pnl_val)

        total_trades = wins + losses
        if total_trades == 0:
            continue

        wr = wins / total_trades
        pf = (gross_wins / gross_losses) if gross_losses > 0 else (10.0 if gross_wins > 0 else 0.0)
        avg_pnl = sum(pnls) / len(pnls) if pnls else 0.0
        total_pnl = sum(pnls)

        # Sharpe proxy: mean / stdev of pnl (annualized not needed for ranking)
        if len(pnls) >= 2:
            std = statistics.stdev(pnls)
            sharpe_proxy = (avg_pnl / std) if std > 0 else 0.0
        else:
            sharpe_proxy = 0.0

        stats[strat] = {
            "trades": total_trades,
            "wins": wins,
            "losses": losses,
            "wr": round(wr, 4),
            "pf": round(pf, 4),
            "avg_pnl": round(avg_pnl, 6),
            "total_pnl": round(total_pnl, 6),
            "sharpe_proxy": round(sharpe_proxy, 4),
        }

    return stats


def _compute_composite_scores(stats: dict[str, dict]) -> dict[str, float]:
    """Compute composite ranking score for strategies with MIN_TRADES_FOR_TIER+ trades.

    Score = 0.4*WR + 0.3*PF_norm + 0.3*avg_pnl_norm
    Normalization: min-max scaling to [0, 1] range.
    """
    # Filter to strategies with enough trades
    eligible = {s: v for s, v in stats.items() if v["trades"] >= MIN_TRADES_FOR_TIER}
    if not eligible:
        return {}

    # Collect raw values for normalization
    wrs = [v["wr"] for v in eligible.values()]
    pfs = [v["pf"] for v in eligible.values()]
    avg_pnls = [v["avg_pnl"] for v in eligible.values()]

    def _normalize(val: float, vals: list[float]) -> float:
        mn, mx = min(vals), max(vals)
        if mx == mn:
            return 0.5
        return (val - mn) / (mx - mn)

    scores = {}
    for strat, v in eligible.items():
        wr_norm = _normalize(v["wr"], wrs)
        pf_norm = _normalize(min(v["pf"], 10.0), pfs)  # cap PF at 10 for normalization
        pnl_norm = _normalize(v["avg_pnl"], avg_pnls)

        composite = W_WR * wr_norm + W_PF * pf_norm + W_PNL * pnl_norm
        scores[strat] = round(composite, 6)

    return scores


def build_tiers(closed_picks: list[dict] | None = None) -> dict:
    """Build the full tier system from closed picks data.

    Returns {
        "elite": [str, ...],       # top 5 strategy names
        "proven": [str, ...],      # next 10
        "experimental": [str, ...], # everything else (with some trades)
        "auto_kill": [str, ...],   # strategies to hard-disable
        "stats": {strategy -> stats_dict},
        "scores": {strategy -> composite_score},
    }
    """
    if closed_picks is None:
        closed_picks = _load_closed_picks()

    stats = _compute_strategy_stats(closed_picks)
    scores = _compute_composite_scores(stats)

    # Auto-kill: 20+ trades and WR < 30%
    auto_kill = []
    for strat, v in stats.items():
        if v["trades"] >= MIN_TRADES_FOR_KILL and v["wr"] < AUTO_KILL_WR_THRESHOLD:
            auto_kill.append(strat)

    # Rank eligible strategies by composite score (descending)
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    # Remove auto-killed strategies from ranking
    ranked = [(s, sc) for s, sc in ranked if s not in auto_kill]

    # Assign tiers
    elite = [s for s, _ in ranked[:ELITE_SIZE]]
    proven = [s for s, _ in ranked[ELITE_SIZE:ELITE_SIZE + PROVEN_SIZE]]

    # Experimental: everything that has at least 1 trade but is not elite/proven/killed
    top_set = set(elite) | set(proven) | set(auto_kill)
    experimental = [s for s in stats if s not in top_set]

    return {
        "elite": elite,
        "proven": proven,
        "experimental": experimental,
        "auto_kill": auto_kill,
        "stats": stats,
        "scores": scores,
    }


# ---------------------------------------------------------------------------
# Cached tier data (lazy-loaded once per process)
# ---------------------------------------------------------------------------

_CACHED_TIERS: dict | None = None


def _get_tiers() -> dict:
    """Get cached tier data, building it on first call."""
    global _CACHED_TIERS
    if _CACHED_TIERS is None:
        _CACHED_TIERS = build_tiers()
    return _CACHED_TIERS


def refresh_tiers(closed_picks: list[dict] | None = None) -> dict:
    """Force-refresh the tier cache. Call after new picks close."""
    global _CACHED_TIERS
    _CACHED_TIERS = build_tiers(closed_picks)
    return _CACHED_TIERS


# ---------------------------------------------------------------------------
# Public API: get_strategy_tier, get_position_multiplier, etc.
# ---------------------------------------------------------------------------

def get_strategy_tier(strategy_name: str) -> str:
    """Return the tier for a strategy: 'ELITE', 'PROVEN', or 'EXPERIMENTAL'."""
    tiers = _get_tiers()
    if strategy_name in tiers["elite"]:
        return "ELITE"
    if strategy_name in tiers["proven"]:
        return "PROVEN"
    return "EXPERIMENTAL"


def get_position_multiplier(strategy_name: str) -> float:
    """Return position sizing multiplier: 3.0 (ELITE), 1.0 (PROVEN), 0.5 (EXPERIMENTAL)."""
    tier = get_strategy_tier(strategy_name)
    if tier == "ELITE":
        return ELITE_MULTIPLIER
    if tier == "PROVEN":
        return PROVEN_MULTIPLIER
    return EXPERIMENTAL_MULTIPLIER


def get_confidence_gate(strategy_name: str) -> float:
    """Return minimum confidence threshold for this strategy's tier."""
    tier = get_strategy_tier(strategy_name)
    if tier == "ELITE":
        return ELITE_MIN_CONFIDENCE
    if tier == "PROVEN":
        return PROVEN_MIN_CONFIDENCE
    return EXPERIMENTAL_MIN_CONFIDENCE


def get_auto_kill_list() -> list[str]:
    """Return list of strategies that should be HARD_DISABLED (20+ trades, WR < 30%)."""
    tiers = _get_tiers()
    return list(tiers["auto_kill"])


def should_trade_now(active_picks: list[dict]) -> bool:
    """Determine if the system should emit new picks this cycle.

    Returns False (don't trade) when:
      - Fewer than MIN_STRATEGIES_FOR_TRADE unique strategies have signals
        (market is unclear -- no consensus across strategies)

    Note: Portfolio stress (>5% unrealized loss) is handled separately via
    compute_portfolio_stress_multiplier() which halves position sizes rather
    than blocking all trades.
    """
    unique_strategies = set()
    for pick in active_picks:
        strat = pick.get("strategy", "")
        if strat:
            unique_strategies.add(strat)

    if len(unique_strategies) < MIN_STRATEGIES_FOR_TRADE:
        print(f"  [PRIORITY] DON'T TRADE: only {len(unique_strategies)} unique strategies "
              f"(need >= {MIN_STRATEGIES_FOR_TRADE}) -- market unclear")
        return False

    return True


def compute_portfolio_stress_multiplier(active_picks: list[dict]) -> float:
    """Compute a position size multiplier based on portfolio stress.

    Returns:
        1.0 if portfolio is healthy
        0.5 if overall active portfolio is losing >5% unrealized (halve new positions)
    """
    if not active_picks:
        return 1.0

    unrealized_pnls = []
    for pick in active_picks:
        pnl = pick.get("unrealized_pnl_pct")
        if pnl is not None:
            try:
                unrealized_pnls.append(float(pnl))
            except (TypeError, ValueError):
                pass

    if not unrealized_pnls:
        return 1.0

    avg_unrealized = sum(unrealized_pnls) / len(unrealized_pnls)

    if avg_unrealized < PORTFOLIO_STRESS_THRESHOLD:
        print(f"  [PRIORITY] PORTFOLIO STRESS: avg unrealized PnL = {avg_unrealized:.2%} "
              f"(threshold = {PORTFOLIO_STRESS_THRESHOLD:.0%}) -- halving new position sizes")
        return 0.5

    return 1.0


# ---------------------------------------------------------------------------
# Apply tier-based gates to picks (called from production_scanner.py)
# ---------------------------------------------------------------------------

def apply_tier_gates(picks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Apply tier-specific confidence gates and position multipliers.

    For each pick:
      - Check if strategy is on auto-kill list -> reject
      - Apply tier-specific confidence gate -> reject if below threshold
      - Set 'tier_priority' field ("ELITE", "PROVEN", "EXPERIMENTAL")
      - Set 'position_multiplier' field (3.0, 1.0, 0.5)

    Returns (passed, rejected) tuple.
    """
    tiers = _get_tiers()
    kill_set = set(tiers["auto_kill"])

    passed = []
    rejected = []

    for pick in picks:
        strat = pick.get("strategy", "")
        conf = pick.get("confidence", 0) or 0

        # Auto-kill gate
        if strat in kill_set:
            pick["_tier_rejected"] = (
                f"AUTO-KILL: {strat} has 20+ trades with WR < 30%"
            )
            rejected.append(pick)
            continue

        # Tier assignment
        tier = get_strategy_tier(strat)
        min_conf = get_confidence_gate(strat)

        # Tier-specific confidence gate
        if conf < min_conf:
            pick["_tier_rejected"] = (
                f"TIER {tier}: conf={conf:.2f} < {min_conf:.2f} threshold"
            )
            rejected.append(pick)
            continue

        # Enrich pick with tier info
        pick["tier_priority"] = tier
        pick["position_multiplier"] = get_position_multiplier(strat)
        passed.append(pick)

    return passed, rejected


# ---------------------------------------------------------------------------
# Persistence: write kill list + tier report to JSON
# ---------------------------------------------------------------------------

def save_kill_list() -> list[str]:
    """Compute and save auto-kill list to strategy_kill_list.json.

    Returns the kill list.
    """
    tiers = _get_tiers()
    kill_list = tiers["auto_kill"]

    kill_data = {
        "auto_kill_strategies": kill_list,
        "criteria": f"WR < {AUTO_KILL_WR_THRESHOLD:.0%} on {MIN_TRADES_FOR_KILL}+ trades",
        "details": {},
    }

    for strat in kill_list:
        st = tiers["stats"].get(strat, {})
        kill_data["details"][strat] = {
            "trades": st.get("trades", 0),
            "wr": st.get("wr", 0),
            "avg_pnl": st.get("avg_pnl", 0),
            "total_pnl": st.get("total_pnl", 0),
        }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(KILL_LIST_PATH, "w") as f:
        json.dump(kill_data, f, indent=2)

    print(f"  [PRIORITY] Saved kill list ({len(kill_list)} strategies) to {KILL_LIST_PATH.name}")
    return kill_list


def save_tier_report() -> None:
    """Save full tier report to strategy_tiers.json for audit/dashboard."""
    tiers = _get_tiers()

    report = {
        "elite": tiers["elite"],
        "proven": tiers["proven"],
        "experimental_count": len(tiers["experimental"]),
        "auto_kill": tiers["auto_kill"],
        "composite_scores": tiers["scores"],
        "strategy_stats": {},
    }

    # Include stats for elite + proven (full detail)
    for strat in tiers["elite"] + tiers["proven"]:
        if strat in tiers["stats"]:
            report["strategy_stats"][strat] = tiers["stats"][strat]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(TIER_REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)

    print(f"  [PRIORITY] Tier report saved to {TIER_REPORT_PATH.name}")
    print(f"    ELITE ({len(tiers['elite'])}): {', '.join(tiers['elite']) or 'none'}")
    print(f"    PROVEN ({len(tiers['proven'])}): {', '.join(tiers['proven']) or 'none'}")
    print(f"    EXPERIMENTAL: {len(tiers['experimental'])} strategies")
    print(f"    AUTO-KILL: {len(tiers['auto_kill'])} strategies")


# ---------------------------------------------------------------------------
# CLI: run standalone to see tier report
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    tiers = build_tiers()

    print("=" * 70)
    print("STRATEGY PRIORITY TIER SYSTEM")
    print("=" * 70)

    print(f"\nELITE (top {ELITE_SIZE} -- 3x sizing, conf >= {ELITE_MIN_CONFIDENCE}):")
    for i, strat in enumerate(tiers["elite"], 1):
        st = tiers["stats"].get(strat, {})
        sc = tiers["scores"].get(strat, 0)
        print(f"  {i}. {strat}: {st.get('trades',0)} trades, "
              f"WR={st.get('wr',0):.1%}, PF={st.get('pf',0):.2f}, "
              f"avg_pnl={st.get('avg_pnl',0):.3%}, score={sc:.4f}")

    print(f"\nPROVEN (next {PROVEN_SIZE} -- 1x sizing, standard gates):")
    for i, strat in enumerate(tiers["proven"], 1):
        st = tiers["stats"].get(strat, {})
        sc = tiers["scores"].get(strat, 0)
        print(f"  {i}. {strat}: {st.get('trades',0)} trades, "
              f"WR={st.get('wr',0):.1%}, PF={st.get('pf',0):.2f}, "
              f"avg_pnl={st.get('avg_pnl',0):.3%}, score={sc:.4f}")

    print(f"\nEXPERIMENTAL ({len(tiers['experimental'])} strategies -- 0.5x sizing, conf >= {EXPERIMENTAL_MIN_CONFIDENCE})")

    print(f"\nAUTO-KILL ({len(tiers['auto_kill'])} strategies -- WR < {AUTO_KILL_WR_THRESHOLD:.0%} on {MIN_TRADES_FOR_KILL}+ trades):")
    for strat in tiers["auto_kill"]:
        st = tiers["stats"].get(strat, {})
        print(f"  - {strat}: {st.get('trades',0)} trades, "
              f"WR={st.get('wr',0):.1%}, avg_pnl={st.get('avg_pnl',0):.3%}")

    # Save outputs
    save_kill_list()
    save_tier_report()

    print(f"\nTotal strategies analyzed: {len(tiers['stats'])}")
    print(f"Strategies with {MIN_TRADES_FOR_TIER}+ trades (tier-eligible): {len(tiers['scores'])}")
