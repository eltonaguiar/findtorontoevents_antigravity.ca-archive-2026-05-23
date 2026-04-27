# Audit Review Critical Fixes

Date: 2026-04-27

## What Was Broken

1. The audit deploy workflow (`.github/workflows/audit-dashboard.yml`) had drifted into an invalid state:

- the inline Python heredoc did not compile after indentation changes
- remote deploy targets mixed `/audit/...` with `/audit_dashboard/...`, which breaks the live dashboard contract because production pages fetch JSON from `/audit/data/...`

2. The daily-loss alert fix in `cross_aggregation/performance_alerts.py` filtered out terminal rows correctly, but then only read `unrealized_pnl_pct`.

In the current audit active-book payload, open rows usually expose live mark-to-market in `pnl_pct`, not `unrealized_pnl_pct`. The result was a silent failure mode where `DAILY_LOSS` never saw real open drawdown.

## What I Changed

1. Workflow deploy fix

- normalized all three site deploy functions back to remote `/audit/...` paths
- kept the intended 120-second timeout path for large JSON uploads
- corrected the inline Python indentation so the heredoc compiles again
- added `tests/test_audit_dashboard_workflow.py` to compile the extracted heredoc and assert remote deploy paths stay under `/audit`

2. Daily-loss alert fix

- kept terminal rows excluded from the alert
- added `_open_pick_mark_to_market_pct()` so open rows can use `unrealized_pnl_pct` when available or fall back to `pnl_pct` when the active-book schema still stores live PnL there
- accepted `ACTIVE` as an open-status alias for defensive compatibility
- extended `tests/test_performance_alerts.py` to cover both the terminal-row regression and the open-row `pnl_pct` fallback

## How It Was Verified

- `python -m pytest tests/test_performance_alerts.py tests/test_audit_dashboard_workflow.py -q` → 9 passed
- extracted the deploy heredoc from `.github/workflows/audit-dashboard.yml` after YAML parsing and compiled it successfully
