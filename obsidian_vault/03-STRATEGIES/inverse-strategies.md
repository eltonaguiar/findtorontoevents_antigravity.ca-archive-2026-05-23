---
tags: [strategy-family, inverse, proven]
created: 2026-05-14
related: [dna-mutations, mutation-recipes]
---

# Inverse Strategy Framework

## What Are Inverse Strategies?

An **inverse strategy** takes a losing strategy's signal generation logic and inverts the directional bias:
- BUY → becomes SELL
- LONG → becomes SHORT
- RSI overbought buy → RSI overbought sell

If the original strategy has negative edge (loses money), its inverse likely has positive edge (makes money) — assuming market efficiency holds.

## Success Statistics (884-strategy winners_registry audit)

| Metric | Value |
|--------|-------|
| Total inverse strategies | 408 |
| Average win rate | 74.6% |
| Average profit factor | 44.28 |
| Top record | inverse_st_multi_day_momentum: 84.3% WR, 99.99 PF |
| Most active | inverse_quan_engine_scalp: 70% WR, 2.0 PF, 1,643 trades |

**74.6% avg WR** is exceptional — well above the 55% promote threshold.

## Proven Inverse Recipes

### 1. inverse_quan_engine_scalp (PROVEN)
- Source: alpha_engine failure candidate
- Trades: 1,643 (largest sample)
- Win rate: 70%
- Profit factor: 2.0
- Status: **Production-ready candidate**

**Mutation steps:**
```
Step 1: Take alpha_engine signal function
Step 2: Invert all directional predicates
Step 3: Keep parameter thresholds identical
Step 4: Run walkforward validation (30-day windows)
Step 5: If WR>55%, PF>1.5 → deploy
```

### 2. inverse_st_multi_day_momentum (RECORD)
- Win rate: 84.3%
- PF: 99.99
- Note: Extremely high PF suggests overfitting or single-big-win scenario; verify multi-window

### 3. inverse_crypto_rsi_whaleconfirmed_v1
- Win rate: 81.8%
- Strong on high-volatility regimes only

### 4. inverse_claude_gainer_1h
- Win rate: 78.7%
- Hourly timeframe, consistent

### 5. inverse_atr_regime_rsi
- Win rate: 74.1%
- Regime-aware (ATR filter) variant

## When to Apply Inverse Mutation

**Decision tree:**
```
Strategy performance:
  WR < 40% on 20+ trades?
    └─ YES → INVERT first (highest upside)
  WR 40–50% on 50+ trades?
    └─ YES → THRESHOLD_TWEAK (relax parameters) before kill
  Stale data only (>90 days old)?
    └─ YES → UN-KILL / revive if fresh forward test passes
  Regime-dependent (fails only in certain markets)?
    └─ YES → REGIME_GATE (activate only in favorable regimes)
  Else → KILL
```

## Deployment Pipeline

1. **Generate inverse** via DNA mutation engine
2. **Validate via walkforward** (minimum 3 windows, 30 days each)
3. **Forward test 30 days** in sandbox
4. **Promote thresholds:** WR > 55% AND PF > 1.5 AND trades ≥ 100
5. **Go live** with 10% capital allocation, monitor daily

## Links

- [[04-MUTATION-RECIPES/inverse-mutation-recipe|Generic inverse mutation template]]
- [[04-MUTATION-RECIPES/inverse-alpha-engine|alpha_engine specific recipe]]
- [[10-ACTION-ITEMS/immediate|Action: Apply inverse to alpha_engine]]

---

*Parent: [[03-STRATEGIES/overview]] — See also: [[02-ASSET-CLASSES/CRYPTO]]*
