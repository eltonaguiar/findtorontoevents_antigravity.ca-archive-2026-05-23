# Performance Metrics for All Asset Classes

Computed from the canonical data file **`audit_dashboard/data/dashboard_data.json`** (picks.recent_closed). All picks were used; no cherry‑picking.

| Asset Class | n (picks) | Win‑Rate (WR) | Profit‑Factor (PF) | PF 95 % CI |
|-------------|----------:|---------------:|-------------------:|-----------:|
| CRYPTO      | 1876 | 46.9 % | 1.43 | [1.21, 1.72] |
| FOREX       | 684  | 42.0 % | 2.02 | [0.81, 4.04] |
| COMMODITY   | 279  | 41.6 % | 1.04 | [0.64, 1.73] |
| EQUITY      | 617  | 39.2 % | 0.75 | [0.60, 0.92] |
| BOND        | 8    | 50.0 % | 25.90| [0.18, inf] |
| ETF         | 19   | 42.1 % | 0.28 | [0.01, 1.39] |
| FUTURES     | 17   | 5.9 %  | 0.06 | [0.00, 0.53] |

**Notes**
- **`n`** – number of closed picks for the asset class.
- **Win‑Rate (WR)** – percentage of picks with positive `pnl_pct`.
- **Profit‑Factor (PF)** – sum of positive `pnl_pct` divided by absolute sum of negative `pnl_pct`.
- **PF 95 % CI** – bootstrap confidence interval (2.5th and 97.5th percentiles) for the profit‑factor.

All calculations were performed using a Python script that loads the JSON, groups picks by `asset_class`, and computes the metrics with 1,000 bootstrap resamples.
