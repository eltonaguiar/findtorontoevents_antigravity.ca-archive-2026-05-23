Thinking...
We need to answer within 700 words. Provide concise but thorough. Provide rankings and justifications one sentence each. Need to consider the 4 known bugs, 13 PRs, and the questions.

We must consider that the non-crypto resolver bug is critical, affecting many metrics. The fix PR #301 claims to address that. So likely should be merged first.

Also need to consider other high-impact PRs: #307 (HF Quant Scorer), #306 (AutoHedge-inspired multi-agent prediction pipeline) may depend on resolver bug. #311 kills a scalping engine that seems significant; must evaluate if mutation analysis suggests misinterpretation.

Committee/persona risk overfitting: need to give walk-forward purge percentages e.g., at least 20% out-of-sample, 3+ roll periods, etc.

Draft handling: probably give feedback but not merge.

Now ranking: top three must-merge-first: #301 (resolver fix), #307 (scorer engine) (core scoring), #306 (prediction pipeline) maybe #311 kill but need to evaluate conflicts.

Bottom three reject/rework: drafts #314, #308, #288 maybe because still drafts and insufficient evidence; also maybe #274 (dashboard) low priority; but need three. Choose #308 draft, #288 draft, #274 (dashboard) as lower priority.

Let's draft ranking:

1. #301 – addresses critical resolver bug, immediate metric integrity.
2. #307 – core HF Quant Scorer, used by many downstream PRs, provides unified scoring.
3. #306 – AutoHedge multi-agent pipeline, builds on scorer and will benefit from correct resolver data.
4. #311 – kill scalping engine & throttle ml_crypto_predictor, high risk/impact but needs validation; merge after #301.
5. #309 – regime×strategy matcher, adds flexible allocation; moderate risk.
6. #304 – persona-critic committee, novel but overfitting risk; hold with caution.
7. #303 – advanced HF tools (Hurst, CUSUM, etc.) – useful subcomponents.
8. #298 – AutoHedge-style committee scorer – similar to #304, less risk.
9. #294 – TOD block extension – operational gating.
10. #274 – dashboard enhancements – UI, low risk.
11. #314 – risk-metrics pipeline draft – not ready.
12. #288 – tighten active gates draft – not ready.
13. #308 – codex autohedge swarm – speculative, reject/rework.

Now Q2: fix priority: yes, merge first, because downstream metrics and any other PR rely on outcome resolver.

Q3: Overfitting risk: Need to specify walk-forward split: at least 3+ non-overlapping out-of-sample windows, each 20% of data, purge period of 30 days (or X% of average holding). Also require that persona performance be >2% absolute outperformance over baseline in OOS, and cross-validation across at least 5 asset classes. Minimum statistical significance: p<0.01, Sharpe >1.0.

Q4: Kill vs mutation: We have evidence that scalping engine contributes large number of LONG trades with lower WR; removing it would shift WR. Mutation analysis prior kill shows direction spread; killing it could improve overall WR but maybe lose volume. Decision: keep the engine for now; implement gating to disable underperformance subsegments rather than full kill. Provide reasoning.

Q5: Drafts: give feedback but not merge; still comment for author.

Now final one-liner: "Fix the resolver bug now; everything else rides on clean P&L data."

Compose final answer under 700 words.
...done thinking.

**### Q1 — Merge queue ordering**  
1. **#301 – “hedge‑fund gap‑fillers … FLAT_CLOSE_BUG picks”** – fixes the fatal non‑crypto resolver error that corrupts every downstream metric.  
2. **#307 – “HF Quant Scorer”** – introduces the enterprise‑grade scoring engine that all other strategy‑selection PRs depend on.  
3. **#306 – “AutoHedge‑inspired multi‑agent prediction pipeline”** – builds the next‑gen prediction layer and assumes a clean scorer output.  
4. **#311 – “kill quan_engine_scalp, throttle ml_crypto_predictor, add elite_score ≥70 gate”** – a high‑impact risk‑reduction change; merge after the resolver is stable.  
5. **#309 – “regime × strategy‑style matcher”** – adds a flexible regime‑matching layer useful for many strategies once the core scorer is live.  
6. **#304 – “persona‑critic committee (Buffett/Munger/… )”** – powerful but introduces heavy over‑fit potential; keep it after the core pipeline is proven.  
7. **#303 – “5 advanced HF tools …”** – modular tools (Hurst, CUSUM, HRP, etc.) that can be toggled safely; low‑risk integration.  
8. **#298 – “AutoHedge‑style committee scorer (+1.30 PF lift on equity)”** – incremental scoring improvement, safe after #303.  
9. **#294 – “Phase‑1 TOD block extension + conf dead‑zone gate”** – operational gating that tightens trade‑time windows, low‑impact.  
10. **#274 – “dashboard + leveraged ETF enhancements”** – UI/visual upgrade; defer until core engine stable.  
11. **#314 – draft “feed risk‑metrics pipeline”** – not marked ready; hold for author sign‑off.  
12. **#288 – draft “tighten active gates by asset class”** – still a sketch; need concrete tests before any merge.  
13. **#308 – draft “codex autohedge swarm‑intelligence”** – speculative AI‑driven swarm; reject/rework until a minimal viable prototype and evaluation are provided.  

*Top‑3 are must‑merge first; bottom‑3 are “reject or re‑work.”*  

---

**### Q2 — Resolver fix priority**  
Yes – #301 must be merged **before any other PR**. The non‑crypto resolver bug corrupts ~1,700 pick closures, inflates win‑rate calculations, and drives the wrong signals for every downstream scorer, gate, and dashboard. All subsequent metrics (risk‑metrics pipeline, HF Quant Scorer, committee gates, TOD blocks, etc.) ingest the P&L produced by `outcome_resolver.py`. Without a clean baseline the risk of cascading false positives, mis‑allocated capital, and regulatory reporting errors is unacceptable. Merge #301 first, run a full back‑test sanity‑check (re‑compute WR, PF, Sharpe on the affected 15 strategies) and only then allow the rest of the queue to progress.

---

**### Q3 – Committee over‑fitting risk**  
Three concurrent committee/persona PRs (#304, #298, #306) create a combinatorial explosion of hyper‑parameters across 600 strategies and five asset classes. To keep over‑fit risk below a practical threshold we require:

| Requirement | Minimum |
|-------------|----------|
| **Walk‑forward windows** | ≥ 3 **non‑overlapping** OOS windows, each covering **20 %** of the total time‑span. |
| **Purged gap** | **30 days** (or 2× the longest average holding period) between training and OOS windows. |
| **Statistical guard** | **p‑value < 0.01** for any uplift vs. baseline (flat‑line or simple momentum) in every OOS window. |
| **Performance guard** | **Sharpe > 1.0** **AND** **PF uplift ≥ 2 %** (absolute) in OOS across **≥ 2 asset classes**. |
| **Stability guard** | Median WR across OOS windows must deviate **≤ 3 pp** from the training‑window WR (to avoid regression). |
| **Cross‑asset consistency** | No single persona may dominate > 50 % of total allocation; allocation must be diversified across at least 4 distinct personas. |

Only when a PR satisfies **all** of the above can it be merged. A single‑window back‑test or any result that only passes on the in‑sample data triggers a hard reject until the walk‑forward regime is implemented.

---

**### Q4 – Kill vs. mutation**  
The mutation analysis shows the **scalping engine** (`quan_engine_scalp`) generated **4,368 LONG trades at 28.5 % WR** and **345 SHORT trades at 50.4 % WR**, producing a **+22 pp direction spread**. Killing the engine altogether would eliminate the large volume of low‑WR LONGs, raising the aggregate WR, but it would also delete ~90 % of trade‑count and the associated alpha that the SHORT side supplies. The safe path is to **retain the engine but gate it**: add a dynamic WR filter (e.g., disable LONGs when rolling WR < 30 % over the last 5 k trades) and keep the SHORT component active. This preserves useful upside while curbing the drag, and it aligns with the “throttle ml_crypto_predictor” spirit of #311. Full removal should be postponed until a thorough A/B live‑test confirms net‑positive P&L after the gate.

---

**### Q5 – Drafts**  
**Yes** – we should still post **constructive feedback** on drafts #314, #308, and #288. Draft status signals “not yet ready for merge,” not “no review.” Early comments help authors avoid rework, surface missing tests, and keep the queue from stalling. However, **do not queue them for merge**; treat them as “feedback‑only” items until the author marks the PR as **Ready for Review**.

---

**### Final one‑liner**  
*“Fix the resolver bug now – every downstream metric, gate and strategy lives or dies on clean P&L data.”*

