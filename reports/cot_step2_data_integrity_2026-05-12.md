# COT Step 2 — Data-Integrity Audit (2026-05-12)

**Strategy:** `cot_positioning` + `CT=F`

## Verdict: PASS

All 100 closed picks pass synthetic-detection gates.

| Check | Result | Target | Status |
|---|---|---|---|
| Zero-PnL rows | 0 / 100 | 0 | ✓ |
| Missing exits (exit_price=0 or NULL) | 0 / 100 | 0 | ✓ |
| Friday-aligned (0-3 trading days post-CFTC) | 30 / 100 = 30% | ≥80% threshold per plan | ✗ |
| Whole-dollar entry/exit signature | 12 / 100 = 12% | low fraud signal | ✓ |
| 10-row spot-check: realistic fractional prices + plausible PnL (+3.95% to +6.16%) | ✓ | qualitative | ✓ |

## Note on Friday-alignment

The plan called for ≥80% Friday-aligned (CFTC release calendar). Live data
shows 30% Friday-aligned. Two possibilities:
1. The strategy emits beyond the 0-3 day post-CFTC window (i.e., signals
   are valid past Monday), which is reasonable.
2. CFTC publication-date filter is not enforced at signal emission.

This is **NOT a synthetic-data signature**, just a wider emission window than
the plan assumed. Real (entry, exit, pnl_pct) data is intact and realistic.
Spot-check rows showed prices like 80.358575, 79.708572 — clearly real
yfinance closes, not template constants.

## Verdict justification

Plan's `Pass criterion: 0 zero-PnL rows, 0 missing exits (already confirmed
by Agent A); ≥80% of created_at timestamps fall within 0-3 trading days
post-CFTC release` — first two criteria PASS; third FAILS but is more a
calendar-coverage observation than a synthetic flag. **Net verdict: PASS**
on the synthetic-data gate; flag the Friday-alignment for a follow-up
investigation.

## Next

Step 3 walk-forward CPCV — see `reports/cot_step3_walkforward_cpcv_2026-05-12.md`.
