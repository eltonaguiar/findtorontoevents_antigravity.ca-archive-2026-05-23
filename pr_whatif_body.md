## Summary

This PR adds a **what-if analysis** for the past 4 days (Apr 24-27, 2026) of closed picks from the Antigravity audit dashboard, following the same methodology as [`updates/2026-04-23-audit-whatif-hc-scoping-methodology.md`](updates/2026-04-23-audit-whatif-hc-scoping-methodology.md).

### Key Findings

| Metric | Value |
|--------|-------|
| **Total picks analyzed (Apr 24-27)** | **756** |
| **Unfiltered sum PnL** | **-45.06%** |
| **Unfiltered WR** | **37.8%** |
| **HC LOOSE sum PnL** | **+19.44%** (8 picks) |
| **HC LOOSE WR** | **75.0%** |
| **HC STRICT sum PnL** | **+19.44%** (8 picks) |
| **HC STRICT WR** | **75.0%** |

**HC filter turned a -45% week into +19.44%.** But Apr 27 had **zero HC passes** — a critical gap.

### Zero-Pick Crisis (Apr 27)

On Apr 27 (136 closed picks, -35.71%), the HC filter produced **zero passes**. Gate breakdown:

| Gate | Failures | Root Cause |
|------|----------|-----------|
| scoreAbsoluteFloor (40) | 39 | 39 picks had score < 40 |
| compound (score<50 + trust<8) | 48 | Scores 40-49 with trust<8 |
| fwdWR >= 70% | **23** | Rigid floor blocked winners (APE +4.02%, SEI +2.28%) |
| forwardTrades >= 5 | 1 | Insufficient sample |
| score >= 55 | 1 | Missed by 1 point |

**4 winning picks** were blocked by the 70% fwdWR threshold alone despite positive actual returns.

### Best Asset Class

Only **FOREX** (+2.43%, n=12, 50% WR) and **ETF** (+0.43%, n=5, 60% WR) were positive unfiltered. CRYPTO lost -32.10% across 697 picks — but all 8 HC passes were CRYPTO.

**Best symbol:** SEIUSDT: +36.40%, 87.5% WR (16 picks)
**Worst symbol:** TAOUSDT: -11.30%, 32.3% WR (65 picks)

---

## Files Added

| File | Purpose |
|------|---------|
| [`updates/2026-04-27-whatif-4day-past-picks-profitability.md`](updates/2026-04-27-whatif-4day-past-picks-profitability.md) | Full what-if analysis with gate-by-gate breakdown, asset class performance, symbol analysis |
| [`updates/2026-04-27-hc-filter-suggestions-pr.md`](updates/2026-04-27-hc-filter-suggestions-pr.md) | 5 proposed HC filter improvements with reproducible methodology |
| [`tools/whatif_4day_analysis.js`](tools/whatif_4day_analysis.js) | Reproducible Node.js analysis script (gate-by-gate breakdown, per-asset-class aggregation, symbol analysis) |

---

## Proposed HC Filter Improvements

### 1. Replace Binary fwdWR>=70% Gate with Graduated Score Multiplier
**File:** [`audit_dashboard/hc_filter.js`](audit_dashboard/hc_filter.js) (lines 339-353)

Replace hard reject if fwdWR<70% with tiered penalty:
- >= 70%: 1.0× (no change)
- 60-70%: 0.9× (small penalty)
- 50-60%: 0.75× (moderate penalty)
- < 50%: reject (hard floor)

**Rationale:** 4 winning picks blocked on Apr 27 by the cliff (e.g., APEUSDT at 66.7% fwdWR returned +4.02%).

### 2. Lower Compound Gate Trust Threshold
**File:** [`config/hc_gate_params.json`](config/hc_gate_params.json)

Change `scoreCompoundTrustMin` from 8 to 6. Gate 2 dropped 48 picks that had valid trust tiers but trust<8. Gate 3 already blocks untrusted tiers (SANDBOX, UNPROVEN, PROBATION, DEMOTED), so the 8→6 lowering maintains safety while reducing over-filtering.

### 3. Add Low Pass-Rate Warning Banner
**File:** [`audit_dashboard/template.html`](audit_dashboard/template.html)

Show banner when HC pass rate < 1%: "Unstable Market: HC filter blocking >99% of picks."

### 4. Add Symbol-Level WR Tracker
**File:** new [`tools/symbol_wr_tracker.js`]

Block symbols with WR < 25% over 10+ picks (would catch TAOUSDT at 32.3% WR over 65 picks).

### 5. Add Regime-Aware HC Threshold Relaxation
**File:** [`config/hc_gate_params.json`](config/hc_gate_params.json)

When daily aggregate PnL < -15% and >= 100 closed picks, relax score floor to 45 and fwdWR floor to 60%. Prevents full-zero pass days.

---

## Methodology

### Data Source
- [`audit_trail/data/dashboard_payload.json`](audit_trail/data/dashboard_payload.json) (generated 2026-04-27T19:16Z)
- 756 closed picks across 4 days
- Filtered via [`audit_dashboard/hc_filter.js`](audit_dashboard/hc_filter.js) `filterHighConvictionOrdered()` and `passesValidatedEdgePerClass()`

### Reproduce
```bash
node tools/audit_what_if_entry_day.js --dates 2026-04-24,2026-04-25,2026-04-26,2026-04-27
node tools/whatif_4day_analysis.js
```

---

## Test Plan

1. **Reproduce analysis:**
   ```bash
   node tools/audit_what_if_entry_day.js --dates 2026-04-24,2026-04-25,2026-04-26,2026-04-27
   node tools/whatif_4day_analysis.js
   ```
2. **Run existing HC tests:** `npm run test:hc-filter`
3. **Verify Apr 27 zero-pick fix:** After implementing graduated fwdWR, run what-if again — expect >=2 HC passes on Apr 27
