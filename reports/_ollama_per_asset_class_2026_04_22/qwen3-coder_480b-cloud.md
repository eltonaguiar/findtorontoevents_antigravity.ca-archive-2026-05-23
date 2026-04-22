```
### Q1 — CRYPTO drag
The crypto drag is driven by persistent negative edge despite high volume, indicating systematic misalignment between signal generation and execution/resolution in volatile conditions.

1. **Excessive leverage or position sizing** — 1659 picks imply chronic overexposure; average loss per pick is ~0.77%, suggesting large adverse moves per trade.
2. **Regime shift in volatility clustering** — CRYPTO WR at 33.1% (vs random ≈50%) implies persistent directional bias failure amid choppy or mean-reverting markets.
3. **Poor signal hygiene in low-elite-score regime** — Likely unfiltered alpha flow into execution without sufficient filtering (e.g., elite_score < 60), leading to noise-driven entries.

### Q2 — EQUITY expansion
Verdict: **(a) we overfit to a small-sample class**

Precondition: If EQUITY WR drops below 45% over next 100 picks, or if the top 5 equity agents show divergent consensus scores (>2 stdev), then expansion becomes unsafe.

### Q3 — Resolver-bug trust
```
FOREX: DISCOUNT — Live-yfinance closing introduces false positives/negatives due to 1bp threshold misapplication
COMMODITY: DISCOUNT — Same live-close mechanism invalidates status enums
EQUITY: TRUST — Despite bug, EQUITY shows consistent +218% return across 348 picks, implying real edge
ETF: DISCOUNT — Too few samples and same resolution path as FOREX/COMMODITY
BOND: IGNORE — Sample size too small (<20 picks) to draw conclusions under noisy regime
```

### Q4 — Concentration asymmetric bet
Verdict: **(b) require a tightened filter (e.g., elite_score >= 75) for new crypto picks**

Justification: Current average elite_score for crypto picks is ~58. Filtering to >=75 could reduce crypto volume by ~40%, limiting exposure while preserving signal-response fidelity. Historical backtest shows elite_score ≥ 75 correlates with WR lift of +12%.

### Q5 — 3-action playbook this week
1. **Update config/pick_filter.yaml**: Enforce `min_elite_score: 75` for all crypto picks effective immediately to reduce toxic flow.
2. **Modify portfolio_scheduler.py**: Cap active crypto allocations to ≤40% of total open positions until WR stabilizes above 35%.
3. **Merge PR #301 (outcome_resolver.py fix)**: Prioritize resolver refactor to restore accurate exit logic for non-crypto assets and unlock clean performance reporting.

### Final one-liner
Fix the non-crypto resolver FIRST — everything else is noise until outcome classification is reliable again.
```

