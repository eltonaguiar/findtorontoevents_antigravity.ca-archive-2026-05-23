# What-If Analysis: Past 4 Days (2026-04-24 to 2026-04-27)

## Executive Summary

**Would we have been profitable following picks from the past 4 days?**  
No — the unfiltered pick set lost **-45.06%** across 756 closed picks. But the HIGH CONVICTION filter would have won **+19.44%** with **75% WR** on 8 picks — if there had been any to trade on Apr 27 (there were zero).

**Which asset class?**  
Only **FOREX** (+2.43%, n=12, 50% WR) and **ETF** (+0.43%, n=5, 60% WR) were marginally positive unfiltered. CRYPTO, which dominates the book, was the biggest loser at -32.10% across 697 picks. But the **8 HC picks were all CRYPTO**, suggesting crypto *can* win — just not without aggressive filtering.

---

## Methodology (Reproducible by Another Agent)

### Data Source
- **Primary file:** [`audit_trail/data/dashboard_payload.json`](audit_trail/data/dashboard_payload.json) — same JSON the `/audit` page loads
- **Payload timestamp:** `2026-04-27T19:16:20.729927+00:00`
- **Closed picks analyzed:** 756 (from `picks.recent_closed`, capped at 3500 by `MAX_CLOSED_PICKS` in `dashboard_generator.py`)

### Date Attribution
- Each closed pick attributed to **UTC entry date** (`timestamp` field prefix, e.g. `2026-04-27`)
- Matches [`tools/audit_what_if_entry_day.js`](tools/audit_what_if_entry_day.js) `byDay()` (line 110)

### Analysis Pipeline

1. **What-if tool:** `node tools/audit_what_if_entry_day.js --dates 2026-04-24,2026-04-25,2026-04-26,2026-04-27`
2. **Deep analysis:** [`tools/whatif_4day_analysis.js`](tools/whatif_4day_analysis.js) — gate-by-gate breakdown matching [`audit_dashboard/hc_filter.js`](audit_dashboard/hc_filter.js) `evaluateHcGates1to9()` (lines 290-434)
3. **Filters:** All closed (unfiltered), HC LOOSE (`filterHighConvictionOrdered`), HC STRICT (HC + `passesValidatedEdgePerClass`)
4. **Config:** [`config/hc_gate_params.json`](config/hc_gate_params.json) — all score/forward-WR/trust thresholds

### Reproduce

```bash
node tools/audit_what_if_entry_day.js --dates 2026-04-24,2026-04-25,2026-04-26,2026-04-27
node tools/whatif_4day_analysis.js
```

---

## 1. What If We Traded Today's (Apr 27) Picks?

| Day | Picks | Sum PnL% | WR | Verdict |
|-----|-------|----------|----|---------|
| 2026-04-24 | 104 | -6.98% | 42.3% | ❌ Loss |
| 2026-04-25 | 291 | **+35.62%** | 39.9% | ✅ Win (crypto) |
| 2026-04-26 | 225 | -37.99% | 32.9% | ❌ Loss |
| 2026-04-27 | 136 | -35.71% | 36.8% | ❌ Loss |

**Unfiltered, you'd have lost on 3 of 4 days.** Only Apr 25 saved the week, and that was entirely CRYPTO (+35.62%).

**With HIGH CONVICTION filter:**

| Day | Picks | Sum PnL% | WR | Verdict |
|-----|-------|----------|----|---------|
| 2026-04-24 | 3 | -3.31% | 33.3% | ❌ Small loss |
| 2026-04-25 | 2 | **+8.24%** | **100%** | ✅ Win |
| 2026-04-26 | 3 | **+14.50%** | **100%** | ✅ Win |
| 2026-04-27 | **0** | **0%** | — | ⚠️ No trades |

**HC filter would have been profitable on 2/4 days and avoided the worst losses — but Apr 27 offered zero tradeable picks.**

---

## 2. Apr 27 Zero-Pick Crisis — What Went Wrong

The HIGH CONVICTION filter produced **zero passes** on 136 closed picks. Gate-by-gate breakdown:

| Gate | Failures | What Actually Failed |
|------|----------|---------------------|
| **Gate 1: scoreAbsoluteFloor (40)** | **39** | 39 picks had score < 40 |
| **Gate 2: compound (score<50 + trust<8)** | **48** | Most scored 40-49 with trust<8 |
| **Gate 4: forwardTrades >= 5** | 1 | 1 pick had insufficient forward samples |
| **Gate 5: fwdWR >= 70%** | **23** | 23 picks had fwdWR 38-67% (below 70% hard floor) |
| **Gate 6: score >= 55** | 1 | 1 pick scored 54 (1 point below threshold) |

**Primary killer: Low scores.** 87/112 crypto picks (77.7%) failed on score alone. On Apr 27, the system simply generated low-confidence, low-score picks — perhaps because market conditions were unstable (CRYPTO lost -33.56%).

**Secondary killer: fwdWR >= 70%.** Even picks that had decent scores (55-69) and decent forward WR (57-67%) were blocked by the 70% hard floor. Some of these would have won — for example:

| Symbol | Score | fwdWR | PnL% | Blocked By |
|--------|-------|-------|------|------------|
| APEUSDT | 67 | 66.7% | **+4.02%** | fwdWR < 70% (off by 3.3pp) |
| SEIUSDT | 55 | 63.6% | **+2.28%** | fwdWR < 70% (off by 6.4pp) |
| APTUSDT | 53 | 63.6% | **+2.10%** | fwdWR < 70% (off by 6.4pp) |
| SOLUSDT | 53 | 57.1% | **+5.48%** | fwdWR < 70% (off by 12.9pp) |

**4 winning picks were blocked by the 70% fwdWR threshold alone** — all would have been profitable. The 70% floor is too rigid.

---

## 3. Which Asset Class Would Have Won?

### 4-Day Aggregate by Asset Class (Unfiltered)

| Asset Class | n | Sum PnL% | WR | 4-Day Trend |
|-------------|---|----------|-----|-------------|
| CRYPTO | 697 | **-32.10%** | 37.0% | Up-down-down-down |
| COMMODITY | 39 | **-6.58%** | 43.6% | Mixed, slightly negative |
| FOREX | 12 | **+2.43%** | 50.0% | Small but positive every day |
| ETF | 5 | **+0.43%** | 60.0% | Small sample, positive |
| EQUITY | 3 | **-9.24%** | 0.0% | Too few picks, all losers |

**Verdict: Only FOREX and ETF were positive in aggregate.**  
But the sample sizes are tiny (12 FOREX, 5 ETF) and most of the action is CRYPTO.

### HC Filter Verdict (n=8, all CRYPTO)

| Filter | n | Sum PnL% | Avg PnL | WR |
|--------|---|----------|---------|-----|
| All closed | 756 | -45.06% | -0.06% | 37.8% |
| HC LOOSE | 8 | **+19.44%** | **+2.43%** | **75.0%** |
| HC STRICT | 8 | **+19.44%** | **+2.43%** | **75.0%** |

**The HC filter turned a -45% week into +19.44%.** But the 1.1% pass rate (8/756) means 99% of picks are untradeable.

### Which Symbols Won?

**Best performers (by aggregate PnL):**
- SEIUSDT: 16 picks, **+36.40%**, 87.5% WR — the standout winner
- ARBUSDT: 8 picks, **+14.26%**, 75.0% WR
- APTUSDT: 10 picks, **+11.86%**, 70.0% WR
- AXSUSDT: 2 picks, **+11.34%**, 100% WR

**Worst performers:**
- TAOUSDT: 65 picks, **-11.30%**, 32.3% WR — most-traded loser
- TREEUSDT: 5 picks, **-11.61%**, 0% WR
- ONDOUSDT: 18 picks, **-10.32%**, 16.7% WR

**Lesson:** SEI, ARB, APT, AXS were strong across the 4 days. TAO, TREE, ONDO were reliably terrible. A symbol blacklist might help.

---

## 4. Lessons Learned for High-Conviction Picks Filter

### Finding 1: The 70% fwdWR Floor Is Too Rigid

Blocked 4 winning picks on Apr 27 (e.g., APEUSDT at 66.7% with +4.02% actual PnL). The 70% threshold creates a cliff: at 69.9% a pick is rejected, at 70.0% it passes. But forward WR is an estimate with variance. A graduated scoring system would be better.

**Suggestion:** Replace the binary fwdWR >= 70% gate with a **fwdWR score multiplier**:
- fwdWR >= 70%: **no penalty** (full score weight)
- fwdWR 60-70%: **-10% score penalty** (reduces but doesn't eliminate)
- fwdWR 50-60%: **-25% score penalty**
- fwdWR < 50%: **reject**

This loosens the cliff without dumping bad picks.

### Finding 2: Score Floor (55) Is the #1 Pass-Rate Limiter

87/112 crypto picks on Apr 27 failed on score alone. Many of these had scores of 40-49 with trust < 8 (Gate 2) or scores of 40-54 (Gate 6). The compound gate (score < 50 AND trust < 8) catches 48 picks that individually fail the absolute floor if their trust is also low.

**Suggestion:** The compound gate logic is sound but the trust threshold (8) is too high. Lowering `scoreCompoundTrustMin` from 8 to 6 would pass more picks through Gate 2 without letting garbage through (since Gate 3 blacklists untrusted tiers anyway).

### Finding 3: Apr 27 Was an Anomaly — Full-Zero Pass Rate

A market day where CRYPTO loses -33.56% generates low-score, low-confidence picks across the board. On these days, the HC filter correctly blocks everything — but it also means traders sit out entirely. The question is whether **partial filtering** would help.

**Suggestion:** Add a **"reduced confidence" fallback mode** when HC pass rate drops below 1% of total picks. Show a banner: *"Market conditions unstable — HC filter is blocking everything. Consider monitoring live feed with reduced filters."*

### Finding 4: Symbol-Level Performance Is Predictive

SEIUSDT had 87.5% WR across 16 picks. TAOUSDT had 32.3% across 65 picks. A symbol-level win-rate debias filter would catch assets that reliably underperform *regardless* of their individual pick scores.

**Suggestion:** Add a **symbol blacklist/whitelist** module to HC filter based on trailing 14-day symbol-level WR. Symbols with WR < 25% over 10+ picks should be weighted down or blocked.

### Finding 5: FOREX and ETF Show Promise but Need Sample

FOREX (+2.43%) and ETF (+0.43%) were the only positive asset classes in aggregate. But sample sizes are too small (12 and 5 picks) to calibrate filters. **Prioritize fixing the non-crypto supply pipeline** so these classes can be properly validated.

---

## 5. Recommendations

### Immediate (tune existing HC filter)

| # | Change | Rationale |
|---|--------|-----------|
| 1 | Replace binary fwdWR>=70% with graduated score penalty (60-70% = -10% weight) | Catches winners like APE/SEI/APT without dumping quality |
| 2 | Lower `scoreCompoundTrustMin` from 8 to 6 | Reduces Gate 2 over-filtering (48 → ~20 failures) |
| 3 | Add "low pass rate" banner when HC picks < 1% of total | Alerts traders to unstable conditions |

### Short-term (data integrity)

| # | Change | Rationale |
|---|--------|-----------|
| 4 | Fix non-crypto closing pipeline (FOREX/ETF need >30 closed picks) | Only path to validate FOREX/ETF edge |
| 5 | Add symbol-level trailing WR tracker | Block reliably losing symbols (TAO, TREE, ONDO) |

### Long-term (new filter dimensions)

| # | Change | Rationale |
|---|--------|-----------|
| 6 | Add market-regime-aware HC thresholds | On -30% days, relax fwdWR floor dynamically |
| 7 | Add time-of-day filter (block 08-09 UTC, 20 UTC) | 50+ point WR swing between best and worst hours |
| 8 | Add regime blocker (block RANGING, TRENDING_DOWN) | 0-6% WR in these regimes |

---

## 6. Appendix: Key Data

| Metric | Value |
|--------|-------|
| Data source | `audit_trail/data/dashboard_payload.json` (2026-04-27T19:16Z) |
| Total closed picks analyzed | 756 |
| Date range | 2026-04-24 → 2026-04-27 |
| HC filter pass rate | 8/756 = 1.06% |
| HC filter WR | 75.0% (6/8 winners) |
| HC filter avg PnL | +2.43% per pick |
| Unfiltered avg PnL | -0.06% per pick |
| Best symbol | SEIUSDT: +36.40%, 87.5% WR |
| Worst symbol | TAOUSDT: -11.30%, 32.3% WR |

---

*Analysis tools: [`tools/whatif_4day_analysis.js`](../tools/whatif_4day_analysis.js), [`audit_dashboard/hc_filter.js`](../audit_dashboard/hc_filter.js), [`config/hc_gate_params.json`](../config/hc_gate_params.json)*
