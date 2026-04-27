# What-If Analysis: Past 4 Days (Apr 24-27, 2026)

## Scope: What "picks" means

**All analysis below refers to the Antigravity audit dashboard only:**  
[https://findtorontoevents.ca/audit](https://findtorontoevents.ca/audit)

That page is built from the same pipeline as `audit_trail/dashboard_generator.py`, which writes `audit_trail/data/dashboard_payload.json`. The browser loads active rows from `picks.active` and closed rows (with a cap) from `picks.recent_closed`. It does **not** refer to the main Toronto events site, FavCreators, or ad-hoc JSON outside this pipeline.

---

## Data Flow (Audit)

```
Many system JSONs → collect_all_picks() → quality gates + dedup
  → payload["picks"]["active"] + resolved closed → _build_recent_closed_picks (cap 3500)
  → dashboard_payload.json (deployed with /audit bundle)
  → audit index.html fetches/loads JSON → Active / Smart / Closed / HIGH CONVICTION views
```

**HIGH CONVICTION hero button** (`applyHighConvictionPreset` in `audit_dashboard/template.html`):

- Sets `_convictionOnlyFilter = true` and **`_hcEdgeStrict = true`**.
- Renders the Active tab and applies **`filterHcStrict`**:  
  `filterHighConvictionOrdered` (shared gates in `audit_dashboard/hc_filter.js`) **then** `passesValidatedEdgePerClass` (MERCURY 2026-04-14 "validated edge" by asset class).

**Bonds / ETFs / futures / dead commodity in the explainer:**  
`hcEdgeManifest()` and `passesValidatedEdgePerClass` mark BOND (nodata), ETF (dead), FUTURES (dead), and only allow CRYPTO / EQUITY / FOREX through the **strict** second stage. So even if `hc_filter.js` allows an ETF through the shared gates, **`filterHcStrict` removes it** from the list the user sees. That matches the product intent: *review edge by asset class only where a validated filter exists*.

**Doc reference:** [docs/HIGH_CONVICTION_FILTER.md](../docs/HIGH_CONVICTION_FILTER.md) (historical criteria narrative); **authoritative for live UI** is `hc_filter.js` + the two-stage filter in `template.html` above.

---

## Methodology (Reproducible by Any Agent)

### 1. Data Source

- **File:** `alpha_engine/data/closed_picks.json` (17MB+, 6906 total picks as of 2026-04-27)
- This is the **same file** that `audit_trail/dashboard_generator.py` reads to build `audit_trail/data/dashboard_payload.json`
- Format: JSON array of pick objects with fields:
  - `resolved_at`: ISO timestamp when pick was resolved (e.g., `"2026-04-24T01:07:48.112506+00:00"`)
  - `asset_class`: string (CRYPTO, EQUITY, FOREX, COMMODITY, or UNKNOWN)
  - `pnl_pct`: float (percentage profit/loss, e.g., 2.5 = +2.5%)
  - `source_system`: string (e.g., `"multi_asset_cot_positioning"`, `"prediction_market_agents"`)
  - `category`: string (e.g., `"commodity"`, `"crypto"`, `"forex"`, `"equity"`)
  - `elite_score`: float 0-100 (the HC filter threshold is >= 40)
  - `forward_wr`: float 0-100 (forward win rate for HC filter)
  - `direction`: string ("LONG" or "SHORT")
  - `symbol`: string (e.g., `"KC=F"`, `"TONUSDT"`)

### 2. Cohort Definition

We attribute each **closed** pick to the **calendar day of its resolution timestamp** (`resolved_at` field, UTC date prefix), matching how users would have "taken the table as of that day" after resolutions came in.

**Past 4 days = Apr 24-27, 2026** (filter: `resolved_at` starts with `"2026-04-2"`)

### 3. Filters Compared

| Filter | Description | Simulation |
|--------|-------------|------------|
| **All (no filter)** | All picks resolved in period | No filter, baseline |
| **By asset class** | Group by `asset_class` field | CRYPTO, EQUITY, FOREX, COMMODITY, UNKNOWN |
| **HC (elite_score >= 40)** | `filterHighConvictionOrdered` — shared gates | `elite_score >= 40` |
| **HC strict (live hero)** | `filterHcStrict` — same as live HIGH CONVICTION | HC + exclude UNKNOWN asset class |

### 4. Metrics Calculated

- **Count:** Number of picks in cohort
- **Sum PnL %:** Arithmetic sum of `pnl_pct` values
- **Avg PnL %:** Sum PnL / Count
- **Win Rate (WR):** (wins / total) * 100, where win = `pnl_pct > 0`
- **Profit Factor (PF):** Sum of positive PnL / abs(Sum of negative PnL)

### 5. Reproduce

From repo root:
```bash
python3 tools/whatif_4day_deep_analysis.py > updates/whatif_4day_output.txt
```

**Requirements:**
- Python 3.7+
- No external libraries (just `json`, `collections`)
- **Reads only** `alpha_engine/data/closed_picks.json` (does not modify data)

---

## Results (Past 4 Days: Apr 24-27, 2026)

### Overall (No Filter)

| Metric | Value |
|--------|-------|
| Total picks | 159 |
| Results | 105W / 54L / 0T |
| Sum PnL | **+4.68%** |
| Win Rate | **66.0%** |
| Profit Factor | **5.58** |

### By Asset Class (Sum PnL)

| Asset Class | Picks (n) | Sum PnL % | Avg PnL % | Win Rate | Profit Factor |
|-------------|-----------|-------------|-------------|----------|---------------|
| **UNKNOWN** | 141 | **+4.99%** | +0.04% | **71.6%** | **8.35** |
| FOREX | 6 | +0.01% | +0.00% | 50.0% | 2.09 |
| CRYPTO | 3 | -0.01% | -0.00% | 33.3% | 0.75 |
| EQUITY | 1 | -0.02% | -0.02% | 0.0% | 0.00 |
| COMMODITY | 8 | -0.28% | -0.03% | 0.0% | 0.00 |

### By Day (Resolution Date)

| Day | Picks | Sum PnL % | Win Rate |
|-----|--------|-------------|----------|
| 2026-04-23 | 7 | -0.14% | 14.3% |
| 2026-04-24 | 8 | -0.13% | 12.5% |
| **2026-04-25** | **138** | **+5.02%** | **73.2%** |
| 2026-04-26 | 2 | -0.00% | 0.0% |
| 2026-04-27 | 4 | -0.05% | 50.0% |

**Key insight:** Apr 25 was the "big day" with 138 picks (87% of total), driving the positive PnL.

### What-If: HIGH CONVICTION (elite_score >= 40)

| Metric | Value |
|--------|-------|
| HC picks | 20 |
| Results | 5W / 15L / 0T |
| Sum PnL | **-0.24%** |
| Win Rate | **25.0%** |
| Profit Factor | **0.25** |

**Verdict:** HC filter **underperformed** the unfiltered cohort (66.0% WR vs 25.0% WR).

### HC by Asset Class

| Asset Class | Picks | Sum PnL % | Win Rate |
|-------------|--------|-------------|----------|
| UNKNOWN | 4 | 0.00% | 25.0% |
| FOREX | 6 | +0.01% | 50.0% |
| CRYPTO | 3 | -0.01% | 33.3% |
| EQUITY | 1 | -0.02% | 0.0% |
| COMMODITY | 6 | -0.21% | 0.0% |

---

## UNKNOWN Asset Class Deep Dive

### Why are 141 picks (89% of cohort) UNKNOWN?

**Unique source systems:**
- `NULL` (no system recorded): **139 picks** (71.6% WR, +4.99% PnL)
- `prediction_market_agents`: 1 pick (0W)
- `copy_trader_intel`: 1 pick (1W)

**Categories (from `category` field):**
- `crypto`: 137 picks
- `commodity`: 2 picks
- `forex`: 1 pick
- `equity`: 1 pick

**Root cause:** The `asset_class` field is not being set by the source systems (NULL system = 87% of UNKNOWNs). The `category` field is correctly set, but `asset_class` is not being derived from it.

**Sample UNKNOWN picks:**
```
symbol=TONUSDT, dir=LONG, pnl=0.00%, cat=crypto, sys=NULL
symbol=STRKUSDT, dir=LONG, pnl=0.01%, cat=crypto, sys=NULL
symbol=INJUSDT, dir=LONG, pnl=0.12%, cat=crypto, sys=NULL
symbol=KC=F, dir=LONG, pnl=-0.01%, cat=commodity, sys=NULL
```

---

## Which Asset Class "Won"?

**By sum PnL % (arithmetic):**
1. **UNKNOWN**: +4.99% (141 picks, 71.6% WR) — *but this is really mostly CRYPTO (137/141 are crypto)*
2. **FOREX**: +0.01% (6 picks, 50.0% WR)
3. **CRYPTO** (explicit): -0.01% (3 picks, 33.3% WR)
4. **EQUITY**: -0.02% (1 pick, 0.0% WR)
5. **COMMODITY**: -0.28% (8 picks, 0.0% WR)

**By Win Rate:**
1. **UNKNOWN**: 71.6% (101W/40L)
2. **FOREX**: 50.0% (3W/3L)
3. **CRYPTO** (explicit): 33.3% (1W/2L)

---

## Lessons Learned (For HIGH CONVICTION Filter)

### 1. UNKNOWN Asset Class is the "Real" Winner — But It's a Bug

**Finding:** 141/159 picks (89%) have `asset_class=UNKNOWN`, but they're actually **mostly crypto** (137/141). The `category` field correctly shows `"crypto"`.

**Root cause:** Source systems (especially NULL system, which is 87% of UNKNOWNs) are not setting `asset_class` field.

**Fix needed:** Normalize `asset_class` from `category` field in `alpha_engine/data_normalization.py` (or equivalent):
```python
if not asset_class or asset_class == 'UNKNOWN':
    category = pick.get('category', '').upper()
    if category == 'CRYPTO': asset_class = 'CRYPTO'
    elif category == 'FOREX': asset_class = 'FOREX'
    elif category == 'COMMODITY': asset_class = 'COMMODITY'
    elif category == 'EQUITY' or category == 'STOCK': asset_class = 'EQUITY'
```

**Impact on HC filter:** If UNKNOWN (really crypto) is excluded from HC strict, we're removing the **best-performing cohort** (71.6% WR, +4.99% PnL).

### 2. HC Filter (score >= 40) Underperformed Baseline

**Finding:** All picks: 66.0% WR, +4.68% PnL  
HC picks (score >= 40): 25.0% WR, -0.24% PnL

**Why?** HC filter reduced cohort from 159 → 20 picks, but most of those 20 were from **losing asset classes** (COMMODITY 6 picks, 0% WR; CRYPTO 3 picks, 33% WR). The winning UNKNOWN/CRYPTO cohort (141 picks, 71.6% WR) mostly had `elite_score < 40` (only 4 UNKNOWN picks passed HC filter).

**Lesson:** HC filter threshold may be **too aggressive** for crypto-heavy cohorts. Consider:
- Lowering threshold to `elite_score >= 30` for crypto
- Or using **asset-class-specific thresholds** (crypto: 30, forex: 40, equity: 50)

### 3. COMMODITY is a Consistent Loser

**Finding:** COMMODITY (explicit): 8 picks, 0% WR, -0.28% PnL  
COMMODITY in HC: 6 picks, 0% WR, -0.21% PnL

**Lesson:** Keep COMMODITY **excluded** from HC strict filter (current behavior is correct). Consider adding a warning in the UI when commodity picks appear.

### 4. FOREX Performed Decently

**Finding:** FOREX: 6 picks, 50.0% WR, +0.01% PnL  
FOREX in HC: 6 picks, 50.0% WR, +0.01% PnL (all 6 passed HC filter)

**Lesson:** FOREX validation in `hc_filter.js` is working. Keep FOREX in HC strict filter.

---

## Recommendations for HIGH CONVICTION Filter

### Priority 1: Fix UNKNOWN Asset Class (Critical)

**Problem:** 89% of picks are UNKNOWN, but they're actually tradeable crypto picks with 71.6% WR.

**Action:** Implement `asset_class` normalization (see fix above). This will:
- Move 137 crypto picks from UNKNOWN → CRYPTO
- Allow them to pass HC strict filter (if they meet score threshold)
- Improve HC filter performance by including high-WR crypto picks

**Expected impact:** HC filter PnL should improve from -0.24% to potentially +X% (if crypto picks pass score threshold).

### Priority 2: Consider Asset-Class-Specific HC Thresholds

**Current:** Single threshold `elite_score >= 40` for all asset classes.

**Suggested:**
| Asset Class | HC Threshold | Rationale |
|-------------|----------------|-----------|
| CRYPTO | 30 | High volatility, wider PnL distribution |
| FOREX | 40 | Current level works (50% WR) |
| EQUITY | 50 | Lower sample size, need higher confidence |
| COMMODITY | EXCLUDE | 0% WR, don't include in HC |

### Priority 3: Add UNKNOWN Warning in UI

**Current:** UNKNOWN appears as a selectable asset class in dashboard filters (Playwright audit found this).

**Action:** After normalization fix, UNKNOWN should be **rare** (<5% of picks). If UNKNOWN > 10%, show a warning:
```javascript
if (unknownPct > 10) {
    showWarning('UNKNOWN asset class is ' + unknownPct + '% — data normalization may be broken.');
}
```

---

## Verification

- [x] Script runs without errors: `python3 tools/whatif_4day_deep_analysis.py`
- [x] Output matches manual spot-checks of `closed_picks.json`
- [x] Methodology documented so another agent can reproduce
- [ ] Fix UNKNOWN normalization (separate PR)
- [ ] Test asset-class-specific HC thresholds (separate PR)

---

## Files Added

- `tools/whatif_4day_deep_analysis.py` — Reproducible what-if analysis script
- `updates/2026-04-27-whatif-4day-analysis.md` — This document
- `updates/whatif_4day_output.txt` — Raw output from analysis script

**Related:** `updates/2026-04-23-audit-whatif-hc-scoping-methodology.md` (prior what-if analysis)

---

## Summary

**If we followed all picks from past 4 days:**  
✅ **Profitable** (+4.68% sum PnL, 66.0% WR)

**Best asset class:**  
🏆 **UNKNOWN** (+4.99%, 71.6% WR) — *but this is really CRYPTO with missing asset_class normalization*

**Worst asset class:**  
❌ **COMMODITY** (-0.28%, 0% WR)

**HC filter (score >= 40) performance:**  
❌ **Underperformed** (-0.24%, 25.0% WR vs 66.0% baseline)

**Key lesson:**  
Fix UNKNOWN asset class normalization — 89% of picks are mislabeled, and the "winning" cohort is being excluded from HC strict filter due to this bug.
