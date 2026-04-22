Thinking...
Hmm, this is a complex multi-strategy performance review with several critical constraints. The user is a senior quant who needs concrete rebalance actions, so the response must be data-driven and specific. The key is to prioritize based on the provided data and context.

First, for Q1, the crypto drag is severe with a 33.1% WR and massive loss. The top causes likely include overconcentration (47.4% volume), poor signal quality (low WR), and potential risk management gaps. Each cause must cite a specific datum.

For Q2, expanding equity seems promising given its high WR and PnL, but the small sample size (348 picks) suggests caution. The verdict should be cautious expansion with a precondition of validating signal robustness.

Q3 requires assessing which non-crypto classes to trust based on the resolver bug. Equity's consistency makes it somewhat trustworthy, while others are noise-dominated. The format must be strict.

Q4's concentration issue is critical. Capping crypto at 40% of active picks is the highest-impact bet given the 72% current exposure and disastrous performance.

Q5's playbook should prioritize quick wins: capping crypto, expanding equity, and fixing the resolver bug. The final one-liner must emphasize stopping the crypto bleed.

The response must stay under 700 words and avoid hedging. Every point should be backed by data from the snapshot or context.
...done thinking.

### Q1 — CRYPTO drag
The crypto book is the primary source of system-wide losses, driven by structural flaws in signal generation and risk management.

1. **Overconcentration & Poor Signal Quality:** 47.4% of volume on a strategy with a 33.1% win rate indicates a flawed alpha model. The sheer number of picks (1659) confirms this is not bad luck but a systematic failure.
2. **Lack of Asymmetric Payoff:** The catastrophic cumulative PnL of -1281.68% suggests winners are small and losers are large, pointing to a critical failure in position sizing or stop-loss execution.
3. **Model Decay/Regime Mismatch:** The strategy is likely optimized for a past market regime (e.g., high volatility) that has since changed, and it is now persistently on the wrong side of the market.

### Q2 — EQUITY expansion
**(b) we run out of quality equity signals**

The 51.5% WR and +218% PnL are compelling, but 348 picks is a small sample. The precondition that would change this answer is **evidence of robust, scalable signal generation**. This requires analyzing the equity universe coverage and ensuring the current win rate isn't clustered around a few high-conviction names or a fleeting market regime.

### Q3 — Resolver-bug trust
FOREX: DISCOUNT — The 48.8% WR and -23.99% PnL are likely noise due to the 1bp drift-based resolution.
COMMODITY: DISCOUNT — The 43.4% WR and +2.08% PnL are statistically insignificant and polluted by resolver noise.
EQUITY: TRUST — The 51.5% status-enum WR is consistent with independent consensus data, though the +218.39% cum PnL should be discounted.
ETF: IGNORE — With only 75 picks, the data is far too sparse to derive any signal, especially under resolver noise.
BOND: IGNORE — Only 17 picks; the sample size is irrelevant for decision-making.

### Q4 — Concentration asymmetric bet
**(a) cap crypto at 40% of active picks**

The 72% concentration in a strategy with a proven -1281% drag is an existential risk. A hard cap forces immediate de-risking and capital reallocation. The number 40% is a starting point to reduce exposure while avoiding a full stop that might itself cause issues.

### Q5 — 3-action playbook this week
1. **Implement a hard cap on crypto picks.** Modify `system/config/allocations.json` to set `max_active_picks` for CRYPTO to 78 (40% of ~196 total active picks).
2. **Increase equity allocation target.** In the same `allocations.json` file, double the `target_weight` for EQUITY and correspondingly reduce CRYPTO's target to begin rotating capital toward the performing class.
3. **Expedite the resolver bug fix.** Merge PR #301 (`alpha_engine/outcome_resolver.py`) to clean non-crypto data, which is a prerequisite for any further valid analysis on FOREX/COMMODITY.

### Final one-liner
Stop the bleeding in crypto immediately; its 72% active concentration is actively destroying the book despite its known 33% win rate.

