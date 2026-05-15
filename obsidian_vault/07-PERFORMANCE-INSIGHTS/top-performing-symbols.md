---
tags: [performance, symbols, top-winners]
created: 2026-05-14
related: [symbol-analysis, blocked-symbols]
---

# Top Performing Symbols

## Purpose

Identify **consistent winners** and **catastrophic losers** by symbol to inform allocation and blacklisting.

## Winners (Positive Edge)

### Tier 1: Stable High Winners (Recommended allocation base)

| Symbol | Asset Class | Estimated WR | Estimated PF | Notes |
|--------|-------------|--------------|--------------|-------|
| BTCUSDT | CRYPTO | >60% (inverse strong) | >2.0 | Inverse_quan_engine_scalp success; base crypto pair |
| ETHUSDT | CRYPTO | Similar to BTC | Similar | Secondary crypto base |
| EURUSD | FOREX | +14% recent (clean subset) | N/A | After data cleanup likely stable |
| GC=F (gold) | COMMODITY | Mixed (regime-dependent) | N/A | Safe-haven behavior may need regime gate |

**Allocation recommendation:** 40% crypto (BTC/ETH split), 30% FOREX major pairs, 30% other (after cleanup)

### Tier 2: Conditional Winners (Require regime or filter)

| Symbol | Asset Class | Condition | Notes |
|--------|-------------|-----------|-------|
| inverse_quan_engine_scalp ANY symbol | CRYPTO | Strategy itself proven | Not symbol-specific |
| INVERSE strategies generally | All | Applied to losing parent | Edge comes from mutation, not symbol |

## Losers (Blacklist Candidates)

### Tier 1: Permanent Blocks (Confirmed catastrophic)

| Symbol | Asset Class | WR (est.) | Losses | Action |
|--------|-------------|-----------|--------|--------|
| TRXUSDT | CRYPTO | <30% | Catastrophic | BLOCKED [[blocked-symbols]] |
| MATICUSDT | CRYPTO | <30% | Catastrophic | BLOCKED |
| CT=F, KC=F, CL=F, SI=F, GC=F | COMMODITY | ~40% | Cumulative negative | BLOCKED |
| USDJPY, EURJPY, GBPJPY... | FOREX | Unknown (corrupted) | -986% total FOREX | QUARANTINE |

### Tier 2: Conditional Losers (Require regime-gate or rehab)

| Symbol | Strategy Dependence | Potential Fix |
|--------|--------------------|---------------|
| IWM, GLD | Kimi-dependent EQUITY/ETF | Diversify away from Kimi; may revive |
| CTA-dependent commodities | cta_replicator | Regime gate (trending only) may rescue |
| JPY crosses | Session bleeders | Session quarantine + timezone gating |

## Symbol-Strategy Cross-Tabulation

**Key insight:** Symbol toxicity is STRATEGY-DEPENDENT:

- TRX bad for alpha_engine → still bad for most strategies → PERMANENT BLOCK
- EURJPY bad for session-overlap strategies → may be ok for session-gated variants
- GC=F mixed results → maybe ok for safe-haven strategies, bad for momentum

**Action:** Evaluate symbol per strategy family, not globally.

## Monitoring Dashboard

Track top 5 winner symbols and top 5 loser symbols weekly:
- Winner list: increase allocation gradually (5% → 10% max per symbol)
- Loser list: investigate, add to blacklist if threshold met

---

*Parent: [[05-SYMBOLS/symbol-analysis]]*
