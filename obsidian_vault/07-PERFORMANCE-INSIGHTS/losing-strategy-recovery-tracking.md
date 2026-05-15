---
tags: [performance, recovery, loser-revival, taxonomy]
created: 2026-05-14
related: [mutation-effectiveness-summary, claude-gainer-family]
---

# Losing Strategy Recovery Taxonomy

## Purpose

Classify failed strategies by recovery pathway: KILL, INVERT, UNKILL, THRESHOLD_TWEAK, REGIME_GATE.

## Decision Tree

```
Strategy flagged (WR or P&L below threshold):
        ↓
Identify cause:
├─ Data stale (>90 days old)?
│  └─ YES → Forward test 30 days → if passes → UN-KILL
├─ Statistics thin (n<10)?
│  └─ YES → Collect more data → reevaluate
├─ WR < 40% on 20+ trades?
│  └─ YES → Try INVERSE mutation first (highest upside)
├─ WR 40–50% on 50+ trades?
│  └─ YES → Try THRESHOLD_TWEAK (relax parameters)
├─ Clear regime dependence (e.g., only loses in sideways)?
│  └─ YES → Apply REGIME_GATE (trade only in favorable regimes)
└─ Else → KILL (auto-kill thresholds met)
```

## Recovery Pathways

### 1. INVERT (Convert Loser → Winner)

**Trigger:** WR < 40% on 20+ trades

**Success rate (population):** 74.6% WR on 408 inverse strategies

**Example:** alpha_engine (34.5% WR) → inverse_alpha_engine (expected 74–75% WR)

**Action:** Immediate mutation applied via DNA engine.

---

### 2. UNKILL (Revive Stale Data Only)

**Trigger:** Strategy killed due to stale data (>90 days no trades); fresh forward test shows WR>55%

**Success rate:** Case study: claude_gainer_st revived (66.7% WR, 81 trades)

**Example flow:**
```
Auto-kill reason: "stale_data" → Strategy status: killed
30 days later: fresh data arrives, forward test run
Result: WR=66.7% → Decision: UN-KILL, status restored to active
```

**Prerequisite:** Must confirm strategy wasn't degraded, just dormant.

---

### 3. THRESHOLD_TWEAK (Relax Parameters)

**Trigger:** WR 40–50% on 50+ trades (marginal but not clearly failing)

**Success rate:** 81.8% WR on n=34 (thin, needs walkforward)

**Method:** Adjust thresholds (RSI from 30→25, fear_greed from 50→35)

**Example:** fear_greed_relaxed_fg35 variant — more permissive, potentially higher recall

**Caveat:** Must still pass walkforward; relax too much → false signals increase.

---

### 4. REGIME_GATE (Conditional Activation)

**Trigger:** Strategy shows clear regime dependence (e.g., wins in trend, loses in range)

**Success rate:** Not quantified yet — pending case study on cta_replicator

**Method:** Wrap strategy with regime filter; trade only when ADX>25 (trending) or similar

**Example:** cta_replicator (40.8% WR overall) → if trending-only WR=55% → gate to trending regimes only

---

### 5. KILL (No Recovery)

**Trigger:** WR<35% OR P&L<-5% on 10+ trades AND not salvageable via other pathways

**Population:** 11 auto-killed in current audit

**Aftermath:** Archive, log kill_reason, prevent resurrection unless new mutation applied

## Recovery Success Tracking

| Pathway | Success Count | Success Rate | Notes |
|---------|---------------|--------------|-------|
| INVERT | 408 total (proven) | N/A (high) | Highest success |
| UNKILL | 1 confirmed (claude_gainer_st) | 1/1 so far | Rare, data-dependent |
| THRESHOLD_TWEAK | Unknown (insufficient walkforwards) | TBD | Needs validation |
| REGIME_GATE | 0 completed | TBD | cta_replicator pending |
| KILL | 11 (permanent) | N/A | No reversals |

## Recommendations

- **Apply INVERT as first-line therapy** for any strategy with WR<40%
- **Use UNKILL sparingly** — only for clear stale data cases with fresh validation
- **Defer THRESHOLD_TWEAK** until walkforward infrastructure stable
- **Pilot REGIME_GATE** on cta_replicator as proof-of-concept

---

*Parent: [[07-PERFORMANCE-INSIGHTS/overview]] — Related: [[alpha-engine-crisis]] (INVERT case), [[claude-gainer-family]] (UNKILL case)*
