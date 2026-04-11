# Investigation: connors_rsi2

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 0.0% (n=2,095)
- Backtest WR: NONE in audit row
- Drift: n/a
- Avg PnL: negative
- Sharpe: not recorded
- Currently open picks: not recorded
- Source system: connors_rsi2 (Connors RSI(2) mean-reversion classic)
- Asset class: equity / penny stocks

Connors RSI(2) is one of the most-published mean-reversion setups in the literature. n=2,095 with 0.0% WR on equity/penny is an extraordinary claim. As with smart_money_consensus, this strongly suggests a label or resolution bug before any strategy-level conclusion.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='connors_rsi2' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation — does it only fail on the penny subset?
- [ ] Check inverse — plausible only if we confirm label polarity is correct first
- [ ] Check regime conditioning — RSI(2) mean reversion is notorious for failing in persistent downtrends; slice by SPY/IWM regime
- [ ] Check source-system split
- [ ] **Critical:** split by market cap. Penny-stock universe has extreme slippage and fill issues that can manufacture 0% WR from a harmless backtest.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS — only after label + penny-slippage ruled out
- Option B: symbol filter — restrict to liquid large-cap equities, exclude penny
- Option C: inverse strategy — deferred until label is validated
- Option D: regime gate — mean reversion only in range regime
- Option E (bespoke): penny-stock slippage audit — compare fill assumptions in pipeline to realistic spreads

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='connors_rsi2' AND status='OPEN'
ORDER BY opened_at DESC;
```

## Notes

- Published Connors RSI(2) backtests on SPY show ~65–70% WR historically. A 0% forward in the same family points hard at a pipeline issue, not the signal.
- Verify the strategy isn't implemented with RSI(2)>threshold for *longs* (the inverse of the published rule).
