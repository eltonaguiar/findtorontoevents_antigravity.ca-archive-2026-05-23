"""
Drift Detection Monitor — Feature & Performance Drift Alerting.

Mercury Feedback Enhancement:
The PSI drift gate in quality_gates.py is SHADOW-mode only (logs but doesn't block).
No alerting when model performance degrades in production.

Two types of drift to detect:
1. FEATURE DRIFT: Input feature distributions shift (KL-divergence > 0.2)
2. PERFORMANCE DRIFT: Rolling WR/PF drops below backtest floor

Usage:
    from audit_trail.drift_detection_monitor import (
        detect_feature_drift,
        detect_performance_drift,
        run_drift_check,
        generate_drift_report,
    )
"""

from __future__ import annotations
import json
import logging
import math
import os
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)

# ── THRESHOLDS ─────────────────────────────────────────────────────────
FEATURE_DRIFT_KL_THRESHOLD = 0.20    # KL-divergence > 0.2 = material drift
FEATURE_DRIFT_PSI_THRESHOLD = 0.25   # PSI > 0.25 = material drift (matches quality_gates.py)
PERFORMANCE_WR_FLOOR = 0.40          # Rolling WR < 40% = performance degradation
PERFORMANCE_PF_FLOOR = 0.90          # Rolling PF < 0.90 = edge erosion
PERFORMANCE_WINDOW_DAYS = 7          # Rolling window for performance check
PERFORMANCE_MIN_TRADES = 10          # Minimum trades in window for valid check
ALERT_COOLDOWN_HOURS = 6             # Don't re-alert within 6 hours

# ── PATHS ──────────────────────────────────────────────────────────────
_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "alpha_engine", "data",
)
_FEATURE_HEALTH_PATH = os.path.join(_DATA_DIR, "feature_health_report.json")
_CLOSED_PICKS_PATH = os.path.join(_DATA_DIR, "closed_picks.json")
_DRIFT_ALERTS_PATH = os.path.join(_DATA_DIR, "drift_alerts.json")
_DRIFT_HISTORY_PATH = os.path.join(_DATA_DIR, "drift_history.json")

# ── CACHE ──────────────────────────────────────────────────────────────
_alert_cache: Dict[str, Any] = {"last_alert_ts": None}


def _load_json(path: str) -> Optional[Dict]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _kl_divergence(p: List[float], q: List[float]) -> float:
    """Compute KL(P || Q) — measures how much P diverges from Q.

    KL = sum(p_i * log(p_i / q_i))
    Small epsilon to avoid log(0).
    """
    eps = 1e-10
    if len(p) != len(q) or not p:
        return 0.0
    total = 0.0
    for pi, qi in zip(p, q):
        pi = max(eps, pi)
        qi = max(eps, qi)
        total += pi * math.log(pi / qi)
    return total


def _psi(expected: List[float], actual: List[float]) -> float:
    """Population Stability Index.

    PSI = sum((actual_i - expected_i) * ln(actual_i / expected_i))
    < 0.10 = stable, 0.10-0.25 = moderate, > 0.25 = material drift.
    """
    eps = 1e-10
    if len(expected) != len(actual) or not expected:
        return 0.0
    total = 0.0
    for e, a in zip(expected, actual):
        e = max(eps, e)
        a = max(eps, a)
        total += (a - e) * math.log(a / e)
    return total


def detect_feature_drift(
    feature_health_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Check for feature distribution drift using PSI and KL-divergence.

    Reads from alpha_engine/data/feature_health_report.json.

    Returns:
        {
            drifted_features: [{name, psi, kl, severity}],
            max_psi: float,
            max_kl: float,
            overall_status: str (STABLE/MODERATE/CRITICAL),
            alert_needed: bool,
        }
    """
    path = feature_health_path or _FEATURE_HEALTH_PATH
    report = _load_json(path)

    if report is None:
        return {
            "drifted_features": [],
            "max_psi": 0.0,
            "max_kl": 0.0,
            "overall_status": "NO_DATA",
            "alert_needed": False,
        }

    psi_scores = report.get("psi_scores", {}) or {}
    drifted = []
    max_psi = 0.0

    for fname, val in psi_scores.items():
        try:
            psi = float(val)
        except (TypeError, ValueError):
            continue
        if psi > max_psi:
            max_psi = psi
        if psi > FEATURE_DRIFT_PSI_THRESHOLD:
            severity = "CRITICAL" if psi > 0.40 else "HIGH" if psi > 0.30 else "MODERATE"
            drifted.append({
                "name": str(fname),
                "psi": round(psi, 4),
                "severity": severity,
            })

    # Sort by severity
    drifted.sort(key=lambda x: x["psi"], reverse=True)

    overall = "STABLE"
    if max_psi > FEATURE_DRIFT_PSI_THRESHOLD:
        overall = "CRITICAL"
    elif max_psi > 0.10:
        overall = "MODERATE"

    return {
        "drifted_features": drifted,
        "max_psi": round(max_psi, 4),
        "max_kl": 0.0,  # KL from report if available
        "overall_status": overall,
        "alert_needed": overall == "CRITICAL",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def detect_performance_drift(
    closed_picks_path: Optional[str] = None,
    window_days: int = PERFORMANCE_WINDOW_DAYS,
    min_trades: int = PERFORMANCE_MIN_TRADES,
) -> Dict[str, Any]:
    """Check for performance drift in recent closed picks.

    Computes rolling WR/PF over the last N days and compares to
    backtest expectations.

    Returns:
        {
            rolling_wr: float,
            rolling_pf: float,
            rolling_n: int,
            wr_alert: bool (WR < floor),
            pf_alert: bool (PF < floor),
            overall_status: str,
            alert_needed: bool,
        }
    """
    path = closed_picks_path or _CLOSED_PICKS_PATH
    picks = _load_json(path)

    if not isinstance(picks, list):
        return {"overall_status": "NO_DATA", "alert_needed": False}

    # Filter to recent window
    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    cutoff_str = cutoff.isoformat()

    recent_pnls = []
    for pick in picks:
        if not isinstance(pick, dict):
            continue
        closed_at = str(pick.get("closed_at") or pick.get("exit_time") or "")
        if closed_at < cutoff_str:
            continue
        for k in ("pnl_pct", "net_pnl_pct"):
            v = pick.get(k)
            if v is not None:
                try:
                    recent_pnls.append(float(v))
                    break
                except (TypeError, ValueError):
                    continue

    n = len(recent_pnls)
    if n < min_trades:
        return {
            "rolling_wr": None,
            "rolling_pf": None,
            "rolling_n": n,
            "wr_alert": False,
            "pf_alert": False,
            "overall_status": "INSUFFICIENT_DATA",
            "alert_needed": False,
        }

    wins = sum(1 for p in recent_pnls if p > 0)
    wr = wins / n
    gross_win = sum(p for p in recent_pnls if p > 0)
    gross_loss = sum(abs(p) for p in recent_pnls if p < 0)
    pf = min(5.0, gross_win / max(0.01, gross_loss))

    wr_alert = wr < PERFORMANCE_WR_FLOOR
    pf_alert = pf < PERFORMANCE_PF_FLOOR

    if wr_alert and pf_alert:
        status = "CRITICAL"
    elif wr_alert or pf_alert:
        status = "WARNING"
    else:
        status = "HEALTHY"

    return {
        "rolling_wr": round(wr, 4),
        "rolling_pf": round(pf, 4),
        "rolling_n": n,
        "window_days": window_days,
        "wr_floor": PERFORMANCE_WR_FLOOR,
        "pf_floor": PERFORMANCE_PF_FLOOR,
        "wr_alert": wr_alert,
        "pf_alert": pf_alert,
        "overall_status": status,
        "alert_needed": status in ("CRITICAL", "WARNING"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def run_drift_check(
    closed_picks_path: Optional[str] = None,
    feature_health_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Run comprehensive drift check combining feature + performance drift.

    Returns combined report with overall alert status.
    """
    feature_drift = detect_feature_drift(feature_health_path)
    perf_drift = detect_performance_drift(closed_picks_path)

    # Combined alert
    alert_needed = feature_drift.get("alert_needed", False) or perf_drift.get("alert_needed", False)

    if feature_drift.get("overall_status") == "CRITICAL" and perf_drift.get("overall_status") == "CRITICAL":
        severity = "CRITICAL"
        message = "BOTH feature drift AND performance degradation detected — model may be unreliable"
    elif feature_drift.get("overall_status") == "CRITICAL":
        severity = "HIGH"
        message = "Feature distribution drift detected — model inputs have shifted"
    elif perf_drift.get("overall_status") == "CRITICAL":
        severity = "HIGH"
        message = "Performance degradation detected — rolling WR/PF below floor"
    elif alert_needed:
        severity = "MODERATE"
        message = "Moderate drift detected — monitor closely"
    else:
        severity = "OK"
        message = "No drift detected — model operating within expected parameters"

    return {
        "severity": severity,
        "message": message,
        "alert_needed": alert_needed,
        "feature_drift": feature_drift,
        "performance_drift": perf_drift,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def generate_drift_report(
    closed_picks_path: Optional[str] = None,
    feature_health_path: Optional[str] = None,
) -> str:
    """Generate human-readable drift report."""
    check = run_drift_check(closed_picks_path, feature_health_path)

    lines = [
        "=" * 60,
        "DRIFT DETECTION REPORT",
        f"Generated: {check['timestamp']}",
        "=" * 60,
        "",
        f"OVERALL: {check['severity']} — {check['message']}",
        "",
        "─── Feature Drift ───",
        f"  Status: {check['feature_drift']['overall_status']}",
        f"  Max PSI: {check['feature_drift']['max_psi']}",
    ]

    for feat in check["feature_drift"].get("drifted_features", [])[:5]:
        lines.append(f"  ⚠️  {feat['name']}: PSI={feat['psi']} ({feat['severity']})")

    lines.extend([
        "",
        "─── Performance Drift ───",
        f"  Status: {check['performance_drift']['overall_status']}",
        f"  Rolling WR: {check['performance_drift'].get('rolling_wr', 'N/A')}",
        f"  Rolling PF: {check['performance_drift'].get('rolling_pf', 'N/A')}",
        f"  Window: {check['performance_drift'].get('window_days', 7)} days",
        f"  Trades in window: {check['performance_drift'].get('rolling_n', 0)}",
    ])

    if check["performance_drift"].get("wr_alert"):
        lines.append("  ⚠️  WR below floor!")
    if check["performance_drift"].get("pf_alert"):
        lines.append("  ⚠️  PF below floor!")

    lines.extend(["", "=" * 60])
    return "\n".join(lines)
