---
tags: [methodology, inverse-validation, proven-framework]
created: 2026-05-14
related: [inverse-strategies, forward-testing]
---

# Inverse Strategy Validation

## Overview

Inverse strategy validation is a **two-phase process**:
1. Generate inverse from failing parent
2. Validate inverse via walkforward + forward test

## Population Benchmarks (from 408 inverse strategies)

| Metric | Population Mean | 95% CI | Promotion Target |
|--------|----------------|--------|------------------|
| Win Rate | 74.6% | [72%, 77%] | >55% |
| Profit Factor | 44.28 | [42, 46.5] | >1.5 |
| Trades | Varies | — | ≥100 |

If your inverse falls outside the 95% CI on WR, investigate for overfitting or data errors.

## Validation Checklist

### Phase A: Historical Walkforward

- [ ] 3+ OOS windows (30 days each)
- [ ] Each window WR > 55%
- [ ] No single window WR < 45%
- [ ] All windows PF > 1.5
- [ ] Max DD across all windows < 20%

**Result:** If pass → proceed to forward test

### Phase B: 30-Day Forward Test

- [ ] Real-time data, no lookahead
- [ ] Blacklist enforced (TRX, MATIC, CT=F, etc. excluded)
- [ ] Daily metrics logged
- [ ] End-of-30-day summary:
  - Rolling WR ≥ 55%?
  - Rolling PF ≥ 1.5?
  - Max DD < 20%?

**Result:** If pass → promote to production pilot

## Common Inverse Failure Modes

1. **Parent was random, not losing** — Parent WR ~50% → inverse also ~50%
2. **Overfit parent parameters** — Inverse inherits overfitting
3. **Regime dependence** — Parent only loses in bear market; inverse only wins in bear market → requires regime gate
4. **Lookahead in parent** — Parent "loses" due to future leakage; inverse also broken

## Decision Matrix

| Parent WR | Parent P&L | Action |
|-----------|------------|--------|
| < 35% | <0 | ✅ INVERT first |
| 35–40% | <0 | ✅ INVERT (kill threshold met) |
| 40–50% | 0 to +5% | ⚠️ THRESHOLD_TWEAK first, then reconsider |
| 50–55% | >0 | ✅ Consider inverse if regime-dependent, else keep parent |
| >55% | >5% | ✅ Keep parent, don't invert |

## Example: alpha_engine Validation

```
Parent: alpha_engine: WR=34.5%, P&L=-51.64% → KILL
Child:  inverse_alpha_engine (theoretical)

Expected child WR: 74.6% ± 2% (from population)
Expected child PF: 44.28 ± 2 (from population)

Walkforward inverse_alpha_engine → expect ALL OOS windows WR>55%
Forward test 30 days → expect WR 65–80%
Promote if met → allocate 10% crypto capital
```

---

*Parent: [[06-BACKTESTING-METHODOLOGY/overview]] — Related: [[03-STRATEGIES/inverse-strategies]]*
