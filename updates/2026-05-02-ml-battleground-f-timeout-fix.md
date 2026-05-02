# ML Battleground System F (Claws of Doom) — Investigation & Fix - 2026-05-02

## Summary

| Aspect | Finding |
|---|---|
| **Root Cause** | Timeout (not chronic/manual cancellation) |
| **Evidence** | Run took 5m 15s (319,000ms) against a 5-minute limit |
| **Trigger** | `schedule` cron (`47 * * * *`) |
| **Cancellation Rate** | 1 in last 100 runs (99% success) — marginal timing, not chronic |
| **Fix Applied** | `timeout-minutes: 5` → `timeout-minutes: 8` |

## Investigation Details

### Run #2013 (cancelled)
- **Created:** 2026-05-02T03:59:24Z  
- **Started:** 2026-05-02T03:59:27Z  
- **Completed:** 2026-05-02T04:04:42Z  
- **Duration:** 5m 15s (~315s) — **15 seconds over the 5-min limit**  
- **Event:** `schedule` (cron trigger)

### Last 5 runs
| Run | Created | Conclusion | Duration |
|-----|---------|------------|----------|
| 2013 | 03:59Z | **cancelled** (timeout) | ~5m 15s |
| 2012 | 02:43Z | success | ~3m 14s |
| 2011 | 01:18Z | success | ~2m 58s |
| 2010 | 00:05Z | success | ~2m 32s |
| 2009 | 23:06Z | success | ~3m 11s |

### Why Freebuff's finding was a false positive

Freebuff's original query used:
```
gh run list --branch main --limit 200 --json workflowName,status,conclusion,...
```

This **scopes 200 rows across ALL workflows**, not per-workflow. With ~310 workflow files and dozens of high-frequency scheduled runs per hour, the 200-row window is dominated by bot workflows. Only **1** Claws of Doom entry made it into the sample — and it happened to be the most recent (cancelled) one. The result was `cancelled=1/1/success=0`, giving the false impression of a chronically cancelled workflow.

**Correct methodology:** `gh run list --workflow ml-battleground-f.yml --limit 50` (per-workflow) or `gh run list --limit 5000` (full repository coverage).

### Workflow steps (timing varies)
1. `actions/checkout@v6` — ~15-30s
2. Fetch 4 JSON files from CLAWSOFDOOM repo (curl) — ~30-60s (network-dependent)
3. Python scan_summary.json generation — ~5-10s
4. Discord notifications (pip install + Python) — ~30-90s (network + API)
5. MySQL audit push (`pip install pymysql` + audit_push.py) — ~30-90s
6. Git commit + push — ~20-60s (network)

Typical runs: **2m 30s – 3m 30s**. Occasional spikes from network latency or API delays can push past 4-5 minutes, hence the timeout hit on run #2013.

## Fix Applied

**File:** `.github/workflows/ml-battleground-f.yml`

```diff
-    timeout-minutes: 5
+    timeout-minutes: 8  # Increased from 5 (was timing out at ~5m15s on 2026-05-02)
```

The 8-minute limit gives ~130% headroom over the typical 3-min runtime, reducing the probability of another timeout to near zero.

## Recommendation Disposition

| Source | Finding | Action |
|--------|---------|--------|
| Freebuff MD | Single cancelled run → false chronic cancellation | **Ignore** — query bug |
| Actual issue | 5-min timeout too tight for occasional spikes | **Fixed** — timeout increased to 8 min |

## TODO
- [x] Identify root cause (timeout, not chronic cancellation)
- [x] Increase timeout to 8 minutes
- [x] Document findings