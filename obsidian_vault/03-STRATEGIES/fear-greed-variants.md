---
tags: [methodology, fear-greed, sentiment, baseline]
created: 2026-05-14
related: [dna-mutations, parameter-tweaks]
---

# Fear-Greed Variant Methodology

## Purpose

Fear-Greed variants adjust the sensitivity thresholds of sentiment-based strategies. The fear/greed index (CNN's index or proprietary equivalent) triggers signals when it crosses configurable boundaries.

## Standard Thresholds

| Variant | Buy Threshold | Sell Threshold | Sentiment Regime |
|---------|---------------|----------------|------------------|
| fg35 (relaxed) | >35 (buy when fearful) | <65 (sell when greedy) | Wide net |
| fg50 (default) | >50 | <50 | Neutral baseline |
| fg65 (strict) | >65 | <35 | Tight net |

## Performance (102 fear_greed strategies audited)

- **Average win rate:** 58.2%
- **Average profit factor:** 1.85
- **Classification:** Baseline tier (only marginally above random)

**Why baseline:** 58.2% WR is positive but not significantly different from 55% promote threshold. Profit factor 1.85 is modest.

## Appropriate Use Cases

1. **Sensitivity analysis** — Compare fg35 vs fg50 vs fg65 on same parent strategy to understand threshold impact
2. **Regime adaptation** — Switch between relaxed/strict variants based on market volatility
3. **Baseline comparator** — Use as control group when testing other mutation types

**Not appropriate for:** Standalone production deployment without additional validation.

## Integration with Other Mutation Types

Fear-Greed variants can be **stacked** with other mutations:
```
Walking forward fear_greed_default
  → Result: wf_fear_greed_default
    → Apply inverse: inverse_wf_fear_greed_default
      → Result: 3-mutation combined strategy
```

## Decision Rules

- If fear_greed variant WR > 60% on 50+ trades → consider for production (but still need walkforward validation)
- If fear_greed variant WR < 55% on 30+ trades → reject or try parameter tweak
- Always pair with walkforward before promotion

## Action Items

- [ ] Log which fear_greed variant each strategy uses (track lineage)
- [ ] Run correlation analysis: do relaxed variants (fg35) have higher false positive rate?
- [ ] Test regime-gate overlay: activate fg35 only in high-volatility regimes, fg65 in low-volatility

---

*Parent: [[03-STRATEGIES/dna-mutations]]*
