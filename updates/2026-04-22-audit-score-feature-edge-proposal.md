# 2026-04-22 Audit Score + Feature Edge Proposal

## What Was Requested

Create a PR with concrete suggestions for whether ML scores and other non-default active-pick fields should be integrated into the `/audit` data pipeline and measured for edge, alongside existing High Conviction and Track% style cohorts.

## What Changed

Added `docs/AUDIT_SCORE_FEATURE_EDGE_PROPOSAL_2026_04_22.md`.

The proposal is grounded in the current repo state:

- `audit_trail/dashboard_generator.py` already normalizes score fields and carries RSI / volume / regime on active rows.
- `audit_dashboard/index.html` already exposes several of those fields in the active table.
- `audit_dashboard/hc_filter.js` already treats High Conviction as a stamped cohort contract.

The new document recommends:

- freezing more at-issue score and feature fields onto the closed book
- treating High Conviction and Track% as cohorts to audit, not final proof of edge
- testing ML scores, RSI, volume, and similar fields for incremental edge before promoting them into live gates

## Verification

Verified by reading the current `main` implementations in:

- `audit_trail/dashboard_generator.py`
- `audit_dashboard/index.html`
- `audit_dashboard/hc_filter.js`
- `tools/edge_by_asset_class.py`
- `docs/ACTIVE_PICKS_ASSET_CLASS_DIAGNOSIS_2026_04_22.md`

This is a docs-only change. No runtime scoring logic, workflow logic, or dashboard behavior was modified in this PR.
