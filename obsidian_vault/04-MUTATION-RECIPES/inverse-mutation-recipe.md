---
tags: [mutation-recipe, inverse-template, how-to]
created: 2026-05-14
related: [dna-mutation-engine, inverse-strategies]
---

# Inverse Mutation Recipe (Generic Template)

## Overview

The inverse mutation is the **highest-success mutation type** (408 instances, 74.6% avg WR, 44.28 avg PF). Use this template to convert any losing strategy (WR<40%) into a winning one.

## Mutation Logic

Flip every directional signal in the parent strategy:

| Signal Type | Parent (loser) | Inverse (winner) |
|-------------|----------------|------------------|
| LONG → | → SHORT |
| BUY → | → SELL |
| OVERBOUGHT → SELL | → OVERBOUGHT → BUY |
| OVERSOLD → BUY | → OVERSOLD → SELL |
| Threshold cross UP → LONG | → Threshold cross UP → SHORT |
| Threshold cross DOWN → SHORT | → Threshold cross DOWN → LONG |

**Non-flipped parameters:** Keep everything else identical (position size, stop-loss, take-profit, time horizon, confidence thresholds).

## Implementation Steps

### Step 1: Identify Parent

```yaml
parent_strategy:
  name: alpha_engine
  winrate: 34.5%
  pnl: -51.64%
  trades: >10
  status: failed
```

### Step 2: Apply Inverse Transformation

```python
# Pseudo-code
def apply_inverse(parent_signals):
    child_signals = {}
    for ts, signal in parent_signals.items():
        flipped = {
            "direction": flip(signal.direction),  # LONG↔SHORT
            "trigger": signal.trigger,           # unchanged
            "params": signal.params.copy(),      # unchanged
            "confidence": signal.confidence      # unchanged
        }
        child_signals[ts] = flipped
    return child_signals
```

### Step 3: Name Convention

```
inverse_{parent_name}
```

Examples:
- inverse_alpha_engine
- inverse_quan_engine_scalp
- inverse_st_multi_day_momentum

### Step 4: Validation Pipeline

```
Generate inverse
    ↓
Walkforward analysis (3+ windows)
    ↓
Forward test (30-day sandbox)
    ↓
Metrics check: WR>55%? PF>1.5? trades≥100?
    ↓
YES → Promote to production (10% initial allocation)
NO  → Kill or try other mutation (threshold tweak)
```

## Success Metrics (Population Benchmark)

From 408 inverse strategies:

| Metric | Population Mean | Target for Promotion |
|--------|----------------|---------------------|
| Win Rate | 74.6% | >55% |
| Profit Factor | 44.28 | >1.5 |
| Trades | Varies | ≥100 (for statistical confidence) |

## Known Pitfalls

1. **Random parent → random inverse** — If parent WR ~50% (no edge), inverse will also be ~50%. Test parent before inverting.
2. **Overfit parameters** — Inverse preserves parent parameters; if parent overfit, inverse will be overfit too. Always walkforward.
3. **Regime dependence** — If parent only works in bull market, inverse will only work in bear market. May require regime gating.

## When NOT to Use Inverse

- Parent has WR > 45% (already marginal winner)
- Parent trades < 10 total (sample too small)
- Parent shows high correlation to market beta (inverse becomes simple beta flip, not true alpha)

---

*Parent: [[04-MUTATION-RECIPES/overview]] — Proven example: [[inverse-quan-engine-scalp]]*
