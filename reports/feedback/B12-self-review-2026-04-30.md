# B12 Multi-AI Feedback — Self-Review (autonomous loop, 2026-05-01)

## A. Confirmed assumptions

1. `JSON_PICK_SOURCES` in `audit_trail/dashboard_generator.py` is the canonical
   registry of all source files. Scanning it covers every source the dashboard
   reads from — correct hook point.

2. The watchdog should NOT import the full dashboard_generator at module level
   (14k lines, expensive). Instead it imports `JSON_PICK_SOURCES` lazily inside
   `scan_sources()` — acceptable tradeoff.

3. `_count_picks()` must handle all the key variants `_extract_picks()` handles
   (picks, active_picks, activePicks, signals, etc.) to give accurate counts.

4. State file (`reports/source_liveness_state.json`) tracks previous row counts
   for delta computation. Not git-tracked (transient). Correct.

5. **Wire-Up Rule: standalone tool**, not a production gate change. Output is a
   warn-only artifact. No scoring/filtering impact.

## B. Surfaced contradictions / blockers

1. **mtime_h can be None** (file missing) — caused a TypeError in the warn
   message format string. Fixed before commit.

2. **Test isolation**: tests must monkeypatch `mod.ROOT` to avoid reading the
   real `alpha_engine/data/` tree in CI. Implemented via `_patched_scan()`.

3. **Optional CI workflow**: B12 spec mentions "optional CI workflow". The
   watchdog is a standalone script; a workflow YAML is a follow-up.

## C. Recommended deltas

- Format None mtime as "MISSING" in warn message (fixed)
- Tests use monkeypatch for ROOT isolation (implemented)

## D. Net verdict

**Ready to ship.** 12/12 tests pass. Warn-only; no production behavior changes.
Unlocks B13 (per-class HMM regime detection) and is a soft prereq for B16
(forward-edge audit artifact reliability).
