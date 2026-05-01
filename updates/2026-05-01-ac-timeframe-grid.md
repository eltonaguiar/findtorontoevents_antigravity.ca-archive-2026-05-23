# Active Pick Coverage: Asset-Class × Timeframe Lane Grid (B2)

**Date:** 2026-05-01
**PR branch:** feat/ac-timeframe-grid-2026-04-30
**Queue item:** B2 — Codebuff Commit 4 (Asset-Class × Timeframe grid panel)
**Risk:** LOW (additive payload key + additive UI panel; no behavior changes)

## What shipped

1. **`audit_trail/dashboard_generator.py`** — New `_build_ac_timeframe_grid(active_picks)` helper.
   - Returns `{asset_class: {timeframe: count}}` for all active picks.
   - Always seeds all 5 standard asset classes (CRYPTO, EQUITY, FOREX, BOND, COMMODITY) × 4 standard timeframes (SCALP, INTRADAY, SWING, POSITION) with 0 counts so empty lanes always appear on the grid.
   - Wired into `payload["performance"]["asset_class_timeframe_grid"]` using `final_active_picks`.

2. **`audit_dashboard/template.html`** — New "Active Pick Coverage Lane Grid" collapsible panel in `renderOverview()`.
   - Placed between "Asset Class Breakdown" and "System Leaderboard" sections.
   - Each cell shows active-pick count (clickable drill-link) or ⚠ (muted, with tooltip) for zero-count lanes.
   - Reads `D.performance?.asset_class_timeframe_grid`; gracefully degrades to empty string when data is absent.

3. **`tests/test_ac_timeframe_grid.py`** — 8 pytest unit tests (all passing).

## Acceptance criteria met

- ✅ All 5 standard asset classes and 4 timeframes always rendered (even with 0 picks).
- ✅ Zero cells show ⚠ with `title` tooltip ("No active picks in X × Y lane").
- ✅ Non-zero cells are clickable drill-links filtering the active picks table.
- ✅ Panel is collapsible (consistent with other Overview section panels).
- ✅ No existing behavior changed; purely additive.

## Wire-Up Rule

`_build_ac_timeframe_grid` is called directly inside `generate()` using `final_active_picks`, which is already in the production pick-generation path. Wire-Up Rule satisfied.

## What's next (B3 — Freshness empty_lanes extension)

B3 extends `tools/generate_asset_class_freshness_report.py` to surface `empty_timeframe_lanes`. B2 (this PR) is the prerequisite per the queue. B3 can start immediately after this lands.
