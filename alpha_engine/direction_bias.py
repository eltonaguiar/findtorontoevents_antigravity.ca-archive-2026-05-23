"""Direction Bias Module — CRYPTO SHORT Enhancement

Addresses the critical finding from asset class analysis:
- CRYPTO SHORT: 61.6% WR, +0.42% avg PnL
- CRYPTO LONG:  45.6% WR, -0.03% avg PnL
- Edge: +16pp win rate advantage for SHORT

This module provides:
1. Position size multipliers by direction (SHORT boosted, LONG reduced)
2. Score adjustment for direction-aware scoring
3. Direction bias configuration per asset class

Evidence: 1,956 CRYPTO closed picks analysis (ASSET_CLASS_DEEP_ANALYSIS_REPORT.md)
Academic support: Liu, Tsyvinski & Wu (2019) - Crypto momentum is asymmetric
"""

from __future__ import annotations
from typing import Dict, Optional


# Direction bias configuration per asset class
# Format: {asset_class: {direction: multiplier}}
DIRECTION_BIAS_CONFIG: Dict[str, Dict[str, float]] = {
    "crypto": {
        "SHORT": 1.25,   # +25% position size for SHORT (61.6% WR edge)
        "LONG": 0.75,    # -25% position size for LONG (45.6% WR)
    },
    "equity": {
        # EQUITY has no proven SHORT edge yet; keep neutral
        "SHORT": 1.0,
        "LONG": 1.0,
    },
    "forex": {
        "SHORT": 1.0,
        "LONG": 1.0,
    },
    "commodity": {
        "SHORT": 1.0,
        "LONG": 1.0,
    },
    "futures": {
        # Agent B found Thursday short momentum +2.56% avg (n=9, WR 66.7%)
        "SHORT": 1.10,   # +10% for SHORT in futures
        "LONG": 1.0,
    },
    "etf": {
        "SHORT": 1.0,
        "LONG": 1.0,
    },
    "bond": {
        "SHORT": 1.0,
        "LONG": 1.0,
    },
}

# Score adjustment by direction (additive bonus to raw score)
DIRECTION_SCORE_ADJUSTMENT: Dict[str, Dict[str, int]] = {
    "crypto": {
        "SHORT": +10,    # +10 points to score for SHORT picks
        "LONG": -5,      # -5 points to score for LONG picks
    },
}


def get_direction_multiplier(
    asset_class: str,
    direction: str,
) -> float:
    """Get position size multiplier based on asset class and direction.

    Args:
        asset_class: Normalized asset class (crypto, equity, forex, etc.)
        direction: Trade direction (LONG, SHORT)

    Returns:
        Position size multiplier (1.0 = no change)
    """
    class_config = DIRECTION_BIAS_CONFIG.get(asset_class.lower(), {})
    return class_config.get(direction.upper(), 1.0)


def get_direction_score_adjustment(
    asset_class: str,
    direction: str,
) -> int:
    """Get score adjustment based on direction bias.

    Args:
        asset_class: Normalized asset class
        direction: Trade direction

    Returns:
        Score adjustment (positive = boost, negative = penalize)
    """
    class_config = DIRECTION_SCORE_ADJUSTMENT.get(asset_class.lower(), {})
    return class_config.get(direction.upper(), 0)


def apply_direction_bias(
    pick: Dict,
    base_position_size: float,
) -> Dict:
    """Apply direction bias to a pick's position size.

    Args:
        pick: Pick dict with 'asset_class', 'direction' fields
        base_position_size: Original position size

    Returns:
        Dict with adjusted position size and metadata
    """
    asset_class = pick.get("asset_class", "unknown").lower()
    direction = pick.get("direction", "LONG").upper()

    multiplier = get_direction_multiplier(asset_class, direction)
    adjusted_size = base_position_size * multiplier

    score_adj = get_direction_score_adjustment(asset_class, direction)

    return {
        **pick,
        "base_position_size": base_position_size,
        "adjusted_position_size": round(adjusted_size, 4),
        "direction_multiplier": multiplier,
        "direction_score_adjustment": score_adj,
        "direction_bias_applied": multiplier != 1.0 or score_adj != 0,
    }


def get_direction_bias_summary() -> Dict:
    """Return summary of all active direction biases for dashboard display."""
    biases = []
    for asset_class, directions in DIRECTION_BIAS_CONFIG.items():
        for direction, multiplier in directions.items():
            if multiplier != 1.0:
                biases.append({
                    "asset_class": asset_class,
                    "direction": direction,
                    "multiplier": multiplier,
                    "pct_change": f"{(multiplier - 1.0) * 100:+.0f}%",
                })
    return {
        "active_biases": biases,
        "total_biases": len(biases),
        "evidence": "CRYPTO SHORT 61.6% WR vs LONG 45.6% WR (n=1,956)",
    }
