# Asset-Class × Timeframe Lane Grid (B2)

**Date:** 2026-05-01  
**PR branch:** `feat/asset-class-tf-grid-2026-04-30`  
**Risk:** LOW — additive panel, no behavior change to picks or scoring

## What ships

A "Active Picks by Lane" panel on /audit showing a 6×4 grid:
- **Rows:** CRYPTO, EQUITY, FOREX, BOND, ETF, COMMODITY
- **Columns:** Scalp, Intraday, Swing, Position
- **Cells:** count of active picks in that (asset class, timeframe) cell
- **Empty cell:** shows "⚠" with tooltip "Empty lane: X × Y has no active picks"
- **Badge:** top-right of panel shows total empty lane count

## Color coding

| Count | Colour |
|---|---|
| 0 | Red (empty lane warning) |
| 1 | Blue/indigo |
| 2–4 | Yellow |
| 5+ | Green |

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | New `_build_asset_class_timeframe_grid()` + inject into payload |
| `audit_dashboard/template.html` | New `#ac-tf-grid-section` panel + `renderAcTfGrid()` call in init |
| `audit_dashboard/dashboard_enhancements.js` | New `renderAcTfGrid()` function |
| `tests/test_asset_class_timeframe_grid.py` | 10 new tests (all pass) |

## Acceptance criteria

- All 6 canonical asset classes appear as rows ✅
- All 4 canonical timeframes appear as columns ✅
- Empty cells show ⚠ icon with tooltip ✅
- 10 unit tests pass ✅
- Playwright snapshot: added to follow-up B3 PR (B3 depends on B2 and validates empty-lane alert behavior)
