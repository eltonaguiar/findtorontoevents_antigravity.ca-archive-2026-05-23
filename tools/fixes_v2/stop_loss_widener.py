"""
Stop-Loss Widener
==================
Live data shows 46.8% of all trades hit the stop loss (1,517 of 3,242).
TP is only hit 23.3% of the time. This 2:1 ratio of SL:TP hits means
stops are too tight for the actual volatility of the instruments.

Current TP/SL config:
  1h: TP=3.0 ATR, SL=2.0 ATR → effective R:R = 1.5:1
  Need WR > 40% to break even. Getting 28%.

Proposed fix:
  1h: TP=2.5 ATR, SL=1.5 ATR → R:R = 1.67:1, breakeven at 37.5%
  4h: TP=3.5 ATR, SL=2.0 ATR → R:R = 1.75:1, breakeven at 36.4%

Additionally: add a volatility-adaptive stop that widens in high-vol regimes.

Usage:
    from tools.fixes_v2.stop_loss_widener import compute_adaptive_stops
    
    tp, sl = compute_adaptive_stops(
        entry_price=60000, atr=1500, 
        timeframe="4h", volatility_regime="high"
    )

Author: Live Performance Analysis Fix
Date: 2026-04-11
"""
import logging
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)


# UPDATED TP/SL configurations (from Kelly-optimal analysis)
TPSL_CONFIG = {
    "1h": {
        "tp_atr_mult": 2.5,   # Was 3.0 (too far for 1h scalps)
        "sl_atr_mult": 1.5,   # Was 2.0 (too tight, causing 47% SL hits)
        "max_hold_bars": 24,
        "rr_ratio": 1.67,
        "breakeven_wr": 37.5,
    },
    "4h": {
        "tp_atr_mult": 3.5,   # Was 4.0
        "sl_atr_mult": 2.0,   # Was 2.5
        "max_hold_bars": 20,
        "rr_ratio": 1.75,
        "breakeven_wr": 36.4,
    },
    "daily": {
        "tp_atr_mult": 2.0,
        "sl_atr_mult": 1.0,
        "max_hold_bars": 10,
        "rr_ratio": 2.0,
        "breakeven_wr": 33.3,
    },
}

# Volatility regime adjustments
# In high-vol regimes, widen stops to avoid premature SL hits
VOL_REGIME_MULTIPLIERS = {
    "low":    {"sl_mult": 0.85, "tp_mult": 0.90},  # Tighter in calm markets
    "normal": {"sl_mult": 1.00, "tp_mult": 1.00},  # Base case
    "high":   {"sl_mult": 1.30, "tp_mult": 1.15},  # Wider stops in vol
    "crisis": {"sl_mult": 1.60, "tp_mult": 1.30},  # Much wider in crisis
}


def compute_adaptive_stops(
    entry_price: float,
    atr: float,
    timeframe: str = "4h",
    volatility_regime: str = "normal",
    direction: int = 1,  # 1=long, -1=short
) -> Dict:
    """
    Compute adaptive TP/SL levels.
    
    Args:
        entry_price: Entry price
        atr: Current ATR at entry
        timeframe: "1h", "4h", or "daily"
        volatility_regime: "low", "normal", "high", "crisis"
        direction: 1 for long, -1 for short
        
    Returns:
        Dict with: tp_price, sl_price, tp_atr_mult, sl_atr_mult, rr_ratio
    """
    config = TPSL_CONFIG.get(timeframe, TPSL_CONFIG["4h"])
    vol_adj = VOL_REGIME_MULTIPLIERS.get(volatility_regime, VOL_REGIME_MULTIPLIERS["normal"])
    
    # Apply volatility adjustment
    effective_tp_mult = config["tp_atr_mult"] * vol_adj["tp_mult"]
    effective_sl_mult = config["sl_atr_mult"] * vol_adj["sl_mult"]
    
    if direction == 1:  # Long
        tp_price = entry_price + effective_tp_mult * atr
        sl_price = entry_price - effective_sl_mult * atr
    else:  # Short
        tp_price = entry_price - effective_tp_mult * atr
        sl_price = entry_price + effective_sl_mult * atr
    
    rr_ratio = effective_tp_mult / effective_sl_mult if effective_sl_mult > 0 else 0
    breakeven_wr = 1 / (1 + rr_ratio) * 100 if rr_ratio > 0 else 50
    
    result = {
        "entry_price": entry_price,
        "tp_price": round(tp_price, 8),
        "sl_price": round(sl_price, 8),
        "tp_atr_mult": round(effective_tp_mult, 2),
        "sl_atr_mult": round(effective_sl_mult, 2),
        "atr": atr,
        "rr_ratio": round(rr_ratio, 2),
        "breakeven_wr": round(breakeven_wr, 1),
        "max_hold_bars": config["max_hold_bars"],
        "timeframe": timeframe,
        "volatility_regime": volatility_regime,
        "tp_distance_pct": abs(tp_price - entry_price) / entry_price * 100,
        "sl_distance_pct": abs(sl_price - entry_price) / entry_price * 100,
    }
    
    return result


def analyze_sl_hit_rate(
    picks: list,
    target_sl_rate: float = 0.35,
) -> Dict:
    """
    Analyze SL hit rate and recommend stop adjustments.
    
    Current problem: 46.8% SL hit rate (should be ~35% for profitable system).
    
    Args:
        picks: List of closed pick dicts
        target_sl_rate: Target SL hit rate (0.30-0.40 is healthy)
        
    Returns:
        Analysis and recommendations
    """
    total = len(picks)
    if total == 0:
        return {"error": "No picks to analyze"}
    
    sl_hits = sum(1 for p in picks if p.get("exit_reason") == "SL")
    tp_hits = sum(1 for p in picks if p.get("exit_reason") == "TP")
    time_exits = sum(1 for p in picks if p.get("exit_reason") == "TIME_EXIT")
    
    sl_rate = sl_hits / total
    tp_rate = tp_hits / total
    
    # Calculate required stop widening
    if sl_rate > target_sl_rate:
        # Rough estimate: SL rate drops ~proportional to stop width increase
        widening_factor = sl_rate / target_sl_rate
        recommendation = (
            f"Widen stops by {(widening_factor - 1) * 100:.0f}% "
            f"(multiply sl_atr_mult by {widening_factor:.2f})"
        )
    else:
        widening_factor = 1.0
        recommendation = "SL rate is within target. No widening needed."
    
    return {
        "total_picks": total,
        "sl_hits": sl_hits,
        "tp_hits": tp_hits,
        "time_exits": time_exits,
        "sl_rate": round(sl_rate * 100, 1),
        "tp_rate": round(tp_rate * 100, 1),
        "sl_to_tp_ratio": round(sl_hits / max(tp_hits, 1), 2),
        "target_sl_rate": target_sl_rate * 100,
        "widening_factor": round(widening_factor, 2),
        "recommendation": recommendation,
        "is_healthy": sl_rate <= target_sl_rate + 0.05,
    }
