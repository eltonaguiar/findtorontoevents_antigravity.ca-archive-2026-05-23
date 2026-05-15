---
tags: [architecture, pipeline, etl, data]
created: 2026-05-14
related: [system-overview, error-audit]
---

# Data Pipeline

## Purpose

The Data Pipeline ingests raw market data, transforms it into strategy-ready signals, and routes trade decisions to execution. It includes error handling, deduplication, and corruption detection.

## Pipeline Stages

```
┌─────────────┐
│ Raw Sources │ — OHLCV bars, order book snapshots, social sentiment
└──────┬──────┘
       │
┌──────▼──────┐
│ Ingestion   │ — API connectors, WebSocket streams, batch file drops
└──────┬──────┘
       │
┌──────▼──────┐
│ Cleaning    │ — Duplicate row removal, timezone normalization, missing data imputation
│ & Filtering │ — Signal freshness validation, stale data detection
└──────┬──────┘
       │
┌──────▼──────┐
│ Symbol Route│ — Universal Resolver validation, blacklist enforcement
│ Resolution  │ — Asset class mapping, subclass gate checks
└──────┬──────┘
       │
┌──────▼──────┐
│ Strategy    │ — Alpha engine calculation, mutation application
│ Computation │ — DNA Mutation Engine transformations
└──────┬──────┘
       │
┌──────▼──────┐
│ Backtest /  │ — Walkforward windows, forward test sandbox
│ Evaluation  │ — WR, PF, PnL, Sharpe computation
└──────┬──────┘
       │
┌──────▼──────┐
│ Registry    │ — Winners Registry persistence, auto-kill/promote gates
│ Update      │ — Mutation lineage, performance tracking
└─────────────┘
```

## Known Data Errors (2026-05-14 Audit)

### FOREX: Corrupted Outcome Rows
- **Problem:** Duplicate outcome rows with negative values, causing -986% total P&L
- **Cause:** Unclear — likely join bug between signal table and execution fills
- **Fix:** Deduplicate by (strategy_id, timestamp, symbol) before aggregation
- **Quarantine:** 286 old trades flagged for manual review before cleanup

### FOREX: JPY Cross Bleeders
- **Problem:** Strategies trade JPY pairs across session boundaries → overnight gaps, unexpected P&L swings
- **Cause:** Timezone-aware session gating not implemented for JPY-specific holidays (Golden Week, etc.)
- **Fix:** Add session_quarantine_days = 7 for all JPY-cross strategies; exclude Shogatsu/Golden Week periods

### COMMODITY: Subclass Enforcement Missing
- **Problem:** CTA replicator allowed to trade all commodity symbols; some subclass (agriculture vs energy vs metals) not tracked
- **Consequence:** 40.8% WR, losing — attribution impossible by subclass
- **Fix:** Add asset_subclass column to symbol metadata table; enforce gate at Universal Resolver

### CRYPTO: Stale Model Promotions
- **Problem:** Claude_gainer_st marked as killed (stale data), then un-killed — shows registry state inconsistency
- **Root cause:** Kill decision based on >90-day-old metrics; revival triggered when fresh forward test showed 66.7% WR on n=81
- **Lesson:** Time-based kills require grace periods; stale ≠ dead

### BOND: Thin Data
- **Problem:** n=18 trades, winrate 57.1% but sample too small for statistical confidence
- **Fix:** Set minimum trade threshold to n=50 before any strategy considered for evaluation

## Data Quality Standards

| Metric          | Minimum Required | Gold Standard |
|-----------------|------------------|---------------|
| Trades count    | 10 per eval gate | 50+ per strategy |
| Win rate        | N/A (noise below 20) | 100+ trades for WR stability |
| Symbol diversity| 3+ symbols       | 10+ symbols per strategy |
| Time horizon    | 7 days           | 30+ days (for forward tests) |

## Action Items

- [ ] Implement deduplication step: GROUP BY (strategy_id, timestamp, symbol), SUM(P&L) per group
- [ ] Add data quality checksum column to raw tables (CRC32 of row values)
- [ ] Build staleness detector: alert if strategy last trade > 30 days old
- [ ] Add pipeline stage: "session_gate" that checks timezone against market hours
- [ ] Create quarantine table for manual review (FOREX corrupted rows, JPY bleeders)

---

*Parent: [[system-overview]] — Related: [[09-ERROR-AUDIT/broken-model-404s]], [[09-ERROR-AUDIT/git-timeout-patterns]]*
