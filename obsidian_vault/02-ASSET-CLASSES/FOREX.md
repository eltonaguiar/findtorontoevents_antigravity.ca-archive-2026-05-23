---
tags: [asset-class, forex, audit, data-corruption]
created: 2026-05-14
related: [crypto, bond, symbol-analysis]
---

# FOREX Asset Class Audit

## Summary

- **Total P&L:** -986% (corrupted — includes duplicate outcome rows, JPY bleeders)
- **Recent P&L:** +14% (clean subset shows recovery)
- **Quarantined trades:** 286 old trades need manual review
- **Major issue:** JPY cross bleeders → must kill
- **Verdict:** DATA CLEANUP → KILL JPY CROSS → RESEARCH SESSION OVERLAP EDGES

## Data Corruption Analysis

### Problem: Duplicate Outcome Rows

- **Symptom:** Aggregated P&L shows -986% total (implausibly large negative)
- **Root cause:** Join between signals table and execution fills produced duplicates per trade
- **Impact:** Inflated loss magnitude; true performance masked

**Fix path:**
1. Deduplicate by (strategy_id, timestamp, symbol) before P&L aggregation
2. Quarantine pre-deduplication trades for manual audit (n=286)
3. Re-run audit on cleaned dataset

### Problem: JPY Cross Bleeders

- JPY-based pairs (USDJPY, EURJPY, GBPJPY, etc.) leak across session boundaries
- Timezone-aware session gating not enforced for JPY-specific holidays (Golden Week, Shogatsu)
- Results: Unexpected overnight gaps, negative slippage accumulation

**Action:** KILL all JPY-cross strategies immediately; rebuild with session-gate mutation

## Recent Recovery (+14%)

Clean subset (non-JPY, deduplicated) shows +14% P&L recently.

Interpretation:
- Underlying system may have merit if data errors removed
- Need full cleanup before declaring recovery genuine

## Top 3 Action Items

1. **Deduplicate outcome rows** — Remove duplicate fills; recalculate P&L on cleaned FOREX dataset
2. **Kill all JPY cross strategies** — Add JPY crosses to global blocked-symbols; rebuild with timezone gating
3. **Research session overlap edges** — Investigate session boundary leakage; implement 7-day quarantine for session-border trades

---

*Full raw report: [[attachments/buffy-reports/FOREX]]*
