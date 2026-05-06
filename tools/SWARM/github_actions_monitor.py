#!/usr/bin/env python3
"""
GitHub Actions Health Monitoring System

A comprehensive monitoring tool for GitHub Actions workflows that checks workflow
status, detects stale runs, predicts failures based on patterns, and alerts on
critical workflow failures (especially audit data pipelines).

Usage:
    python github_actions_monitor.py status --repo owner/repo --token $GH_TOKEN
    python github_actions_monitor.py analyze --repo owner/repo --token $GH_TOKEN --days 7
    python github_actions_monitor.py watch --repo owner/repo --token $GH_TOKEN --interval 30
    python github_actions_monitor.py workflow --repo owner/repo --token $GH_TOKEN --name workflow.yml
    python github_actions_monitor.py report --repo owner/repo --token $GH_TOKEN --format markdown

Environment Variables:
    GH_AMPERE: GitHub personal access token (used if --token not provided)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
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
logger = logging.getLogger("github_actions_monitor")

# ---------------------------------------------------------------------------
# ANSI color codes for terminal output
# ---------------------------------------------------------------------------
class Colors:
    """ANSI escape codes for colored terminal output."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"


def colorize(text: str, color: str) -> str:
    """Wrap text in ANSI color codes."""
    return f"{color}{text}{Colors.RESET}"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------
@dataclass
class WorkflowInfo:
    """Represents a GitHub Actions workflow."""

    id: int
    name: str
    path: str
    state: str
    created_at: str
    updated_at: str
    html_url: str
    badge_url: str


@dataclass
class WorkflowRun:
    """Represents a single workflow run."""

    id: int
    name: str
    head_branch: str
    head_sha: str
    run_number: int
    event: str
    status: str
    conclusion: Optional[str]
    workflow_id: int
    url: str
    html_url: str
    created_at: str
    updated_at: str
    run_started_at: Optional[str] = None
    run_attempt: int = 1
    duration_seconds: Optional[float] = None


@dataclass
class WorkflowHealth:
    """Health analysis for a single workflow."""

    workflow_id: int
    workflow_name: str
    workflow_path: str
    total_runs: int
    successful_runs: int
    failed_runs: int
    cancelled_runs: int
    skipped_runs: int
    success_rate: float
    avg_duration_seconds: float
    median_duration_seconds: float
    max_duration_seconds: float
    min_duration_seconds: float
    last_run_at: Optional[str]
    last_status: Optional[str]
    last_conclusion: Optional[str]
    staleness_hours: Optional[float]
    most_failing_step: Optional[str]
    failure_pattern: Optional[str]
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    is_critical: bool
    is_stale: bool
    recommendation: str
    recent_failure_rate: float = 0.0
    duration_trend: str = "stable"  # increasing, decreasing, stable


@dataclass
class MonitorReport:
    """Overall monitoring report."""

    repo_owner: str
    repo_name: str
    generated_at: str
    total_workflows: int
    active_workflows: int
    critical_workflows: List[WorkflowHealth] = field(default_factory=list)
    stale_workflows: List[WorkflowHealth] = field(default_factory=list)
    failed_workflows: List[WorkflowHealth] = field(default_factory=list)
    all_workflows: List[WorkflowHealth] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    api_rate_limit_remaining: Optional[int] = None
    api_rate_limit_reset: Optional[str] = None


# ---------------------------------------------------------------------------
# GitHub API client (urllib.request based, zero external dependencies)
# ---------------------------------------------------------------------------
class GitHubAPIError(Exception):
    """Custom exception for GitHub API errors."""

    def __init__(self, message: str, status_code: Optional[int] = None, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class RateLimitExceededError(GitHubAPIError):
    """Raised when GitHub API rate limit is exceeded."""
    pass


class GitHubClient:
    """
    Lightweight GitHub API client using only urllib from the standard library.
    Handles authentication, rate-limit checks, and pagination.
    """

    BASE_URL = "https://api.github.com"

    def __init__(self, token: str):
        self.token = token
        self.rate_limit_remaining: Optional[int] = None
        self.rate_limit_reset: Optional[int] = None
        self.last_response_headers: Dict[str, str] = {}

    def _build_request(self, path: str, method: str = "GET", data: Optional[bytes] = None) -> urllib.request.Request:
        """Build an authenticated request object."""
        url = f"{self.BASE_URL}{path}" if not path.startswith("http") else path
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "github-actions-monitor/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, method=method, headers=headers, data=data)
        return req

    def _check_rate_limit(self, headers: Dict[str, str]) -> None:
        """Extract and check rate limit headers."""
        self.last_response_headers = dict(headers)
        remaining = headers.get("X-RateLimit-Remaining")
        reset_ts = headers.get("X-RateLimit-Reset")
        if remaining is not None:
            self.rate_limit_remaining = int(remaining)
        if reset_ts is not None:
            self.rate_limit_reset = int(reset_ts)

        if self.rate_limit_remaining is not None and self.rate_limit_remaining < 10:
            reset_dt = datetime.fromtimestamp(self.rate_limit_reset, tz=timezone.utc) if self.rate_limit_reset else None
            reset_str = reset_dt.isoformat() if reset_dt else "unknown"
            logger.warning(
                "Rate limit almost exhausted: %s remaining, resets at %s",
                self.rate_limit_remaining,
                reset_str,
            )
        if self.rate_limit_remaining is not None and self.rate_limit_remaining <= 0:
            raise RateLimitExceededError(
                "GitHub API rate limit exceeded. Wait until reset.",
                status_code=429,
            )

    def request(self, path: str, method: str = "GET", data: Optional[bytes] = None) -> Tuple[Any, Dict[str, str]]:
        """
        Execute an API request and return parsed JSON + headers.

        Args:
            path: API path (e.g., "/repos/owner/repo/actions/workflows")
            method: HTTP method
            data: Optional JSON payload bytes

        Returns:
            Tuple of (parsed_json, response_headers)

        Raises:
            GitHubAPIError: On API errors (4xx, 5xx)
            RateLimitExceededError: When rate limited
            urllib.error.URLError: On network failures
        """
        req = self._build_request(path, method, data)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                headers = dict(response.headers)
                self._check_rate_limit(headers)
                body = response.read().decode("utf-8")
                parsed = json.loads(body) if body else {}
                return parsed, headers
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            self._check_rate_limit(dict(e.headers))
            if e.code == 404:
                raise GitHubAPIError(f"Resource not found: {path}", status_code=404, response_body=body)
            if e.code == 401:
                raise GitHubAPIError("Authentication failed. Check your token.", status_code=401, response_body=body)
            if e.code == 403:
                raise GitHubAPIError(f"Permission denied or rate limited: {path}", status_code=403, response_body=body)
            raise GitHubAPIError(f"HTTP {e.code}: {e.reason}", status_code=e.code, response_body=body)
        except urllib.error.URLError as e:
            raise GitHubAPIError(f"Network error: {e.reason}", status_code=0) from e
        except TimeoutError as e:
            raise GitHubAPIError("Request timed out after 30 seconds", status_code=0) from e

    def paginate(self, path: str, per_page: int = 100, max_pages: int = 10) -> List[Dict[str, Any]]:
        """
        Fetch all pages of a paginated API endpoint.

        Args:
            path: API path (query params will be appended)
            per_page: Items per page
            max_pages: Safety limit on number of pages

        Returns:
            Combined list of items from all pages
        """
        all_items: List[Dict[str, Any]] = []
        separator = "&" if "?" in path else "?"
        for page in range(1, max_pages + 1):
            page_path = f"{path}{separator}per_page={per_page}&page={page}"
            data, headers = self.request(page_path)
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict) and "workflows" in data:
                items = data.get("workflows", [])
            elif isinstance(data, dict) and "workflow_runs" in data:
                items = data.get("workflow_runs", [])
            else:
                items = [data] if data else []
            if not items:
                break
            all_items.extend(items)
            # Check if we've fetched all items
            if len(items) < per_page:
                break
        return all_items


# ---------------------------------------------------------------------------
# Core monitoring functions
# ---------------------------------------------------------------------------

def get_workflows(repo_owner: str, repo_name: str, token: str, client: Optional[GitHubClient] = None) -> List[WorkflowInfo]:
    """
    Fetch all workflows for a repository via the GitHub API.
    """
    _client = client or GitHubClient(token)
    path = f"/repos/{repo_owner}/{repo_name}/actions/workflows"
    logger.info("Fetching workflows for %s/%s ...", repo_owner, repo_name)

    try:
        data, _ = _client.request(path)
        workflows_raw = data.get("workflows", []) if isinstance(data, dict) else []
        workflows: List[WorkflowInfo] = []
        for wf in workflows_raw:
            workflows.append(
                WorkflowInfo(
                    id=wf.get("id", 0),
                    name=wf.get("name", "Unknown"),
                    path=wf.get("path", ""),
                    state=wf.get("state", "unknown"),
                    created_at=wf.get("created_at", ""),
                    updated_at=wf.get("updated_at", ""),
                    html_url=wf.get("html_url", ""),
                    badge_url=wf.get("badge_url", ""),
                )
            )
        logger.info("Found %d workflow(s)", len(workflows))
        return workflows
    except GitHubAPIError:
        raise
    except Exception as e:
        raise GitHubAPIError(f"Unexpected error fetching workflows: {e}") from e


def get_recent_runs(
    repo_owner: str,
    repo_name: str,
    token: str,
    workflow_id: int,
    per_page: int = 30,
    client: Optional[GitHubClient] = None,
) -> List[WorkflowRun]:
    """
    Get recent runs for a specific workflow.

    Args:
        repo_owner: Repository owner
        repo_name: Repository name
        token: GitHub personal access token
        workflow_id: Numeric workflow ID
        per_page: Number of recent runs to fetch (default 30, max 100)

    Returns:
        List of WorkflowRun dataclass instances, newest first

    Raises:
        GitHubAPIError: On API or network errors
    """
    _client = client or GitHubClient(token)
    path = f"/repos/{repo_owner}/{repo_name}/actions/workflows/{workflow_id}/runs?per_page={min(per_page, 100)}"
    logger.debug("Fetching runs for workflow %d ...", workflow_id)

    try:
        data, _ = _client.request(path)
        runs_raw = data.get("workflow_runs", []) if isinstance(data, dict) else []
        runs: List[WorkflowRun] = []
        for run in runs_raw:
            # Calculate duration if both timestamps are available
            duration: Optional[float] = None
            started = run.get("run_started_at") or run.get("created_at")
            updated = run.get("updated_at")
            if started and updated:
                try:
                    start_dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                    duration = (end_dt - start_dt).total_seconds()
                except (ValueError, TypeError):
                    pass

            runs.append(
                WorkflowRun(
                    id=run.get("id", 0),
                    name=run.get("name", "Unknown"),
                    head_branch=run.get("head_branch", ""),
                    head_sha=run.get("head_sha", ""),
                    run_number=run.get("run_number", 0),
                    event=run.get("event", ""),
                    status=run.get("status", "unknown"),
                    conclusion=run.get("conclusion"),
                    workflow_id=run.get("workflow_id", workflow_id),
                    url=run.get("url", ""),
                    html_url=run.get("html_url", ""),
                    created_at=run.get("created_at", ""),
                    updated_at=run.get("updated_at", ""),
                    run_started_at=run.get("run_started_at"),
                    run_attempt=run.get("run_attempt", 1),
                    duration_seconds=duration,
                )
            )
        logger.debug("Found %d run(s) for workflow %d", len(runs), workflow_id)
        return runs
    except GitHubAPIError:
        raise
    except Exception as e:
        raise GitHubAPIError(f"Unexpected error fetching runs for workflow {workflow_id}: {e}") from e


def _parse_iso_dt(iso_string: str) -> Optional[datetime]:
    """Safely parse an ISO 8601 datetime string."""
    if not iso_string:
        return None
    try:
        return datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def analyze_workflow_health(runs: List[WorkflowRun]) -> Dict[str, Any]:
    """
    Analyze a workflow's health from its recent runs.

    Metrics computed:
        - success_rate: % of completed runs that succeeded
        - avg_duration: mean run duration in seconds
        - median_duration: median run duration
        - last_run: timestamp of most recent run
        - staleness_hours: hours since last run completed
        - most_failing_step: heuristically determined common failure point
        - failure_pattern: description of observed failure pattern
        - recent_failure_rate: failure rate in the last 7 days
        - duration_trend: 'increasing', 'decreasing', or 'stable'

    Args:
        runs: List of WorkflowRun objects (newest first)

    Returns:
        Dictionary of health metrics
    """
    if not runs:
        return {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "cancelled_runs": 0,
            "skipped_runs": 0,
            "success_rate": 0.0,
            "avg_duration_seconds": 0.0,
            "median_duration_seconds": 0.0,
            "max_duration_seconds": 0.0,
            "min_duration_seconds": 0.0,
            "last_run_at": None,
            "last_status": None,
            "last_conclusion": None,
            "staleness_hours": None,
            "most_failing_step": None,
            "failure_pattern": None,
            "recent_failure_rate": 0.0,
            "duration_trend": "stable",
        }

    total = len(runs)
    successful = sum(1 for r in runs if r.conclusion == "success")
    failed = sum(1 for r in runs if r.conclusion == "failure")
    cancelled = sum(1 for r in runs if r.conclusion == "cancelled")
    skipped = sum(1 for r in runs if r.conclusion == "skipped")

    completed = [r for r in runs if r.status == "completed"]
    success_rate = (successful / len(completed) * 100) if completed else 0.0

    # Duration statistics
    durations = [r.duration_seconds for r in runs if r.duration_seconds is not None]
    avg_duration = sum(durations) / len(durations) if durations else 0.0
    sorted_durations = sorted(durations) if durations else []
    median_duration = (
        sorted_durations[len(sorted_durations) // 2]
        if sorted_durations
        else 0.0
    )
    max_duration = max(durations) if durations else 0.0
    min_duration = min(durations) if durations else 0.0

    # Last run and staleness
    last_run = runs[0] if runs else None
    last_run_at = last_run.created_at if last_run else None
    last_status = last_run.status if last_run else None
    last_conclusion = last_run.conclusion if last_run else None

    now = datetime.now(timezone.utc)
    staleness_hours: Optional[float] = None
    if last_run and last_run.updated_at:
        last_dt = _parse_iso_dt(last_run.updated_at)
        if last_dt:
            staleness_hours = (now - last_dt).total_seconds() / 3600.0

    # Recent failure rate (last 7 days)
    cutoff_7d = now.timestamp() - (7 * 24 * 3600)
    recent_runs = []
    for r in runs:
        if r.created_at:
            dt = _parse_iso_dt(r.created_at)
            if dt and dt.timestamp() > cutoff_7d:
                recent_runs.append(r)
    recent_completed = [r for r in recent_runs if r.status == "completed"]
    recent_failed = sum(1 for r in recent_runs if r.conclusion == "failure")
    recent_failure_rate = (recent_failed / len(recent_completed) * 100) if recent_completed else 0.0

    # Duration trend: compare first half vs second half of runs
    # runs are newest-first, so durations[:mid] = newer, durations[mid:] = older
    duration_trend = "stable"
    if len(durations) >= 6:
        mid = len(durations) // 2
        newer_avg = sum(durations[:mid]) / mid if mid > 0 else 0
        older_avg = sum(durations[mid:]) / (len(durations) - mid) if (len(durations) - mid) > 0 else 0
        if newer_avg > older_avg * 1.2:
            duration_trend = "increasing"
        elif newer_avg < older_avg * 0.8:
            duration_trend = "decreasing"

    # Failure pattern heuristic
    most_failing_step: Optional[str] = None
    failure_pattern: Optional[str] = None
    if failed > 0:
        failure_patterns: Dict[str, int] = {}
        for r in runs:
            if r.conclusion == "failure":
                # Infer failure step from event type as a heuristic
                key = r.event or "unknown"
                failure_patterns[key] = failure_patterns.get(key, 0) + 1
        if failure_patterns:
            most_common = max(failure_patterns, key=failure_patterns.get)  # type: ignore[arg-type]
            most_failing_step = f"trigger:{most_common}"
            failure_pattern = f"{failed} failures, often on {most_common} trigger"

    return {
        "total_runs": total,
        "successful_runs": successful,
        "failed_runs": failed,
        "cancelled_runs": cancelled,
        "skipped_runs": skipped,
        "success_rate": round(success_rate, 1),
        "avg_duration_seconds": round(avg_duration, 1),
        "median_duration_seconds": round(median_duration, 1),
        "max_duration_seconds": round(max_duration, 1),
        "min_duration_seconds": round(min_duration, 1),
        "last_run_at": last_run_at,
        "last_status": last_status,
        "last_conclusion": last_conclusion,
        "staleness_hours": round(staleness_hours, 1) if staleness_hours is not None else None,
        "most_failing_step": most_failing_step,
        "failure_pattern": failure_pattern,
        "recent_failure_rate": round(recent_failure_rate, 1),
        "duration_trend": duration_trend,
    }


def identify_critical_workflows(workflows: List[WorkflowInfo]) -> List[int]:
    """
    Flag critical workflow IDs based on naming patterns.

    Critical workflows include:
        - audit-dashboard.yml
        - audit-drift-telemetry.yml
        - audit-impact-tracker.yml
        - alpha-engine-*.yml
        - actions-failure-guardian.yml
        - Any workflow with 'audit' in its path/name

    Args:
        workflows: List of WorkflowInfo objects

    Returns:
        List of workflow IDs flagged as critical
    """
    critical_ids: List[int] = []
    for wf in workflows:
        path_lower = wf.path.lower()
        name_lower = wf.name.lower()
        if any(
            [
                "audit-dashboard" in path_lower,
                "audit-drift-telemetry" in path_lower,
                "audit-impact-tracker" in path_lower,
                "audit" in path_lower,
                "alpha-engine" in path_lower,
                "actions-failure-guardian" in path_lower,
            ]
        ):
            critical_ids.append(wf.id)
    logger.debug("Identified %d critical workflow(s)", len(critical_ids))
    return critical_ids


def predict_failure_likelihood(health_stats: Dict[str, Any]) -> str:
    """
    Predict failure risk level using simple heuristics.

    Rules:
        - Recent failure rate > 30%  => HIGH risk
        - Duration increasing        => MEDIUM risk
        - No runs in 48h + previous failures => HIGH risk
        - No runs in 24h             => MEDIUM risk
        - Stable + recent success    => LOW risk
        - Any failure + stale > 24h  => HIGH risk

    Args:
        health_stats: Output dictionary from analyze_workflow_health()

    Returns:
        Risk level string: 'LOW', 'MEDIUM', 'HIGH', or 'CRITICAL'
    """
    recent_failure_rate = health_stats.get("recent_failure_rate", 0.0)
    duration_trend = health_stats.get("duration_trend", "stable")
    staleness_hours = health_stats.get("staleness_hours")
    failed_runs = health_stats.get("failed_runs", 0)
    success_rate = health_stats.get("success_rate", 100.0)
    last_conclusion = health_stats.get("last_conclusion")

    # CRITICAL: currently failing AND stale
    if last_conclusion == "failure" and staleness_hours is not None and staleness_hours > 24:
        return "CRITICAL"

    # HIGH risk conditions
    if recent_failure_rate > 30:
        return "HIGH"
    if staleness_hours is not None and staleness_hours > 48 and failed_runs > 0:
        return "HIGH"
    if success_rate < 50 and health_stats.get("total_runs", 0) >= 5:
        return "HIGH"

    # MEDIUM risk conditions
    if duration_trend == "increasing":
        return "MEDIUM"
    if staleness_hours is not None and staleness_hours > 24:
        return "MEDIUM"
    if last_conclusion == "failure":
        return "MEDIUM"
    if recent_failure_rate > 10:
        return "MEDIUM"

    # Default: LOW
    return "LOW"


def build_recommendation(health: WorkflowHealth) -> str:
    """Generate a human-readable recommendation based on health analysis."""
    recs: List[str] = []

    if health.is_stale:
        recs.append(f"Has not run in {health.staleness_hours:.0f}h — verify trigger configuration")

    if health.last_conclusion == "failure":
        recs.append("Last run failed — investigate logs and recent changes")

    if health.recent_failure_rate > 30:
        recs.append(f"High failure rate ({health.recent_failure_rate:.0f}%) — review workflow steps")

    if health.duration_trend == "increasing":
        recs.append("Run duration increasing — potential resource or dependency issue")

    if health.most_failing_step:
        recs.append(f"Common failure: {health.most_failing_step}")

    if not recs:
        if health.success_rate >= 90:
            recs.append("Workflow healthy — no action needed")
        else:
            recs.append("Monitor for trends")

    return "; ".join(recs)


# ---------------------------------------------------------------------------
# High-level orchestration
# ---------------------------------------------------------------------------

def monitor_repository(
    repo_owner: str,
    repo_name: str,
    token: str,
    days: int = 7,
    run_limit: int = 30,
) -> MonitorReport:
    """
    Perform a full health check on all workflows in a repository.

    Args:
        repo_owner: Repository owner
        repo_name: Repository name
        token: GitHub personal access token
        days: Analysis window in days (affects staleness thresholds)
        run_limit: Number of recent runs to analyze per workflow

    Returns:
        MonitorReport with complete health analysis
    """
    client = GitHubClient(token)
    report = MonitorReport(
        repo_owner=repo_owner,
        repo_name=repo_name,
        generated_at=datetime.now(timezone.utc).isoformat(),
        total_workflows=0,
        active_workflows=0,
    )

    # Fetch workflows (reuse client so rate-limit is tracked)
    workflows = get_workflows(repo_owner, repo_name, token, client=client)
    report.total_workflows = len(workflows)
    report.api_rate_limit_remaining = client.rate_limit_remaining

    critical_ids = identify_critical_workflows(workflows)

    for wf in workflows:
        if wf.state != "active":
            continue
        report.active_workflows += 1

        # Fetch recent runs (reuse client so rate-limit is tracked)
        try:
            runs = get_recent_runs(repo_owner, repo_name, token, wf.id, per_page=run_limit, client=client)
        except GitHubAPIError as e:
            logger.error("Failed to fetch runs for '%s': %s", wf.name, e)
            runs = []

        # Analyze health
        stats = analyze_workflow_health(runs)
        risk = predict_failure_likelihood(stats)

        staleness = stats.get("staleness_hours")
        is_stale = staleness is not None and staleness > 24
        is_critical = wf.id in critical_ids

        health = WorkflowHealth(
            workflow_id=wf.id,
            workflow_name=wf.name,
            workflow_path=wf.path,
            total_runs=stats["total_runs"],
            successful_runs=stats["successful_runs"],
            failed_runs=stats["failed_runs"],
            cancelled_runs=stats["cancelled_runs"],
            skipped_runs=stats["skipped_runs"],
            success_rate=stats["success_rate"],
            avg_duration_seconds=stats["avg_duration_seconds"],
            median_duration_seconds=stats["median_duration_seconds"],
            max_duration_seconds=stats["max_duration_seconds"],
            min_duration_seconds=stats["min_duration_seconds"],
            last_run_at=stats["last_run_at"],
            last_status=stats["last_status"],
            last_conclusion=stats["last_conclusion"],
            staleness_hours=staleness,
            most_failing_step=stats["most_failing_step"],
            failure_pattern=stats["failure_pattern"],
            risk_level=risk,
            is_critical=is_critical,
            is_stale=is_stale,
            recommendation="",
            recent_failure_rate=stats["recent_failure_rate"],
            duration_trend=stats["duration_trend"],
        )
        health.recommendation = build_recommendation(health)

        report.all_workflows.append(health)

        if is_critical:
            report.critical_workflows.append(health)
        if is_stale:
            report.stale_workflows.append(health)
        if health.last_conclusion == "failure":
            report.failed_workflows.append(health)

    # Generate top-level recommendations
    report.recommendations = _generate_top_recommendations(report)
    report.api_rate_limit_remaining = client.rate_limit_remaining

    return report


def _generate_top_recommendations(report: MonitorReport) -> List[str]:
    """Generate repository-level recommendations."""
    recs: List[str] = []

    if report.stale_workflows:
        stale_names = [w.workflow_name for w in report.stale_workflows]
        recs.append(
            f"Stale workflows ({len(report.stale_workflows)}): {', '.join(stale_names[:5])}"
            + ("..." if len(report.stale_workflows) > 5 else "")
        )

    if report.failed_workflows:
        failed_names = [w.workflow_name for w in report.failed_workflows]
        recs.append(
            f"Failing workflows ({len(report.failed_workflows)}): {', '.join(failed_names[:5])}"
            + ("..." if len(report.failed_workflows) > 5 else "")
        )

    critical_stale = [w for w in report.critical_workflows if w.is_stale]
    if critical_stale:
        recs.append(
            f"URGENT: {len(critical_stale)} critical workflow(s) stale — audit data may be outdated"
        )

    high_risk = [w for w in report.all_workflows if w.risk_level in ("HIGH", "CRITICAL")]
    if high_risk:
        recs.append(f"{len(high_risk)} workflow(s) at HIGH/CRITICAL risk — review recommended")

    if not recs:
        recs.append("All workflows healthy — no immediate action required")

    return recs


# ---------------------------------------------------------------------------
# Output formatters
# ---------------------------------------------------------------------------

def _risk_color(risk: str) -> str:
    """Return ANSI color for a risk level."""
    return {
        "LOW": Colors.GREEN,
        "MEDIUM": Colors.YELLOW,
        "HIGH": Colors.RED,
        "CRITICAL": Colors.BG_RED + Colors.WHITE,
    }.get(risk, Colors.RESET)


def _status_dot(conclusion: Optional[str]) -> str:
    """Return a colored status dot."""
    mapping = {
        "success": colorize("●", Colors.GREEN),
        "failure": colorize("●", Colors.RED),
        "cancelled": colorize("●", Colors.YELLOW),
        "skipped": colorize("●", Colors.DIM + Colors.WHITE),
        None: colorize("●", Colors.CYAN),
    }
    return mapping.get(conclusion, colorize("●", Colors.WHITE))


def format_status_line(health: WorkflowHealth) -> str:
    """Format a single workflow status line for terminal output."""
    dot = _status_dot(health.last_conclusion)
    name = health.workflow_name[:36].ljust(36)
    status = (health.last_conclusion or health.last_status or "unknown")[:10].ljust(10)
    last = health.last_run_at[:10] if health.last_run_at else "N/A".ljust(10)
    rate = f"{health.success_rate:.0f}%".rjust(6)
    risk = colorize(health.risk_level.rjust(8), _risk_color(health.risk_level))
    stale = colorize("STALE", Colors.YELLOW) if health.is_stale else "     "
    crit = colorize("[CRIT]", Colors.RED) if health.is_critical else "      "
    return f"  {dot} {name} {status} {last} {rate} {risk} {stale} {crit}"


def print_report(report: MonitorReport, verbose: bool = False) -> None:
    """Print a formatted monitoring report to the terminal."""
    print()
    print(colorize("=" * 90, Colors.CYAN))
    header = f"  GitHub Actions Health Report: {report.repo_owner}/{report.repo_name}"
    print(colorize(header, Colors.BOLD + Colors.CYAN))
    print(colorize(f"  Generated: {report.generated_at}", Colors.DIM))
    if report.api_rate_limit_remaining is not None:
        rl_color = Colors.GREEN if report.api_rate_limit_remaining > 100 else Colors.YELLOW if report.api_rate_limit_remaining > 10 else Colors.RED
        print(colorize(f"  API Rate Limit Remaining: {report.api_rate_limit_remaining}", rl_color))
    print(colorize("=" * 90, Colors.CYAN))
    print()

    # Summary
    print(colorize("  SUMMARY", Colors.BOLD + Colors.WHITE))
    print(f"    Total workflows : {report.total_workflows}")
    print(f"    Active workflows: {report.active_workflows}")
    print(f"    Critical        : {len(report.critical_workflows)}")
    print(f"    Stale (>24h)    : {len(report.stale_workflows)}")
    print(f"    Currently failed: {len(report.failed_workflows)}")
    print()

    # Critical alerts
    critical_issues = [w for w in report.all_workflows if w.risk_level in ("HIGH", "CRITICAL") or w.is_stale]
    if critical_issues:
        print(colorize("  ⚠ CRITICAL ALERTS", Colors.BOLD + Colors.RED))
        for w in critical_issues[:20]:
            msg = f"    [{w.risk_level}] {w.workflow_name}"
            if w.is_stale and w.staleness_hours:
                msg += f" — stale ({w.staleness_hours:.0f}h)"
            if w.last_conclusion == "failure":
                msg += " — last run FAILED"
            print(colorize(msg, _risk_color(w.risk_level)))
        print()

    # Recommendations
    print(colorize("  RECOMMENDATIONS", Colors.BOLD + Colors.YELLOW))
    for rec in report.recommendations:
        prefix = "✓" if "healthy" in rec.lower() or "no action" in rec.lower() else "►"
        print(f"    {prefix} {rec}")
    print()

    # Workflow table
    print(colorize("  WORKFLOW DETAILS", Colors.BOLD + Colors.WHITE))
    col_header = f"  {'':2} {'Workflow':36} {'Status':10} {'Last Run':10} {'Rate':6} {'Risk':8} {'Stale':6} {'':6}"
    print(colorize(col_header, Colors.DIM))
    print(colorize("  " + "-" * 86, Colors.DIM))

    # Sort: critical first, then by risk level, then by staleness
    sorted_workflows = sorted(
        report.all_workflows,
        key=lambda w: (
            0 if w.is_critical else 1,
            {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}.get(w.risk_level, 4),
            -(w.staleness_hours or 0),
        ),
    )

    for w in sorted_workflows:
        print(format_status_line(w))
        if verbose and w.recommendation:
            rec_color = Colors.YELLOW if w.risk_level in ("HIGH", "CRITICAL") else Colors.DIM
            print(f"       → {colorize(w.recommendation, rec_color)}")

    print(colorize("  " + "-" * 86, Colors.DIM))
    print()


def export_json(report: MonitorReport, filepath: str) -> None:
    """Export the monitoring report as JSON."""
    data = {
        "repo_owner": report.repo_owner,
        "repo_name": report.repo_name,
        "generated_at": report.generated_at,
        "total_workflows": report.total_workflows,
        "active_workflows": report.active_workflows,
        "api_rate_limit_remaining": report.api_rate_limit_remaining,
        "recommendations": report.recommendations,
        "workflows": [asdict(w) for w in report.all_workflows],
        "critical_workflows": [asdict(w) for w in report.critical_workflows],
        "stale_workflows": [asdict(w) for w in report.stale_workflows],
        "failed_workflows": [asdict(w) for w in report.failed_workflows],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info("JSON report written to %s", filepath)


def export_markdown(report: MonitorReport, filepath: str) -> None:
    """Export the monitoring report as a Markdown document."""
    lines: List[str] = []
    lines.append(f"# GitHub Actions Health Report: `{report.repo_owner}/{report.repo_name}`")
    lines.append("")
    lines.append(f"**Generated:** {report.generated_at}")
    lines.append(f"**API Rate Limit Remaining:** {report.api_rate_limit_remaining or 'N/A'}")
    lines.append("")

    # Summary
    lines.append("## Summary")
    lines.append("")
    lines.append(f"| Metric | Value |")
    lines.append(f"|--------|-------|")
    lines.append(f"| Total Workflows | {report.total_workflows} |")
    lines.append(f"| Active Workflows | {report.active_workflows} |")
    lines.append(f"| Critical Workflows | {len(report.critical_workflows)} |")
    lines.append(f"| Stale Workflows (>24h) | {len(report.stale_workflows)} |")
    lines.append(f"| Currently Failed | {len(report.failed_workflows)} |")
    lines.append("")

    # Recommendations
    lines.append("## Recommendations")
    lines.append("")
    for rec in report.recommendations:
        lines.append(f"- {rec}")
    lines.append("")

    # Critical alerts
    critical = [w for w in report.all_workflows if w.risk_level in ("HIGH", "CRITICAL") or w.is_stale]
    if critical:
        lines.append("## Critical Alerts")
        lines.append("")
        for w in critical:
            badge = "[CRIT]" if w.risk_level in ("HIGH", "CRITICAL") else "[WARN]"
            lines.append(f"- **{badge} [{w.risk_level}]** `{w.workflow_path}`")
            if w.is_stale:
                lines.append(f"  - Stale: {w.staleness_hours:.1f} hours since last run")
            if w.last_conclusion == "failure":
                lines.append(f"  - Last run: **FAILED**")
            lines.append(f"  - Success rate: {w.success_rate}%")
            lines.append(f"  - Recommendation: {w.recommendation}")
        lines.append("")

    # All workflows table
    lines.append("## All Workflows")
    lines.append("")
    lines.append("| Workflow | Status | Last Run | Success Rate | Risk | Stale | Critical |")
    lines.append("|----------|--------|----------|--------------|------|-------|----------|")
    for w in sorted(report.all_workflows, key=lambda x: x.workflow_name):
        stale = "YES" if w.is_stale else ""
        crit = "YES" if w.is_critical else ""
        status = w.last_conclusion or w.last_status or "unknown"
        last = w.last_run_at[:16].replace("T", " ") if w.last_run_at else "N/A"
        lines.append(
            f"| `{w.workflow_path.split('/')[-1]}` | {status} | {last} | "
            f"{w.success_rate}% | {w.risk_level} | {stale} | {crit} |"
        )
    lines.append("")

    # Details
    lines.append("## Detailed Analysis")
    lines.append("")
    for w in sorted(report.all_workflows, key=lambda x: x.workflow_name):
        lines.append(f"### `{w.workflow_path.split('/')[-1]}`")
        lines.append("")
        lines.append(f"- **Name:** {w.workflow_name}")
        lines.append(f"- **Risk Level:** {w.risk_level}")
        lines.append(f"- **Total Runs (fetched):** {w.total_runs}")
        lines.append(f"- **Success Rate:** {w.success_rate}%")
        lines.append(f"- **Recent Failure Rate (7d):** {w.recent_failure_rate}%")
        lines.append(f"- **Last Run:** {w.last_run_at or 'N/A'}")
        lines.append(f"- **Last Conclusion:** {w.last_conclusion or 'N/A'}")
        lines.append(f"- **Staleness:** {w.staleness_hours:.1f}h" if w.staleness_hours else "- **Staleness:** N/A")
        lines.append(f"- **Avg Duration:** {w.avg_duration_seconds:.0f}s")
        lines.append(f"- **Duration Trend:** {w.duration_trend}")
        lines.append(f"- **Most Failing Step:** {w.most_failing_step or 'N/A'}")
        lines.append(f"- **Recommendation:** {w.recommendation}")
        lines.append("")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info("Markdown report written to %s", filepath)


# ---------------------------------------------------------------------------
# Watch mode
# ---------------------------------------------------------------------------

def watch_mode(
    repo_owner: str,
    repo_name: str,
    token: str,
    interval_minutes: int,
    alert_on_failure: bool,
) -> None:
    """
    Continuously monitor workflows at a set interval.

    Args:
        repo_owner: Repository owner
        repo_name: Repository name
        token: GitHub personal access token
        interval_minutes: Minutes between checks
        alert_on_failure: Print alert banner on failure detection
    """
    print(colorize(f"Entering watch mode — checking every {interval_minutes} minute(s)", Colors.CYAN))
    print(colorize("Press Ctrl+C to exit", Colors.DIM))
    print()

    iteration = 0
    while True:
        iteration += 1
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        print(colorize(f"[Check #{iteration}] {timestamp}", Colors.BOLD + Colors.CYAN))

        try:
            report = monitor_repository(repo_owner, repo_name, token)
            print_report(report, verbose=False)

            if alert_on_failure and (report.failed_workflows or report.stale_workflows):
                print()
                print(colorize("  ╔" + "═" * 58 + "╗", Colors.RED))
                print(colorize("  ║  ⚠ ALERT: Failures or stale workflows detected!        ║", Colors.BOLD + Colors.RED))
                print(colorize("  ╚" + "═" * 58 + "╝", Colors.RED))
                print()

        except GitHubAPIError as e:
            logger.error("Monitoring error: %s", e)
            if isinstance(e, RateLimitExceededError):
                reset_ts = getattr(e, "rate_limit_reset", None)
                if reset_ts:
                    wait = max(0, reset_ts - int(time.time()))
                    logger.info("Waiting %d seconds for rate limit reset...", wait)
                    time.sleep(min(wait, 600))

        except KeyboardInterrupt:
            print(colorize("\nWatch mode stopped.", Colors.YELLOW))
            break

        # Sleep until next check
        try:
            time.sleep(interval_minutes * 60)
        except KeyboardInterrupt:
            print(colorize("\nWatch mode stopped.", Colors.YELLOW))
            break


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_repo(repo: str) -> Tuple[str, str]:
    """Parse 'owner/repo' string into tuple."""
    parts = repo.split("/")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("Repo must be in 'owner/repo' format")
    return parts[0], parts[1]


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="github_actions_monitor",
        description="Monitor GitHub Actions workflow health",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s status --repo owner/repo --token $GH_TOKEN
  %(prog)s analyze --repo owner/repo --token $GH_TOKEN --days 7
  %(prog)s watch --repo owner/repo --token $GH_TOKEN --interval 30
  %(prog)s workflow --repo owner/repo --token $GH_TOKEN --name audit-dashboard.yml
  %(prog)s report --repo owner/repo --token $GH_TOKEN --format markdown --output report.md
        """,
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GH_AMPERE"),
        help="GitHub personal access token (or set GH_AMPERE env var)",
    )
    parser.add_argument(
        "--repo",
        required=True,
        help="Repository in 'owner/repo' format",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # status
    status_parser = subparsers.add_parser("status", help="Quick status check")
    status_parser.add_argument("--verbose", "-v", action="store_true", help="Show detailed output")

    # analyze
    analyze_parser = subparsers.add_parser("analyze", help="Detailed health analysis")
    analyze_parser.add_argument("--days", type=int, default=7, help="Analysis window in days")
    analyze_parser.add_argument("--runs", type=int, default=30, help="Number of runs to analyze per workflow")
    analyze_parser.add_argument("--verbose", "-v", action="store_true", help="Show detailed output")

    # watch
    watch_parser = subparsers.add_parser("watch", help="Continuous monitoring mode")
    watch_parser.add_argument("--interval", type=int, default=30, help="Check interval in minutes")
    watch_parser.add_argument("--alert-on-failure", action="store_true", help="Print alerts on failures")

    # workflow
    workflow_parser = subparsers.add_parser("workflow", help="Check a specific workflow")
    workflow_parser.add_argument("--name", required=True, help="Workflow file name (e.g., audit-dashboard.yml)")
    workflow_parser.add_argument("--verbose", "-v", action="store_true", help="Show detailed output")

    # report
    report_parser = subparsers.add_parser("report", help="Export a report")
    report_parser.add_argument("--format", choices=["json", "markdown"], default="markdown", help="Output format")
    report_parser.add_argument("--output", required=True, help="Output file path")

    return parser


def cmd_status(args: argparse.Namespace) -> int:
    """Handle the 'status' subcommand."""
    owner, repo = _parse_repo(args.repo)
    if not args.token:
        print(colorize("Error: GitHub token required. Use --token or set GH_AMPERE env var.", Colors.RED))
        return 1

    report = monitor_repository(owner, repo, args.token)
    print_report(report, verbose=args.verbose)
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """Handle the 'analyze' subcommand."""
    owner, repo = _parse_repo(args.repo)
    if not args.token:
        print(colorize("Error: GitHub token required. Use --token or set GH_AMPERE env var.", Colors.RED))
        return 1

    report = monitor_repository(owner, repo, args.token, days=args.days, run_limit=args.runs)
    print_report(report, verbose=True)

    # Print extra analysis
    print(colorize("  ANALYSIS INSIGHTS", Colors.BOLD + Colors.MAGENTA))
    total_runs = sum(w.total_runs for w in report.all_workflows)
    avg_success = sum(w.success_rate for w in report.all_workflows) / max(len(report.all_workflows), 1)
    print(f"    Combined runs analyzed : {total_runs}")
    print(f"    Average success rate   : {avg_success:.1f}%")

    trend_up = sum(1 for w in report.all_workflows if w.duration_trend == "increasing")
    trend_down = sum(1 for w in report.all_workflows if w.duration_trend == "decreasing")
    if trend_up:
        print(colorize(f"    Workflows with increasing duration: {trend_up}", Colors.YELLOW))
    if trend_down:
        print(f"    Workflows with decreasing duration: {trend_down}")
    print()

    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    """Handle the 'watch' subcommand."""
    owner, repo = _parse_repo(args.repo)
    if not args.token:
        print(colorize("Error: GitHub token required. Use --token or set GH_AMPERE env var.", Colors.RED))
        return 1

    watch_mode(owner, repo, args.token, args.interval, args.alert_on_failure)
    return 0


def cmd_workflow(args: argparse.Namespace) -> int:
    """Handle the 'workflow' subcommand."""
    owner, repo = _parse_repo(args.repo)
    if not args.token:
        print(colorize("Error: GitHub token required. Use --token or set GH_AMPERE env var.", Colors.RED))
        return 1

    # Find the workflow by name
    workflows = get_workflows(owner, repo, args.token)
    target = None
    for wf in workflows:
        if args.name.lower() in wf.path.lower() or args.name.lower() in wf.name.lower():
            target = wf
            break

    if target is None:
        print(colorize(f"Workflow '{args.name}' not found.", Colors.RED))
        print("Available workflows:")
        for wf in workflows:
            print(f"  - {wf.path} ({wf.name})")
        return 1

    runs = get_recent_runs(owner, repo, args.token, target.id, per_page=30)
    stats = analyze_workflow_health(runs)
    risk = predict_failure_likelihood(stats)

    print()
    print(colorize("=" * 60, Colors.CYAN))
    print(colorize(f"  Workflow: {target.name}", Colors.BOLD + Colors.CYAN))
    print(colorize(f"  Path: {target.path}", Colors.DIM))
    print(colorize(f"  State: {target.state}", Colors.DIM))
    print(colorize("=" * 60, Colors.CYAN))
    print()

    for key, value in stats.items():
        label = key.replace("_", " ").title()
        print(f"  {label:30}: {value}")

    print(f"  {'Predicted Risk':30}: {colorize(risk, _risk_color(risk))}")

    if runs:
        print()
        print(colorize("  Recent Runs:", Colors.BOLD + Colors.WHITE))
        print(colorize(f"  {'#':4} {'Status':12} {'Conclusion':12} {'Duration':10} {'Started':20}", Colors.DIM))
        for i, run in enumerate(runs[:10]):
            dur = f"{run.duration_seconds:.0f}s" if run.duration_seconds else "N/A"
            started = run.created_at[:16].replace("T", " ") if run.created_at else "N/A"
            status_col = Colors.GREEN if run.conclusion == "success" else Colors.RED if run.conclusion == "failure" else Colors.YELLOW
            print(
                f"  {run.run_number:4} {colorize(run.status, status_col):12} "
                f"{run.conclusion or 'N/A':12} {dur:10} {started:20}"
            )
    print()
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """Handle the 'report' subcommand."""
    owner, repo = _parse_repo(args.repo)
    if not args.token:
        print(colorize("Error: GitHub token required. Use --token or set GH_AMPERE env var.", Colors.RED))
        return 1

    report = monitor_repository(owner, repo, args.token)

    if args.format == "json":
        export_json(report, args.output)
    else:
        export_markdown(report, args.output)

    print(colorize(f"Report exported to: {args.output}", Colors.GREEN))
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
        "status": cmd_status,
        "analyze": cmd_analyze,
        "watch": cmd_watch,
        "workflow": cmd_workflow,
        "report": cmd_report,
    }

    handler = handlers.get(args.command)
    if handler is None:
        parser.print_help()
        return 1

    try:
        return handler(args)
    except GitHubAPIError as e:
        print(colorize(f"GitHub API Error: {e}", Colors.RED))
        if e.status_code:
            print(colorize(f"HTTP Status: {e.status_code}", Colors.DIM))
        return 1
    except KeyboardInterrupt:
        print(colorize("\nInterrupted.", Colors.YELLOW))
        return 130
    except Exception as e:
        logger.exception("Unexpected error")
        print(colorize(f"Unexpected error: {e}", Colors.RED))
        return 1


if __name__ == "__main__":
    sys.exit(main())
