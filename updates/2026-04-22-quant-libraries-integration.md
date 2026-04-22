# Quant Libraries Integration: Phase 4 & 6 Analytics Expansion

**Date:** 2026-04-22
**Context:** Following the 24-hour review and the effectiveness audit, we have initiated the integration of professional-grade quantitative financial libraries into our pipeline. This directly unlocks Phase 4 (Risk-Adjusted Metrics) and Phase 6 (MFE/MAE) capabilities.

This update summarizes the newly integrated libraries and their specific benefits for the `findtorontoevents.ca/audit` dashboard.

---

## 1. `pypbo` — Probability of Backtest Overfitting & Deflated Sharpe
**Goal:** Address survivorship bias and multiple-testing inflation.
**Benefits:**
- **Probabilistic Sharpe Ratio (PSR):** Adjusts our Sharpe Ratio calculations for non-normality (skewness and kurtosis), which is critical for crypto and high-volatility strategies where returns are almost never normally distributed.
- **Deflated Sharpe Ratio (DSR):** Corrects the Sharpe Ratio for the number of strategies backtested. Since our consensus engine evaluates thousands of permutations, a bare Sharpe of 1.5 might actually be statistically insignificant. DSR provides the "true" risk-adjusted edge.

## 2. `skfolio` — Walk-Forward & Combinatorial Purged CV
**Goal:** Robust portfolio optimization and out-of-sample validation.
**Benefits:**
- **Combinatorial Purged Cross-Validation (CPCV):** Standard K-fold cross-validation leaks information when applied to time-series data. CPCV purges overlapping training and testing sets, preventing our ML predictors and dynamic alpha-engine weights from "memorizing" future market regimes.
- **Walk-Forward Validation:** Integrates smoothly into our strategy performance evaluation, giving us honest metrics of how strategies adapt to new data.

## 3. `arch.bootstrap` — Block-Bootstrap CIs
**Goal:** Compute honest Confidence Intervals (CIs) on non-IID trades.
**Benefits:**
- Trades are not independent (e.g., a regime shift triggers multiple system trades simultaneously). IID bootstrap drastically underestimates variance.
- `arch.bootstrap` gives us **MovingBlockBootstrap** and **StationaryBootstrap**, allowing us to resample at the `strategy_id` or time-block level. This powers the 95% CI bands we now require before publicizing Profit Factors (PF) on the dashboard.

## 4. `fredapi` & `pandas-datareader` — Bond & Non-US Equity Data
**Goal:** Eliminate data deserts in our non-crypto asset classes.
**Benefits:**
- **`fredapi`:** Grants access to 800k+ Federal Reserve Economic Data series, including ALFRED (point-in-time data). This enables us to properly backtest Bond/Yield curve strategies without look-ahead bias.
- **`pandas-datareader` (Stooq):** Fills the massive gap in non-US equity historical data, allowing us to compute Maximum Favorable/Adverse Excursion (MFE/MAE) across global equities.

## Next Steps
We are actively building the pipelines in `tools/risk_adjusted_metrics.py` and `tools/regime_decomposition.py`. These metrics will gate any future banner claims on the dashboard, strictly adhering to the "no point estimates without risk-adjusted companions" rule.
