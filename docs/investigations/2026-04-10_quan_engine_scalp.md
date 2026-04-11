# Investigation: quan_engine_scalp

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 28.5% (n=2914)
- Backtest WR: NONE on file for this rollup
- Drift: n/a (no BT anchor in the audit row)
- Avg PnL: negative (aggregate paper PnL -$1.02M)
- Sharpe: -6.24
- Profit factor: 0.38
- Currently open picks: 10
- Source system: quan_engine (scalp tier)
- Asset class: crypto (scalp module)

This is the worst single-strategy bleed in the audit by absolute paper PnL. Large n (2914) makes the edge assessment statistically firm — this is not a small-sample artifact.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT symbol, direction, timeframe, entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome FROM trading_picks WHERE strategy='quan_engine_scalp' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv` per MUTATION_THREE_AXIS_PROTOCOL.md
- [ ] Check symbol rotation opportunity (does it work on a subset of symbols?)
- [ ] Check inverse (is the inverse edge-positive? With PF 0.38 and n=2914, the inverse is a strong candidate)
- [ ] Check regime conditioning (does it only fail in bull/bear/ranging?)
- [ ] Check source-system split (does one quan_engine feed variant drive the bleed?)

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS if investigation confirms no edge in any axis
- Option B: symbol filter if only subset is broken
- Option C: inverse strategy — PF 0.38 over n=2914 is a textbook inverse candidate (1/0.38 ~ 2.6 PF if symmetric). Must still validate per MUTATION §5 mutation quality score.
- Option D: regime gate if only fails in specific conditions

## Open picks audit

10 open picks exist. Export:

```sql
SELECT symbol, direction, entry_price, opened_at, timeframe
FROM trading_picks
WHERE strategy='quan_engine_scalp' AND status='OPEN'
ORDER BY opened_at DESC;
```

Close proposal: do NOT close pre-investigation. If three-axis autopsy confirms inverse edge, flip rather than close.

## Notes

- Sharpe -6.24 is an extreme outlier — even random scalping rarely reaches this. Suggests systematic directional bias against the tape.
- Scalp timeframe means costs (fees/slippage) eat a huge share of edge; check if Avg PnL net of costs differs materially from gross.
- With 10 open picks it is a live bleed — prioritize this investigation first.
