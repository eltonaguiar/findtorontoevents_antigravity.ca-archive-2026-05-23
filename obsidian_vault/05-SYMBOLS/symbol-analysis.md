---
tags: [symbols, performance-analysis, win-rate]
created: 2026-05-14
related: [blocked-symbols, stable-high-variance]
---

# Symbol Performance Analysis

## Purpose

Track **per-symbol win rate and P&L** to identify systematic losers (bleeders) that should be blocked or quarantined.

## Analysis Approach

For each symbol S:

```
Symbol S metrics:
  - Total trades on S across all strategies
  - Weighted average win rate (weighted by strategy allocation)
  - Total P&L generated on S
  - Number of strategies trading S
  - Avg position size on S
```

**Bleeder flag:** If symbol S shows:
- WR < 35% on ≥50 trades, OR
- P&L contribution < -5% on ≥50 trades

Then add to blacklist.

## Current Bleeder Candidates (From Audit)

| Symbol | Asset Class | Trades (est.) | WR (est.) | P&L | Action |
|--------|-------------|---------------|-----------|-----|--------|
| TRXUSDT | CRYPTO | High | <30% (catastrophic) | -∞ | BLOCKED |
| MATICUSDT | CRYPTO | High | <30% (catastrophic) | -∞ | BLOCKED |
| CT=F | COMMODITY | High (CTA) | ~40% | - | BLOCKED |
| KC=F | COMMODITY | Med | <35% | - | BLOCKED |
| CL=F | COMMODITY | High (CTA) | ~40% | - | BLOCKED |
| SI=F | COMMODITY | Med | <35% | - | BLOCKED |
| GC=F | COMMODITY | Med | <35%? | - | BLOCKED |
| USDJPY | FOREX | 286 old trades | unknown (corrupted) | -986% total | QUARANTINE |
| EURJPY, GBPJPY... | FOREX | similar | similar | similar | QUARANTINE |
| IWM | ETF | Med | unknown (Kimi-dependent) | - | BLOCKED |
| GLD | ETF | Med | unknown (Kimi-dependent) | - | BLOCKED |

## Positive Symbol Candidates (Stable Performers)

| Symbol | Asset Class | WR (est.) | P&L | Recommendation |
|--------|-------------|-----------|-----|---------------|
| BTCUSDT | CRYPTO | High (inverse strategies perform) | + | MAINTAIN, allocate more |
| ETHUSDT | CRYPTO | Similar | + | MAINTAIN |
| GC=F (when not bled) | COMMODITY | Mixed | Mixed | Investigate regime dependence |
| EURUSD | FOREX | Unknown (clean subset +14%) | + | HOLD pending cleanup |

## Action Items

- [ ] Export per-symbol trade blotter (all strategies)
- [ ] Compute WR and P&L per symbol
- [ ] Flag symbols with WR < 35% on n≥50
- [ ] Flag symbols with negative P&L contribution on n≥50
- [ ] Add new flags to [[blocked-symbols]] if warranted
- [ ] Create symbol watchlist: track top 10 winners and top 10 losers separately

## Ongoing Monitoring

- Daily: Scan new trades for blacklisted symbols (should be zero)
- Weekly: Update symbol performance table
- Monthly: Review watchlist, promote stable winners, demote new bleeders

---

*Parent: [[05-SYMBOLS/overview]] — Related: [[06-BACKTESTING-METHODOLOGY/statistical-significance]]*
