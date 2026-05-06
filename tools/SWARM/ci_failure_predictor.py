#!/usr/bin/env python3
"""
CI Failure Predictor Module

A lightweight failure prediction system for GitHub Actions workflows that:
    - Extracts features from workflow run history
    - Predicts failure probability using rule-based heuristics
    - Generates actionable recommendations
    - Correlates CI failures with audit data gaps

This module works as a standalone tool or integrates with
`github_actions_monitor.py` for comprehensive CI health monitoring.

Usage:
    # As a module
    from ci_failure_predictor import extract_features, predict_failure_probability
    features = extract_features(runs)
    prediction = predict_failure_probability(features)

    # CLI
    python ci_failure_predictor.py predict --history runs.json
    python ci_failure_predictor.py correlate --runs runs.json --audit audit_data.json
    python ci_failure_predictor.py analyze --history runs.json --output report.json

Environment Variables:
    GH_AMPERE: GitHub personal access token (for fetching run data)
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ci_failure_predictor")

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class RunFeatures:
    """Extracted features from a single workflow run for prediction."""

    run_id: int
    hour_of_day: int  # 0-23
    day_of_week: int  # 0=Monday, 6=Sunday
    is_weekend: bool
    run_duration_seconds: Optional[float]
    commit_message_length: int
    files_changed: int  # estimated from payload if available
    previous_failure_count: int  # failures in previous 5 runs
    time_since_last_run_hours: Optional[float]
    # Derived features
    is_morning: bool  # 6-12
    is_evening: bool  # 18-23
    is_night: bool  # 0-5
    consecutive_failures: int  # streak of failures up to this run


@dataclass
class FailurePrediction:
    """Prediction result for a workflow run."""

    run_id: int
    failure_probability: float  # 0.0 to 1.0
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    contributing_factors: List[str] = field(default_factory=list)
    confidence_score: float = 0.5  # 0.0 to 1.0
    recommended_action: str = ""


@dataclass
class AuditGap:
    """Represents a gap in audit data correlated with CI failures."""

    start_date: str
    end_date: str
    duration_hours: float
    missing_audit_types: List[str]
    correlated_failures: int
    severity: str  # LOW, MEDIUM, HIGH


@dataclass
class CorrelationResult:
    """Result of correlating CI failures with audit data gaps."""

    total_gaps: int
    total_correlated_failures: int
    gaps: List[AuditGap]
    correlation_strength: float  # 0.0 to 1.0
    summary: str
    recommendations: List[str] = field(default_factory=list)


@dataclass
class PredictorReport:
    """Overall prediction report."""

    generated_at: str
    total_runs_analyzed: int
    predictions: List[FailurePrediction]
    aggregate_risk_score: float  # 0.0 to 1.0
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    top_risk_factors: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------


def load_run_history(filepath: str) -> List[Dict[str, Any]]:
    """
    Load historical workflow run data from a JSON file.

    Expected JSON format:
        [
            {
                "id": 12345,
                "created_at": "2024-01-15T08:30:00Z",
                "updated_at": "2024-01-15T08:35:00Z",
                "status": "completed",
                "conclusion": "success",
                "run_started_at": "2024-01-15T08:30:00Z",
                "head_commit": {"message": "fix: update dashboard"},
                "event": "push",
                "head_sha": "abc123..."
            },
            ...
        ]

    Args:
        filepath: Path to the JSON file

    Returns:
        List of run dictionaries, newest first

    Raises:
        FileNotFoundError: If the file does not exist
        json.JSONDecodeError: If the file contains invalid JSON
    """
    logger.info("Loading run history from %s", filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict):
        # Handle GitHub API response wrapper format
        runs = data.get("workflow_runs", [])
    elif isinstance(data, list):
        runs = data
    else:
        runs = []

    # Sort by created_at descending (newest first)
    runs.sort(
        key=lambda r: r.get("created_at", ""),
        reverse=True,
    )

    logger.info("Loaded %d run record(s)", len(runs))
    return runs


def _parse_timestamp(ts: Optional[str]) -> Optional[datetime]:
    """Safely parse an ISO 8601 timestamp string to a datetime."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def extract_features(runs: List[Dict[str, Any]]) -> List[RunFeatures]:
    """
    Extract predictive features from workflow run history.

    Features extracted per run:
        - hour_of_day: Hour the run started (0-23)
        - day_of_week: Day of week (0=Monday, 6=Sunday)
        - is_weekend: Whether the run started on a weekend
        - run_duration_seconds: How long the run took
        - commit_message_length: Length of the commit message
        - files_changed: Estimated number of files changed
        - previous_failure_count: Failures in the 5 runs prior
        - time_since_last_run_hours: Hours since the previous run
        - is_morning/is_evening/is_night: Time-of-day buckets
        - consecutive_failures: Current streak of consecutive failures

    Args:
        runs: List of run dictionaries, ordered newest first

    Returns:
        List of RunFeatures dataclass instances (same order as input)
    """
    if not runs:
        logger.warning("No runs provided for feature extraction")
        return []

    features_list: List[RunFeatures] = []
    total_runs = len(runs)

    # Compute failure streaks (traverse oldest to newest)
    failure_streaks: Dict[int, int] = {}
    current_streak = 0
    for run in reversed(runs):
        rid = run.get("id", 0)
        if run.get("conclusion") == "failure":
            current_streak += 1
        else:
            current_streak = 0
        failure_streaks[rid] = current_streak

    for idx, run in enumerate(runs):
        rid = run.get("id", 0)
        created_at = run.get("created_at", "")
        run_started = run.get("run_started_at") or created_at
        updated_at = run.get("updated_at", "")

        # Time features
        start_dt = _parse_timestamp(run_started)
        if start_dt:
            hour_of_day = start_dt.hour
            day_of_week = start_dt.weekday()
            is_weekend = day_of_week >= 5
            is_morning = 6 <= hour_of_day <= 12
            is_evening = 18 <= hour_of_day <= 23
            is_night = 0 <= hour_of_day <= 5
        else:
            hour_of_day = 12
            day_of_week = 0
            is_weekend = False
            is_morning = False
            is_evening = False
            is_night = False

        # Duration
        duration: Optional[float] = None
        if run_started and updated_at:
            start_dt = _parse_timestamp(run_started)
            end_dt = _parse_timestamp(updated_at)
            if start_dt and end_dt:
                duration = (end_dt - start_dt).total_seconds()

        # Commit message length
        head_commit = run.get("head_commit", {}) or {}
        commit_message = head_commit.get("message", "") if isinstance(head_commit, dict) else ""
        commit_message_length = len(commit_message)

        # Files changed (from pull_request payload if available)
        files_changed = 0
        pull_requests = run.get("pull_requests", [])
        if pull_requests and isinstance(pull_requests, list):
            # GitHub doesn't always provide this; use heuristics
            files_changed = pull_requests[0].get("changed_files", 0) if isinstance(pull_requests[0], dict) else 0
        # If not available, estimate from commit message keywords
        if files_changed == 0 and commit_message:
            # Simple heuristic: keywords suggesting large changes
            large_change_keywords = ["refactor", "rewrite", "restructure", "merge", "bulk"]
            if any(kw in commit_message.lower() for kw in large_change_keywords):
                files_changed = 10  # heuristic estimate
            else:
                files_changed = 3  # default estimate

        # Previous failure count (in 5 prior runs)
        # runs is ordered newest-first; idx is the current run.
        # We want the 5 runs *older* than idx, i.e. idx+1 through idx+5.
        prior_start = min(idx + 5, total_runs)
        prior_runs = runs[idx + 1 : prior_start + 1]  # 5 older runs only
        previous_failure_count = sum(
            1 for r in prior_runs if r.get("conclusion") == "failure"
        )

        # Time since last run (previous run in the list is more recent since we go newest first)
        time_since_last: Optional[float] = None
        if idx > 0:
            prev_run = runs[idx - 1]
            prev_created = _parse_timestamp(prev_run.get("created_at", ""))
            curr_created = _parse_timestamp(created_at)
            if prev_created and curr_created:
                time_since_last = (prev_created - curr_created).total_seconds() / 3600.0

        features_list.append(
            RunFeatures(
                run_id=rid,
                hour_of_day=hour_of_day,
                day_of_week=day_of_week,
                is_weekend=is_weekend,
                run_duration_seconds=duration,
                commit_message_length=commit_message_length,
                files_changed=files_changed,
                previous_failure_count=previous_failure_count,
                time_since_last_run_hours=time_since_last,
                is_morning=is_morning,
                is_evening=is_evening,
                is_night=is_night,
                consecutive_failures=failure_streaks.get(rid, 0),
            )
        )

    logger.info("Extracted features for %d run(s)", len(features_list))
    return features_list


# ---------------------------------------------------------------------------
# Prediction engine
# ---------------------------------------------------------------------------


def predict_failure_probability(features: RunFeatures) -> FailurePrediction:
    """
    Predict failure probability for a single run using rule-based heuristics.

    Scoring system (probability 0.0 to 1.0):
        Base: 0.1 (10% baseline failure rate assumption)

        Risk factors (additive):
            - Previous 5 runs had >2 failures     : +0.25
            - Consecutive failure streak >= 2     : +0.20
            - Weekend run                         : +0.10
            - Night run (0-5h)                    : +0.08
            - Very long commit message (>200 chars): +0.05
            - Large change set (>15 files)        : +0.10
            - Missing duration (incomplete data)  : +0.05
            - Evening run (18-23h)                : +0.03

        Protective factors (subtractive):
            - Morning run (6-12h)                 : -0.05
            - Short commit message (<50 chars)    : -0.03
            - No previous failures                : -0.05

    Confidence score:
        - Full features available               : 0.8
        - Missing duration                      : 0.6
        - Missing multiple features             : 0.4

    Args:
        features: A RunFeatures dataclass instance

    Returns:
        FailurePrediction with probability, risk level, and recommendations
    """
    probability = 0.1  # baseline
    factors: List[str] = []
    confidence = 0.8
    missing_features = 0

    # Previous failure count
    if features.previous_failure_count >= 3:
        probability += 0.30
        factors.append(f"{features.previous_failure_count} failures in previous 5 runs")
    elif features.previous_failure_count >= 2:
        probability += 0.20
        factors.append(f"{features.previous_failure_count} failures in previous 5 runs")
    elif features.previous_failure_count >= 1:
        probability += 0.10
        factors.append("1 failure in previous 5 runs")
    else:
        probability -= 0.05
        factors.append("No recent failures (protective)")

    # Consecutive failures streak
    if features.consecutive_failures >= 3:
        probability += 0.30
        factors.append(f"{features.consecutive_failures} consecutive failures")
    elif features.consecutive_failures >= 2:
        probability += 0.20
        factors.append(f"{features.consecutive_failures} consecutive failures")
    elif features.consecutive_failures >= 1:
        probability += 0.08
        factors.append("1 consecutive failure")

    # Weekend
    if features.is_weekend:
        probability += 0.10
        factors.append("Weekend run")

    # Time of day
    if features.is_night:
        probability += 0.08
        factors.append("Night run (0-5h)")
    elif features.is_evening:
        probability += 0.03
        factors.append("Evening run (18-23h)")
    elif features.is_morning:
        probability -= 0.05
        factors.append("Morning run (protective)")

    # Commit message length
    if features.commit_message_length > 200:
        probability += 0.05
        factors.append("Very long commit message")
    elif features.commit_message_length < 50:
        probability -= 0.03
        factors.append("Short commit message (protective)")

    # Files changed
    if features.files_changed > 15:
        probability += 0.12
        factors.append("Large change set (>15 files)")
    elif features.files_changed > 8:
        probability += 0.06
        factors.append("Medium change set (8-15 files)")
    elif features.files_changed <= 2:
        probability -= 0.03
        factors.append("Small change set (protective)")

    # Duration data availability
    if features.run_duration_seconds is None:
        probability += 0.05
        missing_features += 1
        factors.append("Missing duration data")

    # Time since last run
    if features.time_since_last_run_hours is not None:
        if features.time_since_last_run_hours > 72:
            probability += 0.08
            factors.append("Very infrequent runs (>72h gap)")
        elif features.time_since_last_run_hours < 1:
            probability += 0.03
            factors.append("Rapid successive runs")

    # Adjust confidence
    if missing_features >= 2:
        confidence = 0.4
    elif missing_features >= 1:
        confidence = 0.6

    # Clamp probability to [0.0, 1.0]
    probability = max(0.0, min(1.0, probability))

    # Determine risk level
    if probability >= 0.6:
        risk_level = "CRITICAL"
    elif probability >= 0.4:
        risk_level = "HIGH"
    elif probability >= 0.2:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    # Generate recommendation
    recommendation = generate_recommendation(risk_level, factors, features)

    return FailurePrediction(
        run_id=features.run_id,
        failure_probability=round(probability, 3),
        risk_level=risk_level,
        contributing_factors=factors,
        confidence_score=round(confidence, 2),
        recommended_action=recommendation,
    )


def generate_recommendation(risk_level: str, factors: List[str], features: RunFeatures) -> str:
    """
    Generate a human-readable recommendation based on prediction results.

    Args:
        risk_level: Predicted risk level (LOW, MEDIUM, HIGH, CRITICAL)
        factors: List of contributing factors
        features: The run features

    Returns:
        Recommendation string
    """
    if risk_level == "CRITICAL":
        return (
            "CRITICAL: Multiple risk indicators detected. "
            "Recommend manual review before merging. "
            "Consider breaking changes into smaller PRs. "
            f"Consecutive failures: {features.consecutive_failures}."
        )
    elif risk_level == "HIGH":
        return (
            "HIGH: Elevated failure risk. "
            "Review recent failure patterns. "
            "Run tests locally before pushing. "
            "Consider scheduling run during business hours."
        )
    elif risk_level == "MEDIUM":
        return (
            "MEDIUM: Moderate risk detected. "
            "Monitor this run closely. "
            "Verify that previous failures have been addressed."
        )
    else:
        return "LOW: Risk indicators are minimal. Standard monitoring is sufficient."


def predict_batch(runs: List[Dict[str, Any]]) -> List[FailurePrediction]:
    """
    Predict failure probability for a batch of runs.

    Args:
        runs: List of run dictionaries (newest first)

    Returns:
        List of FailurePrediction instances
    """
    features_list = extract_features(runs)
    predictions = []
    for features in features_list:
        pred = predict_failure_probability(features)
        predictions.append(pred)
    return predictions


# ---------------------------------------------------------------------------
# Audit correlation
# ---------------------------------------------------------------------------


def correlate_failures_with_audit(
    runs: List[Dict[str, Any]],
    audit_data: List[Dict[str, Any]],
) -> CorrelationResult:
    """
    Check if CI workflow failures correlate with gaps in audit data.

    This helps identify when failing CI pipelines are causing audit data
    to become stale or incomplete.

    Expected audit_data format:
        [
            {
                "date": "2024-01-15",
                "audit_type": "drift",
                "has_data": true,
                "records_count": 150
            },
            ...
        ]

    Args:
        runs: List of workflow run dictionaries (newest first)
        audit_data: List of audit data point dictionaries

    Returns:
        CorrelationResult with gap analysis and recommendations
    """
    logger.info(
        "Correlating %d runs with %d audit data points",
        len(runs),
        len(audit_data),
    )

    if not runs or not audit_data:
        return CorrelationResult(
            total_gaps=0,
            total_correlated_failures=0,
            gaps=[],
            correlation_strength=0.0,
            summary="Insufficient data for correlation analysis",
            recommendations=["Provide both runs and audit data for correlation"],
        )

    # Build a lookup of failed runs by date
    failed_dates: Dict[str, List[Dict[str, Any]]] = {}
    for run in runs:
        if run.get("conclusion") == "failure":
            created = run.get("created_at", "")
            if created:
                date_str = created[:10]  # YYYY-MM-DD
                failed_dates.setdefault(date_str, []).append(run)

    # Find audit gaps (dates with missing data)
    gaps: List[AuditGap] = []
    sorted_audit = sorted(audit_data, key=lambda x: x.get("date", ""))

    # Group audit data by date
    audit_by_date: Dict[str, List[Dict[str, Any]]] = {}
    for entry in sorted_audit:
        d = entry.get("date", "")
        if d:
            audit_by_date.setdefault(d, []).append(entry)

    # Find consecutive date ranges with missing data
    all_dates = sorted(audit_by_date.keys())
    if not all_dates:
        return CorrelationResult(
            total_gaps=0,
            total_correlated_failures=0,
            gaps=[],
            correlation_strength=0.0,
            summary="No audit dates found in data",
            recommendations=["Verify audit_data contains 'date' field"],
        )

    # Detect gaps by checking for dates with has_data=false or no audit records
    missing_dates: List[str] = []
    for date_str, entries in sorted(audit_by_date.items()):
        has_any_data = any(e.get("has_data", True) for e in entries)
        if not has_any_data:
            missing_dates.append(date_str)

    # Group consecutive missing dates into gaps
    if missing_dates:
        gap_start = missing_dates[0]
        gap_end = missing_dates[0]
        for i in range(1, len(missing_dates)):
            prev_dt = datetime.strptime(gap_end, "%Y-%m-%d")
            curr_dt = datetime.strptime(missing_dates[i], "%Y-%m-%d")
            if (curr_dt - prev_dt).days <= 1:
                gap_end = missing_dates[i]
            else:
                # Close previous gap
                start_dt = datetime.strptime(gap_start, "%Y-%m-%d")
                end_dt_obj = datetime.strptime(gap_end, "%Y-%m-%d")
                duration_hours = (end_dt_obj - start_dt).total_seconds() / 3600.0 + 24

                # Find correlated failures
                correlated_failures = []
                for d in failed_dates:
                    if gap_start <= d <= gap_end:
                        correlated_failures.extend(failed_dates[d])

                # Determine missing audit types
                missing_types = list(set(
                    e.get("audit_type", "unknown")
                    for e in sorted_audit
                    if gap_start <= e.get("date", "") <= gap_end and not e.get("has_data", True)
                ))

                severity = (
                    "HIGH" if len(correlated_failures) >= 3 or duration_hours > 48
                    else "MEDIUM" if len(correlated_failures) >= 1 or duration_hours > 24
                    else "LOW"
                )

                gaps.append(
                    AuditGap(
                        start_date=gap_start,
                        end_date=gap_end,
                        duration_hours=duration_hours,
                        missing_audit_types=missing_types if missing_types else ["unknown"],
                        correlated_failures=len(correlated_failures),
                        severity=severity,
                    )
                )
                gap_start = missing_dates[i]
                gap_end = missing_dates[i]

        # Close last gap
        start_dt = datetime.strptime(gap_start, "%Y-%m-%d")
        end_dt_obj = datetime.strptime(gap_end, "%Y-%m-%d")
        duration_hours = (end_dt_obj - start_dt).total_seconds() / 3600.0 + 24

        correlated_failures = []
        for d in failed_dates:
            if gap_start <= d <= gap_end:
                correlated_failures.extend(failed_dates[d])

        missing_types = list(set(
            e.get("audit_type", "unknown")
            for e in sorted_audit
            if gap_start <= e.get("date", "") <= gap_end and not e.get("has_data", True)
        ))

        severity = (
            "HIGH" if len(correlated_failures) >= 3 or duration_hours > 48
            else "MEDIUM" if len(correlated_failures) >= 1 or duration_hours > 24
            else "LOW"
        )

        gaps.append(
            AuditGap(
                start_date=gap_start,
                end_date=gap_end,
                duration_hours=duration_hours,
                missing_audit_types=missing_types if missing_types else ["unknown"],
                correlated_failures=len(correlated_failures),
                severity=severity,
            )
        )

    # Calculate correlation strength
    total_correlated = sum(g.correlated_failures for g in gaps)
    total_failures = sum(len(v) for v in failed_dates.values())

    correlation_strength = 0.0
    if total_failures > 0 and gaps:
        correlation_strength = min(1.0, total_correlated / total_failures)
    elif gaps and not total_failures:
        correlation_strength = 0.1  # gaps exist but no CI failures detected

    # Build summary
    if gaps:
        summary = (
            f"Found {len(gaps)} audit data gap(s) totaling "
            f"{sum(g.duration_hours for g in gaps):.0f} hours. "
            f"{total_correlated} CI failure(s) correlated with gaps."
        )
    else:
        summary = "No audit data gaps detected."

    # Generate recommendations
    recommendations: List[str] = []
    if gaps:
        high_severity_gaps = [g for g in gaps if g.severity == "HIGH"]
        if high_severity_gaps:
            recommendations.append(
                f"URGENT: {len(high_severity_gaps)} high-severity gap(s) detected — "
                "audit data may be significantly outdated"
            )
        if correlation_strength > 0.5:
            recommendations.append(
                "Strong correlation between CI failures and audit gaps — "
                "fix CI pipelines to restore audit data freshness"
            )
        elif correlation_strength > 0.2:
            recommendations.append(
                "Moderate correlation detected — monitor CI health to prevent audit gaps"
            )
        recommendations.append(
            "Implement retry logic in audit data collection workflows"
        )
    else:
        recommendations.append("No action needed — audit data coverage is complete")

    return CorrelationResult(
        total_gaps=len(gaps),
        total_correlated_failures=total_correlated,
        gaps=gaps,
        correlation_strength=round(correlation_strength, 3),
        summary=summary,
        recommendations=recommendations,
    )


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------


def generate_predictor_report(
    runs: List[Dict[str, Any]],
    audit_data: Optional[List[Dict[str, Any]]] = None,
) -> PredictorReport:
    """
    Generate a comprehensive prediction report.

    Args:
        runs: List of workflow run dictionaries
        audit_data: Optional audit data for correlation analysis

    Returns:
        PredictorReport with predictions and aggregate statistics
    """
    predictions = predict_batch(runs)

    high_risk = sum(1 for p in predictions if p.risk_level == "HIGH")
    medium_risk = sum(1 for p in predictions if p.risk_level == "MEDIUM")
    critical_risk = sum(1 for p in predictions if p.risk_level == "CRITICAL")
    low_risk = sum(1 for p in predictions if p.risk_level == "LOW")

    # Aggregate risk score: weighted average
    if predictions:
        weights = {"CRITICAL": 1.0, "HIGH": 0.7, "MEDIUM": 0.4, "LOW": 0.1}
        aggregate = sum(
            p.failure_probability * weights.get(p.risk_level, 0.5)
            for p in predictions
        ) / len(predictions)
    else:
        aggregate = 0.0

    # Top risk factors
    factor_counts: Dict[str, int] = {}
    for p in predictions:
        for f in p.contributing_factors:
            if "protective" not in f.lower():
                factor_counts[f] = factor_counts.get(f, 0) + 1
    top_factors = sorted(factor_counts.keys(), key=lambda x: factor_counts[x], reverse=True)[:5]

    # Recommendations
    recommendations: List[str] = []
    if critical_risk > 0:
        recommendations.append(f"{critical_risk} run(s) at CRITICAL risk — immediate review required")
    if high_risk > 0:
        recommendations.append(f"{high_risk} run(s) at HIGH risk — review recommended")
    if medium_risk > len(predictions) * 0.3:
        recommendations.append(f"{medium_risk} runs at MEDIUM risk — monitor trends")

    if audit_data:
        corr = correlate_failures_with_audit(runs, audit_data)
        if corr.total_gaps > 0:
            recommendations.append(
                f"Audit data correlation: {corr.total_gaps} gap(s) found "
                f"(strength: {corr.correlation_strength:.0%})"
            )
            recommendations.extend(corr.recommendations)

    if not recommendations:
        recommendations.append("No significant risks detected")

    return PredictorReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        total_runs_analyzed=len(runs),
        predictions=predictions,
        aggregate_risk_score=round(aggregate, 3),
        high_risk_count=high_risk + critical_risk,
        medium_risk_count=medium_risk,
        low_risk_count=low_risk,
        top_risk_factors=top_factors,
        recommendations=recommendations,
    )


# ---------------------------------------------------------------------------
# Output formatters
# ---------------------------------------------------------------------------


def format_prediction_table(predictions: List[FailurePrediction]) -> None:
    """Print predictions as a formatted table to stdout."""
    if not predictions:
        print("  No predictions to display.")
        return

    # ANSI colors
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    DIM = "\033[2m"

    def risk_color(level: str) -> str:
        return {"LOW": GREEN, "MEDIUM": YELLOW, "HIGH": RED, "CRITICAL": "\033[41m\033[97m"}.get(level, RESET)

    print()
    print(f"  {BOLD}PREDICTIONS{RESET}")
    header = f"  {'Run ID':>10} {'Prob':>6} {'Risk':>8} {'Confidence':>10} {'Top Factor':45}"
    print(f"  {DIM}{header}{RESET}")
    print(f"  {DIM}{'-' * 90}{RESET}")

    for p in predictions[:20]:  # limit to 20 for display
        top_factor = p.contributing_factors[0] if p.contributing_factors else "N/A"
        top_factor = top_factor[:44]
        line = (
            f"  {p.run_id:>10} {p.failure_probability:>5.0%} "
            f"{risk_color(p.risk_level)}{p.risk_level:>8}{RESET} "
            f"{p.confidence_score:>9.0%} {top_factor:45}"
        )
        print(line)

    print(f"  {DIM}{'-' * 90}{RESET}")
    print()


def export_prediction_json(report: PredictorReport, filepath: str) -> None:
    """Export prediction report as JSON."""
    data = {
        "generated_at": report.generated_at,
        "total_runs_analyzed": report.total_runs_analyzed,
        "aggregate_risk_score": report.aggregate_risk_score,
        "risk_distribution": {
            "low": report.low_risk_count,
            "medium": report.medium_risk_count,
            "high": report.high_risk_count,
        },
        "top_risk_factors": report.top_risk_factors,
        "recommendations": report.recommendations,
        "predictions": [
            {
                "run_id": p.run_id,
                "failure_probability": p.failure_probability,
                "risk_level": p.risk_level,
                "confidence_score": p.confidence_score,
                "contributing_factors": p.contributing_factors,
                "recommended_action": p.recommended_action,
            }
            for p in report.predictions
        ],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info("Prediction report exported to %s", filepath)


def export_prediction_markdown(report: PredictorReport, filepath: str) -> None:
    """Export prediction report as Markdown."""
    lines: List[str] = []
    lines.append("# CI Failure Prediction Report")
    lines.append("")
    lines.append(f"**Generated:** {report.generated_at}")
    lines.append(f"**Runs Analyzed:** {report.total_runs_analyzed}")
    lines.append(f"**Aggregate Risk Score:** {report.aggregate_risk_score:.1%}")
    lines.append("")

    lines.append("## Risk Distribution")
    lines.append("")
    lines.append("| Level | Count |")
    lines.append("|-------|-------|")
    lines.append(f"| LOW | {report.low_risk_count} |")
    lines.append(f"| MEDIUM | {report.medium_risk_count} |")
    lines.append(f"| HIGH | {report.high_risk_count} |")
    lines.append("")

    lines.append("## Top Risk Factors")
    lines.append("")
    for factor in report.top_risk_factors:
        lines.append(f"- {factor}")
    lines.append("")

    lines.append("## Recommendations")
    lines.append("")
    for rec in report.recommendations:
        lines.append(f"- {rec}")
    lines.append("")

    lines.append("## Predictions")
    lines.append("")
    lines.append("| Run ID | Probability | Risk | Confidence | Factors |")
    lines.append("|--------|-------------|------|------------|---------|")
    for p in report.predictions[:50]:
        factors_str = "; ".join(p.contributing_factors[:2])
        lines.append(
            f"| {p.run_id} | {p.failure_probability:.1%} | {p.risk_level} | "
            f"{p.confidence_score:.0%} | {factors_str} |"
        )
    lines.append("")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info("Markdown report exported to %s", filepath)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="ci_failure_predictor",
        description="Predict CI workflow failures and correlate with audit data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s predict --history runs.json
  %(prog)s predict --history runs.json --output predictions.json
  %(prog)s correlate --runs runs.json --audit audit_data.json
  %(prog)s analyze --history runs.json --audit audit_data.json --output report.json
  %(prog)s analyze --history runs.json --format markdown --output report.md
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # predict
    predict_parser = subparsers.add_parser("predict", help="Predict failure probability")
    predict_parser.add_argument("--history", required=True, help="Path to runs JSON file")
    predict_parser.add_argument("--format", choices=["table", "json"], default="table", help="Output format")
    predict_parser.add_argument("--output", help="Output file path (optional)")

    # correlate
    corr_parser = subparsers.add_parser("correlate", help="Correlate failures with audit gaps")
    corr_parser.add_argument("--runs", required=True, help="Path to runs JSON file")
    corr_parser.add_argument("--audit", required=True, help="Path to audit data JSON file")
    corr_parser.add_argument("--output", help="Output file path for JSON result")

    # analyze
    analyze_parser = subparsers.add_parser("analyze", help="Full analysis with predictions + correlation")
    analyze_parser.add_argument("--history", required=True, help="Path to runs JSON file")
    analyze_parser.add_argument("--audit", help="Optional path to audit data JSON file")
    analyze_parser.add_argument("--format", choices=["json", "markdown"], default="json", help="Export format")
    analyze_parser.add_argument("--output", required=True, help="Output file path")

    return parser


def cmd_predict(args: argparse.Namespace) -> int:
    """Handle the 'predict' subcommand."""
    try:
        runs = load_run_history(args.history)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("Failed to load history: %s", e)
        return 1

    predictions = predict_batch(runs)

    if args.format == "json" and args.output:
        report = PredictorReport(
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_runs_analyzed=len(runs),
            predictions=predictions,
            aggregate_risk_score=0.0,
            high_risk_count=sum(1 for p in predictions if p.risk_level in ("HIGH", "CRITICAL")),
            medium_risk_count=sum(1 for p in predictions if p.risk_level == "MEDIUM"),
            low_risk_count=sum(1 for p in predictions if p.risk_level == "LOW"),
        )
        export_prediction_json(report, args.output)
    else:
        format_prediction_table(predictions)

        # Summary
        RESET = "\033[0m"
        BOLD = "\033[1m"
        RED = "\033[91m"
        GREEN = "\033[92m"
        YELLOW = "\033[93m"

        high = sum(1 for p in predictions if p.risk_level in ("HIGH", "CRITICAL"))
        med = sum(1 for p in predictions if p.risk_level == "MEDIUM")
        low = sum(1 for p in predictions if p.risk_level == "LOW")

        print(f"  {BOLD}Summary:{RESET}")
        print(f"    Runs analyzed: {len(predictions)}")
        print(f"    {GREEN}LOW:{RESET}    {low}")
        print(f"    {YELLOW}MEDIUM:{RESET} {med}")
        print(f"    {RED}HIGH+:{RESET}  {high}")
        print()

    return 0


def cmd_correlate(args: argparse.Namespace) -> int:
    """Handle the 'correlate' subcommand."""
    try:
        runs = load_run_history(args.runs)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("Failed to load runs: %s", e)
        return 1

    try:
        with open(args.audit, "r", encoding="utf-8") as f:
            audit_data = json.load(f)
        if isinstance(audit_data, dict):
            audit_data = audit_data.get("audit_data", [])
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("Failed to load audit data: %s", e)
        return 1

    result = correlate_failures_with_audit(runs, audit_data)

    # Print summary
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    CYAN = "\033[94m"

    print()
    print(f"  {CYAN}{'=' * 60}{RESET}")
    print(f"  {BOLD}AUDIT CORRELATION RESULTS{RESET}")
    print(f"  {CYAN}{'=' * 60}{RESET}")
    print()
    print(f"  {result.summary}")
    print(f"  Correlation strength: {result.correlation_strength:.1%}")
    print(f"  Total gaps: {result.total_gaps}")
    print(f"  Total correlated failures: {result.total_correlated_failures}")
    print()

    if result.gaps:
        print(f"  {BOLD}GAPS:{RESET}")
        for gap in result.gaps:
            severity_color = RED if gap.severity == "HIGH" else YELLOW if gap.severity == "MEDIUM" else RESET
            print(
                f"    [{severity_color}{gap.severity}{RESET}] {gap.start_date} to {gap.end_date} "
                f"({gap.duration_hours:.0f}h) — {gap.correlated_failures} failures, "
                f"missing: {', '.join(gap.missing_audit_types)}"
            )
        print()

    print(f"  {BOLD}Recommendations:{RESET}")
    for rec in result.recommendations:
        prefix = "✓" if "No action" in rec else "►"
        print(f"    {prefix} {rec}")
    print()

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump({
                "total_gaps": result.total_gaps,
                "total_correlated_failures": result.total_correlated_failures,
                "correlation_strength": result.correlation_strength,
                "summary": result.summary,
                "recommendations": result.recommendations,
                "gaps": [asdict(g) for g in result.gaps],
            }, f, indent=2, default=str)
        logger.info("Correlation result exported to %s", args.output)

    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """Handle the 'analyze' subcommand."""
    try:
        runs = load_run_history(args.history)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("Failed to load history: %s", e)
        return 1

    audit_data = None
    if args.audit:
        try:
            with open(args.audit, "r", encoding="utf-8") as f:
                audit_data = json.load(f)
            if isinstance(audit_data, dict):
                audit_data = audit_data.get("audit_data", [])
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error("Failed to load audit data: %s", e)
            return 1

    report = generate_predictor_report(runs, audit_data)

    if args.format == "json":
        export_prediction_json(report, args.output)
    else:
        export_prediction_markdown(report, args.output)

    # Print summary to stdout
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    CYAN = "\033[94m"

    print()
    print(f"  {CYAN}{'=' * 60}{RESET}")
    print(f"  {BOLD}PREDICTION REPORT{RESET}")
    print(f"  {CYAN}{'=' * 60}{RESET}")
    print(f"  Runs analyzed:      {report.total_runs_analyzed}")
    print(f"  Aggregate risk:     {report.aggregate_risk_score:.1%}")
    print(f"  {GREEN}LOW:{RESET}    {report.low_risk_count}")
    print(f"  {YELLOW}MEDIUM:{RESET} {report.medium_risk_count}")
    print(f"  {RED}HIGH+:{RESET}  {report.high_risk_count}")
    print()
    print(f"  {BOLD}Recommendations:{RESET}")
    for rec in report.recommendations:
        prefix = "✓" if "No significant" in rec or "no action" in rec.lower() else "►"
        print(f"    {prefix} {rec}")
    print(f"  Report exported to: {args.output}")
    print()

    return 0


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    """Main entry point for the CLI."""
    parser = create_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 1

    handlers = {
        "predict": cmd_predict,
        "correlate": cmd_correlate,
        "analyze": cmd_analyze,
    }

    handler = handlers.get(args.command)
    if handler is None:
        parser.print_help()
        return 1

    try:
        return handler(args)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return 130
    except Exception as e:
        logger.exception("Unexpected error")
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
