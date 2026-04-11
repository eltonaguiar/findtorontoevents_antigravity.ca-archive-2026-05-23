# Investigation: kimi_signal_tracking

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Special-case notice

**`kimi_signal_tracking` is a `source_system`, NOT a `strategy`.** It is listed in this investigation batch alongside true strategies because it currently shows both:

1. **A data-integrity bug** — 336 rows in the last 24h have an **empty `strategy` field**. This is being addressed separately from this doc; do not conflate the fix with a strategy-level decision.
2. **A performance problem** — even setting aside the empty-field rows, the rollup aggregates to **3.0% WR / -8.35% avg PnL**.

Any action taken under this investigation must specify whether it targets the source_system (feed-level block) or a downstream strategy derived from that feed.

## Evidence

- Forward WR: 3.0%
- Sample: 336 rows in the last 24h with empty `strategy` field
- Backtest WR: NONE
- Drift: n/a
- Avg PnL: -8.35%
- Sharpe: not recorded
- Currently open picks: not recorded in audit row
- Source system: kimi_signal_tracking
- Asset class: mixed (unknown until empty-strategy bug is resolved)

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE source_system='kimi_signal_tracking' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC` *(note: filter on `source_system`, not `strategy`, because strategy is empty)*
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Check symbol rotation
- [ ] Check inverse
- [ ] Check regime conditioning
- [ ] Check source-system split — since this IS a source_system, the "split" axis is which downstream strategy label *would* be on the rows once the empty-field bug is fixed
- [ ] **Critical:** block any strategy-level action until the empty-`strategy` bug fix lands. Without strategy labels, mutation analysis cannot produce actionable per-strategy output.

## Proposed mitigation (not executed)

- Option A: add source_system to `BLOCKED_SOURCE_SYSTEMS` (feed-level) — premature until empty-field fix lands
- Option B: symbol filter — apply as source-level universe restriction
- Option C: inverse strategy — not meaningful at the feed level
- Option D: regime gate
- Option E (bespoke): **fix the empty-strategy bug first**, then re-run this investigation with populated strategy labels. The 3.0% WR may be concentrated in one child strategy.

## Open picks audit

```sql
SELECT symbol, direction, entry_price, opened_at, strategy
FROM trading_picks
WHERE source_system='kimi_signal_tracking' AND status='OPEN'
ORDER BY opened_at DESC;
```

Also list the distinct strategy values (including NULL/empty) to quantify the data gap:

```sql
SELECT COALESCE(NULLIF(strategy,''), '<empty>') AS strat, COUNT(*)
FROM trading_picks
WHERE source_system='kimi_signal_tracking'
GROUP BY strat
ORDER BY COUNT(*) DESC;
```

## Notes

- This row is a **feed-level** signal, not a strategy-level one. Any protocol step that says "rehab the strategy" must be interpreted at the feed level.
- Coordinate with whoever is fixing the empty-`strategy` field bug before taking any action. If that fix relabels the 336 rows, the rollup numbers here will change.
- 3.0% WR with -8.35% avg is bad, but at feed level it may still contain a recoverable subset once labels are applied.
