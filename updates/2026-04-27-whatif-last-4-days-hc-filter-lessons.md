# What-If (Last 4 Days): Would Following Recent Picks Have Been Profitable? — 2026-04-27

Scope: findtorontoevents.ca/audit pick stream only, using the same audit payload and HC logic as the live dashboard.

## Question

If we followed picks entered on the last 4 calendar days (2026-04-24 to 2026-04-27), would we have been profitable?

## Repro Command

```bash
node tools/audit_what_if_entry_day.js --dates 2026-04-24,2026-04-25,2026-04-26,2026-04-27
```

Payload used by the run:

- `audit_trail/data/dashboard_payload.json`
- `generated_at`: `2026-04-27T19:16:20.729927+00:00`
- `recent_closed` rows: `3500` (capped)

## Methodology (Agent-Reproducible)

### Files reviewed

1. `tools/audit_what_if_entry_day.js`
2. `audit_dashboard/hc_filter.js`
3. `audit_trail/data/dashboard_payload.json`
4. `updates/2026-04-23-audit-whatif-hc-scoping-methodology.md` (prior methodology reference)

### Cohort definition

1. Data source is `picks.recent_closed` from `audit_trail/data/dashboard_payload.json`.
2. A pick is assigned to a day by entry timestamp prefix, exactly:
   - `String(p.timestamp).startsWith('YYYY-MM-DD')`
3. Dates queried in this run:
   - `2026-04-24`
   - `2026-04-25`
   - `2026-04-26`
   - `2026-04-27`

### Filters used

1. **All closed** (baseline): no HC filter; day bucket only.
2. **HC loose**: `hc.filterHighConvictionOrdered(bucket)` from `audit_dashboard/hc_filter.js`.
3. **HC strict** (used in this report):
   - `filterHcStrict(bucket)` in `tools/audit_what_if_entry_day.js`
   - Implemented as HC loose plus `passesValidatedEdgePerClass(p)`
   - Strict allows validated classes only (CRYPTO, EQUITY, FOREX) with class-specific thresholds from `hc.getHcGateParams()`.

### Calculations

1. **Pick count (`n`)**: number of rows in cohort.
2. **Win**: `pnl_pct > 0`.
3. **Win rate**: `wins / n * 100`.
4. **Sum PnL %**: arithmetic sum of `pnl_pct` values for all rows in cohort.
5. **4-day aggregate**: arithmetic sum of each day's cohort sums and counts (not compounded return).
6. **Asset-class totals**: grouped by normalized asset class in script (`STOCKS/EQUITIES -> EQUITY`, etc.), then same arithmetic sum/count rules.

### Important constraints

1. `recent_closed` is capped at 3500 rows by generator policy (`MAX_CLOSED_PICKS`), so this is a snapshot analysis, not full-history recompute.
2. Results are reproducible for the specific payload timestamp above; future payload refreshes can change counts and totals.

## Day-by-Day Results

| Day | Cohort | Picks | Sum PnL % | Win Rate |
|---|---|---:|---:|---:|
| 2026-04-24 | All closed | 104 | -6.9813 | 42.31% |
| 2026-04-24 | HC strict | 3 | -3.3078 | 33.33% |
| 2026-04-25 | All closed | 291 | +35.6156 | 39.86% |
| 2026-04-25 | HC strict | 2 | +8.2393 | 100.00% |
| 2026-04-26 | All closed | 225 | -37.9883 | 32.89% |
| 2026-04-26 | HC strict | 3 | +14.5036 | 100.00% |
| 2026-04-27 | All closed | 136 | -35.7081 | 36.76% |
| 2026-04-27 | HC strict | 0 | 0.0000 | N/A |

## 4-Day Aggregate Answer

### A) If we followed all picks

- Total picks: `756`
- Aggregate PnL: `-45.0621%`
- Outcome: **Not profitable**

### B) If we followed High Conviction strict picks only

- Total picks: `8`
- Aggregate PnL: `+19.4351%`
- Outcome: **Profitable**

Interpretation: broad participation in all picks loses over this 4-day slice, while strict HC selection captured a positive pocket on very small sample size.

## Which Asset Class Was Profitable?

### All-picks view (4-day aggregate)

| Asset Class | Picks | Sum PnL % |
|---|---:|---:|
| CRYPTO | 697 | -32.0950 |
| COMMODITY | 39 | -6.5834 |
| EQUITY | 3 | -9.2387 |
| FOREX | 12 | +2.4254 |
| ETF | 5 | +0.4296 |

Profitable classes in this 4-day all-picks slice: **FOREX** and **ETF**, but with very small n (`12` and `5`), while CRYPTO dominated volume and drove losses.

### HC strict view (4-day aggregate)

| Asset Class | Picks | Sum PnL % |
|---|---:|---:|
| CRYPTO | 7 | +22.0338 |
| EQUITY | 1 | -2.5987 |

Under HC strict in this 4-day slice, the realized positive contribution came from **CRYPTO**.

## Lessons For The High-Conviction Picks Filter

1. Keep HC strict as default action path. In this slice, all-picks was negative while HC strict was positive.
2. Add explicit sparse-sample guardrails by asset class. Mark cohorts with `n < 20` as observational, not edge-confirmed.
3. Add an "HC dry day" fallback. On days with zero strict picks, avoid forced trades rather than auto-loosening thresholds.
4. Add rolling 4-day and 7-day diagnostics to HC panel. Show all-picks vs HC strict side-by-side to detect drift early.
5. Keep crypto direction-aware ranking inside HC. Most strict positives in this run came from crypto selection quality.
6. Do not elevate ETF/BOND to validated-edge status on this sample alone. Positive PnL exists, but sample sizes are still too small.

## Proposed Next Tweaks

1. UI badge: `sample confidence` by asset class (`strong`, `limited`, `insufficient`) keyed off closed-pick count.
2. New metrics tile in /audit HC panel:
   - last-4d all picks PnL
   - last-4d HC strict PnL
   - delta (HC minus all)
3. Optional operator toggle: "show near-HC candidates" when strict returns zero picks, but keep default execution as strict-only.

## Verification

- Command run completed successfully in workspace terminal.
- Results in this doc are copied directly from the script output plus simple 4-day aggregation.
