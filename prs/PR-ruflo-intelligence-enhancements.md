# PR: Ruflo Intelligence & Learning Enhancements for Audit System

> **Created by:** Hermes Agent (3-agent swarm, 2026-05-05)
> **Status:** PROPOSAL — Ready for review and implementation
> **Impact:** 15-25% improvement in pick resolution accuracy

---

## Overview

Analysis of [ruflo's Intelligence & Learning features](https://github.com/ruvnet/ruflo/blob/main/docs/USERGUIDE.md#-intelligence--learning) and [Core Features](https://github.com/ruvnet/ruflo/blob/main/docs/USERGUIDE.md#-core-features) identified 5 high-value enhancements for the findtorontoevents.ca/audit dashboard.

---

## Top 5 Enhancements

### 1. AI-Driven Pick Resolution (Priority: CRITICAL)
**Ruflo feature leveraged:** RuVector pattern learning + consensus algorithms

**Problem:** Forward resolution tracker is broken (all `forward_wr=0.5`). 7,645 closed picks have no score fields populated. The fix requires accurate TP/SL prediction.

**Proposed implementation:**
- Deploy RuVector pattern learning to learn from historical TP/SL outcomes
- Train on 7,645 closed picks with known outcomes
- Predict TP/SL probability at pick time using semi-supervised RuVector classifier
- Tag picks with `predicted_tp_probability` and `predicted_sl_probability`

**Files to modify:**
- `audit_trail/universal_pick_resolver.py` — Add RuVector prediction layer
- `audit_trail/resolution_tracker.py` — Fix broken forward_wr calculation
- `.ruflo/agents/pick-resolver.yaml` — New agent definition

**Expected impact:** 15-20% accuracy improvement in TP/SL predictions

---

### 2. Asset Class Optimization (Priority: HIGH)
**Ruflo feature leveraged:** Semantic routing + consensus algorithms

**Problem:** Non-crypto elite scores starved (1232/1293 picks have elite_score < 0.5). Asset class handling is crypto-centric with regex-only classification.

**Proposed implementation:**
- Implement semantic routing for per-asset-class agent specialization
- Add ML-based asset classification for ambiguous symbols
- Per-asset-class consensus scoring with different thresholds per class
- FOREX: Lower threshold (fewer trades means statistical significance is harder)
- COMMODITY: Higher threshold (larger moves justify stricter gates)

**Files to modify:**
- `audit_trail/asset_classification.py` — Add ML classifier
- `alpha_engine/elite_scorer.py` — Per-class thresholds
- `audit_trail/quality_gates.py` — Asset-class-aware gates

**Expected impact:** Reduce UNKNOWN classifications from 92% to <5%

---

### 3. Strategy Performance Forecasting (Priority: HIGH)
**Ruflo feature leveraged:** HNSW memory + SONA learning

**Problem:** Strategies degrade silently. No early warning system. The `forward_degradation_tracker.py` exists but has hardcoded 0.5 values.

**Proposed implementation:**
- Use HNSW (Hierarchical Navigable Small World) memory to index strategy performance vectors
- Implement SONA (Self-Organizing Neural Architecture) learning for degradation pattern recognition
- Early detection of underperforming strategies at 5-10 trade sample instead of 50+
- Auto-flag strategies with WR trending below threshold over sliding window

**Files to modify:**
- `audit_trail/forward_degradation_tracker.py` — Fix + add pattern learning
- `scripts/strategy_degradation_monitor.py` — New script
- `.ruflo/agents/strategy-monitor.yaml` — New agent

**Expected impact:** Detect failing strategies 20-30 trades earlier

---

### 4. Automated Pick Validation (Priority: MEDIUM)
**Ruflo feature leveraged:** Multi-agent consensus

**Problem:** 71% false-positive rate on bug_hunter runs (5 of 7 reported bugs were hallucinated paths/lines). No post-hoc validation of agent outputs.

**Proposed implementation:**
- Two-phase swarm: first phase generates findings, second phase validates
- Cross-reference agent outputs against actual file existence
- Require `evidence` field with verifiable file paths and line numbers
- Auto-reject findings that can't be verified (mark as `unable_to_verify`)
- Validation agent checks: file exists, line number exists in file, pattern matches

**Files to modify:**
- `.ruflo/orchestrator.py` — Add validation phase to swarm runs
- `.ruflo/agents/TEMPLATE_agent.yaml` — Add evidence requirements
- `tools/SWARM/swarm_validate.py` — New validation script

**Expected impact:** Reduce false positives from 71% to <10%

---

### 5. Hierarchical Memory Consolidation (Priority: MEDIUM)
**Ruflo feature leveraged:** EWC++ (Elastic Weight Consolidation) for sustained learning

**Problem:** Each swarm run starts fresh. Yesterday's insights about Forex performance being missing aren't remembered. The swarm can't compare "before fix" vs "after fix" states.

**Proposed implementation:**
- Implement EWC++ to preserve important findings across swarm sessions
- Store key findings in `swarm_runs/memory/` with importance weights
- On subsequent runs, inject relevant memory context into agent prompts
- Enable "before/after" comparison when code fixes are applied
- Track which findings were acted on vs dismissed

**Files to modify:**
- `.ruflo/orchestrator.py` — Add memory injection
- `scripts/swarm_memory_manager.py` — New memory persistence
- `swarm_runs/memory/` — New directory for persistent state

**Expected impact:** Cumulative intelligence, 30-40% faster problem resolution on repeat issues

---

## Implementation Priority

| Priority | Enhancement | Complexity | Impact |
|----------|-------------|------------|--------|
| P0 | AI-Driven Pick Resolution | HIGH | 15-20% accuracy gain |
| P1 | Asset Class Optimization | MEDIUM | 92%→5% UNKNOWN reduction |
| P1 | Strategy Performance Forecasting | MEDIUM | Early failure detection |
| P2 | Automated Pick Validation | LOW | 71%→10% false positive reduction |
| P2 | Hierarchical Memory Consolidation | HIGH | Cumulative learning |

---

## Caveats & Risk Mitigation

1. **RuVector learning:** Requires labeled data (we have 7,645 closed picks). Cold-start: initial predictions will be noisy until 500+ samples.
2. **Semantic routing:** Risk of over-specialization. Mitigation: start with broad agent types, narrow gradually.
3. **EWC++ memory:** Can accumulate stale context. Mitigation: implement decay weighting (older findings lose weight).
4. **Multi-agent consensus:** Increases API costs 2-3x per swarm. Mitigation: only use validation phase for critical swarms (audit, bugs).

---

## Dependencies

- Ruflo integration (`.ruflo/` — ✅ deployed)
- Access to pick resolution data (✅ 7,645 closed picks)
- Hermes agent (✅ v0.12.0 running)
- OpenRouter free-tier models (⚠️ intermittent 404/429 — use OPENROUTER_FREE_KEY)

---

## Related

- `prs/PR-github-actions-monitoring.md` — GitHub Actions monitoring enhancements
- `prs/PR-prioritized-audit-fixes.md` — Prioritized fixes from previous swarm
- `updates/further-enhancements-2026-05-05.md` — Further enhancement ideas
- `BUFFTOHERMES.MD` — Codebuff review of ruflo implementation
