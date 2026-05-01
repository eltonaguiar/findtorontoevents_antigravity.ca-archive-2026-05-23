# B28 — Self-review (autonomous loop, 2026-05-01)

External AI feedback unavailable in this session context (FreeBuff/Codebuff/OpenCode
not accessible from the autonomous loop). This document records the loop's own
analysis per §5's checklist format.

## A. Confirmed assumptions

1. **File paths correct.** `audit_trail/dashboard_generator.py` at line 3910 is the
   last `JSON_PICK_SOURCES.append(...)` call. Appending after it is the natural
   extension point — same pattern as tradingagents (line 3895) and skyrocket_detector
   (line 3910).

2. **`_extract_picks()` does NOT yet handle `long_picks`.**
   The function at line 6752 checks: `consensus_picks`, `activePicks`, `active_picks`,
   `open_picks`, `picks`, `forward_picks`, `open_trades`, `trades`, `top`, `winners`,
   `super_signals`, `signals`, `predictions`, `forward_signals`, `closedPicks`,
   `closed_picks`, `trades`. The key `long_picks` is NOT in this list.
   `audit_dashboard/data/ueps_picks.json` top-level structure is:
   `{ generated_at, universe_size, filtered_universe_size, long_picks: [30 items],
      swing_picks, short_picks, summary }`.
   Without adding `long_picks` to the key list, every UEPS registration would
   extract 0 picks. Adding `swing_picks` as well is prudent.

3. **Wire-Up Rule satisfied.** `JSON_PICK_SOURCES` is the production caller — picks
   registered here flow through `calculate_smart_score` and `passes_active_gate`
   on every dashboard rebuild. This is explicit wiring, not opt-in.

4. **Race condition root cause.** `alpha_engine/data/active_picks.json` is written
   by multiple crons (alpha-engine-live.yml, copy-trader-intelligence.yml). PR #547's
   `sync_to_active_picks()` inserts rows but competing crons fully overwrite the file,
   erasing the inserted rows within ~4h. The fix is to stop treating active_picks.json
   as the UEPS persistence layer and register the dedicated `ueps_picks.json` instead.

5. **Workflow change.** The UEPS workflow currently `git add`s both
   `audit_dashboard/data/ueps_picks.json` AND `alpha_engine/data/active_picks.json`.
   After B28, active_picks.json no longer needs to be touched by the UEPS workflow.
   The git-add line should drop `alpha_engine/data/active_picks.json`.

## B. Surfaced contradictions / blockers

- `sync_to_active_picks()` in `tools/run_ueps_pickers.py` is called at line 237.
  After B28 the call is harmless (it writes to active_picks.json which other crons
  overwrite anyway), but it's misleading. The doc says to "deprecate (leave running
  for now, harmless when overwritten)". I'll add a comment but leave the call in
  place — removing it is a follow-up cleanup.

- `ueps_picks.json` also contains `swing_picks` and `short_picks`. B28 should
  register only `long_picks` since the UEPS strategy is long-term value. If we
  included `swing_picks`, we'd mis-classify medium-term UEPS picks. Keep the
  source registration for `long_picks` only; if swing_picks need separate wiring,
  that's a future item.

## C. Recommended deltas

- Add `"long_picks"` to `_extract_picks()` key list (before `"swing_picks"` if we
  add that later; after `"picks"` alphabetically is fine).
- Drop `alpha_engine/data/active_picks.json` from the UEPS workflow git-add.
- New test: `tests/test_ueps_dashboard_wireup.py` asserting the JSON_PICK_SOURCES
  entry exists and `_extract_picks()` returns 30 picks from a fixture matching
  the real ueps_picks.json schema.

## D. Net verdict

**Ready to ship.** ~25 lines total across 3 files + 1 new test file. No behavioral
risk — purely additive source registration. The `active_picks.json` git-add removal
is safe: it only stops a write that was being overwritten anyway within 4h.
