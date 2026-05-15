---
tags: [mutation-recipe, regime-gate, conditional]
created: 2026-05-14
related: [dna-mutations, forex-bleeders]
---

# Recipe: Regime Gate Mutation

## Purpose

Regime gate mutation wraps a strategy with a **market regime filter** so it only trades in favorable conditions. This converts a universal but mediocre strategy into a specialized high-performing one.

## What Is Market Regime?

Market regime = current market state:
- **Trending vs Range-bound** (measured by ADX, Hurst exponent)
- **High vs Low volatility** (ATR percentile, VIX)
- **Bull vs Bear** (price above/below moving average)
- **Risk-on vs Risk-off** (fear/greed index)

## When to Apply Regime Gate

**Parent strategy pattern:**
- WR varies dramatically across regimes (e.g., 70% in trending, 30% in range-bound)
- Overall WR ~40–50% (masked by regime mixing)
- N≥50 trades to detect regime split

**Target candidates (from audit):**
- cta_replicator (40.8% WR, likely trend-only but regime timing off)
- FOREX JPY bleeders (session overlap issues)
- BOND strategies (thin data, regime unclear)

## Implementation Template

```python
def regime_gate_wrapper(parent_signals, market_data):
    filtered_signals = {}
    current_regime = detect_regime(market_data)  # e.g., "TRENDING_HIGH_VOL"
    
    # Only allow trades in favorable regimes
    if current_regime in parent_strategy.allowed_regimes:
        filtered_signals[timestamp] = parent_signals[timestamp]
    
    return filtered_signals
```

### Regime Detection Methods

| Method | Indicator | Threshold |
|--------|-----------|-----------|
| Trend strength | ADX(14) | >25 = trending, <20 = range-bound |
| Volatility | ATR percentile (20-day) | >80% = high vol, <20% = low vol |
| Direction | Price vs MA(50) | Above = bull, below = bear |
| Sentiment | Fear/Greed index | <30 = fear, >70 = greed |

## Case Study: CTA Replicator Rehab

**Current state:** 40.8% WR, losing

**Hypothesis:** CTA strategies only work in strong trends; range-bound periods kill performance

**Apply regime gate:**
```
Step 1: Segment historical trades into trending vs range-bound regimes
Step 2: Compute per-regime WR
Step 3: If trending WR > 55% and range-bound WR < 30% → gate to trending only
Step 4: Regime gate: TRENDING ONLY
Step 5: Expected combined WR = (weight_trending × 55%) + (weight_range × 0%)  → >40%
```

## Case Study: JPY Cross Bleeders

**Problem:** FOREX JPY strategies bleed across session boundaries

**Regime gate:**
- Allowed regime: Tokyo session open OR London session open
- Blocked regime: Session transitions, holiday periods (Golden Week)
- Quarantine period: 7 days after regime shift

## Success Metrics

After regime gating:
- Overall WR should increase if regime filter correctly isolates favorable conditions
- Trade count decreases (fewer signals) — acceptable if WR improves substantially
- PF should increase if winners in regime, losers filtered out

## Validation Steps

1. **Regime analysis:** Backtest parent across manually-labeled regimes; confirm performance variance
2. **Gate definition:** Set allowed_regimes list (e.g., ["TRENDING_HIGH_VOL", "BULL"])
3. **Walkforward:** Apply regime gate on OOS windows, verify WR>55%
4. **Forward test:** 30 days in sandbox, ensure gate logic doesn't miss opportunities
5. **Promote** if regime-filtered WR ≥ 55% and PF ≥ 1.5

---

*Parent: [[04-MUTATION-RECIPES/overview]] — Candidate: [[asset-classes/COMMODITY#cta-replicator]], [[asset-classes/FOREX#jy-cross-bleeders]]*
