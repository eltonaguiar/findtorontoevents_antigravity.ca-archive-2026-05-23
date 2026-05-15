---
tags: [architecture, engine, dna-mutation, core-system]
created: 2026-05-14
related: [system-overview, winners-registry, mutation-recipe]
---

# DNA Mutation Engine

## Purpose

The DNA Mutation Engine is the **automated strategy generator and lifecycle manager** for the FindTorontoEvents system. It produces strategy variants, evaluates their performance, and enforces auto-kill/promote policies.

## Registry Statistics (as of 2026-05-14)

- **Total strategies tracked**: 884
- **Mutation types deployed**: 4 (INVERSE, WALKFORWARD, PARAMETER_TWEAK, FEAR_GREED_VARIANTS)
- **Active strategies**: To be determined post-kill audit
- **Promoted strategies**: 0 (auto-promote not yet triggered)
- **Killed strategies**: 11 (auto-kill triggered)

## Mutation Type Distribution

| Type              | Count | Avg WR  | Avg PF   | Status      |
|-------------------|-------|---------|----------|-------------|
| INVERSE           | 408   | 74.6%   | 44.28    | ✅ Gold     |
| WALKFORWARD       | 374   | 70.6%   | 4.07     | ✅ Gold     |
| FEAR_GREED_VARIANTS| 102  | 58.2%   | 1.85     | ⚠️ Baseline |
| PARAMETER_TWEAK   | 34    | 81.8%   | N/A      | ⚠️ Thin data|

## Auto-Kill & Promote Rules

**Gate thresholds (applied after min_trades_before_eval = 5):**

### Kill Conditions (ANY triggers kill)
- `kill_wr_threshold`: WR < 35.0%
- `kill_pnl_threshold`: PnL < -5.0

### Promote Conditions (BOTH required)
- `promote_wr_threshold`: WR > 55.0%
- `promote_pnl_threshold`: PnL > 5.0

**Additional constraints:**
- `min_trades_before_eval`: 5 trades minimum before evaluation eligible
- Currently: 11 killed, 0 promoted → thresholds may be too aggressive on kill side, too conservative on promote side

## Lifecycle Stages

1. **GENERATE** — Mutation applied to parent strategy, new child strategy instantiated
2. **TRACK** — First 5 trades logged, performance metrics accumulated
3. **EVALUATE** — Post-5-trade checkpoint: check thresholds, route to kill/promote/hold
4. **ACT** — Kill → archived; Promote → production deployment; Hold → continue tracking

## Key Insights

**Inverse mutation dominance:** 408 strategies, 74.6% avg WR, 44.28 avg PF — highest success rate across all mutation types by wide margin. Strong evidence that **market inefficiency is systematically inverted**.

**Walkforward robustness:** 374 strategies, 70.6% avg WR, 4.07 avg PF — not as high as inverse but more robust to regime shifts. Multi-window validation filters overfitting.

**Fear-Greed variants:** 102 strategies, 58.2% avg WR — only marginally above random; sufficient as baseline but should not be production-deployed alone.

**Parameter tweaks:** 81.8% WR on n=34 is promising but sample too small; needs walkforward validation before trust.

## Action Items (DNA Engine)

- [ ] Recalibrate kill threshold: 11 kills / 884 strategies = 1.2% kill rate (too low or thresholds too tight?)
- [ ] Trigger promote cycle: establish clear promote pipeline (currently 0 promoted)
- [ ] Log lineage graph: map parent-child relationships for all 884 strategies
- [ ] Add regime gating: register market regime (bull/bear/sideways) per strategy for cross-analysis
- [ ] Integrate symbol blocking: enforce CT=F, KC=F, CL=F, TRX, MATIC exclusions pre-mutation

---

*Parent: [[system-overview]] — Registry: [[attachments/swarm-insights/winners_registry_extract]]*
