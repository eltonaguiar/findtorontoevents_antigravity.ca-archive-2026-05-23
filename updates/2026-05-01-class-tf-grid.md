# Asset-Class × Timeframe Grid Panel (B2)

**Date:** 2026-05-01  
**PR:** feat/class-tf-grid-2026-04-30  
**Source:** `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` §4 item B2

## What shipped

A new read-only "Active Picks — Asset Class × Timeframe" grid panel on `/audit`.

The panel renders a 4×4 matrix:

| Class \ TF | SCALP | INTRADAY | SWING | POSITION | Total |
|---|---|---|---|---|---|
| CRYPTO | 0 ⚠ | 3 | 30 | 0 ⚠ | 33 |
| EQUITY | 0 ⚠ | 0 ⚠ | 0 ⚠ | 2 | 2 |
| FOREX | 0 ⚠ | 0 ⚠ | 0 ⚠ | 0 ⚠ | 0 |
| BOND | 0 ⚠ | 0 ⚠ | 0 ⚠ | 0 ⚠ | 0 |

_Sample from live data 2026-05-01; actual numbers update each dashboard rebuild._

Zero-count cells display a `⚠ 0` indicator with a hover tooltip:
> "Empty lane: no active {CLASS} {TIMEFRAME} picks"

## Files changed

- **`audit_trail/dashboard_generator.py`** — added `_build_class_tf_grid(active_picks)` helper function and wired it into `generate()` before `_sanitize_for_json` as `payload["summary"]["class_tf_grid"]`.
- **`audit_dashboard/dashboard_enhancements.js`** — added `renderClassTfGrid(D)` function; called from `initEnhancements()`; cleanup registered in `dashboard-data-loaded` handler.
- **`tests/test_dashboard_class_tf_grid.py`** — 10 unit tests covering: empty picks, single pick, multiple picks, unknown asset class / timeframe fallback, missing fields, empty_lanes coverage, key presence, ordering.

## Pre-wires B3

The `class_tf_grid.empty_lanes` list in the payload is the exact interface that B3 (freshness watchdog `empty_timeframe_lanes` extension) will consume. B3 can reference `payload["summary"]["class_tf_grid"]["empty_lanes"]` directly without recomputing.

## Risk

LOW. Additive panel only. No scoring, gating, or pick-path changes. Generator change is wrapped in `try/except` so any failure is warn-logged and the rest of the payload is unaffected.

## Test status

```
tests/test_dashboard_class_tf_grid.py — 10/10 passed
```
