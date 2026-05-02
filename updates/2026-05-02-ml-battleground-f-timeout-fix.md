# ML Battleground System F (Claws of Doom) - Investigation and Fix - 2026-05-02

## TL;DR

- **Root Cause:** Run #2013 took 5m 15s (319,000ms) against a 5-minute limit -> timeout, not chronic failure
- **Fix Applied:** timeout-minutes: 5 -> 8 in .github/workflows/ml-battleground-f.yml
- **Cancellation Rate:** 1 in last 100 runs (99% success) - marginal timing, not chronic

---

## Run #2013 - Confirmed Timeout

| Field | Value |
|---|---|
| Created | 2026-05-02T03:59:24Z |
| Started | 2026-05-02T03:59:27Z |
| Completed | 2026-05-02T04:04:42Z |
| Duration | 5m 15s (319,000ms) |
| Timeout | 5 minutes (300,000ms) |
| Overage | 15 seconds |
| Event | schedule (cron 47 * * * *) |

Evidence: gh api .../actions/runs/25243240818/timing returned run_duration_ms: 319000.

### Last 5 runs

| Run | Created | Conclusion | Duration |
|-----|---------|------------|----------|
| 2013 | 03:59Z | cancelled (timeout) | ~5m 15s |
| 2012 | 02:43Z | success | ~3m 14s |
| 2011 | 01:18Z | success | ~2m 58s |
| 2010 | 00:05Z | success | ~2m 32s |
| 2009 | 23:06Z | success | ~3m 11s |

---

## Why Freebuffs Original Finding Was a False Positive

Freebuffs query used:
bash
gh run list --branch main --limit 200 --json workflowName,status,conclusion,...

This scopes 200 rows across ALL workflows, not per-workflow. With ~310 workflow files and dozens of high-frequency scheduled runs per hour, only 1 Claws of Doom entry made it into the 200-row window - the most recent (cancelled) one. Result: cancelled=1/1/success=0, falsely implying a chronically cancelled workflow.

Correct methodology: gh run list --workflow ml-battleground-f.yml --limit 50 (per-workflow) or gh run list --limit 5000 (full repository coverage).

---

## Why Run #2013 Hit the Limit

The workflow has 6 steps that can all vary in runtime:
1. actions/checkout@v6 + git init
2. 4x curl calls to CLAWSOFDOOM API (network + response parsing)
3. python summary_generator.py (file I/O + Discord formatting)
4. Discord notifications via Python (pip install + import + API call)
5. MySQL push via audit_push.py (pip install pymysql + DB write)
6. git commit + git push (can stall on rate-limiting)

At typical 3-3.5 min total, the 5-min limit left only 1.5 min of headroom. When step 3 or 4 fluctuates (network latency, API response size, pip install time), it pushes over the edge.

---

## Fix Applied

Changed .github/workflows/ml-battleground-f.yml:

Before: timeout-minutes: 5
After:  timeout-minutes: 8  # Increased from 5 (was timing out at ~5m15s on 2026-05-02)

8 minutes gives ~130% headroom over the typical 3-min runtime.

---

## Related

- Full audit: updates/2026-05-02-gha-5min-timeout-audit.md
- Freebuffs flawed analysis: updates/github-actions-failing-cancelled-review-2026-05-02.md (do not act on - query bug)
