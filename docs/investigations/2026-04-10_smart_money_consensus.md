# Investigation: smart_money_consensus

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 0.0% (n=3,250)
- Backtest WR: NONE in audit row
- Drift: n/a
- Avg PnL: negative
- Sharpe: not recorded
- Currently open picks: not recorded in audit row
- Source system: smart_money_consensus
- Asset class: equity

n=3,250 with 0.0% WR is the largest-sample catastrophe in the audit. This cannot be a sampling accident; it is either a resolution/label bug, a polarity inversion, or a real anti-edge.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='smart_money_consensus' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation — any sector or market cap with non-zero WR?
- [ ] Check inverse — 0/3250 is the strongest inverse candidate in the whole audit
- [ ] Check regime conditioning
- [ ] Check source-system split — "consensus" implies multiple upstream smart-money feeds; is one upstream feed dominating and inverting the signal?
- [ ] **Critical:** verify the resolver is marking WON/LOST correctly for equity trades. A true 0/3250 across equities is almost impossible without a label bug.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS — only if label-bug ruled out
- Option B: symbol filter
- Option C: inverse strategy — pre-authorized strong candidate
- Option D: regime gate
- Option E (bespoke): **label audit first.** If resolver is marking every equity close as a loss, nothing downstream of that is trustworthy.

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='smart_money_consensus' AND status='OPEN'
ORDER BY opened_at DESC;
```

## Notes

- 0/3250 ~ p < 10^-many under any reasonable null. Either the strategy is the perfect inverse of a winner, or the resolution layer is broken.
- Before mutation, confirm the `exit_price` column is populated for these rows (see recent P0 fix on `exit_price` persistence in commit 34f2ea0f49).
- Equity smart-money-consensus signals historically come from 13F / whale trackers — check feed recency vs close latency.
