#!/usr/bin/env python3
"""
Actions Failure Guardian

Finds failed workflow runs whose workflow/branch has not had a newer run,
and triggers rerun of failed jobs to self-heal transient failures.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import requests


API_BASE = "https://api.github.com"
BAD_CONCLUSIONS = {"failure", "timed_out", "action_required", "startup_failure", "stale"}


def _iso_to_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def gh_request(method: str, path: str, token: str, **kwargs) -> requests.Response:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "actions-failure-guardian/1.0",
    }
    return requests.request(method, f"{API_BASE}{path}", headers=headers, timeout=30, **kwargs)


def load_runs(repo: str, token: str, pages: int, per_page: int) -> List[Dict[str, Any]]:
    runs: List[Dict[str, Any]] = []
    for page in range(1, pages + 1):
        resp = gh_request(
            "GET",
            f"/repos/{repo}/actions/runs",
            token,
            params={"per_page": per_page, "page": page},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to fetch runs page {page}: {resp.status_code} {resp.text[:300]}")
        payload = resp.json()
        chunk = payload.get("workflow_runs", [])
        if not chunk:
            break
        runs.extend(chunk)
    return runs


def find_unresolved_latest_failures(
    runs: List[Dict[str, Any]],
    target_branch: str,
) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[int, str], List[Dict[str, Any]]] = defaultdict(list)
    for run in runs:
        wid = run.get("workflow_id")
        branch = run.get("head_branch")
        if wid is None or not branch:
            continue
        if target_branch and branch != target_branch:
            continue
        grouped[(int(wid), branch)].append(run)

    unresolved: List[Dict[str, Any]] = []
    for (_wid, _branch), items in grouped.items():
        items.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        latest = items[0]
        if latest.get("status") != "completed":
            continue
        if latest.get("conclusion") not in BAD_CONCLUSIONS:
            continue
        unresolved.append(
            {
                "run_id": latest.get("id"),
                "run_number": latest.get("run_number"),
                "workflow_id": latest.get("workflow_id"),
                "workflow_name": latest.get("name"),
                "branch": latest.get("head_branch"),
                "conclusion": latest.get("conclusion"),
                "created_at": latest.get("created_at"),
                "html_url": latest.get("html_url"),
            }
        )

    unresolved.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return unresolved


def rerun_failed_jobs(repo: str, token: str, run_id: int) -> tuple[bool, str]:
    resp = gh_request("POST", f"/repos/{repo}/actions/runs/{run_id}/rerun-failed-jobs", token)
    if resp.status_code in (201, 202):
        return True, f"rerun requested ({resp.status_code})"
    return False, f"{resp.status_code}: {resp.text[:250]}"


def post_discord_summary(webhook: str, report: Dict[str, Any]) -> None:
    if not webhook:
        return
    unresolved = report.get("unresolved_failures", [])
    rerun_ok = [r for r in unresolved if r.get("rerun_triggered")]
    rerun_fail = [r for r in unresolved if r.get("rerun_attempted") and not r.get("rerun_triggered")]

    lines = [
        f"Scanned runs: {report.get('runs_scanned', 0)}",
        f"Unresolved failures: {len(unresolved)}",
        f"Reruns triggered: {len(rerun_ok)}",
        f"Rerun failures: {len(rerun_fail)}",
    ]
    if unresolved:
        lines.append("")
        lines.append("Latest unresolved:")
        for row in unresolved[:5]:
            lines.append(
                f"- {row.get('workflow_name')} #{row.get('run_number')} ({row.get('conclusion')})"
            )

    payload = {
        "embeds": [
            {
                "title": "GitHub Actions Failure Guardian",
                "description": "\n".join(lines),
                "color": 15158332 if unresolved else 3066993,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ]
    }
    import time as _time
    for _attempt in range(3):
        try:
            r = requests.post(webhook, json=payload, timeout=10)
            if r.status_code in (200, 204):
                break
            if r.status_code == 429:
                _time.sleep(r.json().get("retry_after", 3))
                continue
            if _attempt < 2:
                _time.sleep(2 * (_attempt + 1))
                continue
            break
        except Exception:
            if _attempt < 2:
                _time.sleep(2 * (_attempt + 1))


def main() -> int:
    token = os.getenv("GIT_PAT_CLASSIC") or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    repo = os.getenv("GITHUB_REPOSITORY", "eltonaguiar/findtorontoevents_antigravity.ca")
    branch = os.getenv("FAILURE_GUARD_BRANCH", "main")
    pages = int(os.getenv("FAILURE_GUARD_PAGES", "6"))
    per_page = int(os.getenv("FAILURE_GUARD_PER_PAGE", "100"))
    max_age_hours = float(os.getenv("FAILURE_GUARD_MAX_AGE_HOURS", "72"))

    if not token:
        print("Missing GITHUB_TOKEN/GH_TOKEN")
        return 1

    runs = load_runs(repo, token, pages=pages, per_page=per_page)
    unresolved = find_unresolved_latest_failures(runs, target_branch=branch)

    now = datetime.now(timezone.utc)
    for row in unresolved:
        row["rerun_attempted"] = False
        row["rerun_triggered"] = False
        row["rerun_message"] = ""

        created = _iso_to_dt(row.get("created_at"))
        age_h = ((now - created).total_seconds() / 3600.0) if created else 9999.0
        row["age_hours"] = round(age_h, 2)
        if age_h > max_age_hours:
            row["rerun_message"] = f"skipped (age {age_h:.1f}h > {max_age_hours:.1f}h)"
            continue

        run_id = int(row["run_id"])
        ok, msg = rerun_failed_jobs(repo, token, run_id)
        row["rerun_attempted"] = True
        row["rerun_triggered"] = ok
        row["rerun_message"] = msg
        # small pacing to avoid burst abuse
        time.sleep(0.4)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo": repo,
        "branch": branch,
        "runs_scanned": len(runs),
        "unresolved_failures_count": len(unresolved),
        "unresolved_failures": unresolved,
    }

    report_path = Path("reports/actions_failure_guardian.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))

    post_discord_summary(os.getenv("DISCORD_WEBHOOK_URL", ""), report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
