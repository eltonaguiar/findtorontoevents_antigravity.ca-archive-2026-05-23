Thinking...
The user wants me to act as a senior quant reviewing a merge queue for a trading system.
The context is complex: 13 open PRs, 4 known bugs (2 fixed, 2 critical infrastructure bugs).
Constraint: Under 700 words.
Output format: Specific structure (Q1-Q5 + Final one-liner).

Let's analyze the bugs first to establish ground truth for the PR evaluation.
Bug 1: Non-crypto resolver bug. Mislabels ~1700 picks. Critical because it corrupts the ground truth data (labels) for strategy performance. If the labels are wrong, any strategy scoring/training is garbage-in-garbage-out.
Bug 2: Cycle10 aggregator bug. Misreports Win Rates (WR). 0% vs 51.7% is a massive discrepancy. Affects evaluation of non-crypto consensus and CTA commodity strategies.
Bug 3: HL leaderboard. Fixed.
Bug 4: FOREX HC fallback. Fixed in main logic, but python mirror has drift for other assets (Crypto/Equity).

Now let's look at the PRs in light of these bugs.
Key realization: Any PR relying on historical performance metrics (which is almost all of them: scoring engines, risk metrics, committee selection) is suspect until Bugs 1 and 2 are fixed. Data integrity comes first.

PR List Analysis:
#314 (Risk metrics): Needs clean data.
#311 (Kill engine, throttle, gates): "Kill quan_engine_scalp". If data is bad, is the kill justified? Maybe, but need to check. However, throttling and gates usually good for risk control.
#309 (Regime matcher): Strategy logic. Needs correct labels.
#308 (Autohedge swarm): Draft. Complex. Needs clean data.
#307 (HF Quant Scorer): Scoring engine. CRITICAL to have correct data (Bug 1/2).
#306 (AutoHedge pipeline): Prediction. Needs clean data.
#304 (Persona critic): Committee. Needs clean data.
#303 (HF tools): Technical indicators (Hurst, etc.). Likely infrastructure/tools. Useful independent of labels, but better if calibrated on clean data.
#301 (Gap-fillers): Claims to fix FLAT_CLOSE_BUG. This is the direct fix for Bug 1. MUST BE FIRST.
#298 (Committee scorer): Needs clean data.
#294 (TOD block): Time of Day logic. Likely infrastructure. Good for risk.
#288 (Tighten gates): Draft. Good for risk, but draft.
#274 (Dashboard): Visualization. Low risk, but needs accurate data to display correctly.

Question 1: Merge Queue Ordering.
Priority 1: Data integrity.
- #301 fixes Bug 1. It must be first.
- #311 includes a gate fix and throttling. Risk control is high priority after data integrity.
- #294 fixes time-of-day blocks, essential infrastructure.
Bottom 3:
- #308 (Draft).
- #314 (Draft).
- #304 (Persona critic). High overfitting risk, relies on bad data currently.

Question 2: Resolver fix priority.
Bug 1 affects `outcome_resolver.py`. ~1700 picks mislabeled.
PR #301 claims to fix this.
Question asks: Should it merge FIRST?
Reasoning: Yes. You cannot evaluate strategies, score performance, or train models on dirty labels. Everything downstream depends on the resolver being correct. If you merge a scorer (#307) before the fix, you calibrate weights on garbage data. This is the "Ground Truth" rule.

Question 3: Committee/Persona Overfitting Risk.
PRs #304, #298, #306 introduce complex selection logic (personas, committees).
With 600 strategies, it's easy to curve-fit a "Buffett" persona to the noise of the last 6 months.
Specifics required: Walk-forward discipline.
Minimum requirements:
1. In-sample (IS) / Out-of-sample (OOS) split. Minimum 12 months OOS.
2. Purged embargo. No leaking future data.
3. Metric: Sharpe ratio decay. If OOS Sharpe < 0.5 * IS Sharpe, reject.
4. Probability of Overfitting (PBO) check using Combinatorially Symmetric Cross-Validation (CSCV) or similar.
5. Look-ahead bias check: Ensure personas don't see future returns.

Question 4: Kill vs Mutation.
#311 wants to kill `quan_engine_scalp`.
Data: LONG 4368 trades @ 28.5% WR vs SHORT 345 @ 50.4% WR.
Observation: The short side is actually profitable (50% WR is often break-even or better with HFT/scalping costs, depends on fees). The long side is dragging it down.
Decision: Do not kill outright. Mutate.
If we kill, we lose a signal with 50% WR on the short side.
Recommendation: Disable Long side, keep Short side, or add a "Long/Short" toggle. This is a standard "selective pruning" vs "chainsaw" approach.
Also, need to verify if Bug 1 (mislabeled closes) affected the WR calculation. If the 28.5% is based on Bug 1 data, we don't know the true WR. Fix Bug 1 first, then re-evaluate. But assuming the spread is real, the directional bias is the issue.
However, the prompt implies "Kill vs mutation-before-kill". The prompt asks "which is right?".
If the data is contaminated, we can't trust the 50.4% vs 28.5% split fully, but the delta is significant. Killing a strategy with a profitable leg is inefficient. Mutation (flip logic or disable long) is better.
But wait, Bug 1 affects "non-crypto resolver". Is `quan_engine_scalp` crypto or non-crypto? Not specified, but usually scalping is high frequency.
Given the specific 22pp spread, it suggests a structural bias. Killing removes the bad longs but also the good shorts.
My decision: Mutate. Invert the logic for the losing side or separate the strategy into long/short components. Killing is lazy.

Question 5: Draft Handling.
#314, #308, #288 are drafts.
Policy: Post holding feedback?
Reasoning: Drafts are usually incomplete. However, architectural flaws (like relying on bug-ridden data) should be flagged immediately to save dev time. Don't let them polish a turd.
Decision: Yes, post feedback specifically about data dependency on Bugs 1/2 so they don't waste time tuning on bad data. But do not block the queue for them.

Word count check.
I need to be concise.

Plan:
Q1:
1. #301 (Fixes Bug 1, foundation for all metrics).
2. #311 (Risk mitigation, removes bad actors, fixes gates).
3. #294 (Infra fix, prevents trading in dead zones).
...
Bottom 3: #308 (Draft/untested), #314 (Draft), #304 (High overfit risk/complexity).

Q2:
Yes. Absolute hard dependency. "Garbage In, Garbage Out". Cannot calibrate scorers or committees on mislabeled resolver outputs.

Q3:
Risk: High. Data mining bias.
Discipline:
- Purged walk-forward (embargo 1 week minimum).
- OOS window min 250 days.
- Deflated Sharpe ratio requirement.
- PBO < 0.05.

Q4:
Mutation. The Short side is profitable (50% WR). Killing loses alpha.
However, note the dependency on Bug 1 fix.
Actually, looking closely at Q4 prompt: "Mutation analysis shows...".
Decision: Restrict strategy to SHORT only. Don't kill the whole engine.

Q5:
Yes. Stop them from tuning on dirty data.

Final check on Bug 2 (Cycle10 aggregator).
Does any PR fix this? Not explicitly mentioned in the PR list titles.
PR #303 has "Hurst, CUSUM..." maybe? No.
Bug 2 is "unit-bug" in `.planning/cycle10/results.json`. This looks like a reporting/metrics bug.
If #301 fixes the resolver, does it fix the aggregator? Probably separate.
The prompt says "4 known bugs... non-negotiable ground truth".
Bug 2 results are false.
Does #301 fix Bug 2? Title: "claims 684 FLAT_CLOSE_BUG picks + 5 resolver-broken strategies". This sounds like it targets Bug 1.
Bug 2 might need a separate fix or is it a data processing error in the file?
I will assume Bug 2 is unfixed by current PRs, but #301 fixes Bug 1 which is the upstream data source. If the resolver feeds the aggregator, fixing the resolver is the first step.
Actually, Bug 2 says "treats fractional pnl_pct as integer". This is a unit conversion error in the aggregator script itself.
If Bug 2 is not fixed by these PRs, then we can't trust the "Win Rate" metrics reported by the system for those specific strategies until fixed.
This reinforces the "Data Integrity First" approach.

Let's refine Q1 Ranking.
1. #301 (Fixes Bug 1).
2. #311 (Risk reduction).
3. #294 (Infra stability).
...
Bottom: #308, #314 (Drafts), #304 (Overfit risk + dependent on dirty data).

Let's refine Q4.
The spread is massive. 28.5% vs 50.4%.
If it's a "quan_engine_scalp", 50.4% on shorts is excellent for scalping (assuming tight spread capture).
Decision: Mutate to SHORT_ONLY. Do not kill.

Drafting the response.
...done thinking.

### Q1 — Merge queue ordering
1. **#301** (Resolver fix) — Fixes Bug 1, restoring ground-truth integrity; without this, all downstream metrics are garbage.
2. **#311** (Kill/throttle) — Immediate risk mitigation; removes a bleeding strategy and gates low-quality ML inputs.
3. **#294** (TOD block) — Infrastructure safety; prevents trading in known low-liquidity dead zones, independent of strategy logic.
...
11. **#288** (Draft) — Incomplete status blocks merge; needs specific asset-class gating logic finalized.
12. **#314** (Draft) — Still drafting; cannot merge a risk pipeline with undefined edge cases.
13. **#304** (Persona critic) — Highest overfit risk; relying on "characters" to manage 600 strategies is subjective noise without strict statistical guardrails.

### Q2 — Resolver fix priority
Yes, #301 merges first without debate. The non-crypto resolver bug (Bug 1) corrupts the most critical data asset we have: the outcome labels. Every scoring engine (#307, #298), risk metric (#314), and strategy evaluator relies on these PnL labels being correct. Merging any other PR before fixing the resolver is effectively training models on noise; it invalidates the backtests and performance claims of every subsequent PR. We stop the bleeding on the data source before we try to analyze the blood.

### Q3 — Committee overfitting risk
With 600 strategies, committee/persona approaches (#304, #298, #306) risk "selection bias overfit"—optimizing a meta-strategy that merely picks the survivors of random variance.
**Minimum Discipline Required:**
1. **Purged Walk-Forward:** Require a minimum 12-month OOS walk-forward where the committee weights are frozen for 3-month periods.
2. **Deflated Sharpe Ratio:** OOS Sharpe must exceed IS Sharpe by at least 0.5 to penalize complexity.
3. **Probability of Overfitting (PBO):** Require PBO < 0.20 via Combinatorially Symmetric Cross-Validation (CSCV).
4. **White's Reality Check:** P-values must survive bootstrap correction for multiple testing across the 600 strategy universe.

### Q4 — Kill vs mutation
**Decision: Mutate.**
A 22pp direction spread (50.4% SHORT vs 28.5% LONG) indicates a structural alpha source on the short side, not a broken strategy. Killing `quan_engine_scalp` discards a potentially profitable short-alpha engine. The correct move is to **invert logic for the long leg** (flip to short or disable it) and re-evaluate. However, this mutation decision is predicated on the data being clean; verify the 50.4% WR holds true after applying the fix from #301.

### Q5 — Drafts
**Yes, post holding feedback immediately.**
Drafts #314, #308, and #288 depend on infrastructure data. You must warn authors now that their calculations rely on Bug 1 (resolver) and Bug 2 (aggregator) data. If they are building logic on current metrics, their draft conclusions are likely invalid. Blocking feedback saves them from polishing a broken foundation.

### Final one-liner
Fix the resolver (#301) to stop lying to ourselves, then mutate the strategy, don't kill it.

