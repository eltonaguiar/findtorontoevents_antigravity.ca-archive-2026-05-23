"""
Strategy Mutations — Viable variants extracted from banned/killed strategies.

Cross-asset analysis found that some banned strategies have profitable subsets
when filtered by symbol or direction. These mutations isolate the winning edge
and discard the losing component.

Mutation types:
  - symbol_lock: Only allow picks on symbols where the strategy is profitable.
  - direction_filter: Only allow picks in the direction where the strategy wins.

All mutations start as CANDIDATE and follow the normal promotion ladder:
  CANDIDATE -> BACKTEST_PASS -> WF_PASS -> STATS_PASS -> FORWARD_PASS -> PRODUCTION
"""

from __future__ import annotations

from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# Symbol-locked variants: strategy profitable on specific symbols only
# ---------------------------------------------------------------------------

SYMBOL_LOCKED_VARIANTS: Dict[str, Dict[str, Any]] = {
    "st_rsi_momentum_confluence_symbol_locked": {
        "parent": "st_rsi_momentum_confluence",
        "mutation_type": "symbol_lock",
        "status": "CANDIDATE",
        "allowed_symbols": [
            "ARBUSDT", "UNIUSDT", "ATOMUSDT", "LINKUSDT", "LTCUSDT",
            "BNBUSDT", "APTUSDT", "ETHUSDT", "BTCUSDT", "TRXUSDT",
        ],
        "blocked_symbols": [
            "DOTUSDT", "OPUSDT", "ADAUSDT", "SOLUSDT", "XRPUSDT",
            "DOGEUSDT", "NEARUSDT", "AVAXUSDT", "SUIUSDT", "IMXUSDT",
        ],
        "backtest_wr": 0.743,
        "backtest_pf": 2.51,
        "backtest_trades": 191,
        "backtest_pnl": 167.88,
        "direction": "LONG",
        "created_at": "2026-04-03",
        "rationale": (
            "Symbol divergence: ARBUSDT 91.5% WR vs DOTUSDT 0% WR. "
            "Lock to profitable symbols."
        ),
    },
}

# ---------------------------------------------------------------------------
# Direction-filtered variants: strategy profitable in one direction only
# ---------------------------------------------------------------------------

DIRECTION_FILTERED_VARIANTS: Dict[str, Dict[str, Any]] = {
    "macd_crossover_short_only": {
        "parent": "macd_crossover",
        "mutation_type": "direction_filter",
        "status": "CANDIDATE",
        "allowed_direction": "SHORT",
        "backtest_wr": 0.786,
        "backtest_trades": 14,
        "backtest_pnl": 2.27,
        "created_at": "2026-04-03",
        "rationale": "SHORT 78.6% WR vs LONG 0% WR. Direction asymmetry.",
    },
    "irb_hoffman_short_only": {
        "parent": "irb_hoffman",
        "mutation_type": "direction_filter",
        "status": "CANDIDATE",
        "allowed_direction": "SHORT",
        "backtest_wr": 0.833,
        "backtest_trades": 6,
        "backtest_pnl": 4.85,
        "created_at": "2026-04-03",
        "rationale": "SHORT 83.3% WR vs LONG 0% WR. Clear direction edge.",
    },
}

# ---------------------------------------------------------------------------
# Combined registry of all mutation variants
# ---------------------------------------------------------------------------

ALL_MUTATIONS: Dict[str, Dict[str, Any]] = {
    **SYMBOL_LOCKED_VARIANTS,
    **DIRECTION_FILTERED_VARIANTS,
}


# ---------------------------------------------------------------------------
# Filter helpers — used by quality_gates.py to enforce mutation constraints
# ---------------------------------------------------------------------------

def check_mutation_filter(
    strategy: str,
    symbol: str,
    direction: str,
) -> tuple[bool, str]:
    """Check if a pick passes the mutation filter for its strategy.

    Returns:
        (allowed, reason) tuple. allowed=True if the pick should proceed.
    """
    # Check symbol-locked variants
    for variant_id, cfg in SYMBOL_LOCKED_VARIANTS.items():
        if strategy == variant_id:
            sym_upper = symbol.upper()
            if sym_upper not in cfg["allowed_symbols"]:
                return False, (
                    f"Symbol {sym_upper} not in allowed list for "
                    f"mutation {variant_id}"
                )
            # Also check direction if specified
            if cfg.get("direction") and direction.upper() != cfg["direction"]:
                return False, (
                    f"Direction {direction} not allowed for "
                    f"mutation {variant_id} (requires {cfg['direction']})"
                )
            return True, "Passes symbol-lock filter"

    # Check direction-filtered variants
    for variant_id, cfg in DIRECTION_FILTERED_VARIANTS.items():
        if strategy == variant_id:
            if direction.upper() != cfg["allowed_direction"]:
                return False, (
                    f"Direction {direction} not allowed for "
                    f"mutation {variant_id} (requires {cfg['allowed_direction']})"
                )
            return True, "Passes direction filter"

    # Not a mutation strategy — always allowed
    return True, "Not a mutation strategy"


def get_mutation_for_parent(
    parent_strategy: str,
    symbol: str,
    direction: str,
) -> Optional[str]:
    """Given a parent strategy name, check if a mutation variant applies.

    If the pick's symbol/direction match a mutation's constraints, return
    the mutation variant ID so the pick can be re-attributed.

    Returns None if no mutation applies.
    """
    for variant_id, cfg in ALL_MUTATIONS.items():
        if cfg["parent"] != parent_strategy:
            continue

        mutation_type = cfg["mutation_type"]

        if mutation_type == "symbol_lock":
            if symbol.upper() in cfg["allowed_symbols"]:
                if cfg.get("direction") and direction.upper() != cfg["direction"]:
                    continue
                return variant_id

        elif mutation_type == "direction_filter":
            if direction.upper() == cfg["allowed_direction"]:
                return variant_id

    return None
