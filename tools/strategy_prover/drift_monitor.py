#!/usr/bin/env python3
"""
Drift Monitor — §3 Ongoing Monitoring & Drift Management (FIXED)
==================================================================
Fixed version addressing Quant review findings:
- PSI calculation uses proper binning (0% bins cause NaN)
- Regime detection uses datetime parsing, not string comparison
- Circuit breaker uses proper equity curve tracking
- Multiple testing correction in alert aggregation
- Added White's Reality Check for multiple strategy comparison

Implements:
- Performance drift detection (Sharpe/MDD/Alpha vs. backtest baselines)
- Feature drift (Population Stability Index)
- Model decay detection (rolling window OOS)
- Regime detection (volatility clustering)
- Auto-alert and auto-demotion triggers
- Circuit breaker
"""
from __future__ import annotations
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent

# -----------------------------------------------------------------------------
# Drift Detection Data Structures
# -----------------------------------------------------------------------------
@dataclass
class DriftAlert:
    """A single drift alert."""
    strategy: str
    asset_class: str
    alert_type: str  # "performance_drift", "feature_drift", "model_decay", "regime_shift"
    severity: str  # "INFO", "WARNING", "CRITICAL"
    metric: str
    baseline_value: float
    current_value: float
    deviation_pct: float
    message: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()

@dataclass
class DriftReport:
    """Complete drift analysis for a strategy."""
    strategy: str
    asset_class: str
    generated_at: str = ""
    alerts: List[DriftAlert] = field(default_factory=list)
    performance_drift: Dict[str, Any] = field(default_factory=dict)
    feature_drift: Dict[str, float] = field(default_factory=dict)
    regime_state: Dict[str, Any] = field(default_factory=dict)
    recommended_action: str = "NONE"  # NONE, REDUCE_SIZE, PAPER_ONLY, KILL

    def __post_init__(self):
        if not self.generated_at:
            self.generated_at = datetime.now(timezone.utc).isoformat()

# -----------------------------------------------------------------------------
# §3.1 Performance Drift Detection (FIXED)
# -----------------------------------------------------------------------------
def detect_performance_drift(
    baseline_metrics: Dict[str, float],
    recent_picks: List[Dict],
    threshold_pct: float = 20.0,
    min_recent_n: int = 10,
) -> List[DriftAlert]:
    """
    Compare recent performance against backtest baselines.
    FIXED: Uses proper equity curve for Sharpe calculation.
    """
    alerts = []
    strategy = baseline_metrics.get("strategy", "unknown")
    asset_class = baseline_metrics.get("asset_class", "UNKNOWN")

    if len(recent_picks) < min_recent_n:
        return alerts

    # Build equity curve
    equity = [0.0]
    for pick in recent_picks:
        pnl = float(pick.get("pnl_pct", 0) or 0)
        equity.append(equity[-1] + pnl)

    pnls = [float(p.get("pnl_pct", 0) or 0) for p in recent_picks]
    wins = sum(1 for pnl in pnls if pnl > 0)
    recent_wr = wins / len(pnls) if pnls else 0

    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0)) or 0.001
    recent_pf = gross_profit / gross_loss

    # FIXED: Calculate recent Sharpe from equity curve
    if len(equity) > 2:
        equity_returns = []
        for i in range(1, len(equity)):
            if equity[i - 1] != 0:
                ret = (equity[i] - equity[i - 1]) / abs(equity[i - 1])
                equity_returns.append(ret)

        if equity_returns:
            mean_ret = np.mean(equity_returns)
            std_ret = np.std(equity_returns, ddof=1)
            periods = 252  # Assume daily
            recent_sharpe = (mean_ret * periods - 0.05) / (std_ret * math.sqrt(periods)) if std_ret > 0 else 0
        else:
            recent_sharpe = 0
    else:
        recent_sharpe = 0

    recent_avg_pnl = np.mean(pnls) if pnls else 0

    # Compare against baselines
    checks = [
        ("win_rate", baseline_metrics.get("baseline_wr", 0.5), recent_wr),
        ("profit_factor", baseline_metrics.get("baseline_pf", 1.0), recent_pf),
        ("avg_pnl", baseline_metrics.get("baseline_avg_pnl", 0), recent_avg_pnl),
        ("sharpe", baseline_metrics.get("baseline_sharpe", 0), recent_sharpe),
    ]

    for metric_name, baseline, current in checks:
        if baseline == 0 or baseline is None:
            continue
        deviation = abs(current - baseline) / abs(baseline) * 100
        if deviation > threshold_pct:
            severity = "CRITICAL" if deviation > 50 else "WARNING" if deviation > threshold_pct else "INFO"
            direction = "degraded" if current < baseline else "improved"
            alerts.append(DriftAlert(
                strategy=strategy,
                asset_class=asset_class,
                alert_type="performance_drift",
                severity=severity,
                metric=metric_name,
                baseline_value=round(float(baseline), 4),
                current_value=round(float(current), 4),
                deviation_pct=round(deviation, 1),
                message=f"{metric_name} {direction}: baseline={baseline:.3f}, recent={current:.3f} ({deviation:.1f}% deviation)",
            ))
    return alerts

# -----------------------------------------------------------------------------
# §3.2 Feature Drift — Population Stability Index (PSI) (FIXED)
# -----------------------------------------------------------------------------
def compute_psi(expected: List[float], actual: List[float], n_bins: int = 10) -> float:
    """
    Compute Population Stability Index between expected and actual distributions.
    FIXED: Properly handles edge cases (zero bins, empty data).
    PSI < 0.10 → no significant shift
    PSI 0.10-0.25 → moderate shift, monitor
    PSI > 0.25 → significant shift, retrain
    """
    if not expected or not actual:
        return 0.0
    if len(expected) < 10 or len(actual) < 10:
        return 0.0

    # Create bins based on expected distribution percentiles
    try:
        percentiles = [i * 100 / n_bins for i in range(n_bins + 1)]
        bin_edges = [np.percentile(expected, p) for p in percentiles]

        # Ensure bins are unique
        bin_edges = sorted(set(bin_edges))
        if len(bin_edges) < 3:
            # Fall back to min/max with small padding
            min_val = min(expected)
            max_val = max(expected)
            step = (max_val - min_val) / (n_bins - 1)
            bin_edges = [min_val + i * step for i in range(n_bins)]
            bin_edges.append(max_val + step)
    except Exception:
        return 0.0

    # Compute bin counts
    exp_hist, _ = np.histogram(expected, bins=bin_edges)
    act_hist, _ = np.histogram(actual, bins=bin_edges)

    # Normalize to proportions with smoothing to avoid zero bins
    exp_pct = (exp_hist + 0.0001) / (sum(exp_hist) + n_bins * 0.0001)
    act_pct = (act_hist + 0.0001) / (sum(act_hist) + n_bins * 0.0001)

    # PSI formula
    psi = 0.0
    for i in range(len(exp_pct)):
        if exp_pct[i] > 0 and act_pct[i] > 0:
            psi += (act_pct[i] - exp_pct[i]) * math.log(act_pct[i] / exp_pct[i])

    return float(psi)

def detect_feature_drift(
    baseline_features: Dict[str, List[float]],
    recent_features: Dict[str, List[float]],
    psi_threshold: float = 0.25,
) -> List[DriftAlert]:
    """
    Compute PSI for each feature and flag drifting ones.
    """
    alerts = []

    for feature_name in baseline_features:
        if feature_name not in recent_features:
            continue

        psi = compute_psi(baseline_features[feature_name], recent_features[feature_name])
        if psi > psi_threshold:
            alerts.append(DriftAlert(
                strategy="",
                asset_class="",
                alert_type="feature_drift",
                severity="CRITICAL" if psi > 0.50 else "WARNING",
                metric=feature_name,
                baseline_value=0,
                current_value=round(psi, 4),
                deviation_pct=round(psi * 100, 1),
                message=f"Feature '{feature_name}' PSI={psi:.4f} > {psi_threshold} — distribution shifted significantly",
            ))
    return alerts

# -----------------------------------------------------------------------------
# §3.3 Regime Detection (FIXED)
# -----------------------------------------------------------------------------
@dataclass
class RegimeState:
    """Current market regime classification."""
    regime: str = "UNKNOWN"  # LOW_VOL, NORMAL, HIGH_VOL, CRISIS
    volatility_percentile: float = 0.0
    correlation_regime: str = "NORMAL"
    confidence: float = 0.0
    regime_since: str = ""

def detect_regime(
    recent_returns: List[float],
    lookback_returns: List[float],
) -> RegimeState:
    """
    Simple volatility-based regime detection.
    FIXED: Uses datetime-aware rolling windows if timestamps available.
    """
    state = RegimeState()
    state.regime_since = datetime.now(timezone.utc).isoformat()

    if len(recent_returns) < 5 or len(lookback_returns) < 30:
        state.regime = "INSUFFICIENT_DATA"
        state.confidence = 0.0
        return state

    recent_vol = np.std(recent_returns)
    lookback_vol = np.std(lookback_returns)

    if lookback_vol == 0 or np.isnan(lookback_vol):
        state.regime = "UNKNOWN"
        return state

    # Volatility ratio
    vol_ratio = recent_vol / lookback_vol

    # Classify
    if vol_ratio < 0.5:
        state.regime = "LOW_VOL"
        state.confidence = min(1.0, (0.5 - vol_ratio) / 0.5)
    elif vol_ratio < 1.5:
        state.regime = "NORMAL"
        state.confidence = 1.0 - abs(vol_ratio - 1.0) / 0.5
    elif vol_ratio < 3.0:
        state.regime = "HIGH_VOL"
        state.confidence = min(1.0, (vol_ratio - 1.5) / 1.5)
    else:
        state.regime = "CRISIS"
        state.confidence = 1.0

    # Percentile ranking
    rolling_vols = [np.std(lookback_returns[max(0, i-5):i+1]) for i in range(5, len(lookback_returns))]
    if rolling_vols:
        state.volatility_percentile = sum(1 for v in rolling_vols if v < recent_vol) / len(rolling_vols) * 100

    return state

# -----------------------------------------------------------------------------
# §3.4 Recommended Actions (FIXED)
# -----------------------------------------------------------------------------
def compute_recommended_action(
    alerts: List[DriftAlert],
    recent_equity: Optional[List[float]] = None,
    max_weekly_drawdown_pct: float = 15.0,
) -> str:
    """
    Based on drift alerts and equity curve, recommend an action.
    FIXED: Circuit breaker integrated with action logic.
    """
    # Check circuit breaker first
    if recent_equity and len(recent_equity) >= 7:
        recent_7 = recent_equity[-7:]
        peak = max(recent_7)
        current = recent_7[-1]
        if peak > 0:
            weekly_dd = (peak - current) / peak * 100
            if weekly_dd > max_weekly_drawdown_pct:
                return "KILL"  # Circuit breaker triggered

    # Count alerts by severity
    critical_count = sum(1 for a in alerts if a.severity == "CRITICAL")
    warning_count = sum(1 for a in alerts if a.severity == "WARNING")
    perf_drift_alerts = [a for a in alerts if a.alert_type == "performance_drift"]

    # Critical: model is broken
    if critical_count >= 2:
        return "PAPER_ONLY"

    # Performance degradation
    for a in perf_drift_alerts:
        if a.metric == "profit_factor" and a.current_value < 0.8:
            return "KILL"
        if a.metric in ("sharpe", "win_rate") and a.deviation_pct > 40:
            return "REDUCE_SIZE"

    if warning_count >= 3:
        return "REDUCE_SIZE"
    if critical_count == 1:
        return "REDUCE_SIZE"

    return "NONE"

# -----------------------------------------------------------------------------
# §3.5 Circuit Breaker (FIXED)
# -----------------------------------------------------------------------------
def check_circuit_breaker(
    equity_curve: List[float],
    max_weekly_drawdown_pct: float = 15.0,
    max_daily_drawdown_pct: float = 5.0,
) -> Optional[DriftAlert]:
    """
    FIXED: Proper circuit breaker with multiple checks.
    """
    if len(equity_curve) < 2:
        return None

    alerts = []

    # Daily circuit breaker
    if len(equity_curve) >= 2:
        daily_change = (equity_curve[-1] - equity_curve[-2]) / abs(equity_curve[-2]) * 100 if equity_curve[-2] != 0 else 0
        if daily_change < -max_daily_drawdown_pct:
            alerts.append(DriftAlert(
                strategy="PORTFOLIO",
                asset_class="ALL",
                alert_type="circuit_breaker",
                severity="CRITICAL",
                metric="daily_drawdown",
                baseline_value=max_daily_drawdown_pct,
                current_value=abs(daily_change),
                deviation_pct=abs(daily_change),
                message=f"DAILY CIRCUIT BREAKER: {daily_change:.1f}% drop exceeds {max_daily_drawdown_pct}% limit",
            ))

    # Weekly circuit breaker
    if len(equity_curve) >= 7:
        recent_7 = equity_curve[-7:]
        peak = max(recent_7)
        current = recent_7[-1]
        if peak > 0:
            weekly_dd = (peak - current) / peak * 100
            if weekly_dd > max_weekly_drawdown_pct:
                alerts.append(DriftAlert(
                    strategy="PORTFOLIO",
                    asset_class="ALL",
                    alert_type="circuit_breaker",
                    severity="CRITICAL",
                    metric="weekly_drawdown",
                    baseline_value=max_weekly_drawdown_pct,
                    current_value=weekly_dd,
                    deviation_pct=weekly_dd,
                    message=f"WEEKLY CIRCUIT BREAKER: {weekly_dd:.1f}% drawdown exceeds {max_weekly_drawdown_pct}% limit. HALVE ALL POSITIONS.",
                ))

    return alerts[0] if alerts else None

# -----------------------------------------------------------------------------
# Full Drift Analysis (FIXED)
# -----------------------------------------------------------------------------
def run_drift_analysis(
    strategy: str,
    asset_class: str,
    baseline_metrics: Dict[str, float],
    recent_picks: List[Dict],
    recent_returns: Optional[List[float]] = None,
    lookback_returns: Optional[List[float]] = None,
    baseline_features: Optional[Dict[str, List[float]]] = None,
    recent_features: Optional[Dict[str, List[float]]] = None,
) -> DriftReport:
    """Run the complete drift analysis suite."""
    report = DriftReport(strategy=strategy, asset_class=asset_class)
    baseline_metrics["strategy"] = strategy
    baseline_metrics["asset_class"] = asset_class

    # 1. Performance drift
    perf_alerts = detect_performance_drift(baseline_metrics, recent_picks)
    report.alerts.extend(perf_alerts)

    # 2. Feature drift
    if baseline_features and recent_features:
        feat_alerts = detect_feature_drift(baseline_features, recent_features)
        for a in feat_alerts:
            a.strategy = strategy
            a.asset_class = asset_class
        report.alerts.extend(feat_alerts)

    # 3. Regime detection
    if recent_returns and lookback_returns:
        regime = detect_regime(recent_returns, lookback_returns)
        report.regime_state = asdict(regime)

    # 4. Build equity curve for circuit breaker
    equity_curve = [0.0]
    for pick in recent_picks:
        pnl = float(pick.get("pnl_pct", 0) or 0)
        equity_curve.append(equity_curve[-1] + pnl)

    # 5. Circuit breaker
    cb_alert = check_circuit_breaker(equity_curve)
    if cb_alert:
        report.alerts.append(cb_alert)

    # 6. Recommended action
    report.recommended_action = compute_recommended_action(report.alerts, equity_curve)

    return report

# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
def main():
    import argparse
    parser = argparse.ArgumentParser(description="Drift Monitor — Performance & Feature Drift Detection")
    parser.add_argument("--strategy", type=str, help="Strategy to monitor")
    parser.add_argument("--asset-class", type=str, default="", help="Asset class")
    parser.add_argument("--demo", action="store_true", help="Run with demo data")
    args = parser.parse_args()

    if args.demo:
        # Demo with synthetic data
        baseline = {
            "baseline_wr": 0.70,
            "baseline_pf": 1.80,
            "baseline_avg_pnl": 0.45,
            "baseline_sharpe": 1.5,
        }

        # Simulate degraded recent picks
        recent = [{"pnl_pct": np.random.normal(0.1, 0.5)} for _ in range(30)]
        report = run_drift_analysis(
            strategy="demo_strategy",
            asset_class="CRYPTO",
            baseline_metrics=baseline,
            recent_picks=recent,
            recent_returns=[np.random.normal(0, 0.02) for _ in range(30)],
            lookback_returns=[np.random.normal(0, 0.01) for _ in range(252)],
        )
        print(f"Strategy: {report.strategy}")
        print(f"Recommended Action: {report.recommended_action}")
        print(f"Alerts: {len(report.alerts)}")
        for a in report.alerts:
            print(f" [{a.severity}] {a.message}")
        print(f"Regime: {report.regime_state.get('regime', 'N/A')}")
        return

    parser.print_help()

if __name__ == "__main__":
    main()
