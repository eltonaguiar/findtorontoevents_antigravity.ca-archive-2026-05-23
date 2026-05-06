# Forward WR Backfill Fix (2026-05-08)

**Date:** 2026-05-08
**Files:** `audit_trail/backfill_forward_wr.py` (new), `audit_trail/data/universal_resolved_picks.json` (annotated), `audit_trail/data/forward_stats.json` (updated)

## Problem

The forward tracker was broken — `universal_resolved_picks.json` had **4,514 / 5,000 picks (90.3%)** missing `forward_wr` and all 5,000 missing `strat_fwd_wr`. These fields are required by quality gates to score active picks; their absence means strategies cannot be properly evaluated against forward-track performance.

Root cause: `stamp_pick_quality.py` stamps `strat_fwd_wr` on `active_picks.json`, but `universal_resolved_picks.json` is populated separately with no backfill step to annotate resolved picks with their strategy's forward win rate.

## Fix

Created `audit_trail/backfill_forward_wr.py` which:
1. Loads all 7,801 closed picks from `alpha_engine/data/closed_picks.json`
2. Computes **Laplace-smoothed** per-strategy win rate: `(wins + 1) / (total + 2)` — alpha=1 to handle low-count strategies without them snapping to 0% or 100%
3. Walks `universal_resolved_picks.json` — annotates missing `forward_wr` (preserving existing values) and stamps `strat_fwd_wr`, `strat_fwd_trades`, `strat_fwd_avg_pnl` on all 5,000 picks
4. Updates `audit_trail/data/forward_stats.json` as the canonical cache for `dashboard_generator.py`

## Results

```
forward_wr   before: 486/5000  → after: 587/5000  (newly annotated: 101)
strat_fwd_wr before: 0/5000    → after: 5000/5000 (updated: 105 strategies)
forward_stats.json updated (178 strategies)
```

Top strategies by smoothed forward WR:
- `cftc_cot_commercial_signal`: 89.1% WR (62 trades, raw 90.3%)
- `cot_positioning`: 87.8% WR (72 trades, raw 88.9%)
- `ml_enhanced_DYDXUSDT_15m_D_ensemble_stack`: 93.9% WR (31 trades)

The 101 newly annotated picks had `forward_wr=null` but their strategy had ≥10 closed trades — these are the ones the forward tracker was previously missing. The 4,413 remaining picks with no `forward_wr` have strategies absent from closed_picks.json (no history yet) — they're correctly left null.

## Running the script

```bash
# Annotate in place
python audit_trail/backfill_forward_wr.py

# Dry run (print only, no writes)
python audit_trail/backfill_forward_wr.py --dry

# Target a specific file
python audit_trail/backfill_forward_wr.py --target /path/to/picks.json
```

## Integration into pipeline

To wire this into the audit-dashboard.yml workflow (so it runs every hour alongside the dashboard generator):

Add before `audit_trail/dashboard_generator.py`:
```yaml
- name: Backfill forward WR
  run: python audit_trail/backfill_forward_wr.py
```

This ensures `universal_resolved_picks.json` is always fresh before the dashboard reads `strat_fwd_wr` from it.