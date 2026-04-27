# Code Review — Last 48 Hours

Date: 2026-04-27

## Scope

Reviewed the real content diffs against `HEAD`, not just `git status` stat noise.

Audit-related code deltas in scope:

- `.github/workflows/audit-dashboard.yml`
- `alpha_engine/circuit_breaker_aggregator.py`
- `cross_aggregation/performance_alerts.py`
- `audit_trail/quality_gates.py`
- `audit_dashboard/template.html`

Observed but not code-reviewable in this window:

- `findtorontoevents.ca` events surface: no pending content diff; only data refreshes such as `next/events.json`
- `live-monitor/sports-betting.html` and related sports PHP files: `git status` marked them modified, but worktree blob hashes matched the index, so there was no actual content delta to review

## Findings

### Critical

1. `.github/workflows/audit-dashboard.yml:617-835`

The inline Python in the deploy step had two production-breaker problems:

- the heredoc no longer compiled after the recent indentation edits
- remote FTP destinations were split between `/audit/...` and `/audit_dashboard/...`, even though the live dashboard hardcodes same-origin fetches from `/audit/data/...`

Impact:

- the workflow can fail before deploy
- if it does run, `dashboard_payload.json`, `stock_prices.json`, and smaller dashboard JSONs can land in the wrong directory, leaving `https://findtorontoevents.ca/audit/` with broken or partial data

Status: fixed locally

2. `cross_aggregation/performance_alerts.py:247-300`

The new `DAILY_LOSS` fix correctly stopped terminal rows from leaking realized PnL into the active-book alert, but it over-corrected by summing only `unrealized_pnl_pct`.

Current active audit rows in `audit_trail/data/dashboard_payload.json` do not carry `unrealized_pnl_pct`; they carry live open PnL in `pnl_pct` while status remains `OPEN`. That means the new logic silently drives the daily-loss sum to zero and disables the risk alert altogether.

Impact:

- phantom HALTs are gone
- real live drawdown protection is also gone

Status: fixed locally

### Medium

3. `audit_trail/quality_gates.py:3942-3948, 4101-4105`

`non_crypto_consensus` was added to both active-display score exemption lists, but the supporting analysis in `docs/AUDIT_DASHBOARD_ASSET_CLASS_TWEAKS_2026_04_27.md:247-262` explicitly says to hold it out of the exemption list until the forex pip-resolution PnL artifact is fixed.

That is not a syntax bug, but it is a policy contradiction inside the same change set: the code ships an exemption the accompanying review says should not ship yet.

Status: left as a review finding; not changed in this pass

## Notes

- `alpha_engine/circuit_breaker_aggregator.py` looks correct. Resetting stale breaker states to `{}` closes the old bug where stale `max_picks=0` or `min_confidence=1.0` overrides could survive after the displayed level was already back to `GREEN`.
- `audit_dashboard/template.html` adding the `All Scores` crypto tile looks low-risk. The new matcher returns `true` only for that synthetic bucket and does not break the existing score-band buckets.

## Verification

- `python -m pytest tests/test_performance_alerts.py tests/test_audit_dashboard_workflow.py -q`
- Parsed the workflow YAML, extracted the deploy heredoc, and verified the inline Python compiles
