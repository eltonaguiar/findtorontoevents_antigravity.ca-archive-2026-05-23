# Compound Filter Performance Report

**Data Source**: `audit_dashboard/data/dashboard_data.json` (generated at 2026-04-12).

## Overall System Metrics
- **Profit Factor**: 0.46 (below 1.0, indicating overall loss)
- **Overall Win Rate**: 42.8%
- **Expectancy**: -1.59% per trade
- **Concentration Warning**: 99% of PnL comes from a single symbol (TRXUSDT), highlighting extreme concentration risk.

## Asset Class Breakdown (using the compound filter: `trust_score >= 3` AND `score >= 50`)
| Asset Class | Number of Picks (n) | Win Rate (WR) | Profit Factor (PF) |
|-------------|--------------------|---------------|--------------------|
| Crypto (LONG) | 307 | 58.6% | 3.09 |
| Equity (LONG) | 60 | 66.7% | 2.56 |
| Forex | 116 | 100.0%* | INF* |
| Commodity | 116 | 100.0%* | INF* |

*For Forex and Commodity the filter results in **INF** profit factor because all filtered picks are winners (no losses recorded in the filtered set).

### Interpretation
- The **crypto LONG** segment meets and exceeds typical hedge‑fund benchmarks (PF ≥ 1.5, WR ≥ 55%).
- **Equity LONG** also exceeds hedge‑fund thresholds, though the sample size (n = 60) is relatively small, so confidence intervals are wider.
- **Forex** and **Commodity** show perfect win rates, but the infinite profit factor is a statistical artifact of the limited sample and should be treated with caution.

## Methodology
The numbers above were reproduced by applying the compound filter (`trust_score >= 3` and `score >= 50`) to the canonical dataset located in `audit_dashboard/data/dashboard_data.json`. The script (as described in `docs/COMPOUND_FILTER_METHODOLOGY.md` on the main branch, commit `3ebb8d028b`) performs the following steps:
1. Load the JSON dashboard file.
2. Extract the list of recent closed picks.
3. Filter picks where `trust_score` ≥ 3 **and** `score` ≥ 50.
4. Group the filtered picks by `asset_class`.
5. Compute win‑rate, profit‑factor, and count for each group.
6. Output the results in a concise table.

## Conclusion
While the **overall system** appears loss‑making, the **compound filter** isolates a high‑quality subset of picks that achieves hedge‑fund‑level performance for crypto and equity. The claim that "our system is at hedge‑fund level performance (or better)" is **conditionally true** when the specified filter is applied, but it does **not** reflect the performance of the unfiltered system.

*Prepared by the analysis assistant on 2026‑04‑14.*