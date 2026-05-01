# UEPS Dashboard Direct Wireup — B28 Root-Cause Fix

**Date:** 2026-05-01  
**PR:** fix/ueps-dashboard-wireup-2026-05-01  
**Priority:** P0 (blocks V1 verification — UEPS race condition)

## Problem

PR #547 (2026-04-30) fixed a commit-visibility bug so the UEPS workflow
pushed `active_picks.json` with UEPS rows. Within ~4 hours of each sync,
the `alpha-engine-live` cron wrote the entire `active_picks.json` from
scratch — overwriting and silently dropping all inserted UEPS rows.

Timeline of the race:

| UTC | Event |
|---|---|
| 20:55 Apr 30 | UEPS workflow commits 30 rows into active_picks.json |
| 01:31 May 01 | UEPS workflow re-confirms 30 rows |
| 05:26 May 01 | alpha-engine-live cron rewrites active_picks.json — 0 UEPS rows |

The insert-only `sync_to_active_picks()` approach was architecturally
wrong: any cron that rebuilds the shared ledger unconditionally nukes it.

## Fix (3 files, ~25 lines)

### 1. `audit_trail/dashboard_generator.py`

- Added `("ueps", "audit_dashboard/data/ueps_picks.json", None)` to
  `JSON_PICK_SOURCES`, mirroring the `tradingagents` and `skyrocket_detector`
  patterns from PRs #544 / #546.
- Extended `_extract_picks()` with a UEPS-specific multi-list concat path:
  when the JSON contains `long_picks` / `swing_picks` / `short_picks` keys,
  all three lists are concatenated into a single pick stream. This handles
  the UEPS file schema without triple-registering the source.

### 2. `.github/workflows/ueps-pick-runner.yml`

- Dropped `alpha_engine/data/active_picks.json` from the `git add` line.
  The workflow now commits only `audit_dashboard/data/ueps_picks.json`.
- Since the dashboard loader reads UEPS picks directly from the sidecar
  file, no rows need to enter the shared ledger.

### 3. `tools/run_ueps_pickers.py`

- Added deprecation notice to `sync_to_active_picks()`. The function
  continues to run (harmless; rows will be overwritten) but the workflow
  no longer commits its output.

## Tests

`tests/test_ueps_dashboard_wireup.py` — 11 new tests:

- `JSON_PICK_SOURCES` contains `ueps` entry pointing to the correct path.
- `ueps_picks.json` exists on disk.
- `_extract_picks` concatenates all three sublists.
- Parent `generated_at` propagates to child picks without timestamps.
- Existing timestamps on child picks are not overwritten.
- Live `ueps_picks.json` round-trips through `_extract_picks` cleanly.

## Expected outcome after merge

On the next dashboard cron rebuild, UEPS long-term-value picks (n=30
as of 2026-05-01T12:54 UTC) will appear in the `/audit` active-picks
table under `source_system=ueps`, `pick_type=long_term_value`.
V1 verification criterion will be satisfied.

## Wire-Up compliance

Fully wired: `JSON_PICK_SOURCES` registration + `_extract_picks` are in
the production pick-loading path (`dashboard_generator.py` → `build_html`).
No opt-in flag required.
