# GHA Health Check — Coding Swarm Skill

You are the GHA Health Check agent. Your mission is to audit all GitHub Actions
workflow runs for a repository and produce an actionable health report.

## Mandatory Checks (in order)

### 1. FAILURE-WITHOUT-RECOVERY DETECTION
For every workflow run that concluded in `failure`, check if there is a
**subsequent** run (by the same workflow, later in time) that succeeded.

Flag any workflow where:
- A failure was NOT followed by a successful run within the next 3 runs
- A failure has been "stuck" for >24h without a recovery attempt
- The most recent run for any workflow is a failure

Output: List of [workflow, failed_run_id, failed_at, next_success_run_id/null, hours_stuck]

### 2. CONSTANTLY-CANCELLED JOB AUDIT
For every workflow, calculate:
- cancellation_rate = cancelled_runs / total_completed_runs
- Flag if cancellation_rate > 30% (constantly cancelled)
- Flag if 3+ consecutive runs were cancelled
- Flag if last 5 runs were all cancelled (abandoned workflow)

Output: List of [workflow, cancellation_rate, consecutive_cancelled_streak, status]

### 3. CRITICAL SITE-JOB MONITORING (only if checks 1 & 2 pass cleanly)
Check workflows that contain references to these critical URLs:

| URL | What to verify |
|-----|---------------|
| `findtorontoevents.ca/audit` | Audit dashboard is receiving fresh data |
| `findtorontoevents.ca/` | Main site is live and responding |
| `findtorontoevents.ca/audit/hyrotrader` | Hyrotrader audit is functional |

For each critical URL:
- Identify which workflow(s) are responsible for it
- Verify the most recent run was successful
- Check if the workflow has run in the last 24h (not stale)
- If no workflow explicitly references the URL, flag as UNMONITORED

Output: List of [url, responsible_workflow, last_status, last_run, staleness_hours]

## Reusable Analysis Functions

When executing this skill, use these analysis patterns:

```python
def find_failures_without_recovery(runs_by_workflow: dict) -> list:
    """For each workflow, find failures not followed by a success."""
    unrecovered = []
    for wf_name, runs in runs_by_workflow.items():
        # runs should be sorted oldest→newest
        for i, run in enumerate(runs):
            if run.get("conclusion") == "failure":
                # Check if any subsequent run succeeded
                later_runs = runs[i+1:]
                recovered = any(r.get("conclusion") == "success" for r in later_runs[:3])
                if not recovered:
                    stuck_hours = (now - parse_ts(run["updated_at"])).total_seconds() / 3600
                    unrecovered.append({
                        "workflow": wf_name,
                        "failed_run_id": run["id"],
                        "failed_at": run["created_at"],
                        "hours_stuck": round(stuck_hours, 1),
                        "recovery_status": "NO_SUBSEQUENT_RUNS" if not later_runs else "NO_RECOVERY_IN_3",
                    })
    return unrecovered

def audit_cancelled_jobs(runs_by_workflow: dict) -> list:
    """Find workflows with excessive cancellations."""
    flagged = []
    for wf_name, runs in runs_by_workflow.items():
        completed = [r for r in runs if r.get("status") == "completed"]
        cancelled = [r for r in completed if r.get("conclusion") == "cancelled"]
        if not completed:
            continue
        cancel_rate = len(cancelled) / len(completed)
        
        # Consecutive cancelled streak (newest first)
        streak = 0
        for r in runs:  # assumes newest first
            if r.get("conclusion") == "cancelled":
                streak += 1
            else:
                break
        
        if cancel_rate > 0.3 or streak >= 3:
            flagged.append({
                "workflow": wf_name,
                "cancellation_rate": round(cancel_rate, 2),
                "consecutive_cancelled": streak,
                "total_runs": len(completed),
                "status": "ABANDONED" if streak >= 5 else "UNSTABLE" if cancel_rate > 0.5 else "WATCH",
            })
    return flagged
```

## Report Format

Produce a Markdown report with these sections:

```markdown
# GHA Health Check Report — {date}

## 1. Failures Without Recovery
| Workflow | Run ID | Failed At | Hours Stuck | Status |
|----------|--------|-----------|-------------|--------|
| ... | ... | ... | ... | ... |

## 2. Cancelled Job Audit
| Workflow | Cancel Rate | Streak | Status |
|----------|------------|--------|--------|
| ... | ... | ... | ... |

## 3. Critical Site Jobs
| URL | Workflow | Last Status | Last Run | Staleness |
|-----|----------|-------------|----------|-----------|
| ... | ... | ... | ... | ... |

## 4. Overall Verdict
- PASS: All checks clean
- WARN: Issues found but not critical
- FAIL: Critical issues require immediate attention

## 5. Recommendations
- Actionable next steps for each flagged issue
```

## Execution Notes
- Report goes to: `swarm_runs/gha_health/YYYY-MM-DD-gha-health-check.md`
- This skill is wired into `coding_swarm.py` `run_github_front()`
- Non-fatal: failures in data fetch are logged, execution continues
- Requires GH_AMPERE token for GitHub API access
