# B28: Fix UEPS Sync Race — Register ueps_picks.json in JSON_PICK_SOURCES

**Date:** 2026-05-01  
**PR:** feat/b28-ueps-json-pick-sources-2026-05-01  
**Risk:** LOW (additive registration, same pattern as PR #544 and #546)  
**Goal:** #1 (Phenomenal performance — audit dashboard)

## Problem

PR #547 (2026-04-30) fixed a bug where UEPS picks weren't being staged to the
shared `active_picks.json` ledger by the `ueps-pick-runner.yml` workflow. The
fix worked — UEPS picks appeared in `active_picks.json` at 20:55 UTC and again
at 01:31 UTC the next day. But within ~4 hours, the `alpha-engine-live.yml` cron
overwrote `active_picks.json` in full (9,824-line write at 05:26 UTC), wiping all
30 UEPS rows. The insert-only `sync_to_active_picks()` cannot survive full-file
overwrites from a competing cron.

**Root cause:** PR #547 was architecturally wrong. It inserted into a shared file
owned by a different cron. The correct fix is for UEPS to own its own file and
register it as a `JSON_PICK_SOURCES` entry — the same pattern used by TradingAgents
(PR #544) and the skyrocket detector (PR #546).

## Changes

### `audit_trail/dashboard_generator.py`
- Added `"long_picks"` to `_extract_picks()` key list (UEPS JSON uses `long_picks`
  as its top-level pick array key, unlike `picks` or `active_picks`).
- Appended `("ueps", "audit_dashboard/data/ueps_picks.json", None)` to
  `JSON_PICK_SOURCES` after the `skyrocket_detector` entry.

### `.github/workflows/ueps-pick-runner.yml`
- Removed `alpha_engine/data/active_picks.json` from the `git add` line.
  The workflow now only commits `audit_dashboard/data/ueps_picks.json`.
- Updated header comments to document the B28 architecture change.

### `tools/run_ueps_pickers.py`
- Added deprecation notice to `sync_to_active_picks()` docstring. The function
  still runs but its output is discarded at runner teardown (since the workflow
  no longer stages `active_picks.json`). Full removal planned after ≥1 week soak.

### `tests/test_ueps_dashboard_wireup.py` (new)
8 pin tests:
1. `ueps` entry is in `JSON_PICK_SOURCES` pointing at `ueps_picks.json`
2. Regression: `tradingagents` and `skyrocket_detector` not accidentally removed
3. `_extract_picks` returns picks from a `long_picks` dict
4. Empty `long_picks` falls through to next key correctly
5. `generated_at` propagated into `long_picks` entries
6. Real `ueps_picks.json` file has required fields on every pick
7. `_extract_picks` on real file returns all 30 long picks
8. Workflow YAML does not stage `active_picks.json`

All 8 new tests pass. All 13 existing `test_ueps_dashboard_integration.py` tests pass.

## After-cost / forward-edge context

This fix does not change pick quality — it only routes existing UEPS picks through
the correct data path. UEPS picks carry `pick_type=long_term_value`, `asset_class=EQUITY`,
`source_system=value_screener`. They will now appear in the main /audit active-picks
table on every dashboard rebuild and survive competing cron writes.

## Acceptance criteria ✅

After merge + next dashboard rebuild:
- UEPS picks from `audit_dashboard/data/ueps_picks.json` surface on /audit's
  main active-picks table under `source_system=ueps`.
- UEPS picks are NOT wiped by the next `alpha-engine-live.yml` cron.
- V1 verification (7 UEPS rows confirmed 2026-05-01) remains durable.
