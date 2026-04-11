# Investigation: cta_golden_cross_200

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 0.0% (n=99)
- Backtest WR: NONE in audit row
- Drift: n/a
- Avg PnL: negative
- Sharpe: not recorded
- Currently open picks: 266
- Source system: cta_golden_cross_200 (classic 50/200 SMA crossover trend-follow)
- Asset class: equity

266 open / 99 closed = ~2.7x open-to-closed ratio. Combined with 0/99 WR this is the "slow horizon, slow resolution" pattern typical of a 200-SMA trend strategy where trades take weeks/months to close.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='cta_golden_cross_200' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation — which equity universe is fed in?
- [ ] Check inverse — death cross variant, but n=99 is too small to commit
- [ ] Check regime conditioning — 50/200 golden cross historically edge-positive in long bull markets only
- [ ] Check source-system split
- [ ] **Critical:** n=99 is small. Verify that the closes are real (not just force-closed at a cutoff or mark-to-market snapshots). For a 200-SMA strategy, only 99 closes may mean the strategy has barely had time to resolve.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS — premature at n=99
- Option B: symbol filter
- Option C: inverse strategy — defer until n >= 200
- Option D: regime gate — pre-authorized natural fit (trend-follow only in uptrend)
- Option E (bespoke): hold status; this is the weakest-evidence strategy in the batch

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='cta_golden_cross_200' AND status='OPEN'
ORDER BY opened_at DESC;
```

Expected 266 rows. Sample 20 oldest to confirm they are real trend positions.

## Notes

- This strategy should probably get the LEAST aggressive action of the 8. n=99 is below the usual min-trades threshold (see `mutation_analysis.py` default `--min-trades 5` but practice for kill is typically n >= 100+).
- The 266 open picks represent future resolution that will change this number substantially. Re-audit after n passes 200.
