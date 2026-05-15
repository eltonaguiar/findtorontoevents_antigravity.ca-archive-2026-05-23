---
tags: [research, walkforward, improvements]
created: 2026-05-14
related: [walkforward-analysis, statistical-significance]
---

# Walkforward Improvement Areas

## Current State

374 walkforward strategies exist, avg WR 70.6%, avg PF 4.07 — but zero promotions to production.

**Paradox:** High OOS performance but no deployment. Root causes:
1. Promote pipeline not connected to walkforward output
2. Walkforward conditions may not meet promotion thresholds (need to check per-strategy)
3. Forward test phase missing for most

## Improvement Proposals

### Improvement 1: Tighten OOS Window Count

**Current:** Assumes 3 windows minimum
**Proposed:** Require 5 OOS windows for promotion candidacy

**Rationale:** More windows reduces chance that good performance is period-specific.

---

### Improvement 2: Add Walkforward Stability Penalty

**Current:** Accept if each window WR>55%
**Proposed:** Also require max drop between windows < 15 percentage points

**Rationale:** Prevents strategies that alternate between 80% and 40% WR (unstable).

---

### Improvement 3: Automatic Forward Test Trigger

**Current:** Manual or disconnected
**Proposed:** When strategy reaches 3 OOS windows ALL meeting thresholds → auto-enqueue for 30-day forward test

**Rationale:** Remove human bottleneck, accelerate pipeline.

---

### Improvement 4: Regime-Aware Walkforward

**Current:** Random time-based windows
**Proposed:** Ensure each OOS window covers diverse regimes (bull, bear, sideways)

**Rationale:** Guarantees robustness, not just time-based.

---

### Improvement 5: Parameter Freeze at Promotion

**Current:** Strategy parameters may drift post-promotion
**Proposed:** Promoted strategies lock parameters at promotion version

**Rationale:** Prevents post-deployment parameter creep that degrades performance.

## Open Questions

1. **Why zero promotions?** Check if promotion gate thresholds are too strict vs walkforward results
2. **How many walkforward strategies also pass forward test?** Unknown — forward test infrastructure may be bottleneck
3. **Are walkforward OOS windows overlapping appropriately?** Audit anchor dates
4. **Do walkforward strategies use lookahead?** Verify no data leakage in window splits

## Action Items

- [ ] Run diagnostic: for each of 374 walkforward strategies, check if any OOS window failed thresholds
- [ ] Compute distribution of min_window_WR across 374 strategies — is median >55%?
- [ ] If <60% of walkforward strategies meet promotion thresholds, lower thresholds to WR>50% OR require 5 windows instead of 3
- [ ] Implement auto-forward-test enqueue on walkforward success
- [ ] Add regime diversity check: each OOS window must span at least one volatility regime shift

---

*Parent: [[06-BACKTESTING-METHODOLOGY/walkforward-analysis]]*
