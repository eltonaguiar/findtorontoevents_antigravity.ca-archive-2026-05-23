---
tags: [mutation-recipe, crossover, hybrid]
created: 2026-05-14
related: [dna-mutations, strategy-families]
---

# Recipe: Crossover Mutation

## Purpose

Crossover mutation combines **two parent strategies** into a hybrid child that merges their signal logic. Rarely used, but can produce novel alpha.

## What Is Crossover?

Unlike inverse (single-parent) or tweak (single-parent parameter vary), crossover produces offspring from **two parents**:

```
Parent A: alpha_engine        (fails: 34.5% WR)
Parent B: inverse_quan_engine (proven: 70% WR)

Child:  alpha_engine + inverse_quan_engine blend
       → maybe: take signals where both agree
       → or: weighted combination (60% A, 40% B)
       → or: A's entry, B's exit logic
```

## When to Consider Crossover

**Prerequisites:**
1. Both parents have large trade samples (n≥100 each)
2. Parents operate on same asset class/timeframe (or compatible)
3. At least one parent is proven winner (prefer both)
4. Correlation between parent signals is MODERATE (0.3–0.7), not extreme

**Not recommended:**
- Two losing parents (likely produces losing child)
- Two highly correlated parents (>0.9) (redundant)
- Heterogeneous timeframes (e.g., 1h parent + 1d parent → incompatible)

## Crossover Patterns

### Pattern 1: Signal Intersection (Conservative)
```
Child signal = ParentA.signal AND ParentB.signal
Only trade when BOTH parents agree (same direction)
Pros: Lower false positives, higher precision
Cons: Fewer trades, missed opportunities
```

### Pattern 2: Weighted Voting (Moderate)
```
Child signal = weighted_sum(ParentA.signal, ParentB.signal)
If weighted_sum > threshold → LONG
If weighted_sum < -threshold → SHORT
Pros: Balances both inputs
Cons: Threshold tuning required
```

### Pattern 3: Entry/Exit Split (Hybrid)
```
Entry logic: ParentA (entry trigger)
Exit logic: ParentB (exit conditions)
Pros: Specialization, clear separation of concerns
Cons: Complex, needs walkforward validation
```

## Risks

⚠️ **Overfitting risk HIGH** — More parameters = more curve-fitting

⚠️ **Interpretability loss** — Hard to debug why child took a trade

⚠️ **Correlation explosion** — Child may simply mirror the stronger parent, making crossover pointless

## Validation Protocol

Crossover strategies must pass **stricter** validation:
- Walkforward: 5 OOS windows minimum (not 3)
- Forward test: 60 days minimum (not 30)
- Promotion criteria: WR ≥ 60% AND PF ≥ 2.0 (higher bar)

## Current Status (Audit 2026-05-14)

No crossover candidates identified in winners_registry. All 884 strategies are single-parent mutations.

**Recommendation:** Consider crossover only after exhausting inverse + walkforward approaches. Rarely needed.

---

*Parent: [[03-STRATEGIES/dna-mutations]] — Usage: LOW PRIORITY*
