Thinking...
Hmm, this is a complex quant trading system audit with multiple PRs and critical bugs. The user needs a structured merge priority decision under tight constraints. 

First, I need to prioritize fixing the known data integrity bugs before any enhancements, so PR #301 addressing the resolver bug must be top. Then the cycle10 unit bug fix because it affects metrics. The third should be the already-fixed HL leaderboard since it's a simple deploy. 

For the resolver priority question, yes, it's foundational - all other PRs depend on clean data. For committee overfitting, I'll specify concrete walk-forward requirements like 5-year data and 30% purge. The kill decision needs mutation testing first given the directional spread. Drafts should get feedback to unblock authors. 

The one-liner should emphasize data integrity as the non-negotiable foundation.
...done thinking.

### Q1 — Merge queue ordering
1. **#301** (fixes critical resolver bug and broken strategies, restoring data integrity)
2. **Cycle10 hotfix** (not listed but required; must fix aggregator unit-bug before any scoring/committee PRs)
3. **#274** (dashboard enhancements provide visibility into bug fixes and system health)
4. #307 (HF Quant Scorer provides robust foundation for strategy evaluation)
5. #303 (advanced tools improve signal quality without overfitting risk)
6. #309 (regime matcher improves allocation but depends on clean data)
7. #298 (committee scorer has some validation but requires further walk-forward proof)
8. #304 (persona-critic committee is high-risk for narrative overfitting without strict purge)
9. #306 (multi-agent pipeline is complex and depends on resolved data)
10. #311 (kill decision requires mutation testing first; too impactful to merge blindly)
11. #308 DRAFT (autohedge swarm too experimental without live testing)
12. #294 (TOD block extension is tactical, not urgent)
13. #288 DRAFT (asset-class gates need deeper analysis to avoid unintended constraints)

### Q2 — Resolver fix priority
Yes, PR #301 must merge first if it genuinely fixes the non-crypto resolver live-close bug. All strategy evaluation, scoring, and committee PRs (#304, #298, #306, #307, etc.) rely on accurate pick outcome labeling. Merging them atop corrupted data would compound errors, invalidating their performance claims and necessitating costly re-evaluation. The resolver is foundational infrastructure—fix data generation before building atop it.

### Q3 — Committee overfitting risk
Require **minimum 5-year walk-forward with 30% purge** for any committee/persona PR. Specifically:  
- **Out-of-sample period ≥ 2 years** (post-purge)  
- **Strategy pool stability ≤ 15% turnover** per cycle  
- **Cross-validation AUC decay ≤ 0.05** vs. in-sample  
- **Asset-class specificity:** No persona weighting allowed on assets with <100k historical trades (e.g., bonds)  

Reject any PR without these guards.

### Q4 — Kill vs mutation
**Mutation-before-kill.** The 22pp direction spread (LONG 28.5% WR vs SHORT 50.4%) signals a latent edge in reversed signals or regime dependency. Force #311 author to:  
1. Run mutation: invert all quan_engine_scalp signals  
2. Test stratified by volatility regime (VIX <20 vs ≥20)  
3. If inverted signals yield WR >45%, retain and add as counter-trend strategy instead of killing.

### Q5 — Drafts
**Yes, post holding feedback immediately.** Drafts (#314, #308, #288) often block parallel workstreams; early architectural feedback prevents divergent development. Specifically:  
- #314: Request integration points with #307’s scorer  
- #308: Demand conflict analysis with #306’s multi-agent pipeline  
- #288: Require backtest on bug-fixed data (#301) first  

### Final one-liner
**Merge nothing until #301 and the cycle10 hotfix deploy—every other PR is building on corrupted sand.**

