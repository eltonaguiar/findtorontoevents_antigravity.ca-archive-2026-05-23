# Monte Carlo Robustness Report

- Generated (UTC): `2026-04-22T01:05:17+00:00`
- Mode: **shuffle-only**  |  Trials: **1000**  |  Seed: **42**
- Min closed picks per strategy: **30**
- Wall time: **0.41s**

## Data quality

- Total records: **5000**
- Usable (CLOSED + numeric pnl_pct + strategy): **5000** (100.0%)
- Missing / non-numeric pnl_pct: **0**
- Missing strategy label: **0**
- Non-CLOSED status: **0**

## Flag summary

- Strategies analyzed (n >= 30): **18**
- LUCKY (realized PF > p90): **8**
- ROBUST (realized PF in [p25, p75]): **4**
- UNLUCKY (realized PF < p10): **0**

## Per-strategy table (sorted by realized PF desc)

| strategy | n | WR% | PF | cum_pnl_pct | sharpe | PF_p5 | PF_p50 | PF_p95 | realized_pctile | flag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Multi-Timeframe Trend Alignment | 46 | 80.4 | 9.179 | 114.50 | 1.224 | 9.179 | 9.179 | 9.179 | 100.0 | LUCKY |
| Extreme Fear Contrarian Buy | 74 | 66.2 | 3.770 | 124.86 | 0.668 | 3.770 | 3.770 | 3.770 | 100.0 | LUCKY |
| unknown | 1581 | 61.8 | 2.679 | 1585.72 | 0.480 | 2.679 | 2.679 | 2.679 | 99.2 | LUCKY |
| MeanReversionBB | 108 | 55.6 | 1.995 | 76.62 | 0.319 | 1.995 | 1.995 | 1.995 | 84.3 | NEUTRAL |
| battleground_vwap_1h_mut | 42 | 50.0 | 1.970 | 25.60 | 0.320 | 1.970 | 1.970 | 1.970 | 42.1 | ROBUST |
| claude_ml_moderate_mut | 156 | 50.6 | 1.845 | 89.85 | 0.293 | 1.845 | 1.845 | 1.845 | 20.2 | NEUTRAL |
| MomentumEMA | 38 | 55.3 | 1.819 | 24.65 | 0.281 | 1.819 | 1.819 | 1.819 | 97.6 | LUCKY |
| signal_engine_momentum_mut | 35 | 48.6 | 1.707 | 16.55 | 0.254 | 1.707 | 1.707 | 1.707 | 82.2 | NEUTRAL |
| luxalgo_confluence | 274 | 46.7 | 1.681 | 136.24 | 0.239 | 1.681 | 1.681 | 1.681 | 53.9 | ROBUST |
| clone_hl_copy_lb_None | 30 | 36.7 | 1.529 | 9.52 | 0.184 | 1.529 | 1.529 | 1.529 | 78.8 | NEUTRAL |
| rapid_rsi_filter_mut | 49 | 42.9 | 1.201 | 9.04 | 0.087 | 1.201 | 1.201 | 1.201 | 95.1 | LUCKY |
| rapid_momentum_filter_mut | 44 | 43.2 | 1.164 | 6.94 | 0.073 | 1.164 | 1.164 | 1.164 | 70.1 | ROBUST |
| st_fear_greed_contrarian | 37 | 35.1 | 1.093 | 3.15 | 0.041 | 1.093 | 1.093 | 1.093 | 78.8 | NEUTRAL |
| hs_lb_None | 265 | 34.0 | 0.858 | -48.25 | -0.073 | 0.858 | 0.858 | 0.858 | 78.6 | NEUTRAL |
| copy_hl_lb_None | 350 | 28.0 | 0.681 | -161.00 | -0.186 | 0.681 | 0.681 | 0.681 | 100.0 | LUCKY |
| battleground_ml_relaxed_mut | 36 | 25.0 | 0.653 | -11.61 | -0.198 | 0.653 | 0.653 | 0.653 | 32.8 | ROBUST |
| enhanced_ml_A_xgboost | 636 | 26.6 | 0.543 | -426.97 | -0.304 | 0.543 | 0.543 | 0.543 | 100.0 | LUCKY |
| st_bb_squeeze_expansion | 33 | 0.0 | 0.000 | -39.30 | -3.066 | 0.000 | 0.000 | 0.000 | 100.0 | LUCKY |

## Top candidates

### LUCKY - overfit-risk watchlist (8)

| strategy | n | WR% | PF | cum_pnl_pct | realized_pctile |
|---|---:|---:|---:|---:|---:|
| Multi-Timeframe Trend Alignment | 46 | 80.4 | 9.179 | 114.50 | 100.0 |
| Extreme Fear Contrarian Buy | 74 | 66.2 | 3.770 | 124.86 | 100.0 |
| unknown | 1581 | 61.8 | 2.679 | 1585.72 | 99.2 |
| MomentumEMA | 38 | 55.3 | 1.819 | 24.65 | 97.6 |
| rapid_rsi_filter_mut | 49 | 42.9 | 1.201 | 9.04 | 95.1 |
| copy_hl_lb_None | 350 | 28.0 | 0.681 | -161.00 | 100.0 |
| enhanced_ml_A_xgboost | 636 | 26.6 | 0.543 | -426.97 | 100.0 |
| st_bb_squeeze_expansion | 33 | 0.0 | 0.000 | -39.30 | 100.0 |

### ROBUST - probable genuine edge (4)

| strategy | n | WR% | PF | cum_pnl_pct | realized_pctile |
|---|---:|---:|---:|---:|---:|
| battleground_vwap_1h_mut | 42 | 50.0 | 1.970 | 25.60 | 42.1 |
| luxalgo_confluence | 274 | 46.7 | 1.681 | 136.24 | 53.9 |
| rapid_momentum_filter_mut | 44 | 43.2 | 1.164 | 6.94 | 70.1 |
| battleground_ml_relaxed_mut | 36 | 25.0 | 0.653 | -11.61 | 32.8 |

### UNLUCKY - underperformers vs null (0)

_None._

## Interpretation notes

- `realized_pctile` is the percentile of the **realized PF** within the Monte Carlo distribution of PFs from 1000 shuffle-only trials of the same trades.
- In **shuffle-only** mode, PF / WR / cum_pnl are order-invariant, so the MC distribution collapses and realized percentile is ~50 for those metrics; sharpe_proxy still varies because it is sensitive to trial resampling noise when numpy operations round differently. For a true null distribution on PF/WR, use `--bootstrap`.
- **LUCKY** strategies cleared the p90 bar of their bootstrap null and should be pressure-tested (walk-forward, regime split, forward paper). **ROBUST** strategies sit in the IQR of the null, which does not prove edge on its own; combine with cum_pnl_pct and n.
