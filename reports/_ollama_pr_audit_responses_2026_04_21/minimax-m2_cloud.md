Thinking...
The user asks for a detailed analysis within 700 words, structured with specific headings. Let's break down the five questions and the final one-liner.

First, we need to understand the context:

- Trading system multi-asset, ~600 strategies, multiple agents. 13 open PRs, 4 critical bugs.

- Known bugs:

  1. Non-crypto resolver live-close bug: closes non-crypto picks at live yfinance spot instead of TP/SL touch. Affects ~1700+ picks across 15 strategies.

  2. Cycle10 aggregator unit-bug: treats fractional pnl_pct as integer-%, causing false 0% WR on non_crypto_consensus and false 8.7% on cta_commodity_momentum_term.

  3. HL leaderboard null-displayName collapse: fixed (commit 1dc8c79c83). Already fixed.

  4. FOREX HC fallback parity drift: fixed for peer branch but 4th Python mirror tools/hc_gates_python.py still has CRYPTO/EQUITY drift.

- The 13 PRs: titles listed. Some are drafts.

We need to answer each question concisely, under 700 words total, with the specified format. We need to rank the PRs (top 3 must-merge-first, bottom 3 reject/rework). Provide justification for each in one sentence.

- The must-merge-first should be PRs that fix core bugs or address critical infrastructure issues that affect metrics. The bottom ones might be lower priority or have overlapping functionality.

Given that bug #1 (non-crypto resolver) is critical, and PR #301 claims to fix FLAT_CLOSE_BUG. So #301 is likely top priority. Also, PR #311 kills quan_engine_scalp, but we have to consider the direction spread.

- The PRs related to scoring (e.g., #307, #303) might be important but not as urgent as bug fixes.

- The drafts: #314, #308, #288. Should we give feedback? The user asks if we should still post holding feedback to them, or leave drafts alone until marked ready.

Now, let's think about each PR and its content:

- #314 DRAFT: feed risk-metrics pipeline (author awaiting reviewer sign-off). This is about risk metrics, but it's a draft. Not critical.

- #311: kill quan_engine_scalp, throttle ml_crypto_predictor, add elite_score ≥70 gate. This is about improving the pipeline, but the kill might have consequences (the direction spread issue). Could be important.

- #309: regime × strategy-style matcher (replaces #305, complements #307). This seems like a new feature for matching regimes and strategies. Might be useful but not critical.

- #308 DRAFT: codex autohedge swarm-intelligence. Draft, about swarm intelligence for autohedge. Not critical.

- #307: HF Quant Scorer — comprehensive hedge-fund-grade scoring engine. This seems important for scoring, but perhaps not as urgent as fixing bugs.

- #306: AutoHedge-inspired multi-agent prediction pipeline. Another multi-agent pipeline, but might be similar to #308.

- #304: persona-critic committee (Buffett/Munger/Druckenmiller/Taleb/Burry). This is about persona-based committees. Overfitting risk is a concern.

- #303: 5 advanced HF tools — Hurst, CUSUM, Vol-sizer, HRP, MTF ensemble. These are tools, but might not be critical.

- #301: hedge-fund gap-fillers — claims 684 FLAT_CLOSE_BUG picks + 5 resolver-broken strategies. This is about fixing bugs (FLAT_CLOSE_BUG and resolver issues). This seems critical because it addresses the known bugs.

- #298: AutoHedge-style committee scorer (+1.30 PF lift on equity, mixed elsewhere). Another committee scorer, but with lift. Might be important but need to check overfitting.

- #294: Phase-1 TOD block extension + conf dead-zone gate. This is about trade-on-docker block extension and configuration. Not critical.

- #288 DRAFT: tighten active gates by asset class. Draft, about tightening gates. Not critical.

- #274: dashboard + leveraged ETF enhancements. Not critical.

Now, the known bugs: bug #1 is critical and affects metrics. Bug #2 is about unit conversion, also affects metrics. Bug #3 is fixed. Bug #4 is partially fixed but still has drift in one mirror.

PR #301 seems to address bug #1 and maybe bug #2? It mentions FLAT_CLOSE_BUG and resolver-broken strategies. So it's directly related to known bug #1. Possibly also to bug #2? Not sure.

Bug #2 is about cycle10 aggregator unit-bug, which is in `.planning/cycle10/results.json`. That might be a data processing issue, not necessarily a code fix in a PR. But PR #301 might address some resolver issues, which could be related.

Given that bug #1 is critical and affects all other PRs' metrics, PR #301 should be merged first.

Now, ranking:

Top 3 must-merge-first: #301 (critical bug fix), #311 (maybe important for gating, but also kills something), #307 or #303? But #311 has the direction spread issue. However, we need to consider the conflict detection in Q4. But for merge ordering, we might want to merge #301 first, then maybe #311 if it's safe, but we need to resolve the kill vs mutation. The user asks for ranking assuming all pass their own tests. But we have to consider the known bugs. Since #301 fixes critical bugs, it's top priority.

Then, perhaps #311 is about gating, but we might want to merge #309 or #307 after #301? But we need to consider the overfitting risk for committee PRs. However, the user wants top-3 must-merge-first, bottom-3 reject or rework.

Let's list the PRs in order of priority:

1. #301 (bug fix, critical)

2. #311 (gating and elite score, but has the kill issue; however, if we assume it passes tests, it might be okay, but we have to address Q4)

3. #307 (scoring engine, important for metrics)

But we also have #309 (regime matcher) which complements #307, so maybe #309 should be merged after #307? But the user wants top-3 must-merge-first, so we need to pick three that are critical.

Alternatively, #294 might be important for TOD block, but not as critical.

Given that #301 fixes critical bugs, it's definitely top. #311 is about killing a component and adding gates, which could be important for reducing noise. #307 is a scoring engine that might be used by other PRs, so it's important.

Now, bottom 3: perhaps drafts that are not ready, or PRs that are not critical. #314, #308, #288 are drafts, but #314 is about risk metrics, which might be important but it's a draft. #308 is about swarm intelligence, not critical. #288 is about tightening gates, but it's a draft.

Other PRs that might be lower priority: #274 (dashboard enhancements), #294 (TOD block extension), #303 (tools), #298 (committee scorer but with overfitting risk), #304 (persona committee, overfitting risk), #306 (multi-agent pipeline), #309 (regime matcher), #306 and #308 similar.

Perhaps bottom 3: #314 (draft, not ready), #308 (draft, not ready), #288 (draft, not ready). But #314 is a draft, but it's about risk metrics, which is important, but since it's a draft, we might not merge it yet. The user says "draft-handling" in Q5, so we need to address that.

But for ranking, we need to consider that drafts are not ready, so they should be at the bottom. However, the user says "assuming all pass their own tests", but drafts might not have passed tests. But the user says "rank the 13 PRs by the order you'd merge them, ASSUMING all pass their own tests." So we assume they are all ready for merging, but we have to consider the content.

Perhaps we should not merge drafts until they are ready, but for ranking, we can put them at the bottom if they are not critical.

Now, let's think about the overfitting risk in Q3. The user asks for specific cutoffs. We need to provide numeric cutoffs for purged walk-forward discipline.

Given 600 strategies and multi-asset data, committee/persona-based selection could overfit. We need to require a minimum number of walk-forward periods, or a minimum number of trades, or a maximum overfitting ratio.

The user mentions "minimum purged walk-forward discipline", so we need to specify a walk-forward testing methodology.

Typically, we might require at least 10 walk-forward periods, with a minimum of 100 trades per period, and a maximum overfitting ratio (like Profitable vs. Random) or a maximum drop in performance in out-of-sample.

But we need to give specific cutoffs.

Now, for Q4: PR #311 wants to kill quan_engine_scalp. The mutation analysis shows LONG 4368 trades @ 28.5% WR vs SHORT 345 @ 50.4% (22pp direction spread). So killing it might remove a profitable short strategy? But the long side is worse. The user asks: kill vs mutation-before-kill: which is right?

We need to decide whether to kill it entirely or mutate it (e.g., keep only short side, or adjust).

The data shows that the short side has higher win rate (50.4% vs 28.5%), so perhaps we should mutate it to keep only the short side, or adjust the strategy.

So, we might recommend mutation before kill, i.e., keep the short side or adjust.

Now, for Q5: drafts. Should we give feedback? The user asks: "Should we still post holding feedback to them, or leave drafts alone until they're marked ready?"

We should probably give feedback even if they are drafts, because the author is waiting for reviewer sign-off for #314. But #308 and #288 are drafts, but we can still provide feedback to guide them.

Now, let's write the answer.

We need to keep it under 700 words. The user wants the output format as specified.

Let's draft the response:

### Q1 — Merge queue ordering

1. #301 (critical bug fix for FLAT_CLOSE_BUG and resolver issues, must be first to ensure metrics integrity)

2. #311 (gating and elite score, but need to resolve kill vs mutation before merging)

3. #307 (comprehensive scoring engine, needed for consistent metrics across strategies)

... and then list the rest in order, but the user wants top-3 and bottom-3 specifically. The user says "Rank the 13 PRs by the order you'd merge them, ... Top-3 must-merge-first; bottom-3 are 'reject or rework.' Justify each in one sentence."

So we need to list all 13 in order, but with top-3 and bottom-3 highlighted. The user says "Top-3 must-merge-first; bottom-3 are 'reject or rework.'" So we need to specify which are top-3 and which are bottom-3.

Let's list them in order:

1. #301 (must-merge-first, bug fix)

2. #311 (must-merge-first, but with caution)

3. #307 (must-merge-first, scoring engine)

4. #309 (regime matcher, complements #307)

5. #303 (advanced tools, but not critical)

6. #298 (committee scorer, but overfitting risk)

7. #304 (persona committee, overfitting risk)

8. #306 (multi-agent pipeline, similar to #308)

9. #294 (TOD block extension, not critical)

10. #274 (dashboard enhancements, not critical)

11. #314 (draft, risk metrics, but not ready)

12. #308 (draft, swarm intelligence, not ready)

13. #288 (draft, tightening gates, not ready)

But we need to justify each in one sentence. Let's do that.

Now, for Q2: about resolver fix priority. We need to say that yes, PR #301 should merge first because it fixes critical bugs that affect metrics for all other PRs.

Q3: committee overfitting risk. We need specific numeric cutoffs. Let's say: require at least 10 walk-forward periods with a minimum of 200 trades per period, and a maximum overfitting ratio (e.g., in-sample profit factor / out-of-sample profit factor) of less than 1.5, and a minimum out-of-sample win rate no more than 10% below in-sample.

But we need to be specific. The user says "minimum purged walk-forward discipline", so we might require that the strategy is tested on at least 10 walk-forward periods, with no look-ahead bias, and the out-of-sample performance is within 20% of in-sample.

Let's think of typical overfitting thresholds. In quant finance, a common rule is that the in-sample Sharpe ratio should be at least 2, and the out-of-sample Sharpe ratio should be at least 1, or the drop should be less than 50%.

But we need to give specific cutoffs for committee/persona selection.

Given that there are 600 strategies, we might want to use a rigorous cross-validation. Let's say:

- Minimum 10 walk-forward periods, each with at least 100 trades.

- The out-of-sample profit factor must be at least 70% of the in-sample profit factor (i.e., no more than 30% drop).

- The out-of-sample win rate must be within 5 percentage points of the in-sample win rate.

But we need to consider the multi-asset nature. Perhaps we need to test each asset class separately.

But the user asks for specific cutoffs, so let's provide numbers.

Q4: kill vs mutation. We need to decide. Based on the data, the short side has higher win rate, so we should mutate (e.g., keep short only, or adjust) rather than kill entirely.

Q5: drafts. We should provide feedback even if they are drafts, especially #314 which is awaiting reviewer sign-off. For #308 and #288, we can provide high-level feedback but wait for them to be ready.

Now, let's write the answer in the required format.

We need to keep it under 700 words. Let's count: The user wants each justification in one sentence, so for 13 PRs, that's 13 sentences. Plus the other sections. Let's aim for concise.

First, Q1: list the 13 PRs in order with one-sentence justification.

Let's draft:

### Q1 — Merge queue ordering

1. #301 – Fixes critical FLAT_CLOSE_BUG and resolver errors that corrupt metrics for all other PRs.
2. #311 – Implements elite_score gate and throttles noisy predictors, but must resolve LONG/SHORT split before merging.
3. #307 – Provides hedge-fund-grade scoring engine needed for consistent strategy evaluation.
4. #309 – Complements #307 with regime×style matching, improving signal quality.
5. #303 – Adds advanced HF tools (Hurst, CUSUM, etc.) but not critical for core functionality.
6. #298 – Committee scorer shows +1.30 PF lift but requires rigorous walk-forward validation.
7. #304 – Persona committee introduces overfitting risk; needs strong purged walk-forward evidence.
8. #306 – Multi-agent pipeline similar to #308; lower priority until swarm intelligence is proven.
9. #294 – Extends TOD block and adds dead-zone gate; not critical for live trading.
10. #274 – Dashboard enhancements; useful but not blocking any core bug fixes.
11. #314 – Draft risk-metrics pipeline; valuable but not ready for merge.
12. #308 – Draft swarm intelligence; too early to assess, needs concrete results.
13. #288 – Draft tightening gates; not critical, wait for full proposal.

But the user says "Top-3 must-merge-first; bottom-3 are 'reject or rework.'" So in the list, we need to specify which are top-3 and bottom-3. The above list has #301, #311, #307 as top-3, and #314, #308, #288 as bottom-3 (drafts, not ready). But #314 is a draft, but it's awaiting reviewer sign-off, so it might be close to ready. However, the user says in Q5 about drafts, so we can address that.

Now, for Q2:

### Q2 — Resolver fix priority

Yes, PR #301 must merge first because it fixes the non-crypto resolver live-close bug (bug #1) that causes ~1700+ mislabeled picks, corrupting the metrics used by all other PRs for backtesting and live evaluation. Without this fix, any PR relying on outcome_resolver data will produce false performance numbers.

Now, Q3:

### Q3 — Committee overfitting risk

Given 600 strategies and multi-asset data, committee/persona selection risks overfitting by cherry-picking favorable regimes. Require at minimum: (1) 10 purged walk-forward periods with ≥200 trades per period, (2) out-of-sample profit factor ≥70% of in-sample (max 30% drop), (3) out-of-sample win rate within ±5 percentage points of in-sample, and (4) no look-ahead bias in feature construction. Any committee failing these cutoffs must be reworked or rejected.

Now, Q4:

### Q4 — Kill vs mutation

The data shows SHORT trades have 50.4% WR vs LONG 28.5% WR, a 22pp spread. Instead of killing quan_engine_scalp entirely, mutate it to retain only the short side (or weight short heavily) and re-test. This preserves a potentially profitable signal while removing the underperforming long leg, avoiding a 22pp win-rate drop.

Now, Q5:

### Q5 — Drafts

Yes, post holding feedback even to drafts. #314 is explicitly awaiting reviewer sign-off, so provide concrete feedback now to avoid later rework. For #308 and #288, give high-level guidance (e.g., required validation steps) but do not block; let authors mark ready when they have results. Drafts should not merge until ready, but feedback accelerates maturity.

Now, final one-liner:

### Final one-liner

Fix the resolver bug first (#301), then validate committees with strict walk-forward rules, and only then merge scoring engines (#307) and gating (#311) after resolving the quan_engine_scalp mutation.
...done thinking.

### Q1 — Merge queue ordering

1. **#301** – Fixes critical FLAT_CLOSE_BUG and resolver errors that corrupt metrics for all other PRs.  
2. **#311** – Implements elite_score gate and throttles noisy predictors, but must resolve LONG/SHORT split before merging.  
3. **#307** – Provides hedge-fund-grade scoring engine needed for consistent strategy evaluation.  
4. **#309** – Complements #307 with regime×style matching, improving signal quality.  
5. **#303** – Adds advanced HF tools (Hurst, CUSUM, etc.) but not critical for core functionality.  
6. **#298** – Committee scorer shows +1.30 PF lift but requires rigorous walk-forward validation.  
7. **#304** – Persona committee introduces overfitting risk; needs strong purged walk-forward evidence.  
8. **#306** – Multi-agent pipeline similar to #308; lower priority until swarm intelligence is proven.  
9. **#294** – Extends TOD block and adds dead-zone gate; not critical for live trading.  
10. **#274** – Dashboard enhancements; useful but not blocking any core bug fixes.  
11. **#314** – Draft risk-metrics pipeline; valuable but not ready for merge.  
12. **#308** – Draft swarm intelligence; too early to assess, needs concrete results.  
13. **#288** – Draft tightening gates; not critical, wait for full proposal.  

### Q2 — Resolver fix priority

Yes, PR #301 must merge first because it fixes the non-crypto resolver live-close bug (bug #1) that causes ~1700+ mislabeled picks, corrupting the metrics used by all other PRs for backtesting and live evaluation. Without this fix, any PR relying on outcome_resolver data will produce false performance numbers.

### Q3 — Committee overfitting risk

Given 600 strategies and multi-asset data, committee/persona selection risks overfitting by cherry-picking favorable regimes. Require at minimum: (1) 10 purged walk-forward periods with ≥200 trades per period, (2) out-of-sample profit factor ≥70% of in-sample (max 30% drop), (3) out-of-sample win rate within ±5 percentage points of in-sample, and (4) no look-ahead bias in feature construction. Any committee failing these cutoffs must be reworked or rejected.

### Q4 — Kill vs mutation

The data shows SHORT trades have 50.4% WR vs LONG 28.5% WR, a 22pp spread. Instead of killing quan_engine_scalp entirely, mutate it to retain only the short side (or weight short heavily) and re-test. This preserves a potentially profitable signal while removing the underperforming long leg, avoiding a 22pp win-rate drop.

### Q5 — Drafts

Yes, post holding feedback even to drafts. #314 is explicitly awaiting reviewer sign-off, so provide concrete feedback now to avoid later rework. For #308 and #288, give high-level guidance (e.g., required validation steps) but do not block; let authors mark ready when they have results. Drafts should not merge until ready, but feedback accelerates maturity.

### Final one-liner

Fix the resolver bug first (#301), then validate committees with strict walk-forward rules, and only then merge scoring engines (#307) and gating (#311) after resolving the quan_engine_scalp mutation.

