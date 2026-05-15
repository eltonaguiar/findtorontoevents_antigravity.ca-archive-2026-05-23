---
tags: [mutation-recipe, inverse-example, momentum]
created: 2026-05-14
related: [inverse-strategies, dna-mutations]
---

# Recipe: inverse_st_multi_day_momentum

## Strategy Profile

- **Name:** inverse_st_multi_day_momentum
- **Parent:** st_multi_day_momentum
- **Mutation:** INVERSE
- **Win Rate:** 84.3% (highest recorded)
- **Profit Factor:** 99.99 (extremely high — potential red flag for overfitting)
- **Status:** RECORD-HOLDER, requires validation

## Performance Notes

**84.3% WR** is exceptional but needs scrutiny:

⚠️ **99.99 PF is suspiciously high.** Possible explanations:
1. Single massive outlier win skewing average
2. Overfit to specific historical period
3. Calculation error in P&L aggregation

**Recommendation:** Verify multi-window walkforward stability before trusting as production template.

## Signal Inversion Pattern

Family: momentum-based (st_multi_day_momentum — likely a multi-day trend-following strategy)

Expected parent logic:
```
Long if:  price > MA(50) AND price > MA(200)  (bullish momentum)
Short if: price < MA(50) AND price < MA(200)  (bearish momentum)
```

Inverse flips to:
```
Long if:  price < MA(50) AND price < MA(200)  (anti-momentum / contrarian)
Short if: price > MA(50) AND price > MA(200)
```

## Validation Required

Before using as reference:

- [ ] Verify multi-window walkforward: does 84.3% WR hold across 3+ OOS windows?
- [ ] Check trade distribution: is 99.99 PF from 1-2 outliers? Inspect P&L histogram
- [ ] Confirm no data leakage: ensure future data not used in signal generation
- [ ] Stress test: apply inverse to different parent momentum variant — does it consistently produce >70% WR?

## When to Apply This Pattern

Use when parent momentum strategy has:
- Clear trend-following logic (MA cross, ADX filter, etc.)
- Negative edge (WR < 40%)
- Sufficient trades (n≥50)

Expected inverse result: Contrarian edge in mean-reverting regimes; may need regime gate for trending markets.

---

*Parent: [[inverse-strategies]]*
