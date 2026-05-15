---
tags: [symbols, blacklist, risk-control]
created: 2026-05-14
related: [universal-resolver, asset-classes]
---

# Blocked Symbols (Global Blacklist)

## Purpose

This is the **master blacklist** of symbols that must never be traded by any strategy. These symbols have demonstrated catastrophic loss patterns.

## Blacklist Categories

| Category | Symbols | Reason |
|----------|---------|--------|
| **Crypto (toxic)** | TRXUSDT, MATICUSDT | Consistent catastrophic losses across multiple strategies |
| **Commodity bleeders** | CT=F, KC=F, CL=F, SI=F, GC=F | CTA replicator dependency causes P&L collapse when these symbols decline |
| **FOREX bleeders** | USDJPY, EURJPY, GBPJPY, AUDJPY, CADJPY | Session overlap bleed; timezone boundary leakage |
| **ETF blacklisted** | IWM, GLB | Kimi-dependent strategies show concentrated risk; IWM/GLD volatility too high |

## Enforcement Points

1. **Pre-trade gate** — Universal Resolver checks blacklist before routing any order
2. **Strategy generation** — DNA Mutation Engine must not create strategies that reference blocked symbols
3. **Manual audit** — Daily scan of trade blotter for blacklisted symbols (should be zero)

## Implementation

```json
{
  "blacklist": {
    "crypto": ["TRXUSDT", "MATICUSDT"],
    "commodity": ["CT=F", "KC=F", "CL=F", "SI=F", "GC=F"],
    "forex": ["USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY"],
    "etf": ["IWM", "GLD"]
  }
}
```

## Symbol-by-Symbol Rationale

### TRXUSDT, MATICUSDT (Crypto)

- Multi-strategy toxic: appear in alpha_engine losses, inverse strategy successes, but pure black
- Likely causes: Low liquidity, extreme volatility, pump-and-dump patterns
- **Action:** Permanently blocked; remove from all strategy universes

### CT=F, KC=F, CL=F, SI=F, GC=F (Commodity)

- CTA replicator heavily dependent: 40.8% WR, losing
- These 5 symbols drive most of the negative edge
- Subclass enforcement needed: separate agriculture (KC=F), energy (CT=F, CL=F), metals (SI=F, GC=F)
- **Action:** Block until new commodity strategy with proven subclass isolation

### JPY Crosses (FOREX)

- Session bleeders: trade across Tokyo-London-New York overlaps
- Timezone-specific holidays cause unexpected gaps (Golden Week, Shogatsu)
- Quarantine: 286 old trades need manual review
- **Action:** Block and rebuild with session-gated mutation

### IWM, GLD (ETF)

- IWM (Russell 2000 ETF) and GLD (Gold ETF) show Kimi dependency concentration
- Part of broader Kimi problem in EQUITY/ETF space
- **Action:** Block until diversification away from Kimi achieved

## Maintenance

- Review blacklist quarterly
- Add new symbols if audit discovers >20% loss rate on 50+ trades
- Remove symbols only after 6 months of clean performance and root cause fixed

## Related

- [[commodity-subclass-blacklist]] — Commodity-specific subclass breakdown
- [[symbol-analysis]] — Per-symbol win rate analysis
- [[universal-resolver]] — Blacklist enforcement at symbol resolution layer

---

*Parent: [[05-SYMBOLS/overview]]*
