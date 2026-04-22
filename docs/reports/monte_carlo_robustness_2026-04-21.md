# Monte Carlo Robustness Report

- Generated (UTC): `2026-04-22T01:05:25+00:00`
- Mode: **bootstrap resample**  |  Trials: **1000**  |  Seed: **42**
- Min closed picks per strategy: **30**
- Wall time: **0.47s**

## Data quality

- Total records: **5000**
- Usable (CLOSED + numeric pnl_pct + strategy): **5000** (100.0%)
- Missing / non-numeric pnl_pct: **0**
- Missing strategy label: **0**
- Non-CLOSED status: **0**

## Flag summary

- Strategies analyzed (n >= 30): **18**
- LUCKY (realized PF > p90): **1**
- ROBUST (realized PF in [p25, p75]): **17**
- UNLUCKY (realized PF < p10): **0**

## Per-strategy table (sorted by realized PF desc)

| strategy | n | WR% | PF | cum_pnl_pct | sharpe | PF_p5 | PF_p50 | PF_p95 | realized_pctile | flag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Multi-Timeframe Trend Alignment | 46 | 80.4 | 9.179 | 114.50 | 1.224 | 5.284 | 9.357 | 20.714 | 48.6 | ROBUST |
| Extreme Fear Contrarian Buy | 74 | 66.2 | 3.770 | 124.86 | 0.668 | 2.522 | 3.755 | 5.892 | 50.9 | ROBUST |
| unknown | 1581 | 61.8 | 2.679 | 1585.72 | 0.480 | 2.436 | 2.677 | 2.931 | 50.5 | ROBUST |
| MeanReversionBB | 108 | 55.6 | 1.995 | 76.62 | 0.319 | 1.459 | 1.978 | 2.929 | 50.9 | ROBUST |
| battleground_vwap_1h_mut | 42 | 50.0 | 1.970 | 25.60 | 0.320 | 1.171 | 1.984 | 3.265 | 49.1 | ROBUST |
| claude_ml_moderate_mut | 156 | 50.6 | 1.845 | 89.85 | 0.293 | 1.442 | 1.831 | 2.417 | 51.0 | ROBUST |
| MomentumEMA | 38 | 55.3 | 1.819 | 24.65 | 0.281 | 1.035 | 1.853 | 3.461 | 47.9 | ROBUST |
| signal_engine_momentum_mut | 35 | 48.6 | 1.707 | 16.55 | 0.254 | 0.929 | 1.689 | 2.989 | 51.3 | ROBUST |
| luxalgo_confluence | 274 | 46.7 | 1.681 | 136.24 | 0.239 | 1.377 | 1.678 | 2.071 | 50.4 | ROBUST |
| clone_hl_copy_lb_None | 30 | 36.7 | 1.529 | 9.52 | 0.184 | 0.746 | 1.551 | 2.907 | 47.8 | ROBUST |
| rapid_rsi_filter_mut | 49 | 42.9 | 1.201 | 9.04 | 0.087 | 0.719 | 1.207 | 1.938 | 49.4 | ROBUST |
| rapid_momentum_filter_mut | 44 | 43.2 | 1.164 | 6.94 | 0.073 | 0.668 | 1.154 | 1.987 | 51.0 | ROBUST |
| st_fear_greed_contrarian | 37 | 35.1 | 1.093 | 3.15 | 0.041 | 0.576 | 1.086 | 1.854 | 50.8 | ROBUST |
| hs_lb_None | 265 | 34.0 | 0.858 | -48.25 | -0.073 | 0.685 | 0.862 | 1.049 | 48.6 | ROBUST |
| copy_hl_lb_None | 350 | 28.0 | 0.681 | -161.00 | -0.186 | 0.553 | 0.681 | 0.834 | 53.8 | ROBUST |
| battleground_ml_relaxed_mut | 36 | 25.0 | 0.653 | -11.61 | -0.198 | 0.306 | 0.639 | 1.131 | 53.2 | ROBUST |
| enhanced_ml_A_xgboost | 636 | 26.6 | 0.543 | -426.97 | -0.304 | 0.459 | 0.538 | 0.625 | 54.9 | ROBUST |
| st_bb_squeeze_expansion | 33 | 0.0 | 0.000 | -39.30 | -3.066 | 0.000 | 0.000 | 0.000 | 100.0 | LUCKY |

## Top candidates

### LUCKY - overfit-risk watchlist (1)

| strategy | n | WR% | PF | cum_pnl_pct | realized_pctile |
|---|---:|---:|---:|---:|---:|
| st_bb_squeeze_expansion | 33 | 0.0 | 0.000 | -39.30 | 100.0 |

### ROBUST - probable genuine edge (15)

| strategy | n | WR% | PF | cum_pnl_pct | realized_pctile |
|---|---:|---:|---:|---:|---:|
| Multi-Timeframe Trend Alignment | 46 | 80.4 | 9.179 | 114.50 | 48.6 |
| Extreme Fear Contrarian Buy | 74 | 66.2 | 3.770 | 124.86 | 50.9 |
| unknown | 1581 | 61.8 | 2.679 | 1585.72 | 50.5 |
| MeanReversionBB | 108 | 55.6 | 1.995 | 76.62 | 50.9 |
| battleground_vwap_1h_mut | 42 | 50.0 | 1.970 | 25.60 | 49.1 |
| claude_ml_moderate_mut | 156 | 50.6 | 1.845 | 89.85 | 51.0 |
| MomentumEMA | 38 | 55.3 | 1.819 | 24.65 | 47.9 |
| signal_engine_momentum_mut | 35 | 48.6 | 1.707 | 16.55 | 51.3 |
| luxalgo_confluence | 274 | 46.7 | 1.681 | 136.24 | 50.4 |
| clone_hl_copy_lb_None | 30 | 36.7 | 1.529 | 9.52 | 47.8 |
| rapid_rsi_filter_mut | 49 | 42.9 | 1.201 | 9.04 | 49.4 |
| rapid_momentum_filter_mut | 44 | 43.2 | 1.164 | 6.94 | 51.0 |
| st_fear_greed_contrarian | 37 | 35.1 | 1.093 | 3.15 | 50.8 |
| hs_lb_None | 265 | 34.0 | 0.858 | -48.25 | 48.6 |
| copy_hl_lb_None | 350 | 28.0 | 0.681 | -161.00 | 53.8 |

### UNLUCKY - underperformers vs null (0)

_None._

## Interpretation notes

- `realized_pctile` is the percentile of the **realized PF** within the Monte Carlo distribution of PFs from 1000 bootstrap resample trials of the same trades.
- In **shuffle-only** mode, PF / WR / cum_pnl are order-invariant, so the MC distribution collapses and realized percentile is ~50 for those metrics; sharpe_proxy still varies because it is sensitive to trial resampling noise when numpy operations round differently. For a true null distribution on PF/WR, use `--bootstrap`.
- **LUCKY** strategies cleared the p90 bar of their bootstrap null and should be pressure-tested (walk-forward, regime split, forward paper). **ROBUST** strategies sit in the IQR of the null, which does not prove edge on its own; combine with cum_pnl_pct and n.
