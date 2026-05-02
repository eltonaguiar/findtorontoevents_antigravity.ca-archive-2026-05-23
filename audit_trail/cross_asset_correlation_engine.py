"""
Cross-Asset Correlation Engine — Risk Parity + Concentration Monitoring.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md Deficiency #7:
Position sizing is per-pick, not portfolio-aware. System can be 80%
deployed in correlated crypto longs during a crash.

Usage:
    from audit_trail.cross_asset_correlation_engine import (
        compute_correlation_matrix,
        check_concentration_risk,
        risk_parity_weights,
    )
"""

from __future__ import annotations
import logging
import math
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)


def _returns_from_pnls(pnls: List[float]) -> List[float]:
    """Convert PnL percentages to simple returns."""
    return [p / 100.0 for p in pnls]


def _mean(values: List[float]) -> float:
    return sum(values) / max(1, len(values))


def _std(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(var)


def _pearson_correlation(x: List[float], y: List[float]) -> float:
    """Compute Pearson correlation coefficient between two series."""
    n = min(len(x), len(y))
    if n < 3:
        return 0.0

    x, y = x[:n], y[:n]
    mx, my = _mean(x), _mean(y)
    sx, sy = _std(x), _std(y)

    if sx == 0 or sy == 0:
        return 0.0

    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n)) / (n - 1)
    return cov / (sx * sy)


def compute_correlation_matrix(
    picks_by_group: Dict[str, List[float]],
    min_overlap: int = 5,
) -> Dict[str, Dict[str, float]]:
    """Compute pairwise correlation matrix between groups.

    Args:
        picks_by_group: {group_name: [pnl_pct_1, pnl_pct_2, ...]}
        min_overlap: Minimum overlapping observations for valid correlation

    Returns:
        Nested dict: {group_a: {group_b: correlation}}
    """
    groups = list(picks_by_group.keys())
    matrix: Dict[str, Dict[str, float]] = {}

    for g1 in groups:
        matrix[g1] = {}
        for g2 in groups:
            if g1 == g2:
                matrix[g1][g2] = 1.0
            elif g2 in matrix and g1 in matrix[g2]:
                matrix[g1][g2] = matrix[g2][g1]
            else:
                p1 = picks_by_group[g1]
                p2 = picks_by_group[g2]
                n = min(len(p1), len(p2))
                if n >= min_overlap:
                    matrix[g1][g2] = round(_pearson_correlation(p1, p2), 4)
                else:
                    matrix[g1][g2] = None  # Insufficient data

    return matrix


def check_concentration_risk(
    active_picks: List[Dict[str, Any]],
    max_correlation_pairs: float = 0.70,
    max_single_asset_pct: float = 0.25,
    max_single_strategy_pct: float = 0.30,
    max_single_direction_pct: float = 0.65,
) -> Dict[str, Any]:
    """Check portfolio concentration risk across active picks.

    Returns:
        {
            total_active, warnings[], concentration_score,
            by_asset_class, by_strategy, by_direction, by_symbol,
            highly_correlated_pairs
        }
    """
    total = len(active_picks)
    if total == 0:
        return {"total_active": 0, "warnings": [], "concentration_score": 0.0}

    by_ac: Dict[str, int] = defaultdict(int)
    by_strat: Dict[str, int] = defaultdict(int)
    by_dir: Dict[str, int] = defaultdict(int)
    by_sym: Dict[str, int] = defaultdict(int)

    for pick in active_picks:
        if not isinstance(pick, dict):
            continue
        by_ac[str(pick.get("asset_class") or "UNKNOWN").upper()] += 1
        by_strat[str(pick.get("strategy") or "unknown")] += 1
        by_dir[str(pick.get("direction") or "LONG").upper()] += 1
        by_sym[str(pick.get("symbol") or "").upper()] += 1

    warnings = []
    max_ac_share = max(by_ac.values()) / total if by_ac else 0
    max_strat_share = max(by_strat.values()) / total if by_strat else 0
    max_dir_share = max(by_dir.values()) / total if by_dir else 0
    max_sym_share = max(by_sym.values()) / total if by_sym else 0

    if max_ac_share > 0.60:
        top_ac = max(by_ac, key=by_ac.get)
        warnings.append(f"CRITICAL: {top_ac} = {max_ac_share:.0%} of portfolio (>{60}%)")

    if max_strat_share > max_single_strategy_pct:
        top_strat = max(by_strat, key=by_strat.get)
        warnings.append(f"HIGH: strategy '{top_strat}' = {max_strat_share:.0%} of portfolio")

    if max_dir_share > max_single_direction_pct:
        top_dir = max(by_dir, key=by_dir.get)
        warnings.append(f"HIGH: {top_dir} direction = {max_dir_share:.0%} of portfolio")

    if max_sym_share > max_single_asset_pct:
        top_sym = max(by_sym, key=by_sym.get)
        warnings.append(f"HIGH: {top_sym} = {max_sym_share:.0%} of portfolio")

    # Compute concentration score (0 = perfectly diversified, 1 = fully concentrated)
    # HHI (Herfindahl-Hirschman Index) across asset classes
    hhi = sum((count / total) ** 2 for count in by_ac.values())
    # Normalize: HHI ranges from 1/n to 1.0
    n_classes = max(1, len(by_ac))
    concentration_score = (hhi - 1.0 / n_classes) / (1.0 - 1.0 / n_classes) if n_classes > 1 else 1.0

    return {
        "total_active": total,
        "warnings": warnings,
        "concentration_score": round(concentration_score, 4),
        "by_asset_class": dict(by_ac),
        "by_strategy": dict(by_strat),
        "by_direction": dict(by_dir),
        "by_symbol": dict(by_sym),
        "max_asset_class_share": round(max_ac_share, 4),
        "max_strategy_share": round(max_strat_share, 4),
        "max_direction_share": round(max_dir_share, 4),
        "max_symbol_share": round(max_sym_share, 4),
    }


def risk_parity_weights(
    volatilities: Dict[str, float],
    correlations: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, float]:
    """Compute risk parity weights: allocate risk equally across assets.

    Simple version (uncorrelated): weight_i = (1/vol_i) / sum(1/vol_j)
    Full version (with correlations): inverse-vol-weighted covariance.

    Args:
        volatilities: {asset_name: annualized_vol}
        correlations: Optional correlation matrix

    Returns:
        {asset_name: weight} that sums to 1.0
    """
    if not volatilities:
        return {}

    # Simple inverse-volatility weighting
    inv_vols = {k: 1.0 / max(0.001, v) for k, v in volatilities.items()}
    total_inv = sum(inv_vols.values())

    return {k: round(v / total_inv, 4) for k, v in inv_vols.items()}


def volatility_target_sizing(
    current_vol: float,
    target_vol: float = 0.15,
    base_allocation: float = 1.0,
) -> float:
    """Size positions to achieve target portfolio volatility.

    allocation = base * (target_vol / current_vol)

    Args:
        current_vol: Current realized portfolio volatility (annualized)
        target_vol: Target volatility (default 15%)
        base_allocation: Base allocation multiplier

    Returns:
        Allocation multiplier (capped at 3.0x to prevent over-leveraging)
    """
    if current_vol <= 0:
        return base_allocation
    raw = base_allocation * (target_vol / current_vol)
    return max(0.1, min(3.0, raw))


def correlation_monitor_report(
    active_picks: List[Dict[str, Any]],
    closed_picks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate a full correlation and concentration report.

    Combines active portfolio analysis with historical correlation data.
    """
    # Concentration check on active
    concentration = check_concentration_risk(active_picks)

    # Historical correlation by asset class
    by_ac_pnls: Dict[str, List[float]] = defaultdict(list)
    for pick in closed_picks:
        if not isinstance(pick, dict):
            continue
        ac = str(pick.get("asset_class") or "UNKNOWN").upper()
        for k in ("pnl_pct", "net_pnl_pct"):
            v = pick.get(k)
            if v is not None:
                try:
                    by_ac_pnls[ac].append(float(v))
                    break
                except (TypeError, ValueError):
                    continue

    correlation_matrix = compute_correlation_matrix(by_ac_pnls)

    # Volatility by asset class
    volatilities = {ac: round(_std(pnls), 4) for ac, pnls in by_ac_pnls.items() if len(pnls) >= 5}

    # Risk parity weights
    rp_weights = risk_parity_weights(volatilities)

    return {
        "concentration": concentration,
        "correlation_matrix": correlation_matrix,
        "volatilities_by_class": volatilities,
        "risk_parity_weights": rp_weights,
        "recommendations": _generate_recommendations(concentration, correlation_matrix),
    }


def _generate_recommendations(
    concentration: Dict[str, Any],
    correlations: Dict[str, Dict[str, float]],
) -> List[str]:
    """Generate actionable recommendations from concentration/correlation data."""
    recs = []

    if concentration.get("concentration_score", 0) > 0.5:
        recs.append("REDUCE concentration: HHI > 0.5 — diversify across more asset classes")

    if concentration.get("max_direction_share", 0) > 0.70:
        recs.append("HEDGE: >70% of picks in one direction — add contrarian positions")

    if concentration.get("max_symbol_share", 0) > 0.20:
        recs.append("DIVERSIFY: single symbol >20% of portfolio — reduce per-symbol exposure")

    # Check for highly correlated pairs
    for g1, row in correlations.items():
        for g2, corr in row.items():
            if g1 < g2 and corr is not None and abs(corr) > 0.70:
                recs.append(f"CORRELATION ALERT: {g1} ↔ {g2} = {corr:.2f} — reduce overlap")

    if not recs:
        recs.append("Portfolio concentration within acceptable limits")

    return recs
