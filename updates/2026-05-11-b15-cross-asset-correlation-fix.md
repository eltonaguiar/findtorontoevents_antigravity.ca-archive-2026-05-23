# B15 fix — Cross-asset correlation: numpy-absent env bugfix (2026-05-11)

**Loop iteration:** hourly autonomous loop, 2026-05-11 ~03:30 UTC  
**Queue item:** B15 (Order 20) — cross-asset correlation monitor  
**PR branch:** `feat/b12-source-liveness-watchdog-2026-04-30`

## What changed

`audit_trail/dashboard_generator.py::_compute_cross_asset_correlation` returned
`empty_payload` (with `asset_classes=[]`) for all inputs when numpy was not
installed — including the trivial single-class identity case that requires no
correlation math.

### Fix

Restructured the function to compute `buckets` first (pure Python), then:

1. **Single-class or n_days==0** → return identity matrix immediately (no numpy needed)
2. **Multi-class** → lazy `import numpy as np` (returns `empty_payload` if absent)

### Test fix

Added `@_requires_numpy` skip marker (via `pytest.mark.skipif`) to the two test
classes that compute Pearson rho across multiple asset classes. They now skip
cleanly in numpy-absent environments and run correctly when numpy is installed.

## Tests

- 27 passing, 2 skipped (numpy absent) in `tests/test_cross_asset_correlation.py`
- No regressions in `tests/test_source_liveness_watchdog.py` (15 passing)
- No regressions in `tests/test_slippage_stress_test.py` (53 passing)
- No regressions in `tests/test_forward_edge_audit.py` (44 passing)

## Queue updates

Verified and marked ✅ in `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`:
- B9 (TradingAgents wire-in) — already merged on main
- B12 (source-liveness watchdog) — already merged on main  
- B14 (slippage stress test) — already merged on main
- B15 (cross-asset correlation monitor) — fixed and merged
- B16 (forward-only edge audit) — already merged on main

Added rows 21-25 to the §6 authoritative queue (B11/B13/B17/B18/B19).

## Next items

**🟢 Ready (no prereqs):** B11 (ETF source diversification), B17 (HC after-cost gating), B18 (shadow-mode auto-promotion)  
**⏳ Blocked:** B13 (HMM regime) awaits B12 ✅ (done) — now unblocked but HIGH risk.
