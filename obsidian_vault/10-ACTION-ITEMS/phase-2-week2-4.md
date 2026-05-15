# Phase 2: Weeks 2–4 — Mutation & Diversification

**Goal:** Deploy winning mutations, reduce single-point dependencies

---

## Mutation Deployment

| Strategy | Mutation | Forward Test Start | Gate Criteria |
|----------|----------|-------------------|---------------|
| inverse_alpha_engine | INVERSE | Week 1 | WR≥55%, PF≥1.5, n≥30 |
| inverse_dna_rapid_fire | INVERSE | Week 2 | same |
| claude_gainer_st | UNKILL (revival) | Week 1 | WR≥60%, n≥20 |
| cta_replicator | REGIME_GATE | Week 1 | WR≥55%, fewer trades ok |

**Deployment ladder:** 0% → 1% → 3% → 5%

---

## Dependency Reduction

### Commodity: Multi_Asset_Copytrader 78.7% dependency
- Activate cta_replicator
- Commission `commodity_yield_curve`, `term_structure_arb`
- Target: Copytrader <60% commodity trades

### Equity: Kimi 254% PnL single-point
- Enable `equity_earnings_momentum`, `earnings_surprise_contrarian`
- Re-enable `etf_rotation_strategy`
- Cap Kimi position at 20% equity allocation

---

## Cross-Asset Symbol Review

- **FOREX:** Block all JPY crosses
- **ETF:** IWM/GLD already blocked, add SPY/QQQ duplicate check
- **EQUITY:** Verify 10 blocked symbols show 0 recent trades
