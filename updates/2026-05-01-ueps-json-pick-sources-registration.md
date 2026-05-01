# B28 — UEPS race-fix: register ueps_picks.json in JSON_PICK_SOURCES

**Date:** 2026-05-01
**PR type:** Bug fix (Bucket B — small, low risk)
**Goal:** Goal #1 — /audit performance (UEPS picks were invisible on /audit due to race condition)

## Problem

PR #547 (2026-04-30) fixed the UEPS → `active_picks.json` sync so that UEPS
rows appeared after the 4-hour cron. However, `alpha_engine/data/active_picks.json`
is a shared file owned by the main alpha-engine-live cron, which overwrites it
wholesale every ~4 hours. Within one alpha-engine-live run, all UEPS rows
inserted by `sync_to_active_picks()` were wiped. The race was deterministic:

| Event | Result |
|---|---|
| UEPS cron @ 20:55 UTC 2026-04-30 | 30 UEPS rows synced to `active_picks.json` |
| Alpha-engine-live @ 05:26 UTC 2026-05-01 | 9,824-line rewrite of `active_picks.json` — UEPS rows gone |
| Verification (V1) 2026-05-01 | 0 UEPS-tagged rows in `active_picks.json` |

## Fix

Register `audit_dashboard/data/ueps_picks.json` directly in
`JSON_PICK_SOURCES` (the dashboard's authoritative source registry). This is
the same pattern as `tradingagents` (PR #544) and `skyrocket_detector` (PR #546).
UEPS now owns its own file; the shared-file race is gone.

Two coupled changes shipped in this PR:
1. **`audit_trail/dashboard_generator.py`** — `JSON_PICK_SOURCES.append(("ueps", ...))`
   and add `"long_picks"`, `"swing_picks"`, `"short_picks"` to `_extract_picks()` key list.
2. **`.github/workflows/ueps-pick-runner.yml`** — drop `alpha_engine/data/active_picks.json`
   from the `git add` line; the workflow only needs to commit `ueps_picks.json` now.

## Wire-Up Rule

`JSON_PICK_SOURCES` is iterated by `dashboard_generator.generate_payload()` →
`_load_picks_from_sources()`. This is a direct production caller. Wire-Up Rule satisfied.

**Known follow-up (out of scope for this PR):**
`_load_ueps_picks_from_disk()` (used by the UEPS sidecar section renderer) still
reads from `alpha_engine/data/active_picks.json`. A follow-up PR should redirect
it to `audit_dashboard/data/ueps_picks.json` so the UEPS section panel is also
race-free.

## Tests

`tests/test_ueps_dashboard_wireup.py` — 9 tests:
- Source registration in `JSON_PICK_SOURCES`
- Path and closed-path correctness
- `_extract_picks()` key coverage for `long_picks`, `swing_picks`, `short_picks`
- Live file round-trip against actual `ueps_picks.json`

All 9 pass locally.

## Expected outcome

After next dashboard rebuild (hourly cron), UEPS picks (30 long_picks) will
surface on `/audit` under the `ueps` source system. V1 verification can then
be re-run and should pass.
