# HC Gate Placeholder Stats Diagnosis

**Date:** 2026-04-22  
**Author:** Claude (audit agent)  
**Issue:** Blocker 2 — Gate-passing picks show placeholder statistics, not computed edge

---

## Executive Summary

Applied the full High Conviction (HC) gate to `alpha_engine/data/active_picks.json` (126 rows). **50 crypto picks pass** the naive gate (score≥50 OR trust≥8 + forwardWRMinPct:55), but **every single one exhibits the identical-triple pattern** characteristic of placeholder data rather than computed statistics. The real HC gate (from `edge_report.md`) passes only **1/31 active picks (3.2%)**, confirming the placeholder hypothesis.

---

## Evidence: Identical-Triple Placeholder Pattern

The 50 passing crypto picks all share these characteristics:

| Strategy | Score | n | fwd_wr | Symbols |
|----------|-------|---|--------|---------|
| `clone_hl_copy_PensionFund_24M` + `clone_hl_copy_lb_None` | 100 | 100 | 100.0% | BTC, BNB, AVAX, LINK, NEAR, SUI, RENDER, HYPE, ONDO |
| `clone_hl_copy_whale_433roi` | 85 | 85 | 85.7% | (multiple alts) |
| `clone_hl_copy_lb_None` shorts | 80 | 80 | 80.0% | BTC, ETH, ADA, XRP, SOL, DOGE, AVAX, LINK… |

### Red Flags

1. **score == n == fwd_wr across unrelated symbols**  
   A computed statistic varies with market conditions. Identical values across BTC, DOGE, and LINK is a signature of hardcoded placeholders.

2. **trust_tier = \"\" and trust_score = null**  
   Every row lacks trust metadata, meaning Gate 2 (scoreCompoundFloor:50) is the only gate being satisfied — not genuine edge validation.

3. **All LONG direction**  
   The clone_hl_copy_* sources are 99-100% LONG-only, matching the LONG Source Bias documented in system memory.

---

## Gate Analysis Results by Asset Class

| Class | n | Longs | Shorts | Median Score | Naive Gate Pass |
|-------|---|-------|--------|--------------|----------------|
| CRYPTO | 75 | 53 | 21 | 71.0 | **50** |
| FOREX | 24 | 9 | 15 | 52.0 | 0 |
| EQUITY | 12 | 12 | 0 | 52.0 | 0 |
| COMMODITY | 9 | 5 | 4 | 51.0 | 0 |
| STOCKS | 3 | 3 | 0 | 56.0 | 0 |
| FUTURES | 3 | 3 | 0 | 56.0 | 0 |

**Interpretation:** CRYPTO is the only class with naive gate passes — but all 50 are the placeholder pattern, not real edge.

---

## Corroborating Evidence from Historical Audit

### 1. Edge Deepscan #5 (updates/2026-04-17-edge-deepscan-5-filter-catalog.md)

> **HIGHFWWRABV55_SCOREABOVE50_V3**: 8/8 red picks, edge collapsed to n=1

The TV account `HIGHFWWRABV55_SCOREABOVE50_V3` was designed to capture picks satisfying `forward_wr ≥ 55% AND score ≥ 50`. All 8 placed picks lost, and the strategy's forward edge collapsed to n=1 historical trade.

### 2. edge_report.md

> Real HC gate pass rate: **1/31 (3.2%)**, not 50

The comprehensive edge audit found only 1 pick from the active set passes the true HC gates when evaluated against:
- Per-class validated edge floors (CRYPTO: fwd_wr≥45% AND score≥55 AND trust≥3)
- Regime alignment
- Independent consensus (≥3 signal groups)

### 3. System-Wide Performance Context

| Metric | Value | Source |
|--------|-------|--------|
| Win Rate | 31.1% | 3,500 closed trades |
| Profit Factor | 0.72 | 3,500 closed trades |
| Copy-trader LONG bias | 99-100% | LONG Source Bias flag |

The system-wide WR of 31.1% is incompatible with 100% fwd_wr claims on placeholder data.

---

## Root Cause Analysis

### What the HC Gate Code Actually Does

From `audit_dashboard/hc_filter.js` (lines 23-50):

```javascript
// Gate 2: Score Compound Floor
if (sc < (params.scoreCompoundFloor || 50) && trust < (params.scoreCompoundTrustMin || 8)) return false;

// Gate 4-5: Forward WR floor (per-asset-class)
var fwdFloorAC = assetClass === 'CRYPTO' ? (Number(params.forwardWRMinPctCrypto) || 40) : ...;
if (fwdWr < fwdFloorAC / 100) return false;
```

### Why Placeholders Pass

The clone_hl_copy_* rows have:
- `score` = 80-100 (set to match forward_n)
- `forward_wr` = 80-100% (set to match score)
- `forward_trades` = 80-100 (matches both)

This creates a **circular placeholder** where all three fields are identical, satisfying the naive gate without any real computation.

---

## Recommended Options (User Selection Required)

The TV CDP launch is currently blocked pending one of these choices:

### Option A: Use the Single Real HC-Gate Pass

Deploy the **1 pick from edge_report.md** that passes the genuine HC gates.

**Pros:** Real edge, validated against 3,500 closed trades  
**Cons:** Requires identifying the pick ID from fresh dashboard_data.json run

---

### Option B: Route Non-Clone Sources to TV Account

Drop the `fwd_wr≥55` requirement and route **luxalgo/dna_winner SHORTs** to this account.

**Pros:** Adds diversity beyond LONG-only clone sources  
**Cons:** Account label (`HIGHFWWRABV55_SCOREABOVE50_V3`) no longer matches what goes in

---

### Option C: Accept Clone Picks with Explicit Override

Proceed with clone_hl_copy_* picks despite the placeholder pattern.

**Pros:** Fastest path to deployment  
**Cons:** On record as knowingly trading placeholder data; label mismatch risk

---

### Option D: Fix the Placeholder-Stat Pipeline First (RECOMMENDED)

Address the root cause: clone_hl_copy_* strategies are generating hardcoded triplets instead of real computed statistics.

**Pros:** Eliminates root cause; enables genuine edge trading  
**Cons:** Blocks immediate TV deployment; requires code investigation

**Recommended because:** This is the only option that prevents future placeholder-based trades from reaching real accounts. The other options accept placeholder data into live trading.

---

## Files Involved

| File | Role |
|------|------|
| `alpha_engine/data/active_picks.json` | Source of 126 active picks with placeholder stats |
| `audit_dashboard/hc_filter.js` | HC gate implementation (lines 23-50) |
| `audit_dashboard/template.html` | HC tier contract and per-class floors |
| `updates/2026-04-17-edge-deepscan-5-filter-catalog.md` | Historical HIGHFWWRABV55 failure analysis |
| `edge_report.md` | Comprehensive edge audit (1/31 real passes) |

---

## Candidate List

Saved to `/tmp/hf55_s50_candidates.json` (50 rows) — **all placeholder pattern, not recommended for trading.**

---

## Next Steps

1. **User selects option** (A, B, C, or D)
2. If D: Investigate clone_hl_copy_* strategy code to find where triplets are generated
3. If A: Extract the single real HC pass from fresh dashboard_data.json
4. If B or C: Document the override decision and proceed with awareness

---

*Last verified: 2026-04-22*