# T2.2: Cross-Asset Correlation Dashboard Panel (B15)

**Date:** 2026-05-08
**Branch:** `audit-loop3-ship-plan-2026-05-08`
**Spec:** B15 cross-asset correlation monitor, promoted from CI quality gate to live dashboard panel.

## What Changed

### 1. `audit_trail/cross_asset_correlation.py` — Enhanced B15 engine

Added two new functions to `build_correlation_report()` for strategy-level correlation analysis:

- **`build_strategy_daily_pnl_series()`** — Builds `{strategy|ASSET_CLASS: {date: mean_pnl_pct}}` daily PnL series for top strategies across asset classes. Uses the same 30d window as the class-level analysis.
- **`compute_strategy_correlations()`** — Computes pairwise Pearson correlations between the top 15 strategies (by trade count) across all asset classes. Flags pairs with `|r| > 0.6` as `high_correlation: true`. Adds `cross_asset: true/false` field to distinguish same-class vs cross-class pairs.

Output fields added to the report JSON:
- `strategy_pairs`: Array of `{strategy_a, class_a, strategy_b, class_b, r, n_obs, high_correlation, cross_asset, ...}` sorted by |r| descending.
- Strategy-level flags added to the `flags` array with `STRATEGY_HIGH_CORR:` prefix.

### 2. `audit_trail/dashboard_generator.py` — Payload wiring

Added `_cross_asset_correlation_summary()` function (lines ~1792-1837):
- Imports `build_correlation_report` from `audit_trail.cross_asset_correlation` with graceful fallback if unavailable.
- Caches the report JSON at `reports/cross_asset_correlation_latest.json` for 90 minutes.
- On cache miss, computes fresh from `audit_dashboard/data/dashboard_data.json`.
- All paths have try/except with `return {}` fallback — non-fatal to dashboard generation.
- Wired into payload dict as `"cross_asset_correlation"` key alongside `"research_reports"`.

### 3. `audit_dashboard/template.html` — Dashboard panel

Added B15 cross-asset correlation panel (HTML + JS) between the walkforward-by-class card and the Tier-2 hero section:
- **Heatmap table** — Class-level correlation matrix with color-coded cells: red (`|r| ≥ 0.6`), orange (`≥ 0.4`), blue (`≥ 0.2`), grey (`< 0.2`). Warning icon for high-correlation pairs.
- **Flag strip** — When high correlations exist, shows a warning banner with class-level pairs and top-5 cross-asset strategy pairs.
- **Graceful degradation** — Panel is `display:none` by default; only appears when `window.DASHBOARD_DATA.cross_asset_correlation` is present and has data.
- **Dual-listener pattern** — `DOMContentLoaded` + `dashboard-data-loaded` event listeners, matching the existing walkforward-by-class card pattern.

### 4. `tools/_insert_b15_panel.py` — Insertion script (one-time use)

Python script that inserted the B15 panel HTML/JS into `template.html` before the `<!-- TIER-2 PROVEN HERO CARDS` marker. Safe to delete after use.

## Verification

- ✅ All 20 B15 unit tests pass (`tests/test_cross_asset_correlation.py`)
- ✅ `dashboard_generator.py` compiles cleanly (`py_compile`)
- ✅ `datetime` import confirmed in scope (line 28)
- ✅ Panel insertion verified at line 978, before TIER-2 at line 1090
- ✅ Code-reviewed by deepseek — no critical issues found

## Design Decisions

- **90-min cache** — The `dashboard_data.json` is ~18MB; recomputing correlation on every dashboard generation would be expensive. The cache keeps it to once every 90 minutes.
- **Pure-Python Pearson** — Avoids numpy dependency in the correlation module (numpy caused CI failures in other pipeline scripts).
- **Top-15 strategies** — Strategy-level pairwise correlation is O(n²); limiting to 15 strategies keeps it at 105 pairs max.
- **`var` style** — JS uses `var` (not `let`/`const`) to match the existing template's style consistently.

## Related

- B15 original spec: CI quality gate in `audit_trail/quality_gates.py`
- Output artifact: `reports/cross_asset_correlation_latest.json`
- Existing usage: `audit_trail/hf_risk_management.py` (correlation_monitor)
