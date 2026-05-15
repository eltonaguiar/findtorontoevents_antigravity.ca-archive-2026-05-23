---
tags: [mutation-recipe, parameter-tweak, threshold-adjustment]
created: 2026-05-14
related: [dna-mutations, walkforward-analysis]
---

# Recipe: Threshold Tweaks (Parameter Mutation)

## Purpose

Parameter tweak mutation adjusts numeric thresholds (e.g., RSI levels, ATR multipliers, moving average windows) to find more permissive or conservative variants of a marginally-performing strategy.

## When to Use

**Parent strategy criteria:**
- Win rate: 45–55% (borderline, not clearly losing or winning)
- Trades: ≥30 (enough to tune parameters)
- P&L: Slightly positive or slightly negative (±5% threshold)

**Avoid if:**
- Parent WR < 40% → use INVERSE instead
- Parent WR > 60% → already strong, no tweak needed

## Fear-Greed Variants as Example

The 102 fear-greed strategies (fear_greed_default, fear_greed_relaxed_fg35, fear_greed_strict_fg65) are parameter tweaks of a single parent:

| Variant | Buy Threshold | Sell Threshold | Avg WR |
|---------|---------------|----------------|--------|
| fg35 (relaxed) | >35 | <65 | ~58% |
| fg50 (default) | >50 | <50 | ~58% |
| fg65 (strict) | >65 | <35 | ~58% |

**Insight:** Threshold tweaks alone produce marginal gains (~58% WR baseline). Must pair with walkforward or inverse for substantial edge.

## Generic Template

### Step 1: Identify Tunable Parameters

```yaml
parent_strategy:
  params:
    rsi_oversold: 30
    rsi_overbought: 70
    atr_multiplier: 2.0
    volume_surge_ratio: 1.5
```

### Step 2: Define Tweak Candidates

Options:
- **Relaxed:** rsi_oversold: 30 → 25, rsi_overbought: 70 → 75 (wider bands)
- **Conservative:** rsi_oversold: 30 → 35, rsi_overbought: 70 → 65 (tighter bands)
- **Multiplicative:** atr_multiplier: 2.0 → 1.5 or 2.5

### Step 3: Generate Mutants

```
parent: default params
  ├── mutant_a: relaxed thresholds (-5 shift)
  ├── mutant_b: conservative thresholds (+5 shift)
  └── mutant_c: extreme relaxed (RSI < 20 / > 80)
```

### Step 4: Walkforward Validate

Each mutant gets 3 OOS windows. Accept if WR≥55% and PF≥1.5.

## Success Rate

From 34 parameter-tweak strategies:
- Avg WR: 81.8% (highest across all mutation types!)
- But n=34 thin → needs walkforward confirmation

**Hypothesis:** Parameter tweaks work best on strategies near the edge of profitability; small adjustments tip them over.

## Recommended Protocol

1. **Start with fear-greed variants** (tested framework)
2. **If successful, generalize** to other parameters (RSI windows, MA periods)
3. **Combine with walkforward:** Use parameter tweak on per-window basis (different params per regime)
4. **Never deploy tweak without walkforward** — 81.8% WR on 34 trades is unreliable

---

*Parent: [[03-STRATEGIES/dna-mutations]]*
