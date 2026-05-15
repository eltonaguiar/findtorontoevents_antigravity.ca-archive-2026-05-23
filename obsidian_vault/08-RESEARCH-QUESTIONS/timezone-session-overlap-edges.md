---
tags: [research, session-overlap, timezone, forex-edges]
created: 2026-05-14
related: [asset-classes/forex, forward-resolution-bugs]
---

# Timezone & Session Overlap Edges

## Problem Statement

FOREX strategies bleed P&L across session boundaries due to timezone misalignment. JPY crosses particularly affected.

## Symptoms

- Unexpected overnight gaps
- Negative P&L during session handoffs (Tokyo→London, London→New York)
- -986% total FOREX P&L partially attributed to session bleeders

## Known Vulnerable Sessions

| Session Handoff | Time (UTC) | Vulnerable Symbols | Risk |
|-----------------|------------|-------------------|------|
| Sydney → Tokyo | 21:00–23:00 | AUDJPY, NZDJPY | Low liquidity gap |
| Tokyo → London | 06:00–08:00 | USDJPY, EURJPY, GBPJPY | Japanese holidays amplify |
| London → New York | 12:00–14:00 | All JPY crosses, EURUSD | Overlap volatility spike |
| New York → Sydney | 20:00–22:00 | Low volume, widened spreads | Poor execution |

## JPY-Specific Holidays

Golden Week (early May), Shogatsu (Jan 1–3) — JPY markets closed or thin → open positions carry over with gap risk.

## Proposed Fixes

### Fix 1: Session Quarantine (7 days)

Any strategy that exits a session boundary is **quarantined for 7 days** before new positions allowed.

**Rationale:** Cool-off period prevents chasing noise during boundary chaos.

---

### Fix 2: Timezone-Gated Execution

Only allow orders during primary session for symbol's domicile:

```
Symbol: USDJPY → Primary session: Tokyo (09:00–15:00 JST)
          → Allow orders only when Japan market open
          → Block outside Tokyo hours
```

---

### Fix 3: Holiday Calendar Integration

 Integrate exchange holiday calendars:
- Tokyo Stock Exchange holidays → exclude JPY pairs
- Federal Reserve holidays → affect USD pairs
- Bank holidays → affect GBP, EUR

---

### Fix 4: Pre-Boundary Flatten

Automatically close all positions 5 minutes before session handoff.

**Downside:** Increases turnover, transaction costs.

## Research Questions

1. **Session bleed quantifiable?** How much P&L loss per year due to handoff gaps? Need metric: "session_bleed_rate"
2. **Can we time the boundaries?** Is there an edge to entering DURING session overlap (higher volatility)?
3. **Do JPY crosses recover?** After Golden Week, do prices revert or gap permanently?

## Action Items

- [ ] Tag all FOREX trades with session_boundary flag (entered within 15 mins of handoff?)
- [ ] Compute session bleed rate: P&L from boundary-crossing trades vs non-boundary
- [ ] If bleed rate < -2% per trade → enforce quarantine
- [ ] Build holiday calendar API integration (skip JPY holidays entirely)
- [ ] Consider: Is the cure worse than disease? Maybe simpler: BLOCK JPY CROSSES entirely

---

*Parent: [[08-RESEARCH-QUESTIONS/overview]] — Related: [[asset-classes/FOREX]]*
