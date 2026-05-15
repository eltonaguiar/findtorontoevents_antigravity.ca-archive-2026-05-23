---
tags: [architecture, resolver, mapping]
created: 2026-05-14
related: [system-overview, symbol-analysis, blocked-symbols]
---

# Universal Resolver

## Purpose

The Universal Resolver is the **symbol-to-strategy mapping layer** that connects strategy signals to tradable instruments. It enforces symbol validity, filters blacklists, and routes orders to the correct asset subclass.

## Responsibilities

1. **Symbol Resolution** — Convert strategy output (e.g., "LONG BTC") into exchange-validated symbol (BTCUSDT, BTCUSD_PERP)
2. **Blacklist Enforcement** — Prevent routing to permanently blocked symbols (TRX, MATIC, CT=F, KC=F, CL=F, JPY crosses, IWM, GLD)
3. **Subclass Gatekeeping** — Ensure commodity strategies don't leak into forex or crypto; enforce asset-class boundaries
4. **Session Overlap Filtering** — Quarantine strategies that bleed across session boundaries (JPY cross bleeders)
5. **Minimum Trade Quota** — Enforce strategy-level minimum trade count (n=50 recommended) before production consideration

## Current Failures

### Symbol Mapping Errors
- **TRXUSDT / MATICUSDT** — Route allowed despite catastrophic loss patterns. Permanently blocked status not enforced.
- **JPY crosses (USDJPY, EURJPY, etc.)** — Session bleeders not quarantined; strategies trade across session boundaries → corrupted P&L
- **IWM / GLD** — ETF blacklist not enforced; Kimi-dependent ETF strategies still routing

### Subclass Leakage
- **Commodity bleeders**: CT=F, KC=F, CL=F, SI=F, GC=F — CTA replicator dependency (40.8% WR, losing) contaminates other classes
- **Forex corruption**: -986% total P&L includes duplicate outcome rows; data cleanup required before resolver logic can be trusted

## Required Rule Set

```json
{
  "blacklist": {
    "crypto": ["TRXUSDT", "MATICUSDT"],
    "commodity": ["CT=F", "KC=F", "CL=F", "SI=F", "GC=F"],
    "forex": ["USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY"],
    "etf": ["IWM", "GLD"]
  },
  "subclass_gate": {
    "enforce": true,
    "cross_allowed": false
  },
  "min_trades_before_deploy": 50,
  "min_winrate_before_deploy": 0.35,
  "session_quarantine_days": 7
}
```

## Action Items

- [ ] Deploy blacklist enforcement as pre-trade gate
- [ ] Add symbol routing audit log (every trade → symbol + strategy + asset class)
- [ ] Implement session quarantine for JPY cross strategies (7-day minimum)
- [ ] Enforce subclass boundaries: commodity strategies cannot resolve forex symbols
- [ ] Set up alert when blocked symbol appears in signal stream

---

*Parent: [[system-overview]] — Interacts with: [[05-SYMBOLS/blocked-symbols]], [[asset-classes/FOREX]]*
