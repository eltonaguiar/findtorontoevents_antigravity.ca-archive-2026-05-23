# resolved_at Pipeline Fix — 2026-05-20

## Bug

**5,293 `quan_engine_scalp` picks had `closed_at` populated but zero had `resolved_at`.**  
The harness reads `resolved_at` to compute pick ages, exit dates, and time-based metrics, so these 5,293 picks were effectively invisible — they appeared as "CLOSED" but with null dates, breaking attribution and performance calculations.

## Root Cause

`alpha_engine/active_picks_sync.py` → `append_to_closed_picks_json()` was the primary writer to `closed_picks.json`. It emitted `closed_at` but never `resolved_at`. Other writers and the dashboard normalizer had no fallback for `resolved_at` when it was missing.

## Fix (3 locations)

### 1. `alpha_engine/active_picks_sync.py` — Primary Writer
**Line ~373**: Added `"resolved_at": t.get("closed_at")` to the entry dict in `append_to_closed_picks_json()`. New picks closed through this pipeline will now carry both `closed_at` and `resolved_at`.

### 2. `audit_trail/dashboard_generator.py` — Normalizer Fallback
**Line ~2253**: Added `pick.get("closed_at")` as a fallback source for `resolved_at` in `_normalize_pick()`. If `resolved_at` is empty but `closed_at` exists, the normalizer copies it over. Defense-in-depth against any future writer that omits `resolved_at`.

### 3. `alpha_engine/data/closed_picks.json` — Historical Backfill
Ran a one-shot backfill script that set `resolved_at = closed_at` for all entries where `resolved_at` was empty. **6,747 total picks backfilled** (broader than just `quan_engine_scalp` — covered all strategies with the same gap).

## Verification

```
Before: quan_engine_scalp: 5,293 picks, 0 have resolved_at
After:  quan_engine_scalp: 5,293 picks, 5,293 have resolved_at ✅
Total closed_picks.json: 6,747 backfilled (was ~0, now 6,747 have resolved_at)
```

## Impact

- **Harness**: `quan_engine_scalp` picks now visible for per-day/per-hour exit analysis
- **AI Leaderboard**: Picks can now be attributed to AI models by resolved date (was previously blocked — all 0-date picks were skipped)
- **Audit Dashboard**: Closed pick tables now show proper exit dates instead of blank
- **Asset Health**: CRYPTO class metrics no longer have a 5,293-row date gap

## Cross-Check

All other writers to `closed_picks.json` were verified:
- `alpha_engine/active_picks_sync.py` → FIXED (this bug)
- `alpha_engine/adaptive_tp_sl.py` → reads only, doesn't write `closed_picks.json`
- `audit_trail/dashboard_generator.py` → FIXED (normalizer fallback added)
- Other consumers read `resolved_at` but don't write it → unaffected
