# B2 Self-Review — Asset-Class × Timeframe Grid Panel
**Date:** 2026-05-01  
**Reviewer:** Autonomous loop (self-analysis, no external AI available in session)  
**Item:** B2 — Asset-Class × TF grid panel (from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`)

---

## A. Confirmed Assumptions

1. **Hook point: `audit_trail/dashboard_generator.py`**  
   JSON_PICK_SOURCES loop at line ~6921 produces `picks.active_raw`. We can aggregate `(asset_class, timeframe)` counts from `active_raw` picks at the point where payload is assembled (search for `"active_raw"` key assignment). This is correct — no behaviour change, purely additive payload field.

2. **Hook point: `audit_dashboard/template.html`**  
   Template is the canonical file (CLAUDE.md: "Edit template.html NOT index.html"). A new `<div>` section can be added near the existing per-class performance tables. The dashboard_generator's `generated_at` guard ensures only fresh data triggers re-render.

3. **Hook point: `audit_dashboard/dashboard_enhancements.js`**  
   This file contains progressive-enhancement JS executed after the main dashboard loads. A new function `renderAssetClassTFGrid()` should be added here, reading `window.DASHBOARD_PAYLOAD.picks.asset_class_tf_grid` (the new field).

4. **Wire-Up Rule compliance:** The aggregation function reads existing `active_raw` picks — it has a production caller (the dashboard payload assembly), so it is NOT opt-in. The rule is satisfied.

5. **Prereqs:** None required. The timeframe field is already on active picks (PR #545 added LONG_TERM classifiers; earlier PRs added SCALP/INTRADAY/SWING/POSITION from TF classifier). Confirmed by sampling active picks.

## B. Surfaced Contradictions / Blockers

1. **Timeframe field sparseness:** Active picks don't uniformly carry a `timeframe` field. Active raw picks from some sources have `timeframe=None` or missing. The grid should bucket unknown/missing timeframes as `"UNKNOWN"` rather than silently dropping them. A row for `UNKNOWN` timeframe makes the sparseness visible (not hidden).

2. **Asset class coverage:** The doc says "4×4 grid (CRYPTO/EQUITY/FOREX/BOND)". However, COMMODITY, ETF, SPORTS, FUTURES also exist in active_raw. The grid should either show ALL classes or show the top 4 + an "Other" rollup. Showing only 4 may hide COMMODITY edge (currently best-performing). Recommendation: show all classes that have ≥1 pick; mark others as implicit "0".

3. **Template.html size:** The file is 4845 lines of hand-coded HTML per CLAUDE.md. Must use `py_compile` check (not run the generator) to verify syntax. The new section must be clearly delimited with comments.

4. **dashboard_enhancements.js may not exist yet or may have a different name.** Need to verify the actual filename before assuming. (Will check before coding.)

## C. Recommended Deltas to the Action-Item Doc

- Show ALL asset classes (not just 4) — use whatever classes appear in active_raw.
- Add `UNKNOWN` bucket for missing timeframe.
- Add an "⚠ 0 active" CSS class to zero-count cells (so empty lane warning is styled, not just tooltip text).
- Timeframe column order: `SCALP → INTRADAY → SWING → POSITION` (shortest to longest holding period).
- Keep the aggregation in a standalone helper function `_compute_asset_class_tf_grid(active_raw_picks)` so it can be unit-tested without importing the whole generator.

## D. Net Verdict

**Ready-to-ship.** Risk is LOW (additive panel). No behaviour change in pick scoring/gating. The two blockers above (timeframe sparseness, asset class coverage) are design decisions, not bugs — handled by implementing with "all classes + UNKNOWN bucket" approach.
