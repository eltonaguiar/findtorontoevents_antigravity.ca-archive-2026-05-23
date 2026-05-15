---
tags: [symbols, commodity, subclass, blacklist]
created: 2026-05-14
related: [blocked-symbols, asset-classes/commodity]
---

# Commodity Subclass Blacklist

## Purpose

Within the COMMODITY asset class, further refine symbol filtering by **subclass** (energy, agriculture, metals). This prevents strategy leakage between unrelated commodity sectors.

## Commodity Subclasses

| Subclass | Symbols | Category |
|----------|---------|----------|
| **Energy** | CL=F (Crude Oil-WTI), BZ=F (Brent), NG=F (Natural Gas) | Fuel/Energy |
| **Agriculture** | KC=F (Coffee), SB=F (Sugar), CC=F (Cocoa), LS=F (Live Cattle), LE=F (Lean Hogs) | Food/Softs |
| **Metals** | GC=F (Gold), SI=F (Silver), HG=F (Copper), PL=F (Platinum) | Precious/Industrial |
| **Grains** | C=F (Corn), S=F (Soybean), W=F (Wheat) | Staples |

## Blacklist Rationale

From audit: CTA replicator (40.8% WR, losing) shows heavy dependency on Multi_asset_copytrader and specific bleeders.

**Confirmed losing symbols** (to be blocked within commodity subclass):
```
CT=F   — likely typo for CL=F? If CT=F is a specific contract, treat as ENERGY bleeder
KC=F   — Coffee (Agriculture): confirmed bleeder
CL=F   — WTI Crude (Energy): confirmed bleeder
SI=F   — Silver (Metals): confirmed bleeder
GC=F   — Gold (Metals): confirmed bleeder
```

**Hypothesis:** Bleeders cluster by subclass:
- Agriculture (KC=F, SB=F?) — high weather-driven volatility, hard to model
- Energy (CL=F, NG=F) — geopolitically driven, sudden spikes
- Metals (SI=F, GC=F) — USD-correlation risk, flight-to-safety swings

## Subclass Enforcement Rule

**Universal Resolver** must enforce:

```
For commodity strategies:
  Strategy.allowed_subclass = ["energy"] | ["agriculture"] | ["metals"] | null (all)

  When resolving symbol:
    IF symbol.subclass NOT IN strategy.allowed_subclass
      → REJECT trade, log violation
    ELSE
      → allow
```

**Why:** Prevents cta_replicator (meant for energy trends) from accidentally trading coffee or silver.

## Action Items

- [ ] Create symbol metadata table with `subclass` field for all tradable commodities
- [ ] Audit each losing strategy: which subclass(es) did it trade?
- [ ] Blacklist subclass per strategy that shows negative edge
- [ ] Enforce resolver gate: reject any symbol whose subclass not in strategy.allowed_subclass
- [ ] Re-audit CTA replicator after subclass isolation: does WR improve if restricted to ENERGY only?

## Relation to Global Blacklist

These symbols appear in both:
- Global blacklist ([[blocked-symbols]]) — blocked across ALL asset classes
- Commodity subclass blacklist (this note) — additional commodity-specific filtering

If symbol is in global blacklist → enforced everywhere, subclass rule irrelevant.

**Current global commodity blacklist:** CT=F, KC=F, CL=F, SI=F, GC=F

---

*Parent: [[05-SYMBOLS/overview]] — Related: [[02-ASSET-CLASSES/COMMODITY]]*
