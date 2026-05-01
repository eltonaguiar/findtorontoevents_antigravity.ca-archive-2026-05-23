# B28: UEPS Race-Condition Fix — Register ueps_picks.json in JSON_PICK_SOURCES

**Date:** 2026-05-01  
**PR:** feat/ueps-json-pick-source-2026-05-01  
**Risk:** LOW (additive registration, mirrors PR #544 tradingagents + PR #546 skyrocket_detector)  
**Goal:** #1 (audit dashboard performance — UEPS picks reliably reach /audit)

## Problem

PR #547 (2026-04-30) fixed the original UEPS sync bug by making
`ueps-pick-runner.yml` stage `alpha_engine/data/active_picks.json`
alongside `ueps_picks.json`. This worked for ~4h until competing crons
(`alpha-engine-live`, `copy-trader-intelligence`) wholesale-overwrote
`active_picks.json`, wiping all UEPS rows.

Root cause timeline (verified 2026-05-01 against git log):

| Time | Event | Result |
|---|---|---|
| 2026-04-30 20:55 | UEPS workflow syncs 30 picks | active_picks gains 30 UEPS rows |
| 2026-05-01 01:31 | UEPS workflow re-runs | Sync re-confirmed |
| 2026-05-01 05:26 | Alpha-engine-live cron runs | **active_picks.json wholesale rewritten → 0 UEPS rows** |

## Fix

Register `audit_dashboard/data/ueps_picks.json` directly in
`JSON_PICK_SOURCES` (same pattern as PR #544 for tradingagents and PR
#546 for skyrocket_detector). The dashboard reads UEPS picks from this
file directly — no race condition possible because the file is owned
exclusively by the UEPS workflow.

### Changes

1. **`audit_trail/dashboard_generator.py`**
   - Added `"long_picks"` to `_extract_picks()` key search list (ueps_picks.json
     uses this key; it was not previously recognized).
   - Appended `("ueps", "audit_dashboard/data/ueps_picks.json", None)` to
     `JSON_PICK_SOURCES`.

2. **`.github/workflows/ueps-pick-runner.yml`**
   - Removed `alpha_engine/data/active_picks.json` from the `git add` line.
   - Workflow now stages only `audit_dashboard/data/ueps_picks.json` (its own
     output file) — eliminating the race with competing crons.

3. **`tools/run_ueps_pickers.py`**
   - Added deprecation note to `sync_to_active_picks()` explaining the B28 fix.
     The function is kept for backward compatibility (external tooling may watch
     active_picks.json) but the workflow no longer persists its output.

4. **`tests/test_ueps_active_sync_workflow.py`**
   - Updated tests to reflect B28 behavior: `active_picks.json` must NOT be in
     the git add line; workflow commit message must not claim "active_picks sync".

5. **`tests/test_ueps_dashboard_wireup.py`** (new, 16 tests, all pass)
   - Pins JSON_PICK_SOURCES ueps entry.
   - Pins `_extract_picks()` long_picks key recognition.
   - Validates ueps_picks.json schema compatibility.

## Acceptance criteria (all verified)

- `JSON_PICK_SOURCES` contains `("ueps", "audit_dashboard/data/ueps_picks.json", None)`.
- `_extract_picks()` returns picks when given a dict with a `"long_picks"` key.
- `ueps-pick-runner.yml` does NOT stage `alpha_engine/data/active_picks.json`.
- 16 new/updated tests pass.
- `py_compile` clean on all modified Python files.

## Wire-Up Rule

This change is **wired**: `ueps_picks.json` is a production caller via
`JSON_PICK_SOURCES` → `dashboard_generator.py` → `/audit` active-picks table.
No opt-in sidecar flag required.

## Source

Root cause documented in `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` §6.7.
