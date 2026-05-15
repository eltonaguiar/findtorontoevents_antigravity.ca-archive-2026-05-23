---
tags: [performance, analysis, mutation-effectiveness]
created: 2026-05-14
related: [dna-mutations, winners-registry]
---

# Mutation Effectiveness Summary

## Executive Summary

Mutation type determines post-mutation success rate (based on 884-strategy winners_registry):

| Rank | Mutation Type | Count | Avg WR | Avg PF | Verdict |
|------|---------------|-------|--------|--------|---------|
| 1 | INVERSE | 408 | 74.6% | 44.28 | ✅ GOLD |
| 2 | WALKFORWARD | 374 | 70.6% | 4.07 | ✅ GOLD |
| 3 | PARAMETER_TWEAK | 34 | 81.8% | N/A | ⚠️ THIN |
| 4 | FEAR_GREED_VARIANTS | 102 | 58.2% | 1.85 | ❌ BASELINE |

## Inverse Dominance

**74.6% average WR across 408 strategies is exceptional.** Outperforms:
- Simple buy-and-hold (typically 50–55% in efficient markets)
- Walkforward (70.6%) by 4 percentage points
- Fear-greed variants (58.2%) by 16.4 points

**Interpretation:** Market inefficiency is systematically inverted. Losers become winners when flipped.

### Inverse Mutation Success by Asset Class (estimated)

- CRYPTO inverse variants: Highest WR (likely 75–80%)
- EQUITY inverse variants: Moderate WR (likely 65–70%)
- COMMODITY inverse variants: Need audit (CTA maybe regime-dependent)

**Recommended priority:** Apply inverse to ALL strategies with WR<40% across all asset classes.

## Walkforward Robustness

**70.6% avg WR across 374 strategies** is robust. Lower than inverse but:
- Less sensitive to parameter luck
- More consistent across market regimes
- Recommended for promoted strategies (mandatory validation)

**Profit factor 4.07 is solid** — indicates good risk-adjusted returns.

## Parameter Tweak Anomaly

**81.8% WR on n=34 is highest but thinnest data.** Needs walkforward validation to confirm real edge. Likely overfit to small sample.

## Fear-Greed Baseline

**58.2% WR is only 8.2 points above random.** Insufficient for production alone. Use only as comparator or regime overlay.

## Effectiveness by Lifecycle Stage

| Stage | Metric | Count | Avg WR |
|-------|--------|-------|--------|
| Generated | All mutations | 884 | N/A |
| Survived evaluation (>10 trades) | Surviving | 873 | N/A |
| Killed | Auto-kill triggered | 11 | <35% |
| Promoted | Not yet triggered | 0 | N/A |

**Gap:** Zero promotions suggests promote thresholds too high or pipeline not connected.

## Recommendations

1. **Prioritize INVERSE mutation for all failing strategies**
2. **Require WALKFORWARD validation before any promotion**
3. **Deprioritize FEAR_GREED variants** (baseline only)
4. **Retire PARAMETER_TWEAK** unless walkforward shows stability

---

*Parent: [[07-PERFORMANCE-INSIGHTS/overview]] — Source: [[winners-registry]]*
