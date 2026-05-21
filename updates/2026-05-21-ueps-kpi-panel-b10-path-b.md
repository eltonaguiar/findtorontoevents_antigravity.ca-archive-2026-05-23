# UEPS KPI Panel — B10 Path B (sidecar unrealized PnL)

**Date:** 2026-05-21  
**Queue item:** B10 (REMAINING_ACTION_ITEMS_2026_04_30.md)  
**Path taken:** Path B — relax Gate 2, implement KPI panel using sidecar unrealized PnL  
**Branch:** feat/ueps-kpi-panel-path-b-2026-04-30  

## Why Path B

B10 had two gates before the UEPS KPI panel could be built:
- Gate 1 (bypass flag) — ✅ resolved 2026-05-16
- Gate 2 (≥10 UEPS closed picks) — ARCH-BLOCKED: UEPS picks regenerate each cron run and never accumulate in `recent_closed`

Path A (wire into outcome_resolver) is architectural scope. Path C needs operator gate-lift. Path B (relax Gate 2, use sidecar unrealized PnL) is self-contained and ships the panel immediately.

## What changed

### `audit_trail/dashboard_generator.py`

Added `_build_ueps_kpi(active_raw_picks)` (after `_build_slippage_validation`):
- Filters `active_raw` to picks where `source_system.startswith("ueps")`
- Computes `n_active`, `avg_unrealized_pnl_pct`, `avg_confidence`, `avg_antigravity_score`
- Per-strategy breakdown: n, avg_pnl_pct, avg_confidence, avg_antigravity_score
- Graceful empty-state when n=0
- `basis: "sidecar_unrealized"` label so dashboard can display the caveat
- Fail-open: returns empty-state dict on any exception

Injected into payload as `picks.ueps_kpi` after the main payload dict is built (reads `active_raw` which is populated by that point).

### `audit_dashboard/template.html`

Added `#ueps-kpi-panel` div inside `#tab-ueps`, before the sub-tabs. Includes inline JS IIFE that:
- Reads `window.DASHBOARD_DATA.picks.ueps_kpi`
- Renders a 4-stat KPI grid (n active, avg unrealized PnL, avg confidence, avg antigravity score)
- Renders per-strategy table
- Listens to `dashboard-data-loaded` event for async data arrival
- Falls back to 3s timeout for edge cases
- Graceful empty-state when n=0

### `tests/test_ueps_kpi_panel.py` (new)

14 tests across 4 classes:
- `TestBuildUepsKpiEmptyState`: None/empty/no-UEPS-picks cases
- `TestBuildUepsKpiAggregation`: correct averages, basis label, note
- `TestBuildUepsKpiByStrategy`: grouping, missing field handling
- `TestBuildUepsKpiFailOpen`: malformed picks skipped, missing pnl fields, ueps prefix variants

All 14 pass.

## Acceptance criteria (from B10)

- `audit_trail/dashboard_generator.py` — ✅ `picks.ueps_kpi` payload section added
- `audit_dashboard/template.html` — ✅ "UEPS Strategy Performance" KPI panel rendered
- Tests: ✅ pytest 14/14 pass for aggregation + fail-open

## Caveat on data

Current state: 22 UEPS active picks, 0 closed. All picks are ≤4h old (just generated). PnL ≈ 0%. The panel shows "sidecar unrealized" badge so users understand these are live positions, not resolved trades. Once UEPS picks close (via Path A wiring or natural TP/SL), the panel will reflect actual realized outcomes. The graceful empty-state handles n=0 cleanly.

## Wire-Up Rule

`_build_ueps_kpi` is called from the production `build_payload()` function in `dashboard_generator.py` — it is wired to the production pick-generation path. The dashboard renders `picks.ueps_kpi` via client JS. No opt-in sidecar flag needed.
