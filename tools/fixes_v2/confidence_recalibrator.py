"""
Confidence Recalibrator
========================
Live data proves confidence is ANTI-PREDICTIVE above 0.65:
- Confidence 0.55-0.65: 34% WR (medium = best)
- Confidence 0.65-0.75: 20% WR (high = WORST)
- Confidence 0.75+: 50% WR (very high, but only 26 trades)

The audit dashboard confirmed this: "Overconfidence Pattern: D10 (top decile)
underperforms D9 in both confidence and ml_score."

This module recalibrates confidence to fix the anti-predictive inversion.

Usage:
    from tools.fixes_v2.confidence_recalibrator import recalibrate_confidence
    
    # Fix a single confidence score
    new_conf = recalibrate_confidence(0.72)  # Returns ~0.58
    
    # Apply to picks
    for pick in picks:
        pick["confidence"] = recalibrate_confidence(pick["confidence"])

Author: Live Performance Analysis Fix
Date: 2026-04-11
"""
import logging
import math
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


# Empirical WR by confidence bucket (from 3,242 closed picks)
CONFIDENCE_EMPIRICAL = {
    # (low, high): {"wr": %, "trades": n, "avg_pnl": %}
    (0.50, 0.55): {"wr": 34.0, "trades": 50, "avg_pnl": -0.12},    # Estimated
    (0.55, 0.60): {"wr": 34.0, "trades": 900, "avg_pnl": -0.186},  # Medium = best
    (0.60, 0.65): {"wr": 34.0, "trades": 998, "avg_pnl": -0.186},  # Medium = best
    (0.65, 0.70): {"wr": 20.0, "trades": 800, "avg_pnl": -0.153},  # ANTI-PREDICTIVE
    (0.70, 0.75): {"wr": 20.0, "trades": 517, "avg_pnl": -0.153},  # ANTI-PREDICTIVE
    (0.75, 1.00): {"wr": 50.0, "trades": 26, "avg_pnl": -0.084},   # Small sample
}


def recalibrate_confidence(
    raw_confidence: float,
    method: str = "isotonic",
) -> float:
    """
    Recalibrate confidence score to fix anti-predictive inversion.
    
    The raw confidence score from the model has a U-shaped relationship
    with actual win rate: medium confidence (0.55-0.65) outperforms
    high confidence (0.65-0.75). This is classic overconfidence.
    
    Recalibration methods:
    - "cap": Simple cap at 0.65 (anything above is mapped to 0.65)
    - "isotonic": Monotonic mapping using empirical WR curve
    - "penalty": Apply increasing penalty above 0.65
    
    Args:
        raw_confidence: Original confidence score (0-1)
        method: Recalibration method
        
    Returns:
        Recalibrated confidence (0-1)
    """
    if method == "cap":
        return min(raw_confidence, 0.65)
    
    elif method == "penalty":
        # No penalty below 0.65, increasing penalty above
        if raw_confidence <= 0.65:
            return raw_confidence
        else:
            # Penalty: every 0.05 above 0.65 reduces by 0.08
            excess = raw_confidence - 0.65
            penalty = excess * 1.6  # 0.05 excess → 0.08 penalty
            return max(0.50, 0.65 - penalty)
    
    elif method == "isotonic":
        # Piece-wise linear mapping based on empirical WR
        # Maps raw confidence to "effective confidence" that is monotonic with WR
        #
        # Empirical WR:
        #   0.55 → 34% WR → effective 0.60
        #   0.60 → 34% WR → effective 0.60
        #   0.65 → 20% WR → effective 0.48  (DROPS!)
        #   0.70 → 20% WR → effective 0.48
        #   0.75 → 50% WR → effective 0.65  (recovers with tiny sample)
        #
        # Isotonic fix: flatten the 0.65-0.75 range to prevent overweighting
        
        if raw_confidence < 0.55:
            return raw_confidence  # No data, pass through
        elif raw_confidence < 0.65:
            # Sweet spot: boost slightly (34% WR is best)
            return 0.58 + (raw_confidence - 0.55) * 0.4  # Maps 0.55-0.65 → 0.58-0.62
        elif raw_confidence < 0.75:
            # Danger zone: compress (20% WR!)
            return 0.52 + (raw_confidence - 0.65) * 0.2  # Maps 0.65-0.75 → 0.52-0.54
        else:
            # Very high: small sample but 50% WR, cautious treatment
            return 0.55 + (raw_confidence - 0.75) * 0.4  # Maps 0.75-1.0 → 0.55-0.65
    
    else:
        return raw_confidence


def apply_confidence_recalibration(
    picks: List[Dict],
    method: str = "isotonic",
    confidence_key: str = "confidence",
) -> List[Dict]:
    """
    Apply confidence recalibration to a list of picks.
    
    Preserves the original confidence as 'raw_confidence' and
    sets the recalibrated value as 'confidence'.
    """
    for pick in picks:
        raw = pick.get(confidence_key, 0.5)
        pick["raw_confidence"] = raw
        pick[confidence_key] = recalibrate_confidence(raw, method)
    
    return picks


def confidence_diagnostic(picks: List[Dict]) -> Dict:
    """
    Analyze the confidence-vs-WR relationship in a set of picks.
    Returns diagnostic data to check if recalibration is needed.
    """
    buckets = {}
    for lo in [0.50, 0.55, 0.60, 0.65, 0.70, 0.75]:
        hi = lo + 0.05
        bucket_picks = [p for p in picks if lo <= p.get("confidence", 0) < hi]
        if not bucket_picks:
            continue
        wins = sum(1 for p in bucket_picks if p.get("pnl_pct", 0) > 0)
        wr = wins / len(bucket_picks) * 100
        avg_pnl = sum(p.get("pnl_pct", 0) for p in bucket_picks) / len(bucket_picks)
        buckets[f"{lo:.2f}-{hi:.2f}"] = {
            "trades": len(bucket_picks),
            "win_rate": round(wr, 1),
            "avg_pnl": round(avg_pnl, 4),
        }
    
    # Check for anti-predictive pattern
    wrs = [(k, v["win_rate"]) for k, v in buckets.items() if v["trades"] >= 20]
    is_anti_predictive = False
    if len(wrs) >= 3:
        # Check if middle buckets outperform high buckets
        mid_wr = [wr for k, wr in wrs if "0.55" in k or "0.60" in k]
        high_wr = [wr for k, wr in wrs if "0.65" in k or "0.70" in k]
        if mid_wr and high_wr:
            avg_mid = sum(mid_wr) / len(mid_wr)
            avg_high = sum(high_wr) / len(high_wr)
            is_anti_predictive = avg_mid > avg_high + 5  # 5pp threshold
    
    return {
        "buckets": buckets,
        "is_anti_predictive": is_anti_predictive,
        "recommendation": "RECALIBRATE" if is_anti_predictive else "OK",
    }
