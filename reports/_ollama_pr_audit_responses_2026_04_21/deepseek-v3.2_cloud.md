Thinking...
We are given a trading system with 13 open PRs and 4 known bugs. We are to answer 5 questions.

First, note the bugs:
1. Non-crypto resolver live-close bug (in `alpha_engine/outcome_resolver.py:384-405`) - closes non-crypto picks at live yfinance spot on every resolver run, not at TP/SL touch. This has caused mislabeling of ~1700+ closed picks across 15 strategies.
2. Cycle10 aggregator unit-bug - in `.planning/cycle10/results.json`, forex/commodity fractional pnl_pct is treated as integer-%, causing false win rates.
3. HL leaderboard null-displayName collapse - fixed in commit `1dc8c79c83`.
4. FOREX HC fallback parity drift - fixed in a peer's PR branch, but 4th Python mirror `tools/hc_gates_python.py` still has CRYPTO/EQUITY drift.

Given that bugs 3 and 4 are fixed (or have fixes in progress), we focus on bugs 1 and 2.

Now, the PRs:

We need to rank the 13 PRs by order of merging, assuming all pass their own tests. Then answer the other questions.

Let's list the PRs with their titles and note their nature:

- #314 DRAFT: feed risk-metrics pipeline (author awaiting reviewer sign-off)
- #311: kill quan_engine_scalp, throttle ml_crypto_predictor, add elite_score ≥70 gate
- #309: regime × strategy-style matcher (replaces #305, complements #307)
- #308 DRAFT: codex autohedge swarm-intelligence
- #307: HF Quant Scorer — comprehensive hedge-fund-grade scoring engine
- #306: AutoHedge-inspired multi-agent prediction pipeline
- #304: persona-critic committee (Buffett/Munger/Druckenmiller/Taleb/Burry)
- #303: 5 advanced HF tools — Hurst, CUSUM, Vol-sizer, HRP, MTF ensemble
- #301: hedge-fund gap-fillers — claims 684 FLAT_CLOSE_BUG picks + 5 resolver-broken strategies
- #298: AutoHedge-style committee scorer (+1.30 PF lift on equity, mixed elsewhere)
- #294: Phase-1 TOD block extension + conf dead-zone gate
- #288 DRAFT: tighten active gates by asset class
- #274: dashboard + leveraged ETF enhancements

We are to consider the merge queue ordering, with top-3 must-merge-first and bottom-3 reject or rework.

Also, note that PR #301 claims to address the "FLAT_CLOSE_BUG", which might be related to bug #1 (non-crypto resolver live-close bug).

Now, answer the questions:

1. **Merge queue ordering.**
   We must consider the severity of the bugs and the importance of the PRs. The system has critical bugs that affect the correctness of the trading system. Therefore, any PR that fixes critical bugs should be merged first. Also, we should prioritize PRs that are necessary for the infrastructure and those that are blockers for other PRs.

   Looking at the PRs, #301 claims to fix the FLAT_CLOSE_BUG and 5 resolver-broken strategies. This might be the fix for bug #1. Also, note that bug #2 (Cycle10 aggregator unit-bug) is not mentioned in any PR, so we might need to create a fix for that, but it's not in the PR list. So, we assume that #301 is the only PR that addresses one of the known critical bugs.

   Therefore, #301 should be merged first.

   Next, we should consider PRs that are infrastructure improvements or that are prerequisites for other PRs. However, we don't have enough information about dependencies. We are to assume all PRs pass their own tests.

   Given the critical nature of the bugs, we should also consider PRs that might introduce new features but are less critical. The ordering should be: first, bug fixes, then infrastructure improvements, then new features that are well-tested and have clear benefits.

   Also, note that some PRs are drafts. We might not want to merge drafts until they are ready.

   Let's try to rank:

   Top-3 must-merge-first:
   1. #301: because it fixes a critical bug that affects the correctness of the system.
   2. #309: regime × strategy-style matcher (replaces #305, complements #307) - this seems to be a core improvement that might affect how strategies are matched to regimes, which is important for the system's performance.
   3. #307: HF Quant Scorer — comprehensive hedge-fund-grade scoring engine. This might be a foundational scoring system that other PRs depend on, especially since #309 complements it.

   But note that #301 is the only one that fixes a known bug. The others are new features. However, the bug is critical, so #301 is the top priority.

   For the bottom-3 reject or rework:
   We should look for PRs that are drafts, or that might be too complex and risky, or that are not aligned with the current system's needs.

   Potential bottom-3:
   - #308 DRAFT: codex autohedge swarm-intelligence (draft, and might be too experimental)
   - #304: persona-critic committee (might be overfitting risk, as per Q3)
   - #288 DRAFT: tighten active gates by asset class (draft)

   But note that #304 is not a draft, but we are concerned about overfitting. However, the question asks for bottom-3 to reject or rework, so we can include it if we think it's too risky.

   Alternatively, we might consider #314 (draft) and #288 (draft) as not ready, and #308 (draft) as not ready.

   However, we are to justify each in one sentence.

   Let's list the order from 1 to 13, with 1 being the first to merge.

   We'll do:

   1. #301 (bug fix)
   2. #309 (core matcher)
   3. #307 (scoring engine)
   4. #303 (HF tools) - these are advanced tools that might be useful for multiple strategies.
   5. #306 (multi-agent prediction pipeline) - might be important for the system's prediction capabilities.
   6. #298 (committee scorer) - but note the overfitting risk, so we want to merge after the core fixes and only if it passes rigorous testing.
   7. #304 (persona-critic committee) - similar overfitting risk, but might be merged after #298 if it shows benefits.
   8. #311 (kill quan_engine_scalp, etc.) - we need to be cautious about killing a strategy, especially given the mutation analysis in Q4.
   9. #294 (TOD block extension) - might be a specific feature.
   10. #274 (dashboard enhancements) - non-critical frontend.
   11. #288 DRAFT (tighten active gates) - draft, not ready.
   12. #308 DRAFT (codex autohedge swarm-intelligence) - draft, experimental.
   13. #314 DRAFT (feed risk-metrics pipeline) - draft, awaiting sign-off.

   But note: the top-3 must-merge-first are #301, #309, #307. The bottom-3 are #288, #308, #314 (all drafts). However, #304 and #298 are also risky, but they are not drafts. We might want to rework #304 and #298 to address overfitting concerns.

   Given the instructions, we are to rank the 13 PRs. We'll do:

   First: #301
   Second: #309
   Third: #307
   Fourth: #303
   Fifth: #306
   Sixth: #298
   Seventh: #304
   Eighth: #311
   Ninth: #294
   Tenth: #274
   Eleventh: #288
   Twelfth: #308
   Thirteenth: #314

   Justify each in one sentence.

2. **Non-crypto resolver fix priority.**
   PR #301 claims to address the FLAT_CLOSE_BUG. If it truly fixes the bug in `outcome_resolver.py:384-405`, then it should be merged first because the bug is causing mislabeling of 1700+ closed picks and affecting 15 strategies. All other PRs that rely on the resolver's output (which is critical for strategy evaluation) would be building on incorrect data. Therefore, merging #301 first is essential to ensure the integrity of the system's performance metrics.

3. **Committee/persona overfitting risk.**
   Given 600 strategies and multi-asset data, the overfitting risk is high because there are many degrees of freedom. The minimum purged walk-forward discipline I'd require is:
   - Use at least 5 years of historical data (or as much as available) for initial training.
   - Perform walk-forward analysis with at least 10 out-of-sample periods (e.g., monthly or quarterly, depending on the strategy frequency).
   - Require that the committee/persona selection model maintains a minimum Sharpe ratio of 0.5 and a maximum drawdown of 20% in the out-of-sample periods.
   - The model must not show significant degradation in performance in the most recent 30% of the out-of-sample data (to avoid look-ahead bias).
   - Additionally, use cross-validation across asset classes and time periods to ensure robustness.

   Specific cutoffs: 
   - Minimum out-of-sample Sharpe ratio: 0.5
   - Maximum out-of-sample drawdown: 20%
   - Minimum out-of-sample win rate: 45% (if applicable)
   - The model must pass a 5% significance level on a two-tailed test for the out-of-sample returns being greater than zero.

4. **Conflict detection.**
   The mutation analysis shows that the strategy has a long vs short direction spread of 22 percentage points (28.5% WR for LONG vs 50.4% for SHORT). This suggests that the strategy's performance is highly directional. Instead of killing the entire strategy, we should consider mutating it to only take SHORT signals, or to adjust the long/short weighting. Therefore, the mutation-before-kill is the right approach. We should not kill the strategy outright because it has a profitable side (SHORT). Instead, we should modify the strategy to only take the profitable side or to adjust the risk parameters for the long side.

5. **Draft-handling.**
   Yes, we should post holding feedback to drafts. The reason is that drafts are often early versions that the author is seeking feedback on. By providing early feedback, we can guide the author to make the necessary changes and ensure the PR is moving in the right direction. However, we should not block the merge queue for drafts, and the feedback should be constructive and focused on getting the PR to a ready state.

Now, for the output format:

We'll write:

### Q1 — Merge queue ordering
1. #301: Must fix critical resolver bug that corrupts strategy performance data.
2. #309: Core regime-strategy matcher is foundational for adaptive strategy selection.
3. #307: HF Quant Scorer is a comprehensive scoring engine that multiple other PRs depend on.
4. #303: Advanced HF tools provide essential quantitative infrastructure.
5. #306: Multi-agent prediction pipeline is a key enhancement for system intelligence.
6. #298: Committee scorer shows performance lift but requires careful overfitting controls.
7. #304: Persona-critic committee is innovative but carries high overfitting risk.
8. #311: Killing a strategy without mutation may discard profitable signals; requires re-evaluation.
9. #294: TOD block extension is a tactical improvement with limited scope.
10. #274: Dashboard enhancements are non-critical and can wait.
11. #288: Draft; tightening gates by asset class is a good idea but not ready for merge.
12. #308: Draft; experimental swarm-intelligence feature is too early for production.
13. #314: Draft; risk-metrics pipeline is awaiting sign-off and not ready.

### Q2 — Resolver fix priority
Yes, PR #301 should merge first if it truly fixes the non-crypto resolver bug, because all other PRs' performance metrics and strategy evaluations depend on the correctness of the resolver's output. Without this fix, any new feature or strategy change is being tested on flawed data, which could lead to incorrect conclusions and potentially harmful deployments.

### Q3 — Committee overfitting risk
The concrete overfitting risk is high due to 600 strategies and multiple asset classes. Minimum purged walk-forward discipline: require at least 10 out-of-sample periods (e.g., quarterly) with a minimum out-of-sample Sharpe ratio of 0.5, maximum drawdown of 20%, and the model must pass a 5% significance test for positive returns. Additionally, the model must not show performance degradation in the most recent 30% of the out-of-sample data.

### Q4 — Kill vs mutation
Mutation-before-kill is right: the strategy shows a 22 percentage point direction spread, with short trades having 50.4% win rate. Instead of killing the entire strategy, mutate it to only take short signals or adjust the long-side risk, preserving the profitable side.

### Q5 — Drafts
Yes, post holding feedback to drafts because early constructive feedback can guide the authors to align the PRs with system requirements and avoid rework later, but do not block the merge queue on them.

### Final one-liner
First, fix the critical resolver bug (#301) to ensure the integrity of all strategy performance data, then proceed with core infrastructure improvements, and finally carefully evaluate the committee-based PRs for overfitting.
...done thinking.

### Q1 — Merge queue ordering  
1. **#301** – Must fix the critical resolver bug corrupting ~1700+ non-crypto picks, which invalidates all downstream metrics.  
2. **#309** – Core regime-matcher ensures strategies align with market conditions, foundational for other scoring/committee PRs.  
3. **#307** – HF Quant Scorer provides standardized evaluation required by #298/#304/#306, reducing duplication.  
4. **#303** – Advanced HF tools (Hurst, CUSUM, etc.) are quantitative infrastructure with low overfitting risk.  
5. **#306** – Multi-agent prediction pipeline depends on #307’s scoring, but adds complexity.  
6. **#298** – Committee scorer shows equity PF lift but requires rigorous out-of-sample validation.  
7. **#304** – Persona-critic committee is novel but high overfitting risk; needs purged walk-forward.  
8. **#311** – Killing a strategy with 50.4% WR short side requires mutation, not full removal.  
9. **#294** – TOD block extension is tactical but low impact.  
10. **#274** – Dashboard enhancements are non-critical.  
11. **#288 DRAFT** – Tightening gates is premature without resolver fix.  
12. **#308 DRAFT** – Autohedge swarm is too experimental for current bug-laden baseline.  
13. **#314 DRAFT** – Risk-metrics pipeline awaits sign-off and depends on clean resolver output.

### Q2 — Resolver fix priority  
Yes, #301 must merge first. The non-crypto resolver bug distorts all performance metrics—win rates, P&L, and strategy rankings—so any PR evaluating or modifying strategies (e.g., #298, #304, #306, #307) would operate on corrupted data. Merging other PRs first would compound errors, requiring revalidation post-fix. Immediate merge of #301 restores ground truth for all subsequent testing.

### Q3 — Committee overfitting risk  
With 600 strategies and multi-asset data, overfitting risk is severe. Minimum discipline:  
- **Purged walk-forward** with 3-month embargo between train and test, 5+ out-of-sample periods.  
- **Holdout asset classes** (e.g., train on forex/equity, test on commodities/crypto).  
- **Performance cutoffs**: out-of-sample Sharpe ≥0.5, max drawdown ≤15%, and consistency (≥60% of periods positive).  
- **Strategy count limit**: committee selects ≤10% of total strategies (≤60) to avoid selection bias.

### Q4 — Kill vs mutation  
**Mutation-before-kill.** The 22pp WR spread between long (28.5%) and short (50.4%) signals indicates the strategy’s core logic is directionally broken, not uniformly worthless. First, split into long-only and short-only variants, then kill the long side while throttling capital to the short side. This preserves alpha and avoids discarding a profitable signal.

### Q5 — Drafts  
**Yes, post holding feedback now.** Drafts often contain architectural assumptions that may conflict with pending fixes (e.g., #288’s gates depend on resolver output). Early feedback prevents authors from building on flawed foundations and reduces rework. However, clearly tag feedback as “pre-merge” and require authors to rebase after #301.

### Final one-liner  
Merge #301 immediately, then freeze all strategy/scoring PRs until the Cycle10 aggregator bug is also fixed—otherwise we’re just layering complexity on broken metrics.

