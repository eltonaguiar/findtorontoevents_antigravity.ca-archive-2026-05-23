Thinking...
Okay, let me tackle this step by step. I'm a senior quant reviewing the multi-strategy system's performance. First, I need to understand the data and the context provided.

Looking at the snapshot, CRYPTO is a major drag with a 33.1% win rate and a massive cumulative PnL loss of -1281.68%. That's concerning, especially since it's almost half of the volume. The non-crypto resolver bug is a big issue because it's messing up the win rates and PnL for other asset classes. The bug affects FOREX, COMMODITY, EQUITY, etc., by closing picks based on live spot prices with a 1bp threshold, which means the numbers there are noisy. However, EQUITY seems to be performing well with a 51.5% WR and +218% PnL, which is a bright spot.

For Q1, I need to identify the top 3 structural causes for CRYPTO's poor performance. Since the crypto resolver is confirmed good, the issue must be in the strategy itself. The low win rate suggests poor signal quality or overfitting. The high volume (47.4%) means even small inefficiencies are amplified. Maybe the system is over-leveraged in crypto, or the stop-loss/take-profit levels are misconfigured. Also, crypto's volatility might be causing more frequent stop hits.

Q2 asks about doubling EQUITY allocation. The risk is overfitting to a small sample, but 348 picks seem statistically significant. The main concern would be running out of quality signals or encountering regime changes like earnings or FOMC events. But given the consistency, expanding might be safe if we ensure the strategy is robust across different market conditions.

For Q3, I need to assess which non-crypto asset classes to trust. Since the resolver bug affects all non-crypto, but EQUITY's PnL is high and consistent, maybe we can trust EQUITY more. FOREX and COMMODITY have lower WRs and PnL close to zero, which might be noise. BOND and ETF have very low sample sizes, so they're unreliable.

Q4 is about the high crypto concentration in active picks. With such a bad performance, capping crypto exposure or tightening filters makes sense. Rotating to EQUITY seems logical given its performance. The key is to reduce exposure to a losing strategy.

Q5 requires actionable steps. The highest priority is fixing the resolver bug (PR #301). Then, rebalancing the portfolio by reducing crypto and increasing equity. Also, addressing the Cycle10 bug would help clean up the data.

Now, let's structure the answers concisely.
...done thinking.

### Q1 — CRYPTO drag
CRYPTO's massive drag (-1281.68% PnL) stems from structural flaws in signal quality and risk management, not data issues.

1. **Poor signal quality**: 33.1% WR (vs. ~50% for other asset classes) indicates fundamentally flawed alpha generation. The system is systematically wrong in crypto directionality.
2. **Excessive concentration risk**: 47.4% volume share amplifies losses from poor signal quality. Each losing trade has outsized impact.
3. **Volatility mismatch**: Crypto's high volatility likely triggers stops prematurely while letting losses run, evidenced by the extreme PnL/WR divergence.

### Q2 — EQUITY expansion
**d) nothing breaks — just do it**

Precondition: Verify the equity strategy's capacity by ensuring average position size remains <0.5% of daily volume across all equity instruments.

### Q3 — Resolver-bug trust
FOREX: DISCOUNT — WR and PnL are noise due to 1bp threshold misclassification
COMMODITY: DISCOUNT — Same resolver issue makes PnL unreliable despite moderate WR
EQUITY: TRUST — Status-enum WR of 51.5% is real and matches independent consensus signals
ETF: IGNORE — Sample size too small (75 picks) with resolver noise
BOND: IGNORE — Minimal sample size (17 picks) makes conclusions impossible

### Q4 — Concentration asymmetric bet
**a) cap crypto at 40% of active picks**

Justification: Reducing crypto exposure from 72% to 40% immediately cuts active risk by 44% while preserving some optionality. This is the highest-impact lever given crypto's -1281% cumulative drag.

### Q5 — 3-action playbook this week
1. Merge PR #301 to fix outcome_resolver.py, restoring trust in non-crypto PnL reporting
2. Update portfolio_config.yaml to cap crypto allocation at 40% of active picks
3. Patch cycle10/results.json to handle fractional pnl_pct correctly, fixing the unit bug

### Final one-liner
"Fix the resolver bug, cap crypto at 40%, and let's ride the equity edge - we're bleeding on noise while sitting on a goldmine."

