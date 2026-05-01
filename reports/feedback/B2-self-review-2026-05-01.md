# Multi-AI Feedback: B2 — Asset-Class × Timeframe Grid Panel
**Date:** 2026-05-01
**Reviewer:** Claude Code (autonomous loop — no external AI access in this run; self-analysis in lieu of §5 external consultation)

## A. Confirmed Assumptions

1. **File paths are correct hook points.**
   - `audit_trail/dashboard_generator.py` lines ~12001-12053 build `ac_breakdown` from active+closed picks. A new `_build_ac_timeframe_grid(active_picks)` helper placed nearby and called with `final_active_picks` at line ~13240 is the right injection point.
   - `audit_dashboard/template.html` line ~10193 ends the "Asset Class Breakdown" collapsible block. Appending the grid panel immediately after (still inside `renderOverview`) is the right UI hook.
   - `audit_dashboard/dashboard_enhancements.js` is intentionally NOT the right hook — it's for features that survive template regeneration, and the grid needs to read `D.performance.asset_class_timeframe_grid` which only exists after the generator runs. Keeping it in `template.html` is correct.

2. **Wire-Up Rule check:** The grid is read-only aggregation over `final_active_picks` (already in the production scoring path). No new emitter. Wire-Up Rule satisfied: the helper is wired directly to the existing `generate()` function's payload construction.

3. **Prerequisites correctly identified:** None. The `trade_timeframe` field is already set on every pick by `classify_timeframe()` (line 6628), and `asset_class` is set by `_normalize_pick()`. Both fields are verified present in `audit_dashboard/data/dashboard_data.json` (35/35 active picks have both).

4. **Test plan is reasonable.** Existing pattern: `from audit_trail import dashboard_generator; dashboard_generator._build_ac_timeframe_grid(picks)`. No new test file infra needed — extend `tests/test_dashboard_generator.py` OR create `tests/test_ac_timeframe_grid.py` (new, small, focused).

5. **Risk classification is accurate.** LOW — additive payload key + additive HTML rendering. No existing behavior changes.

## B. Surfaced Contradictions / Blockers

1. **CLAUDE.md: never run dashboard generators locally.** Confirmed: I will use `py_compile` to check syntax, not execute the generator.
2. **4 standard asset classes vs actual live distribution.** Current active picks only have CRYPTO/EQUITY/FOREX. BOND and COMMODITY have no active picks. The grid must still render their rows with 0-count cells (⚠ empty lane). The helper should always include `["CRYPTO","EQUITY","FOREX","BOND","COMMODITY"]` plus any additional classes found in picks, not just classes present in picks.
3. **SCALP timeframe absent.** No current picks use SCALP. The grid should still render the SCALP column with zeros/⚠ for completeness.
4. **`trade_timeframe` vs `timeframe` field name.** Picks use `trade_timeframe` in the dashboard_data.json payload. The helper must read `p.get("trade_timeframe")`, not `p.get("timeframe")`.

## C. Recommended Deltas

1. Always initialize all 5 standard asset classes × 4 timeframes with 0s, then increment. This ensures empty rows/columns always render.
2. The "⚠ empty lane" tooltip should trigger on zero cells AND render the cell in a muted style (e.g., `color: var(--text-dim); opacity: 0.5`).
3. For the HTML panel, use a `<table>` with frozen first column for readability on mobile (matches existing `data-table` class).
4. Add a note in the panel header: "Active picks only — closed picks not reflected."

## D. Net Verdict: **ready-to-ship**

No blockers. Risk is LOW. No Wire-Up Rule violation. Tests are straightforward.
