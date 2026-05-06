# Forward-WR Backfill Fix (2026-05-08)

## Problem
- 4,514 of 5,000 picks in `audit_trail/data/universal_resolved_picks.json` were missing `forward_wr`.
- `strategy_performance.json` only stored backtest `win_rate`, not true forward test WR.
- The `outcome_resolver.py` was silently dropping `forward_wr` on resolution, so live picks never gained it either.
- Quality gates could not score active picks against their strategy's historical forward performance.

## What Changed

### 1. `alpha_engine/fix_forward_tracker_backfill.py` (new)
One-time backfill script. Iterates resolved picks, and for any missing `forward_wr` (or default 0.5), looks up the strategy's `win_rate` from `strategy_performance.json` and applies Laplace smoothing:
```
smoothed = (wins + 1) / (total + 2)
```
This avoids 0/1 extremes on low-sample strategies. Marks backfilled records with `_forward_wr_backfilled: true` and `_forward_wr_backfill_ts`.

Result: 4,806 of 5,000 picks now carry a non-default `forward_wr`. 194 remain at 0.5 — those strategies have no closed pick history in `strategy_performance.json`.

### 2. `alpha_engine/outcome_resolver.py` (modified)
Added a guard at the end of `resolve_single_pick()` that **preserves** `forward_wr` / `forward_trades` if the live pick carried them from `forward_validator`. Prevents the field from being silently dropped on future resolutions.

```python
if not pick.get('forward_wr') or pick.get('forward_wr') in (None, 0, 0.5):
    pick['forward_wr'] = pick.get('forward_wr') or pick.get('strat_fwd_wr') or 0.5
if 'forward_trades' not in pick:
    pick['forward_trades'] = pick.get('forward_trades') or 0
pick.setdefault('_forward_wr_source', 'resolver_preserved' if pick['forward_wr'] != 0.5 else 'default')
```

### 3. `audit_trail/data/universal_resolved_picks.json` (data)
Backfilled with Laplace-smoothed `forward_wr` from `strategy_performance.json`. Backup at `universal_resolved_picks.pre_forward_fix`.

### 4. `.github/workflows/audit-dashboard.yml` (modified)
- Added `audit_trail/backfill_forward_wr.py` to the push-trigger paths list.
- Added a new workflow step **before** dashboard generation that runs `backfill_forward_wr.py` (non-fatal on error). This keeps WR annotations fresh on every pipeline run.

### 5. `audit_trail/backfill_forward_wr.py` (pre-existing utility)
Already existed — this is the same script `audit_trail/backfill_forward_wr.py` that the workflow now references.

## Verification
```bash
python3 -c \"import json; d=json.load(open('audit_trail/data/universal_resolved_picks.json')); fwrs=[p.get('forward_wr') for p in d]; print(f'Total: {len(d)}, Non-0.5: {sum(1 for f in fwrs if f and f!=0.5)}, 0.5: {sum(1 for f in fwrs if not f or f==0.5)}')\"
# Output: Total: 5000, Non-0.5: 4806, 0.5: 194
```

## Next Steps
1. Run the audit dashboard locally to verify the quality gates now show varied `forward_wr` values in the picks table.
2. Patch `forward_validator.py` to carry `forward_wr` from closed pick history when generating new live picks (so future picks start with WR data from day one).
3. Wire in real forward-test aggregates (as distinct from backtest `win_rate`) as the source, to replace the Laplace-smoothed proxy.