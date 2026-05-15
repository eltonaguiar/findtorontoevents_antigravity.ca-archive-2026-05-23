---
tags: [methodology, walkforward, validation, gold-standard]
created: 2026-05-14
related: [dna-mutations, inverse-strategies]
---

# Walkforward Analysis Methodology

## What Is Walkforward Analysis?

Walkforward analysis is a **time-series cross-validation** technique that splits historical data into rolling training (in-sample) and testing (out-of-sample) windows. Parameters are re-optimized on each training window and validated on the subsequent testing window.

**Why it's gold standard:** Prevents overfitting by ensuring strategy robustness across non-contiguous, out-of-sample periods.

## Configuration

```
Window structure:
  - In-sample (IS) window: 60 days
  - Out-of-sample (OOS) window: 30 days
  - Anchor point: 30-day overlap between consecutive windows
  - Total windows: Min 3 (90 days total coverage)

Example:
  Window 1: IS=[Jan-Feb], OOS=[Mar]
  Window 2: IS=[Feb-Mar], OOS=[Apr]
  Window 3: IS=[Mar-Apr], OOS=[May]
```

## Acceptance Criteria

1. **Win rate:** >55% on ALL out-of-sample windows
2. **Consistency:** No single OOS window WR < 45%
3. **Profit factor:** >1.5 across all OOS windows
4. **Drawdown:** Max DD < 20% per OOS window

If any criterion fails → strategy rejected or sent back for parameter tweaking.

## Results Summary (374 walkforward strategies)

| Metric | Value |
|--------|-------|
| Total walkforward strategies | 374 |
| Avg win rate (OOS) | 70.6% |
| Avg profit factor | 4.07 |
| Promotion rate | 0 / 374 (not yet triggered) |

**Note:** Despite high OOS performance (70.6% WR), zero promotions occurred. Suggests promotion gate logic not connected to walkforward output.

## Walkforward vs Simple Backtest

| Aspect | Simple Backtest | Walkforward |
|--------|----------------|-------------|
| Data per window | All historical | IS + OOS only |
| Overfitting risk | High | Low |
| Parameter stability | Unknown | Tested |
| Empire-building | Possible | Filtered out |
| Production reliability | Uncertain | Proven |

**Rule:** NO strategy goes live without at least 3 OOS windows meeting acceptance criteria.

## Implementation Checklist

- [ ] Set up rolling window scheduler (cron: daily at market close)
- [ ] Store IS parameters snapshot per window (for audit trail)
- [ ] Log OOS metrics per window (WR, PF, Sharpe, MaxDD)
- [ ] Alert if any OOS window fails minimum thresholds
- [ ] Freeze strategy version upon promotion (immutable after deployment)

---

*Parent: [[06-BACKTESTING-METHODOLOGY/overview]] — Related: [[inverse-strategies]] (also uses OOS validation)*
