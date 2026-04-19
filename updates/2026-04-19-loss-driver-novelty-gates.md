# 2026-04-19 - Loss Driver + Novelty/Correlation Gates

## What was broken
- We had no repo-native, repeatable script to quantify strategy loss drivers from `closed_picks.json`, especially for underperforming asset classes like FOREX and COMMODITY.
- We also lacked an explicit candidate-vs-validated strategy correlation gate script to block highly redundant strategies before promotion.
- Discovery protocol guidance from the latest Mercury workflow existed conceptually but was not captured as a concrete repository document.

## What changed
- Added `scripts/strategy_loss_driver_report.py`.
  - Builds asset-level and strategy-level PnL attribution from `alpha_engine/data/closed_picks.json`.
  - Produces top/worst strategy slices per asset class.
  - Produces a focused "loss_driver_focus" section for FOREX and COMMODITY with actionable recommendations.
  - Writes machine-readable output to `tmp_analysis/loss_driver_report.json`.
- Added `scripts/strategy_correlation_guard.py`.
  - Dynamically compares a candidate strategy's daily return series vs survivor-validated strategies.
  - Fails candidates whose absolute correlation exceeds a configurable threshold.
- Added `docs/STRATEGY_DISCOVERY_PROTOCOL_MERCURY_2026_04_19.md`.
  - Documents the discovery pipeline and explicitly calls out pre-backtest correlation pruning as a critical gate.

## Verification
- Syntax check passed:
  - `c:/findtorontoevents_antigravity.ca/.venv/Scripts/python.exe -m py_compile scripts/strategy_correlation_guard.py scripts/strategy_loss_driver_report.py`
- Executed loss-driver script successfully:
  - `c:/findtorontoevents_antigravity.ca/.venv/Scripts/python.exe scripts/strategy_loss_driver_report.py`
  - Generated `tmp_analysis/loss_driver_report.json` and printed summary table.
