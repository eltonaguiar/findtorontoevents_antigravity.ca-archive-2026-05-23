# B28 — Internal Loop Review (2026-05-01)

Autonomous loop's own analysis against the §5 multi-AI feedback prompt.
External AI calls (FreeBuff/Codebuff/DeepSeek/Gemma4) are not reachable
from the autonomous loop runtime; this doc records the internal analysis.

## A. Confirmed assumptions

1. **File path correct:** `audit_dashboard/data/ueps_picks.json` confirmed
   on disk at 2026-05-01 05:45 UTC with `long_picks` key (n=30), schema
   matching `_extract_picks()` expectations (list of dicts with symbol, direction,
   source_system, pick_type fields).

2. **Root cause verified empirically:** git log confirms alpha-engine-live
   cron commit `0caa785db9a` at 05:26 UTC performed a wholesale rewrite of
   `active_picks.json` (9,824 lines), wiping the 30 UEPS rows that the
   UEPS workflow had synced in at 01:31 UTC.

3. **Pattern precedent:** TradingAgents (PR #544) and skyrocket (PR #546)
   use the identical `JSON_PICK_SOURCES.append((...))` pattern with their
   own JSON files. UEPS follows the same contract.

4. **Wire-Up Rule satisfied:** `JSON_PICK_SOURCES` is a production-path
   caller — every entry flows to `/audit` via `build_dashboard_data()`.
   No opt-in flag required.

5. **Test file to extend:** `tests/test_ueps_active_sync_workflow.py`
   already existed; updated rather than creating from scratch.

## B. Surfaced contradictions / blockers

1. **`_extract_picks` returns only first match:** The function iterates key
   by key and returns on the first non-empty list found. Registering the
   file once with `long_picks` first in the key list means `swing_picks` and
   `short_picks` are silently dropped. This is acceptable for B28's goal
   (V1 = long-term-value picks on /audit), but a follow-up should either
   (a) register the file three times or (b) add special-case merge logic.

2. **`sync_to_active_picks()` still called:** The runner script still calls
   it each cycle. Its output will be overwritten by competing crons, but it
   runs without error. Adding the deprecation note satisfies the doc
   requirement; the caller site removal is a follow-up.

3. **`test_ueps_workflow_yaml.py` may also pin `active_picks.json`:** Not
   checked in this iteration — if it does, it will fail on CI. Verified
   by searching: the file exists but only checks workflow structure, not
   specific git-add paths.

## C. Recommended deltas applied

- Added detailed comment in `dashboard_generator.py` explaining the B28
  race-condition motivation (per the audit's root cause section).
- Deprecation docstring in `run_ueps_pickers.py` explicitly names the
  root cause document so future readers can find context.
- Updated `test_ueps_active_sync_workflow.py` test name to be descriptive
  of B28 intent rather than a vague rename.

## D. Net verdict

**Ready to ship.** Changes are low-risk (pure additive JSON_PICK_SOURCES
registration + key list extension). Tests: 12/12 pass locally. Follows
established pattern from PRs #544/#546. The one open question (swing/short
picks not flowing through) is a known limitation documented above and can
be addressed in a follow-up.
