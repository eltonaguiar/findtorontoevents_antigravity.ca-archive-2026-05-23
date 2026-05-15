---
tags: [asset-class, bond, audit]
created: 2026-05-14
related: [asset-class-overview, commodity, crypto]
---

# BOND Asset Class Audit

## Summary

- **Trades analyzed:** 18 (thin data — below minimum threshold)
- **Key strategies:** Multi_asset_copytrader (57.1% WR, n=7), Kimi_riseoftheclaw (44.4% WR, n=9)
- **Verdict:** REHAB → THIN DATA → RAISE MINIMUMS

## Performance Breakdown

### Multi_asset_copytrader (Winner)
- Win rate: 57.1% (7 trades)
- Status: Winning but underpowered (n=7 < 50 minimum)
- Action: Pipeline activation — scale up allocation once n≥50 achieved

### Kimi_riseoftheclaw (Loser)
- Win rate: 44.4% (9 trades)
- Status: Losing, needs rehab
- P&L contribution: Minimal due to thin data

## Systemic Issues

1. **Sample size too small** — 18 trades across 2 strategies means no statistical confidence
2. **Score floor too low** — Minimum score threshold of 35 allows marginal strategies through; raise to 45+ for BOND
3. **Pipeline activation blocked** — Multi_asset_copytrader shows promise but needs n≥50 before capital allocation

## Top 3 Action Items

1. **Raise minimum trade threshold** — BOND strategies require n≥50 before evaluation (currently n=18 fails this)
2. **Increase score floor** — Raise minimum strategy score from 35 to 45 to filter noise
3. **Activate pipeline** — For Multi_asset_copytrader: increase signal frequency to reach n=50 within 30 days

## Dependency Risk

Low — thin data means no heavy dependencies on single strategies yet.

---

*Full raw report: [[attachments/buffy-reports/BOND]]*
