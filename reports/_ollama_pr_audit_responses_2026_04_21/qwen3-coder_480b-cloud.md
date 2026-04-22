```
### Q1 — Merge queue ordering
1. **#301** – Must merge first if it truly fixes the flat-close resolver bug, as all downstream metrics depend on accurate pick closure.
2. **#307** – HF Quant Scorer is infrastructural and unlocks consistent evaluation across strategies; merging early enables better validation of others.
3. **#294** – TOD block extension with dead-zone gating provides immediate risk control benefit for live trading windows.

Bottom 3:
- **#314 (DRAFT)** – Not ready; lacks sufficient testing or clarity for integration.
- **#308 (DRAFT)** – Autohedge swarm logic unproven at scale; needs maturity before consideration.
- **#274** – Dashboard enhancements are low-priority polish compared to systemic correctness issues.

### Q2 — Resolver fix priority
Yes, PR #301 must merge **first**, assuming it fully resolves `outcome_resolver.py:384-405`. Since this bug mislabels over 1700 picks and skews performance metrics across 15 strategies, any PR merged before its fix will generate invalid backtests and live evaluations. All other PRs’ outputs—especially scorers, aggregators, and dashboards—are compromised unless based on clean resolved outcomes. Merging anything ahead of this fix risks polluting the system state irreversibly.

### Q3 — Committee overfitting risk
Minimum required discipline: Walk-forward period ≥ 252 days, purged lookback ≥ 18 months, in-sample max 33% of total data. For multi-agent committees like Buffett/Taleb hybrids (#304) or AutoHedge-style predictors (#298/#306), insist on Sharpe degradation < 0.15 when tested out-of-sample versus in-sample. Require minimum n=5 non-overlapping folds with p-value > 0.10 on paired t-test between in- and out-of-sample returns. Anything less is high-risk storytelling, not signal generation.

### Q4 — Kill vs mutation
Do **mutation analysis first**. Killing `quan_engine_scalp` without understanding why SHORTs have a 22pp higher WR than LONGs ignores a potential edge asymmetry. If mutations confirm structural flaws in long-side scalp behavior, then kill with justification. Otherwise, refine the engine instead of discarding it. Blind deletion risks throwing away profitable capacity masked by poor parameterization or execution timing—especially given the strong directional bias shown here.

### Q5 — Drafts
No. Do not post detailed feedback on drafts until authors mark them ready. Drafts signal WIP and may change significantly. Premature critique adds noise, discourages exploration, and wastes reviewer cycles better spent on stable code paths. Hold formal reviews for draft-to-ready transitions only, unless specifically requested by author for guidance.

### Final one-liner
Fix the outcome resolver now—everything else depends on trustworthy trade closures.
```

