---
tags: [asset-class, etf, audit, candidate]
created: 2026-05-14
related: [equity, commodity]
---

# ETF Asset Class Audit

## Summary

- **Trades analyzed:** 86 (thin data — below n=50 threshold)
- **Dependency:** Kimi-dependent (similar to EQUITY)
- **Blacklist status:** IWM & GLD already blacklisted (good)
- **Verdict:** CANDIDATE — scale with more ETF signals, enforce blacklist

## Data Quality

**Sample size: n=86 trades** — below recommended minimum of 50 for reliable statistics.

Implications:
- Win rate estimates have high variance (±15% confidence interval)
- Cannot trust P&L attribution yet
- Strategy rankings unstable

**Action:** Increase ETF signal sources until n≥200 before classification.

## Kimi Dependency

ETF strategies heavily reliant on Kimi_riseoftheclaw patterns.

Risk: Same single-point failure as EQUITY class.

Mitigation: Diversify with non-Kimi ETF strategies (bracket trades, sector rotation, volatility-based).

## Blacklist Enforcement

✅ **IWM & GLD already blacklisted** — suggests previous bleeders identified and blocked.

Maintain enforcement. Audit quarterly for additional ETF bleeders (e.g., TLT, SPY, QQQ if they underperform).

## Top 3 Action Items

1. **Scale ETF signal sources** — Add 3+ independent ETF strategies to reach n≥200 trades for statistical reliability
2. **Enforce blacklist rigorously** — IWM & GLD must stay blocked; add any new bleeders immediately
3. **Reduce Kimi dependency** — Target <50% P&L contribution from Kimi-family strategies within 90 days

---

*Full raw report: [[attachments/buffy-reports/ETF]]*
