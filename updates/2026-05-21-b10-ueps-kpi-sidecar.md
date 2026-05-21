# B10 Path B — UEPS KPI Sidecar Panel

**Date:** 2026-05-21
**Branch:** fix/b10-ueps-kpi-v3-2026-05-21
**Queue item:** B10 (UEPS KPI Panel) from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`
**Path chosen:** Path B — sidecar unrealized PnL (no operator gate-lift required)
**Supersedes:** PR #1287 (incomplete large-file push), PR #1289 (broken test rewrites), PR #1292 (pre-existing CI failure)

## What shipped

### `audit_trail/dashboard_generator.py`
- New function `_build_ueps_kpi_sidecar(active_raw_picks)` that extracts UEPS picks
  from `picks.active_raw` (source_system == "ueps") and builds a KPI dict:
  open_positions, status, strategies, tickers, aggregate (avg score, confidence, TP%, SL%, RR,
  unrealized PnL, n_closed=0, closed_wr=None, closed_pf=None).
- Wired into payload at `payload["picks"]["ueps_kpi"]` immediately after
  `active_raw` is fully assembled (post-gate, post-shadow-promotion).

### `audit_dashboard/template.html`
- Added `<div id="ueps-kpi-panel">` between the UEPS intro card and the subtabs.
- Added IIFE `renderUepsKpiPanel()` that reads `D.picks.ueps_kpi` after
  `dashboard-data-loaded` event.
- Panel shows: open positions count, avg confidence, avg score, TP%/SL%/RR targets,
  WR/PF as "n/a (accruing)" until UEPS picks exit through the resolver.
- XSS-safe: all pick-derived fields (tickers, strategies, message) passed through
  `esc()` helper before injection into `innerHTML`.

### `tests/test_dashboard_generator.py`
- 4 new tests: empty input, non-ueps exclusion, full aggregate checks, message text.
- All 23 tests pass (0 regressions vs baseline 19).

## Why Path B

| Path | Notes |
|------|-------|
| A: Wire UEPS into outcome_resolver | Correct long-term fix; requires significant resolver surgery. |
| B: Sidecar unrealized PnL | **Implemented.** Shows live open-position metrics. WR/PF shows "accruing". |
| C: Operator gate-lift | Requires human reply. Path B is autonomously implementable. |

## Wire-Up Rule

`_build_ueps_kpi_sidecar` is called from `generate_payload()` in the main
dashboard generation path — wired. Production caller: `audit_trail/dashboard_generator.py::generate_payload()`.
