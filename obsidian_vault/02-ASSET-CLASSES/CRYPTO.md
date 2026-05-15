---
tags: [asset-class, crypto, audit, alpha-engine-failure]
created: 2026-05-14
related: [bond, commodity, inverse-strategies]
---

# CRYPTO Asset Class Audit

## Summary

- **Trades analyzed:** 1,512 (largest dataset)
- **Failed strategy:** alpha_engine (-51.64% PnL, 34.5% WR) → KILL or INVERT
- **Proven winner:** inverse_quan_engine_scalp (70% WR, 2.0 PF, 1,643 trades)
- **Permanent blocks:** TRXUSDT, MATICUSDT (catastrophic toxicity)
- **Revival candidate:** claude_gainer_st (66.7% WR, 81 trades) — stale kill reversed

## Core Findings

### 1. Alpha Engine Crisis

**Performance:**
- Win Rate: 34.5%
- P&L: -51.64%
- Status: FAILED

**Decision: KILL and REPLACE with INVERSE mutation**

Rationale:
- WR < 35% → kill threshold met
- P&L < -5% → kill threshold met
- Sample size: Large enough (implied by 1,512 total crypto trades)
- Inverse mutation proven successful on other strategies → high confidence inverse will convert loser to winner

**Implementation path:**
```
alpha_engine (kill) 
    → inverse_alpha_engine (generate) 
    → forward test 30 days 
    → if WR>55%, PF>1.5 → promote to production
```

### 2. Inverse Strategy Success Pattern

**408 inverse strategies** across all asset classes show:
- Avg WR: 74.6%
- Avg PF: 44.28 (extremely high — suggests inverted losers become extreme winners)

**Top performers:**
| Strategy | WR | PF | Trades |
|----------|----|----|--------|
| inverse_st_multi_day_momentum | 84.3% | 99.99 | N/A |
| inverse_crypto_rsi_whaleconfirmed_v1 | 81.8% | N/A | N/A |
| inverse_claude_gainer_1h | 78.7% | N/A | N/A |
| inverse_atr_regime_rsi | 74.1% | N/A | N/A |
| **inverse_quan_engine_scalp** | **70.0%** | **2.0** | **1,643** |

**inverse_quan_engine_scalp** is the only inverse strategy with both sufficient trades (1,643) AND reasonable PF (2.0) — the most trusted inverse variant. Deploy as alpha_engine replacement template.

### 3. Symbol Toxicity: TRX & MATIC

**Confirmed permanent blocks:**
- TRXUSDT — catastrophic losses across multiple strategies
- MATICUSDT — same

**Action:** Add to global blocked-symbols.md. Pre-trade gate must reject these symbols unconditionally.

### 4. Claude Gainer Stale-Kill Reversal

Initially marked as killed (likely due to stale data), but fresh analysis shows:
- Win Rate: 66.7%
- Trades: 81
- Status: REVIVED ("un-killed")

**Lesson:** Stale data ≠ dead strategy. Always forward-test before permanent kill.

## Top 3 Action Items

1. **Deploy inverse mutation to alpha_engine** — Use inverse_quan_engine_scalp as template
2. **Block TRXUSDT & MATICUSDT permanently** — Add to universal resolver blacklist pre-trade
3. **Revive claude_gainer_st** — Stale kill reversed; forward test for 30 days at WR>55% → promote

---

*Full raw report: [[attachments/buffy-reports/CRYPTO]]*
