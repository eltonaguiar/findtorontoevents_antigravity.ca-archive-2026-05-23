---
tags: [methodology, backtesting, standards]
created: 2026-05-14
related: [walkforward-analysis, inverse-strategy-validation]
---

# Backtesting Methodology Overview

## Gold Standards

Two validation approaches are proven effective:

1. **Walkforward Analysis** (374 strategies, 70.6% avg WR)
   - Multi-window out-of-sample testing
   - Prevents overfitting
   - Mandatory for promotion

2. **Inverse Strategy Validation** (408 strategies, 74.6% avg WR)
   - Invert losing strategy → expect winning
   - Fast track if parent clearly negative
   - Still requires walkforward on child

## Lesser Standards (Baseline Only)

- Fear-Greed variants (58.2% avg WR) — use for sensitivity, not production
- Parameter tweaks alone (81.8% WR on n=34) — needs walkforward confirmation

## Validation Thresholds

| Metric | Promotion Threshold | Kill Threshold |
|--------|--------------------|----------------|
| Win Rate | >55% (on 20+ trades) | <35% (on 10+ trades) |
| Profit Factor | >1.5 (on 20+ trades) | <0.5? (implied) |
| P&L | >5% cumulative | <-5% cumulative |
| Trades | ≥100 for production | ≥10 for evaluation gate |

## Testing Phases

```
Phase 1: Historical Walkforward
  - 3+ OOS windows
  - All windows meet thresholds
  → PASS → Phase 2

Phase 2: Forward Test (Sandbox)
  - 30 consecutive calendar days minimum
  - Real-time data, no lookahead
  - Track daily metrics
  → PASS → Phase 3

Phase 3: Production Pilot (10% allocation)
  - 30 days live with real capital
  - Daily monitoring, weekly review
  → If WR>55%, PF>1.5 for full 30 days → FULL DEPLOYMENT
  → If metrics degrade → kill or quarantine
```

## Common Pitfalls to Avoid

1. **Lookahead bias** — Using future data in signal generation (causes overoptimistic backtests)
2. ** Survivorship bias** — Only testing strategies that survived; must include killed ones in分母
3. **Overfitting to single period** — Walkforward prevents this
4. **Ignoring transaction costs** — Include slippage + fees in all backtests
5. **Small sample delusion** — Never trust WR from n<30 trades

## Required Documentation Per Strategy

Every strategy promoted must have:
- Walkforward report (3 OOS windows, metrics per window)
- Forward test log (30-day daily P&L, WR, PF)
- Symbol exposure list (which symbols traded, counts, P&L per symbol)
- Risk metrics (max DD, Sharpe if available)
- Regime breakdown (performance by market condition)

---

*Parent: [[06-BACKTESTING-METHODOLOGY/overview]]*
