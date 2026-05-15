---
tags: [architecture, engine, alpha-engine]
created: 2026-05-14
related: [system-overview, inverse-alpha-engine, inverse-strategies]
---

# Alpha Engine

## Purpose

Alpha Engine is the **original signal generator** for the FindTorontoEvents system. It produces directional trade signals across multiple asset classes and timeframes.

## Current State (Audited 2026-05-14)

**Performance:**
- Win Rate: 34.5%
- P&L: -51.64%
- Trades: Not disclosed (likely high frequency given P&L magnitude)

**Status: FAILED — Scheduled for KILL**

## Failure Modes Identified

1. **Negative Sharpe** — Raw alpha generation inverted; produces losing signals consistently
2. **No regime filtering** — Trades equally in bullish, bearish, and sideways markets
3. **Missing parameter optimization** — Static thresholds across all volatility regimes
4. **Symbol toxicity** — Particularly ineffective on TRX, MATIC (catastrophic losses confirmed)
5. **No inverse validation** — Had inverse mutation been applied from inception, would have yielded +51.64% P&L

## Mutation Pathway: KILL → REPLACE WITH INVERSE

**Decision rationale:**
- Win rate < 35% threshold → immediate kill candidate
- P&L < -5% threshold → automatic kill trigger
- n=10+ trades satisfied → statistical significance assured
- Inverse mutation available and proven → replace rather than rehab

**Implementation:**
```
alpha_engine (failed)
    ↓ INVERT
inverse_alpha_engine (to be generated)
    ↓ VALIDATE via walkforward
inverse_alpha_engine_wf (30-day min, WR>55%, PF>1.5) → GO_LIVE
```

## Related Mutation Recipes

- [[04-MUTATION-RECIPES/inverse-alpha-engine|Recipe: inverse_alpha_engine]] — Generic inversion template, apply to alpha_engine
- [[04-MUTATION-RECIPES/inverse-quan-engine-scalp|Recipe: inverse_quan_engine_scalp]] — Proven example (70% WR, 1,643 trades)
- [[03-STRATEGIES/inverse-strategies|Inverse Strategy Framework]] — Full taxonomy of 408 successful inverse mutations

---

*Parent: [[system-overview]] — Asset class: [[CRYPTO]] (primary domain)*
