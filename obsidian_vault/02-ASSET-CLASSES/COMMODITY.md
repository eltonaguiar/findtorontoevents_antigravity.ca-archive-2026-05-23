---
tags: [asset-class, commodity, audit, dependency-risk]
created: 2026-05-14
related: [bond, crypto, symbol-analysis]
---

# COMMODITY Asset Class Audit

## Summary

- **Trades analyzed:** 673
- **Top dependency:** Multi_asset_copytrader (78.7% dependency risk)
- **Losing strategy:** Cta_replicator (40.8% WR, losing)
- **Subclass blacklist:** CT=F, KC=F, CL=F, SI=F, GC=F (confirmed bleeders)
- **Verdict:** ENFORCE SUBCLASS ISOLATION + DIVERSIFY or KILL cta_replicator

## Performance Breakdown

### Dependency Concentration

**Multi_asset_copytraader dependency: 78.7%**

- Critical single-point risk: if Multi_asset_copytrader degrades, 78.7% of commodity P&L collapses
- Action: Reduce dependency to <50% by Q3 via diversification deployment

### Cta_replicator Analysis

- Win rate: 40.8%
- P&L: Losing (exact amount undisclosed)
- Status: UNDERPERFORMING — candidate for REHAB or KILL

**Decision criteria:**
- WR < 40% on n=673 trades → threshold for kill
- But: May be regime-dependent (CTAs trend-follow, struggle in range-bound)
- Action: BEFORE KILL → try REGIME_GATE mutation (trades only in trending regimes)

## Subclass Bleeders (Kill List)

**Confirmed losing symbols across multiple strategies:**
```
CT=F  — Crude Oil
KC=F  — Coffee
CL=F  — Crude Oil (light)
SI=F  — Silver
GC=F  — Gold
```

These symbols consistently drain P&L across:
- Cta_replicator
- Multi_asset_copytrader variants
- Other commodity strategies not yet evaluated

**Action:** Add to commodity-subclass-blacklist.md. Prevent any new strategy from trading these symbols.

## Top 3 Action Items

1. **Enforce subclass enforcement** — Create commodity subclass tags (energy, agriculture, metals); ensure each strategy targets specific subclass only
2. **Diversify away from Multi_asset_copytrader dependency** — Deploy 3+ independent commodity strategies to reduce concentration to <50%
3. **Rehab or kill cta_replicator** — Apply regime-gate mutation first; if WR remains <40% after regime filter → KILL

## Statistical Snapshot

| Metric | Value | Interpretation |
|--------|-------|----------------|
| Total trades | 673 | Decent sample size |
| Top 1 strategy dependency | 78.7% | ⚠️ Critical concentration |
| Avg WR (weighted) | ~38% (estimated) | Below 40% threshold |
| Bleeder symbols | 5 identified | Actionable blacklist |

---

*Full raw report: [[attachments/buffy-reports/COMMODITY]]*
