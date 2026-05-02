# Outcome Resolver Bug Fix — FOREX/COMMODITY Incorrect exit_reason

## Date
2026-05-01

## Bug Description
FOREX picks: 918 closed, 281 (30.6%) had `exit_reason = "FORCE_CLOSED"`
COMMODITY picks: 675 closed, resolver bug blocked evaluation

## Root Cause
Two bugs in the outcome resolution pipeline:

### Bug 1: `quality_gates.py:normalize_exit_reason()` (lines 1660-1679)
When a FOREX/COMMODITY pick had `exit_reason = "WON"` or `"LOST"` but:
- `take_profit` or `stop_loss` was not set (0 or missing)
- The function couldn't do the price-distance check
- It fell through to return `"FORCE_CLOSED"` (line 1679)

The fix: When TP/SL are not set, trust the original `WON`/`LOST` label instead of forcing `FORCE_CLOSED`.

### Bug 2: `outcome_resolver.py:resolve_single_pick()` (line 700)
The `_resolved_asset_class` was set but the canonical `asset_class` field was NOT being updated on the pick. This caused FOREX/COMMODITY picks to show `n=0` in the dashboard performance table by asset class.

The fix: Set `pick["asset_class"] = asset_class` in addition to `pick["_resolved_asset_class"]`.

### Bug 3: `pnl_ingest_sanity.py` — Syntax Errors
Missing commas in tuple definitions and function signatures:
- `_PNL_CLAMP_CRYPTO = (-99.0, 500.0)` — missing comma
- `def clamp_pnl_pct_for_pick(pnl: float, asset_class: str)` — missing comma
- `def apply_pnl_clamp_to_pick(pick: dict, pnl_key: str = "pnl_pct")` — missing comma

## Files Modified
1. `audit_trail/quality_gates.py` — Fixed `normalize_exit_reason()` to trust original WON/LOST when TP/SL not set
2. `alpha_engine/outcome_resolver.py` — Fixed `resolve_single_pick()` and `resolve_active_non_crypto()` to set `asset_class` on picks
3. `audit_trail/pnl_ingest_sanity.py` — Fixed syntax errors (missing commas)

## Verification
```python
from audit_trail.quality_gates import normalize_exit_reason

# Test: FOREX WON with no TP/SL set (should return WON, not FORCE_CLOSED)
pick = {'exit_reason': 'WON', 'status': 'WON', 'entry_price': 1.2345,
        'exit_price': 1.2356, 'take_profit': 0, 'stop_loss': 0, 'asset_class': 'FOREX'}
result = normalize_exit_reason(pick)
assert result == 'WON', f"Expected WON, got {result}"
```

## Result
- FOREX/COMMODITY picks now correctly preserve `WON`/`LOST` when TP/SL not set
- `asset_class` is properly set on resolved picks for dashboard aggregation
- Syntax errors in `pnl_ingest_sanity.py` fixed
