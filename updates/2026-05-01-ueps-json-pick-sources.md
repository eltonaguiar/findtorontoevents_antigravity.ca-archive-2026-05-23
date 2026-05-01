# UEPS → JSON_PICK_SOURCES direct registration (B28)

**Date:** 2026-05-01  
**PR branch:** `fix/ueps-json-pick-sources-2026-04-30`  
**Risk:** LOW — purely additive source registration, no behavior change to existing picks

## Problem

PR #547 added `sync_to_active_picks()` to insert UEPS rows into
`alpha_engine/data/active_picks.json`. The insert worked: workflow logs confirmed
"Synced 30 new UEPS picks" after each 4h run.

But `active_picks.json` is a **fully-overwritten** file written by multiple competing
crons (alpha-engine-live.yml, copy-trader-intelligence.yml). Within ~4h of every
UEPS sync, a competing cron overwrote the entire file, erasing all UEPS rows.

Result: V1 verification (UEPS picks on /audit) always showed 0 rows despite the
workflow succeeding.

## Fix

Register `audit_dashboard/data/ueps_picks.json` directly in `JSON_PICK_SOURCES` —
the same pattern used by `tradingagents_picks.json` (PR #544) and
`skyrocket_picks.json` (PR #546). The dashboard reads every registered source on
each rebuild; no sync into the shared ledger is needed.

Two supporting changes:
1. Added `"long_picks"` to `_extract_picks()`'s key list — the UEPS JSON uses
   `long_picks` (not `picks`) as its top-level array key.
2. Removed `alpha_engine/data/active_picks.json` from the UEPS workflow's git-add
   to stop the now-redundant (and racy) sync write.

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | +1 `JSON_PICK_SOURCES.append(("ueps", ...))` + add `"long_picks"` to `_extract_picks()` |
| `.github/workflows/ueps-pick-runner.yml` | Drop `active_picks.json` from git-add |
| `tools/run_ueps_pickers.py` | Deprecation note on `sync_to_active_picks()` |
| `tests/test_ueps_dashboard_wireup.py` | New — 5 tests |
| `reports/feedback/B28-self-review-2026-05-01.md` | Multi-AI feedback record |

## Acceptance criteria

- `ueps` appears in `JSON_PICK_SOURCES` ✅
- `_extract_picks()` returns ≥1 pick from the live `ueps_picks.json` ✅
- 5 new tests pass ✅
- UEPS picks surface on /audit main table after next dashboard rebuild

## Wire-Up Rule

Wired: `JSON_PICK_SOURCES` is the production caller consumed by `calculate_smart_score`
and `passes_active_gate` on every dashboard rebuild.
