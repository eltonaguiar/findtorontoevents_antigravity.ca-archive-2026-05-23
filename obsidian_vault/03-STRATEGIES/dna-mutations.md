---
tags: [strategy-family, dna-mutations, mutation-types]
created: 2026-05-14
related: [dna-mutation-engine, inverse-strategies, walkforward-analysis]
---

# DNA Mutations Overview

## Four Mutation Types

The DNA Mutation Engine applies one of four transformation types to parent strategies to generate children:

### 1. INVERSE (408 strategies) — GOLD STANDARD

**Definition:** Invert all directional signals (BUY→SELL, LONG→SHORT, threshold-cross-up→threshold-cross-down)

**Success rate:** 74.6% avg WR, 44.28 avg PF

**Best for:** Strategies with clear negative edge (WR<40%, PnL<0)

**Example:**
```
Parent: RSI > 70 → SELL   (loses money)
Child:  RSI > 70 → BUY    (makes money)
```

**Limitations:** Does not work if strategy is already random (WR ~50%). Requires identifiable directional bias to flip.

---

### 2. WALKFORWARD (374 strategies) — GOLD STANDARD

**Definition:** Re-calibrate strategy parameters on rolling time windows (e.g., retrain monthly, test out-of-sample)

**Success rate:** 70.6% avg WR, 4.07 avg PF

**Best for:** Robustness validation; regime-shift resilience

**Implementation:**
```
Step 1: Split data into in-sample (IS) and out-of-sample (OOS) windows
Step 2: Optimize parameters on IS window
Step 3: Apply calibrated parameters to OOS window
Step 4: Slide window forward, repeat
Step 5: Accept if WR>55% across 3+ OOS windows
```

**Note:** Lower PF than inverse but more stable across market regimes.

---

### 3. FEAR_GREED_VARIANTS (102 strategies) — BASELINE

**Definition:** Vary fear/greed index thresholds (default fg50 → fg35, fg65, etc.)

**Success rate:** 58.2% avg WR, 1.85 avg PF

**Best for:** Sensitivity analysis; baseline comparison

**Limitations:** Only marginally above random; insufficient alone for production deployment

**Example variants:**
- fear_greed_default (fg50)
- fear_greed_relaxed_fg35 (more permissive)
- fear_greed_strict_fg65 (more conservative)

---

### 4. PARAMETER_TWEAK (34 strategies) — SITUATIONAL

**Definition:** Adjust parameter thresholds (e.g., RSI 30→25, ATR multiplier 2.0→1.5)

**Success rate:** 81.8% WR (highest), but n=34 too small for confidence

**Best for:** Fine-tuning borderline strategies (WR 45–55%)

**Limitations:** Thin data; may overfit; requires walkforward validation to confirm

## Mutation Effectiveness Cross-Comparison

| Rank | Mutation Type | Count  | Avg WR | Avg PF  | Production Ready |
|------|---------------|--------|--------|---------|-----------------|
| 1    | INVERSE       | 408    | 74.6%  | 44.28   | ✅ YES          |
| 2    | WALKFORWARD   | 374    | 70.6%  | 4.07    | ✅ YES          |
| 3    | PARAMETER_TWEAK| 34    | 81.8%  | N/A     | ⚠️ AFTER WALKFORWARD |
| 4    | FEAR_GREED_VARIANTS| 102 | 58.2% | 1.85   | ❌ NO (baseline only) |

## Deployment Priority

1. **INVERSE** — Apply to all strategies with WR<40% (alpha_engine, cta_replicator, bond Kimi variant)
2. **WALKFORWARD** — Run on all promoted strategies before production (mandatory validation)
3. **PARAMETER_TWEAK** — Only after walkforward shows stable edge
4. **FEAR_GREED_VARIANTS** — Use for sensitivity analysis, not standalone deployment

---

*Parent: [[03-STRATEGIES/overview]] — Engine: [[01-ARCHITECTURE/dna-mutation-engine]]*
