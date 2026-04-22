Thinking...
This is a complex trading system review with multiple moving parts. Let me break down each question systematically.

### Understanding the Context
- We have a large multi-asset trading system with ~600 strategies
- 4 critical bugs were identified, 2 already fixed
- 13 PRs are pending review, some introducing significant changes
- The system handles real money across multiple asset classes

### Q1 — Merge Queue Ordering
The priority should be:
1. Fix critical data integrity issues first
2. Address immediate performance/risk concerns
3. Then consider feature additions
4. Leave experimental/risky changes for last

Looking at the PRs:
- #301 claims to fix the resolver bug (critical)
- #311 addresses system performance
- #294 is a TOD block extension (likely infrastructure)
- #288 (draft) tightens gates (risk management)
- #274 dashboard (visibility)
- #303 HF tools (improvements)
- #307 scoring engine
- #309 regime matching
- #304 persona committee
- #298 committee scorer
- #306 multi-agent pipeline
- #308 autohedge swarm (draft)
- #314 risk metrics (draft)

### Q2 — Resolver Fix Priority
Yes, data integrity is paramount. All downstream analysis and decisions depend on accurate trade resolution. The bug affects 1700+ picks and 15 strategies, which could significantly impact strategy evaluation and risk metrics. Any PR that fixes this should be prioritized, but we need to verify #301 actually fixes the issue.

### Q3 — Committee Overfitting Risk
With 600 strategies, the risk is high. Need:
- Minimum 5 years of walk-forward testing
- At least 3 market regimes covered
- Out-of-sample period ≥ 18 months
- Strategy correlation < 0.7 within committee
- Minimum 100 trades per strategy in backtest
- Sharpe ratio > 1.0 in both in-sample and out-of-sample

### Q4 — Kill vs Mutation
The data shows clear directional bias - the strategy works well on SHORT but poorly on LONG. Instead of killing, we should:
1. Disable LONG positions
2. Keep SHORT positions
3. Investigate why there's such a large performance gap
4. Consider if the strategy can be rebalanced

### Q5 — Drafts
Yes, provide feedback on drafts. Early feedback prevents wasted effort and ensures alignment with system architecture. However, mark comments as "suggestions" rather than required changes.

### Final One-liner
"Fix data integrity first, then performance, then features - we can't build on a broken foundation."
...done thinking.

### Q1 — Merge queue ordering
1. **#301** - Must fix resolver bug first as it corrupts all strategy metrics
2. **#311** - Addresses immediate system performance and risk with quantifiable improvements
3. **#294** - Extends TOD blocks to prevent dead-zone execution risks
4. **#288 DRAFT** - Tightens active gates to reduce exposure during volatility
5. **#274** - Enhances dashboard visibility for monitoring
6. **#303** - Adds advanced risk tools with clear quantitative benefits
7. **#307** - Implements comprehensive scoring engine
8. **#309** - Improves regime matching
9. **#304** - Adds persona committee (needs robust testing)
10. **#298** - Committee scorer (lower priority than core fixes)
11. **#306** - Multi-agent pipeline (high complexity)
12. **#308 DRAFT** - Autohedge swarm (too experimental)
13. **#314 DRAFT** - Risk metrics (can wait for core fixes)

### Q2 — Resolver fix priority
Absolutely - data integrity must be the top priority. The resolver bug affects 1,700+ trades across 15 strategies, meaning all performance metrics, risk calculations, and strategy evaluations downstream are compromised. No new features or scoring improvements should be merged until this foundational issue is resolved, as they would be built on inaccurate data. #301 should be thoroughly reviewed and merged first, with verification that it fully addresses the non-crypto resolver live-close bug.

### Q3 — Committee overfitting risk
Minimum requirements:
- 5+ years of walk-forward testing across 3+ market regimes
- 24-month out-of-sample period with no parameter tuning
- Minimum 100 trades per strategy in backtest
- Strategy correlation matrix showing <0.7 inter-committee correlation
- Sharpe ratio >1.0 in both in-sample and out-of-sample periods
- Maximum 20% degradation in out-of-sample vs in-sample performance
- Cross-validation across at least 5 different time periods

### Q4 — Kill vs mutation
Mutation-before-kill is correct. The strategy shows strong directional bias (SHORT: 50.4% WR vs LONG: 28.5% WR). We should:
1. Immediately disable LONG positions
2. Preserve and monitor SHORT positions
3. Investigate the cause of the directional disparity
4. Consider retraining the model with directional constraints

### Q5 — Drafts
Yes, provide constructive feedback on drafts. Early input prevents misaligned development and saves time. However, clearly mark comments as non-blocking suggestions since the code is still in flux. This maintains momentum while ensuring quality.

### Final one-liner
"Merge #301 first - we can't make decisions with corrupted trade data affecting 15 strategies and 1,700+ positions."

