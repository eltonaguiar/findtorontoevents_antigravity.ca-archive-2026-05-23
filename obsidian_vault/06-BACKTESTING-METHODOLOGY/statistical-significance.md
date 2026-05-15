---
tags: [methodology, statistics, confidence]
created: 2026-05-14
related: [walkforward-analysis, symbol-analysis]
---

# Statistical Significance in Strategy Evaluation

## Purpose

Distinguish **real edge** from **random luck** in backtest results. Never trust a strategy with insufficient trades or wide confidence intervals.

## Minimum Sample Requirements

| Metric | Minimum for Evaluation | Gold Standard for Promotion |
|--------|----------------------|----------------------------|
| Trades | ≥10 (auto-kill gate) | ≥100 (production promotion) |
| Win Rate CI width | ±15% acceptable | ±5% preferred |
| Time horizon | 7 days | 30+ days |

**Rule of thumb:** Need at least 30 trades for binomially-distributed win rate to approximate normal distribution.

## Confidence Intervals for Win Rate

Given n trades with observed WR_obs:

```
WR_true 95% CI = WR_obs ± 1.96 * sqrt(WR_obs * (1 - WR_obs) / n)
```

**Examples:**

| n | WR_obs | 95% CI Lower | 95% CI Upper |
|---|--------|--------------|--------------|
| 10 | 70% | 35% | 93% |
| 30 | 70% | 51% | 85% |
| 100| 70% | 60% | 79% |
| 300| 70% | 65% | 75% |

**Interpretation:** WR=70% on n=10 is statistically indistinguishable from 50%. WR=70% on n=300 is solid.

## Applied to Audit Findings

### alpha_engine (n not disclosed, WR=34.5%)

If n≈100: CI = 34.5% ± 9% → [25.5%, 43.5%] — includes 50% (random)
→ Cannot reject null hypothesis of no edge → KILL justified

### inverse_quan_engine_scalp (n=1643, WR=70%)

CI = 70% ± 2.1% → [67.9%, 72.1%] — clear deviation from 50%
→ Statistically significant edge → TRUSTED

### BOND Multi_asset_copytrader (n=7, WR=57.1%)

CI = 57.1% ± 36% → [21%, 93%] — huge uncertainty
→ Cannot conclude edge → raise min_trades to 50 minimum

## Profit Factor Significance

PF = gross_profit / gross_loss

Even with PF>2, need sufficient trades:

```
n=10, PF=2.0 → could be 2 wins, 1 loss (not robust)
n=100, PF=2.0 → more stable
```

**Rule:** Require both PF>1.5 AND trades≥100 for promotion.

## Multiple Hypothesis Problem

Testing 408 inverse strategies → expect ~20 false positives at 5% significance.

**Solution:** Use stricter thresholds (55% WR vs 50% random) and require walkforward confirmation.

## Action Items

- [ ] Compute 95% CI for every strategy in winners_registry
- [ ] Flag strategies where CI includes 50% WR (edge not statistically significant)
- [ ] Raise auto-kill trade minimum from 10 to 30 for more reliable evals
- [ ] Require promotion candidates to have CI width ≤10% (n≥100 implied)

---

*Parent: [[06-BACKTESTING-METHODOLOGY/overview]]*
