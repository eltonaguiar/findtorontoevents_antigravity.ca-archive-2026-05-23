# Investigation: ig_contrarian_sentiment

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 0.6% (n=176 at_raw)
- Backtest WR: NONE in audit row
- Drift: n/a
- Avg PnL: negative
- Sharpe: not recorded
- Currently open picks: 2,074 (by far the largest open-picks count in the audit)
- Source system: ig_contrarian (IG client-sentiment contrarian feed)
- Asset class: forex

The 2,074 open picks vs 176 closed is the most alarming geometry in the audit: the generator is emitting at ~12x the rate at which trades close. Either TP/SL is absent, or positions are so large-bar that they never resolve.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='ig_contrarian_sentiment' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation opportunity — does any specific FX pair have edge?
- [ ] Check inverse — contrarian sentiment at 0.6% WR means the consensus direction is right ~99% of the time in this forward sample. Flip should be the first experiment.
- [ ] Check regime conditioning — does the IG client-sentiment signal only invert during trending regimes?
- [ ] Check source-system split — is this one specific IG sentiment endpoint?
- [ ] **Critical:** investigate whether the 2,074 open picks represent real open orders or just un-reconciled forward samples. The resolver may be stalling.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS if investigation confirms no edge
- Option B: symbol filter — limit to FX pairs that actually close
- Option C: inverse strategy — pre-authorized strong candidate (0.6% WR is essentially the inverse of a winner)
- Option D: regime gate
- Option E (bespoke): fix the pick-resolution pipeline so that the 2,074 open picks actually mark-to-market. Without this, the 0.6% forward WR number may itself be unreliable.

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='ig_contrarian_sentiment' AND status='OPEN'
ORDER BY opened_at DESC;
```

Expected 2,074 rows. Priority: audit sample of 50 oldest, check if any have a TP/SL set at all.

## Notes

- 0.6% WR on n=176 is functionally "always wrong."
- The open/closed ratio (~12x) strongly suggests a pipeline bug on resolution, not only a strategy bug.
- Forex contrarian sentiment (IG client positioning) is a historically-documented edge on *majors* — zero edge in aggregate suggests either symbol sprawl or direction inversion.
