---
tags: [methodology, forward-testing, sandbox, production-ramp]
created: 2026-05-14
related: [walkforward-analysis, action-items]
---

# Forward Testing Methodology

## Purpose

Forward testing validates strategy performance in **real-time, real-market conditions** before production deployment. Acts as final check after historical walkforward passes.

## Configuration

```
Duration: 30 consecutive calendar days minimum
Capital: Sandbox / paper trading account (no real money)
Data: Live market feed (no lookahead)
Symbols: Full tradable universe (with blacklists enforced)
```

## Daily Protocol

1. **Morning** — Generate signals based on previous close data
2. **Execution** — Log intended trades (paper fills at market open)
3. **Tracking** — Record daily P&L, win/loss, running metrics
4. **Evening** — Run end-of-day metrics update

## Metrics Tracked (Daily)

| Metric | Calculation | Target |
|--------|-------------|--------|
| Win Rate | wins / total trades | >55% (rolling) |
| Profit Factor | gross_profit / gross_loss | >1.5 (rolling) |
| Cumulative P&L | sum(daily P&L) | >0 |
| Max Drawdown | peak-to-trough | <20% |
| Sharpe ratio | (mean daily return / std) | >1.0 |

## Go/No-Go Thresholds (After 30 Days)

| Condition | Decision |
|-----------|----------|
| Rolling WR ≥ 55% AND PF ≥ 1.5 AND MaxDD < 20% | ✅ PROMOTE to production pilot (10% allocation) |
| WR 50–55% OR PF 1.2–1.5 | ⏸️ EXTEND forward test another 30 days |
| WR < 50% OR PF < 1.2 OR MaxDD > 25% | ❌ KILL strategy |

## Approval Workflow

```
Strategy passes walkforward → enter Forward Test Queue
        ↓
30-day forward test completes → evaluate metrics
        ↓
Metrics meet thresholds? → YES → Production Pilot (10% allocation)
                      → NO  → Kill or extend test
        ↓
Production Pilot 30 days → final review
        ↓
Full deployment (100% allocation) if pilot successful
```

## Integration with DNA Mutation Engine

Forward test results feed back to Winners Registry:
- Success → status: promoted, promote_reason: "forward_test_pass"
- Failure → status: killed, kill_reason: "forward_test_fail_WR_48.5%"

## Current Forward Test Candidates (from audit)

1. inverse_alpha_engine — generate → walkforward → forward test
2. inverse variants of cta_replicator (if regime-gated) — pending regime analysis
3. claude_gainer_st — already forward-tested (66.7% WR, confirmed revived)

## Action Items

- [ ] Set up paper trading sandbox environment (non-real capital)
- [ ] Automate daily metrics collection (end-of-day rollup)
- [ ] Create 30-day countdown dashboard per forward-test strategy
- [ ] Document forward test results in strategy's registry entry

---

*Parent: [[06-BACKTESTING-METHODOLOGY/overview]]*
