# Task: Add Sharpe & Sortino Ratios to edge_filter_engine_v3

## Context
Repo: `c:\findtorontoevents_antigravity.ca`
Target file: `tools/edge_filter_engine_v3.py`

Current metrics: profit factor, win rate, expectancy, avg_pnl, total_pnl.  
A quant/hedge fund manager expects **Sharpe ratio** and **Sortino ratio** as standard risk-adjusted return metrics.

## Requirements

1. Add `sharpe_ratio` and `sortino_ratio` to the `compute_filter_metrics` return dict.
   - Sharpe = mean(pnl_pct) / std(pnl_pct) * sqrt(252/trades_per_year)
   - Sortino = mean(pnl_pct) / std(negative_pnl_pct) * sqrt(252/trades_per_year)
   - If std=0, return 0 (not infinity)
   - Assume trades are uncorrelated; annualization factor = sqrt(252) if we assume ~1 trade/day. For simplicity, use sqrt(n) scaling or just raw Sharpe without annualization if n is small. Better: compute daily returns from picks and use sqrt(252) annualization.

2. Add a helper function `compute_sharpe_sortino(picks: List[dict]) -> Tuple[float, float]`.

3. Update `write_weekly_report` to include Sharpe and Sortino in the Markdown output under each asset class filter.

4. Update `write_decision_log` to include Sharpe/Sortino in the verification section.

5. Add a success criterion: "All deployable filters have Sharpe > 0.5" as a soft check (log warning if below).

## Constraints
- Do NOT break existing metrics dict keys
- Do NOT modify the filter derivation logic
- Run the engine after changes and verify output includes Sharpe/Sortino
- Keep code clean, typed, documented
