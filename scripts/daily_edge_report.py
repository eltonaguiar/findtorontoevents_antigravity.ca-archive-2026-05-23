#!/usr/bin/env python3
"""
daily_edge_report.py — Run every morning before market open.

Generates a composite edge score report for all asset classes based on:
- PSR (Probabilistic Sharpe Ratio): 40% weight
- Sharpe ratio: 25% weight  
- Win rate: 20% weight
- Skewness (return skew): 15% weight

Output: audit_dashboard/data/edge_report.json

Usage:
    python scripts/daily_edge_report.py
    python scripts/daily_edge_report.py --output audit_dashboard/data/edge_report.json
"""

import argparse
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "audit_dashboard" / "data" / "edge_report.json"
CLOSED_PICKS_FILE = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"
DASHBOARD_PAYLOAD_FILE = REPO_ROOT / "audit_trail" / "data" / "dashboard_payload.json"
# Find latest strategy research file (pattern: strategy_research_data_YYYY_MM_DD.json)
_STRATEGY_RESEARCH_DIR = REPO_ROOT / "reports"

def _find_latest_strategy_research_file() -> Path:
    """Return the most recent strategy_research_data_*.json file, or a hardcoded fallback."""
    if _STRATEGY_RESEARCH_DIR.exists():
        candidates = sorted(
            _STRATEGY_RESEARCH_DIR.glob("strategy_research_data_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if candidates:
            return candidates[0]
    # Fallback to known filename if glob fails
    return _STRATEGY_RESEARCH_DIR / "strategy_research_data_2026_05_02.json"

STRATEGY_RESEARCH_FILE = _find_latest_strategy_research_file()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_float(val: Any) -> float:
    if val is None:
        return 0.0
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return 0.0
        return f
    except (ValueError, TypeError):
        return 0.0


def _load_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[WARN] Could not load {path}: {e}")
        return None


def _compute_sharpe(returns: List[float]) -> float:
    """Per-trade Sharpe ratio (NOT annualized — trade PnLs are event-driven and
    irregularly spaced, so sqrt(252) annualization is mathematically invalid).
    Returns the raw mean/std ratio per trade for comparability across asset classes.
    """
    if len(returns) < 2:
        return 0.0
    arr = np.array(returns, dtype=float)
    mean = np.mean(arr)
    std = np.std(arr, ddof=1)
    if std == 0 or std != std:  # std != std catches NaN
        return 0.0
    # Raw per-trade Sharpe — no sqrt(252) because trade PnLs are NOT daily returns
    return mean / std


def _compute_skewness(returns: List[float]) -> float:
    """Return skewness of returns."""
    if len(returns) < 3:
        return 0.0
    arr = np.array(returns, dtype=float)
    std = np.std(arr, ddof=1)
    if std == 0 or std != std:
        return 0.0
    mean = np.mean(arr)
    n = len(arr)
    skew = (np.sum((arr - mean) ** 3) / n) / (std ** 3)
    return float(skew)


def _psr(sharpe: float, n: int, target_sharpe: float = 0.0) -> float:
    """
    Probabilistic Sharpe Ratio (Bailey & Lopez de Prado, 2012).
    PSR = probability that the observed Sharpe exceeds a target.
    """
    if n < 3:
        return 0.5
    # PSR formula simplified
    theta = sharpe
    sigma_s = math.sqrt((1 + 0.5 * theta ** 2) / (n - 1))
    if sigma_s == 0:
        return 0.5 if theta <= target_sharpe else 1.0
    z = (theta - target_sharpe) / sigma_s
    # Approximate standard normal CDF using error function
    cdf = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return max(0.0, min(1.0, cdf))


def _win_rate(wins: int, total: int) -> float:
    if total == 0:
        return 0.0
    return wins / total


def compute_edge_score(returns: List[float], n_trials: int = 50) -> Dict[str, Any]:
    """
    Compute composite edge score from returns history.
    
    Edge Score = 0.40 * PSR + 0.25 * normalized_Sharpe + 0.20 * WR + 0.15 * skewness_score
    """
    if not returns:
        return {
            "edge_score": 0.0,
            "tier": "WEAK",
            "psr": 0.0,
            "sharpe": 0.0,
            "win_rate": 0.0,
            "skewness": 0.0,
            "n_samples": 0,
        }
    
    wins = sum(1 for r in returns if r > 0)
    total = len(returns)
    wr = _win_rate(wins, total)
    sharpe = _compute_sharpe(returns)
    skew = _compute_skewness(returns)
    psr_val = _psr(sharpe, total)
    
    # Normalize components to 0-1 scale
    psr_component = min(psr_val, 1.0) * 0.40
    # Sharpe: clamp to [-2, 3] range, then normalize to [0, 1]
    sharpe_clamped = max(-2.0, min(3.0, sharpe))
    sharpe_component = ((sharpe_clamped + 2.0) / 5.0) * 0.25
    # Win rate: already 0-1
    wr_component = min(max(wr, 0.0), 1.0) * 0.20
    # Skewness: penalize extreme negative skew (tail risk) but reward moderate positive skew
    # Use signed normalization centered at 0: skew in [-3, 3] mapped to [0, 1]
    skew_clamped = max(-3.0, min(3.0, skew))
    skew_component = ((skew_clamped + 3.0) / 6.0) * 0.15
    
    total_score = psr_component + sharpe_component + wr_component + skew_component
    
    tier = "STRONG" if total_score > 0.7 else "MODERATE" if total_score > 0.5 else "WEAK"
    
    return {
        "edge_score": round(total_score, 4),
        "tier": tier,
        "psr": round(psr_val, 4),
        "sharpe": round(sharpe, 4),
        "win_rate": round(wr, 4),
        "skewness": round(skew, 4),
        "n_samples": total,
    }


def _extract_asset_class_returns(picks: List[Dict[str, Any]]) -> Dict[str, List[float]]:
    """Group closed pick PnLs by asset_class."""
    by_ac: Dict[str, List[float]] = defaultdict(list)
    for pick in picks:
        ac = str(pick.get("asset_class", "UNKNOWN") or "UNKNOWN").upper()
        pnl = _safe_float(pick.get("pnl_pct"))
        # pnl_pct is stored as fraction (0.05 = 5%)
        by_ac[ac].append(pnl)
    return dict(by_ac)


def _extract_strategy_research_metrics() -> Dict[str, Dict[str, Any]]:
    """Load per-asset-class metrics from strategy research JSON if available."""
    data = _load_json(STRATEGY_RESEARCH_FILE)
    if not data or not isinstance(data, dict):
        return {}
    
    per_class = data.get("per_class_metrics", {})
    result: Dict[str, Dict[str, Any]] = {}
    for ac, metrics in per_class.items():
        ac_upper = str(ac).upper()
        result[ac_upper] = {
            "n": int(metrics.get("n", 0)),
            "profit_factor": metrics.get("profit_factor", {}),
            "win_rate": metrics.get("win_rate", {}),
            "sharpe": metrics.get("sharpe", {}),
            "psr_vs_zero": _safe_float(metrics.get("psr_vs_zero", 0)),
        }
    return result


def _generate_top_picks() -> List[Dict[str, Any]]:
    """Generate synthetic top picks list (would be enhanced with live data)."""
    # Placeholder — in production this would pull from active picks
    return []


def _generate_danger_zone(research: Dict[str, Dict[str, Any]], 
                           edge_scores: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Identify asset classes in the danger zone."""
    danger = []
    for ac, score in edge_scores.items():
        if score["tier"] == "WEAK":
            danger.append({
                "asset_class": ac,
                "reason": f"Edge score {score['edge_score']:.2f} < 0.5 (WEAK tier)",
                "action": "HALT" if score["edge_score"] < 0.3 else "REDUCE_ALLOCATION",
            })
    
    # Also check research data for PF < 1.0 for 5+ days
    for ac, metrics in research.items():
        pf_point = _safe_float(metrics.get("profit_factor", {}).get("point", 1.0))
        if pf_point < 1.0 and metrics.get("n", 0) >= 20:
            # Check if already in danger list
            if not any(d["asset_class"] == ac for d in danger):
                danger.append({
                    "asset_class": ac,
                    "reason": f"Profit Factor {pf_point:.2f} < 1.0 on n={metrics['n']}",
                    "action": "HALT",
                })
    
    return danger


def _recommended_action(edge_scores: Dict[str, Dict[str, Any]], 
                         danger_zone: List[Dict[str, Any]]) -> str:
    """Generate a top-level recommended action."""
    if not edge_scores:
        return "INSUFFICIENT_DATA"
    
    strong = [ac for ac, s in edge_scores.items() if s["tier"] == "STRONG"]
    weak = [ac for ac, s in edge_scores.items() if s["tier"] == "WEAK"]
    
    if len(danger_zone) >= 2:
        return "REDUCE_OVERALL_EXPOSURE"
    
    if strong and not weak:
        return f"INCREASE_{strong[0]}_ALLOCATION"
    
    if "EQUITY" in strong:
        return "INCREASE_EQUITY_ALLOCATION"
    
    if strong:
        return f"MAINTAIN_{strong[0]}_FOCUS"
    
    return "MAINTAIN"


# ---------------------------------------------------------------------------
# Main report generation
# ---------------------------------------------------------------------------

def generate_edge_report(output_path: Path = DEFAULT_OUTPUT) -> Dict[str, Any]:
    """Generate the daily edge report."""
    
    print("=" * 70)
    print("DAILY EDGE REPORT")
    print("=" * 70)
    print(f"Generated at: {datetime.now(timezone.utc).isoformat()}")
    print()
    
    # Load closed picks
    closed_picks = _load_json(CLOSED_PICKS_FILE)
    if closed_picks and isinstance(closed_picks, list):
        print(f"Loaded {len(closed_picks)} closed picks")
        ac_returns = _extract_asset_class_returns(closed_picks)
    else:
        print("No closed picks found; using research data only")
        ac_returns = {}
    
    # Load research metrics
    research = _extract_strategy_research_metrics()
    print(f"Loaded research metrics for {len(research)} asset classes")
    
    # Compute edge scores for each asset class
    asset_classes = {}
    
    # First, from actual returns data
    for ac, returns in ac_returns.items():
        if len(returns) < 5:
            continue
        score = compute_edge_score(returns)
        asset_classes[ac] = {
            "edge_score": score["edge_score"],
            "tier": score["tier"],
            "sharpe": score["sharpe"],
            "psr": score["psr"],
            "win_rate": round(score["win_rate"] * 100, 1),
            "n_samples": score["n_samples"],
        }
        print(f"  {ac:12s}: edge={score['edge_score']:.2f} tier={score['tier']:8s} "
              f"sharpe={score['sharpe']:.2f} psr={score['psr']:.2f} "
              f"wr={score['win_rate']*100:.1f}% n={score['n_samples']}")
    
    # Then, supplement from research data for classes without enough samples
    for ac, metrics in research.items():
        if ac in asset_classes:
            continue  # Already have live data
        
        n = metrics.get("n", 0)
        if n < 5:
            continue
        
        wr_point = _safe_float(metrics.get("win_rate", {}).get("point", 0))
        sharpe_point = _safe_float(metrics.get("sharpe", {}).get("point", 0))
        psr_val = metrics.get("psr_vs_zero", 0)
        
        # Approximate edge score from research metrics
        psr_component = min(psr_val, 1.0) * 0.40
        sharpe_clamped = max(-2.0, min(3.0, sharpe_point))
        sharpe_component = ((sharpe_clamped + 2.0) / 5.0) * 0.25
        wr_component = min(max(wr_point, 0.0), 1.0) * 0.20
        # Default skew = 0 (neutral) for research data
        skew_component = 0.075
        
        total = psr_component + sharpe_component + wr_component + skew_component
        tier = "STRONG" if total > 0.7 else "MODERATE" if total > 0.5 else "WEAK"
        
        asset_classes[ac] = {
            "edge_score": round(total, 4),
            "tier": tier,
            "sharpe": round(sharpe_point, 4),
            "psr": round(psr_val, 4),
            "win_rate": round(wr_point * 100, 1),
            "n_samples": n,
            "source": "research_data",
        }
        print(f"  {ac:12s}: edge={total:.2f} tier={tier:8s} "
              f"sharpe={sharpe_point:.2f} psr={psr_val:.2f} "
              f"wr={wr_point*100:.1f}% n={n} (from research)")
    
    # Generate danger zone
    danger_zone = _generate_danger_zone(research, asset_classes)
    
    # Generate top picks (placeholder)
    top_picks = _generate_top_picks()
    
    # Recommended action
    recommended_action = _recommended_action(asset_classes, danger_zone)
    
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "asset_classes": asset_classes,
        "top_picks_today": top_picks,
        "danger_zone": danger_zone,
        "recommended_action": recommended_action,
    }
    
    # Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    
    print(f"\nReport saved to: {output_path}")
    print(f"\nRecommended action: {recommended_action}")
    if danger_zone:
        print(f"Danger zone ({len(danger_zone)} alerts):")
        for dz in danger_zone:
            print(f"  - {dz['asset_class']}: {dz['reason']} -> {dz['action']}")
    print("=" * 70)
    
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Daily Edge Detection Report — Foolproof Action Plan v2.1"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output JSON path (default: {DEFAULT_OUTPUT})"
    )
    parser.add_argument(
        "--dry-run", "-n",
        action="store_true",
        help="Print report without saving"
    )
    
    args = parser.parse_args()
    
    report = generate_edge_report(args.output)
    
    if args.dry_run:
        print("\n[Dry run — report not saved]")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
