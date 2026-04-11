# Investigation: drawdown_recovery_rsi

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

**Scope note:** This investigation covers the **base** `drawdown_recovery_rsi` only. The ETH variant (`drawdown_recovery_rsi_ETH` / similar) is **out of scope** and must not be acted on under this document.

## Evidence

- Forward WR: 16.7%
- Backtest WR: 100%
- Drift: -83pp (one of the largest in the audit)
- Avg PnL: negative (exact number not in audit row)
- Sharpe: not recorded
- Currently open picks: not recorded in audit row
- Source system: drawdown_recovery family
- Asset class: crypto (base variant)

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='drawdown_recovery_rsi' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation opportunity
- [ ] Check inverse (is the inverse edge-positive?)
- [ ] Check regime conditioning — "drawdown recovery" inherently assumes mean reversion; does it only fail in trending bears?
- [ ] Check source-system split
- [ ] **Critical:** locate the original backtest report claiming 100% WR. A 100% BT is almost always overfitting or look-ahead leak — the drift is diagnostic, not the strategy.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS if investigation confirms no edge
- Option B: symbol filter — drawdown recovery may work on majors but not alts
- Option C: inverse strategy — plausible if the recovery logic is backwards (chasing dead bounces)
- Option D: regime gate — HIGH PRIORITY. A drawdown-recovery logic naturally belongs to range / early-bull regimes, not trend-down.
- Option E (bespoke): fix the backtest harness that produced 100% WR, as the underlying cause may be a label-definition bug that is separate from any real edge.

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='drawdown_recovery_rsi' AND status='OPEN'
ORDER BY opened_at DESC;
```

## Notes

- 100% → 16.7% drift is the second-worst drift signature in the audit batch.
- Confirm ETH variant really is a separate `strategy` string in `trading_picks` — if not, the export SQL must be filtered further to exclude ETH-symbol rows.
- Investigate whether the BT 100% number came from a fixed window that happened to be an all-rally period.
