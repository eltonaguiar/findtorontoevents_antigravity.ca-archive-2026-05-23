# B13 — Per-class HMM Regime Filter Sidecar

**Date:** 2026-05-09  
**Branch:** `feat/b13-per-class-regime-filter-2026-05-09`  
**Prereqs satisfied:** B5 (merged #843 2026-05-06), B12 (merged #581 2026-05-01); 7-day soak expired 2026-05-08 21:20 UTC  
**Risk:** HIGH — changes pick-gating path; fully mitigated by default-OFF flags  

## What ships

### `alpha_engine/risk/regime_filter.py` (new, ~120 LOC)

Per-asset-class regime filter sidecar. Reads `alpha_engine/data/regime_report.json`
and applies an allow-matrix keyed on `(asset_class, regime, direction)`.

**Default behavior at merge: zero production impact.**

- `REGIME_FILTER_ENABLED=0` (default) → sidecar is a no-op.
- `REGIME_FILTER_LOG_ONLY=1` (default) → first enable is shadow-only (logs
  blocks, never returns False).
- `REGIME_FILTER_CRYPTO_ENABLED=1` (default for CRYPTO when master ON) → only
  CRYPTO filtering is active when master is flipped ON.
- All non-CRYPTO classes are permissive stubs (all-True matrix rows) until
  per-class regime enrichment ships in a follow-up item.

**CRYPTO allow-matrix:**

| Regime | LONG | SHORT |
|--------|------|-------|
| BULL   | ✅   | ❌ blocked |
| BEAR   | ❌ blocked | ✅ |
| CHOPPY | ✅   | ✅ |
| RANGING | ✅  | ✅ |
| NEUTRAL | ✅  | ✅ |

### `audit_trail/quality_gates.py` (hook added after line 4099)

10-line try/except block calling `passes_regime_filter(pick)` immediately after
the existing `_crypto_short_gate_block_reason` check. ImportError is caught
silently (no-op), so the hook is safe if the sidecar file is temporarily absent.

### `tests/test_regime_filter_sidecar.py` (new, 14 tests)

Covers: default-off, per-class flag off, log-only shadow, BULL/BEAR/CHOPPY
matrix, SELL→SHORT normalization, missing-file default, permissive stubs for
FOREX/EQUITY/unknown class.

### `tests/test_quality_gates.py` (2 regression tests added)

`TestB13RegimeFilterHookRegression` — confirms ImportError is caught silently
and that default-OFF (REGIME_FILTER_ENABLED=0) causes no behavior change.

## Wire-Up Rule compliance

`passes_active_gate` (in `quality_gates.py`) is called from:
- `audit_trail/dashboard_generator.py` (production visibility gate)
- `audit_trail/integrate_quality_gates.py` (direct pick-generation flow)

The new `passes_regime_filter` call lives inside `passes_active_gate` →
Wire-Up Rule criterion 1 satisfied (wired to production pick/score path).

## Activation instructions (operator)

1. **14-day shadow run (recommended first step):**
   ```
   REGIME_FILTER_ENABLED=1
   REGIME_FILTER_LOG_ONLY=1   # logs blocks, never actually blocks
   ```
2. **Flip to active blocking (after shadow validates no false positives):**
   ```
   REGIME_FILTER_ENABLED=1
   REGIME_FILTER_LOG_ONLY=0
   REGIME_FILTER_CRYPTO_ENABLED=1
   ```
3. **Per-class enrichment follow-up:** add per-class regime keys to
   `regime_report.json` and set `_ALLOW_MATRIX` for FOREX/EQUITY/COMMODITY
   based on empirical regime-vs-WR correlation data.

## Test results

- `tests/test_regime_filter_sidecar.py`: **14/14 PASSED**
- `tests/test_quality_gates.py` B13 subset: **2/2 PASSED** (56/57 total;
  pre-existing failure `test_smart_gate_uses_strategy_score_overrides_for_proven_non_crypto`
  is unrelated to B13 and present on main before this branch)

## References

- `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` §6.5 B13
- `reports/feedback/B13-claude-sonnet-self-review-2026-05-06.md`
- `reports/feedback/B13-explore-agent-2026-05-07.md`
