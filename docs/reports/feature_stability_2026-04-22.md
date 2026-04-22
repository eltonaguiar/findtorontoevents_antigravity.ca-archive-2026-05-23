# Feature Stability Audit — 2026-04-22

**Method:** Purged K-fold CV over closed-pick ledger. K=5, embargo=10 bars, min_n_per_fold=20, pnl significance threshold ±0.5%.
**Stability** = fraction of folds where the train-derived edge sign matched the test-realized edge sign. **Consistency** = fraction where signs match AND |test mean_pnl| > threshold.

**Dataset:** 5000 closed picks (status=CLOSED, |pnl|<=1000%).
**Time range:** 2026-03-26T12:33:07+00:00 -> 2026-04-21T21:33:39+00:00

> **Caveat (per project memory rule 'Confidence != Edge'):** high stability on past data is necessary but not sufficient to promote a feature. Forward-paper before adjusting live scoring.

## Feature: `direction`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `LONG` | 5/5 | 4/1 | 80% | +0.36 | 46.2% | -0.17, +0.35, +0.46, +0.79, +0.41 | 3799 |
| `SHORT` | 5/5 | 1/2 | 20% | +0.08 | 36.9% | +0.86, +0.20, +0.70, -0.28, -0.24 | 1201 |

## Feature: `exit_reason`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `SL_HIT` | 5/5 | 5/5 | 100% | -1.72 | 0.1% | -1.58, -1.66, -1.72, -1.80, -1.82 | 2641 |
| `TP_HIT` | 5/5 | 5/5 | 100% | +2.83 | 100.0% | +2.73, +2.67, +2.76, +2.95, +3.05 | 2068 |
| `TIME_EXIT` | 4/5 | 4/1 | 100% | +0.38 | 45.5% | +0.26, +0.36, +0.35, +0.89 | 274 |

## Feature: `tod_bucket`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `04-07` | 5/5 | 4/4 | 80% | +0.39 | 42.5% | -0.62, +0.42, +1.28, +1.03, +0.54 | 621 |
| `12-15` | 5/5 | 5/3 | 100% | +0.65 | 53.0% | +0.20, +0.54, +1.02, +0.99, +0.47 | 859 |
| `08-11` | 5/5 | 4/2 | 80% | +0.28 | 42.5% | -0.24, +0.45, +0.56, +0.85, +0.32 | 659 |
| `16-19` | 5/5 | 5/2 | 100% | +0.40 | 48.0% | +0.51, +0.11, +0.72, +0.43, +0.34 | 657 |
| `00-03` | 5/5 | 3/1 | 60% | +0.10 | 40.0% | +0.34, +0.32, -0.30, +0.77, -0.06 | 1007 |
| `20-23` | 5/5 | 4/0 | 80% | +0.10 | 40.8% | +0.35, +0.16, +0.45, +0.03, -0.22 | 1093 |

## Feature: `dow`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `tue` | 5/5 | 5/4 | 100% | +0.95 | 60.3% | +0.97, +0.39, +1.28, +0.98, +0.78 | 450 |
| `fri` | 4/5 | 3/4 | 75% | +0.29 | 43.9% | -0.86, +0.53, +1.17, +0.57 | 665 |
| `thu` | 4/5 | 3/3 | 75% | +0.40 | 47.0% | -0.42, +0.78, +0.75, +0.67 | 632 |
| `wed` | 4/5 | 3/1 | 75% | +0.33 | 44.4% | -0.03, +0.07, +0.36, +0.86 | 446 |
| `sun` | 5/5 | 5/1 | 100% | +0.32 | 44.3% | +0.47, +0.34, +0.48, +1.95, +0.07 | 1205 |
| `sat` | 5/5 | 0/1 | 0% | +0.04 | 40.6% | +0.70, +0.31, -0.25, -0.08, -0.37 | 786 |
| `mon` | 5/5 | 0/3 | 0% | +0.00 | 35.2% | +0.25, -1.31, -1.11, +0.63, +0.22 | 681 |

## Feature: `rr_bucket`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `2.0-3.0` | 5/5 | 5/4 | 100% | +1.00 | 58.3% | +0.37, +1.15, +1.30, +1.30, +0.97 | 1607 |
| `1.5-2.0` | 5/5 | 3/0 | 60% | -0.07 | 35.9% | -0.27, -0.41, +0.16, +0.26, -0.22 | 2657 |
| `1.0-1.5` | 5/5 | 1/0 | 20% | +0.03 | 42.9% | +0.18, -0.05, -0.25, +0.25, +0.07 | 697 |

## Feature: `hold_bucket`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `4-12h` | 4/5 | 3/2 | 75% | +0.41 | 45.7% | -0.34, +0.40, +1.35, +1.15 | 475 |
| `1-3d` | 4/5 | 3/2 | 75% | +0.23 | 44.1% | +0.62, +0.32, -0.45, +1.65 | 290 |
| `1-4h` | 5/5 | 4/2 | 80% | +0.30 | 44.7% | +0.34, +0.54, +0.80, +0.21, -0.05 | 1767 |
| `3d+` | 5/5 | 3/2 | 60% | +0.20 | 39.3% | +0.01, -0.37, -0.17, +1.28, +0.74 | 972 |
| `<1h` | 5/5 | 5/0 | 100% | +0.37 | 46.9% | +0.13, +0.39, +0.46, +0.48, +0.08 | 1251 |
| `12-24h` | 3/5 | 0/2 | 0% | +0.10 | 40.1% | -0.20, +1.52, -0.78 | 82 |

## Feature: `source_system`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `quan_engine` | 5/5 | 5/5 | 100% | +1.63 | 76.2% | +0.83, +1.70, +2.10, +1.60, +2.03 | 986 |
| `claude_gainer_st` | 2/5 | 2/2 | 100% | -0.83 | 14.1% | -0.65, -0.58 | 48 |
| `ml_crypto_pred` | 5/5 | 5/4 | 100% | -0.70 | 26.0% | -0.71, -0.37, -0.75, -0.61, -1.21 | 656 |
| `alpha_engine` | 5/5 | 5/4 | 100% | -0.55 | 25.4% | -0.78, -0.59, -0.64, -0.05, -0.90 | 409 |
| `signal_validation` | 4/5 | 4/3 | 100% | +0.68 | 54.9% | +0.44, +0.85, +0.97, +1.37 | 138 |
| `aggregated_picks` | 5/5 | 3/4 | 60% | +0.57 | 46.6% | -1.16, -1.37, +1.30, +2.00, +0.25 | 276 |
| `dna_winner_picks` | 4/5 | 3/2 | 75% | +0.33 | 43.9% | -0.36, +0.66, +0.71, +0.07 | 347 |
| `luxalgo_filters` | 5/5 | 3/2 | 60% | +0.49 | 46.5% | -0.11, +0.13, +0.68, +1.32, -0.02 | 273 |
| `copy_trader_intel` | 3/5 | 3/1 | 100% | -0.31 | 31.0% | -0.00, -0.79, -0.18 | 286 |
| `copy_trader_highscore` | 3/5 | 1/2 | 33% | -0.10 | 33.5% | +0.64, -0.65, -0.18 | 278 |
| `kimi_signal_tracking` | 4/5 | 0/3 | 0% | +0.07 | 39.6% | -1.06, -0.51, +0.32, +1.32 | 413 |
| `dna_rapid_fire_mutations` | 2/5 | 1/0 | 50% | +0.30 | 43.5% | -0.04, +0.19 | 105 |
| `stocks_competition` | 2/5 | 1/0 | 50% | -0.25 | 32.6% | -0.43, +0.15 | 62 |
| `signal_engine_mutations` | 1/5 | 0/0 | 0% | +0.13 | 40.7% | -0.44 | 28 |

## Feature: `strategy`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `Extreme Fear Contrarian Buy` | 1/5 | 1/1 | 100% | +0.41 | 42.5% | +3.18 | 33 |
| `enhanced_ml_A_xgboost` | 5/5 | 5/4 | 100% | -0.68 | 26.4% | -0.57, -0.43, -0.70, -0.59, -1.18 | 633 |
| `claude_ml_moderate_mut` | 4/5 | 3/3 | 75% | +0.55 | 50.2% | -0.31, +0.75, +0.65, +1.20 | 151 |
| `copy_hl_lb_None` | 2/5 | 2/1 | 100% | -0.53 | 28.2% | -0.79, -0.35 | 346 |
| `luxalgo_confluence` | 5/5 | 3/2 | 60% | +0.49 | 46.5% | -0.11, +0.13, +0.68, +1.32, -0.02 | 273 |
| `hs_lb_None` | 3/5 | 1/2 | 33% | -0.07 | 34.8% | +1.13, -0.65, -0.20 | 262 |
| `MeanReversionBB` | 1/5 | 1/0 | 100% | +0.94 | 61.7% | +0.42 | 48 |

## Feature: `symbol`

| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |
|-------|------------|-----------|-----------|------------|----------|----------------------|---|
| `MATICUSDT` | 5/5 | 5/5 | 100% | +2.49 | 99.7% | +2.47, +2.50, +2.50, +2.50, +2.45 | 703 |
| `TRXUSDT` | 4/5 | 4/4 | 100% | -1.35 | 6.6% | -1.17, -1.36, -1.67, -1.56 | 286 |
| `SEIUSDT` | 2/5 | 2/2 | 100% | +1.21 | 64.3% | +0.83, +1.53 | 70 |
| `WLDUSDT` | 1/5 | 1/1 | 100% | +1.00 | 57.1% | +0.96 | 36 |
| `MANA-USD` | 1/5 | 1/1 | 100% | -0.34 | 33.3% | -0.88 | 24 |
| `CHZ-USD` | 1/5 | 1/1 | 100% | -0.50 | 24.1% | -0.80 | 20 |
| `APEUSDT` | 1/5 | 1/1 | 100% | -1.48 | 10.0% | -0.75 | 20 |
| `BTCUSDT` | 4/5 | 3/3 | 75% | +0.99 | 52.7% | -0.20, +1.69, +2.21, +1.31 | 196 |
| `SOLUSDT` | 4/5 | 4/3 | 100% | -0.53 | 24.3% | -0.02, -0.88, -0.73, -0.79 | 192 |
| `ETHUSDT` | 4/5 | 4/3 | 100% | +0.63 | 44.4% | +0.71, +0.89, +1.42, +0.30 | 169 |
| `JTOUSDT` | 4/5 | 4/3 | 100% | -1.02 | 18.3% | -0.24, -2.00, -1.61, -0.62 | 145 |
| `DOTUSDT` | 3/5 | 3/2 | 100% | -0.30 | 32.3% | -1.62, -0.12, -0.50 | 72 |
| `APTUSDT` | 5/5 | 3/5 | 60% | +0.37 | 46.9% | +1.45, +0.72, +1.32, -0.59, -1.77 | 164 |
| `ARBUSDT` | 2/5 | 2/1 | 100% | -0.68 | 23.8% | -0.48, -1.71 | 65 |
| `TRX-USD` | 2/5 | 2/1 | 100% | -0.99 | 23.5% | -0.43, -2.11 | 53 |
| `AVAXUSDT` | 3/5 | 1/1 | 33% | +0.59 | 43.1% | -0.38, +0.65, -0.34 | 87 |
| `TIAUSDT` | 2/5 | 1/0 | 50% | +0.02 | 39.2% | -0.28, -0.39 | 67 |
| `KASUSDT` | 1/5 | 0/0 | 0% | +0.96 | 44.8% | -0.37 | 61 |
| `ADAUSDT` | 2/5 | 1/0 | 50% | +0.02 | 35.3% | +0.33, +0.27 | 52 |
| `RENDERUSDT` | 2/5 | 0/0 | 0% | +0.29 | 41.5% | -0.05, -0.23 | 47 |
| `XRPUSDT` | 2/5 | 0/2 | 0% | +0.19 | 44.0% | +0.67, -1.31 | 42 |
| `ETCUSDT` | 1/5 | 0/1 | 0% | -0.20 | 25.0% | +2.09 | 35 |
| `DOGEUSDT` | 1/5 | 1/0 | 100% | -1.06 | 9.7% | -0.07 | 26 |
| `SUIUSDT` | 1/5 | 1/0 | 100% | -0.20 | 34.0% | -0.03 | 20 |
| `NEARUSDT` | 1/5 | 0/0 | 0% | +0.46 | 50.0% | -0.40 | 20 |
| `JUPUSDT` | 1/5 | 1/0 | 100% | +0.53 | 48.1% | +0.43 | 20 |
| `CHZUSDT` | 1/5 | 0/1 | 0% | +1.34 | 68.8% | -1.75 | 20 |

---

## Concrete Scoring Recommendations

### Boost in HC scoring (HIGH stability + positive edge)

| Feature | Value | Stability | Train Mean PnL | Train WR | n |
|---------|-------|-----------|----------------|----------|---|
| `exit_reason` | `TP_HIT` | 100% | +2.83% | 100.0% | 2068 |
| `symbol` | `MATICUSDT` | 100% | +2.49% | 99.7% | 703 |
| `source_system` | `quan_engine` | 100% | +1.63% | 76.2% | 986 |
| `rr_bucket` | `2.0-3.0` | 100% | +1.00% | 58.3% | 1607 |
| `dow` | `tue` | 100% | +0.95% | 60.3% | 450 |
| `source_system` | `signal_validation` | 100% | +0.68% | 54.9% | 138 |
| `tod_bucket` | `12-15` | 100% | +0.65% | 53.0% | 859 |

**Action:** Add a small positive multiplier to HC `score` (e.g., +5 to +10) when one or more of these feature values matches the candidate pick. Forward-paper for >=2 weeks before promoting to production weights.

### Demote/block in HC scoring (HIGH stability + negative edge)

| Feature | Value | Stability | Train Mean PnL | Train WR | n |
|---------|-------|-----------|----------------|----------|---|
| `exit_reason` | `SL_HIT` | 100% | -1.72% | 0.1% | 2641 |
| `symbol` | `TRXUSDT` | 100% | -1.35% | 6.6% | 286 |
| `symbol` | `JTOUSDT` | 100% | -1.02% | 18.3% | 145 |
| `source_system` | `ml_crypto_pred` | 100% | -0.70% | 26.0% | 656 |
| `strategy` | `enhanced_ml_A_xgboost` | 100% | -0.68% | 26.4% | 633 |
| `source_system` | `alpha_engine` | 100% | -0.55% | 25.4% | 409 |
| `symbol` | `SOLUSDT` | 100% | -0.53% | 24.3% | 192 |

**Action:** Add a negative multiplier (-5 to -10) or a hard block when one of these feature values is present. For strategy-level drags, follow MUTATION_THREE_AXIS_PROTOCOL before retiring.

---

## Methodology Notes

- Sparse-coverage features (`elite_score`, `forward_wr`, `trust_tier`, `regime`, `confidence`, `volume_ratio`, `rsi_at_entry`) excluded — coverage <50% would force imputation that biases CV toward the imputed default. The Optuna sweep on 2026-04-21 already showed sparse fields dominate non-binding plateaus.
- Records are sorted by `resolved_at` (chronological close), then split into K contiguous folds. Embargo trims the 10 adjacent records on both sides of TRAIN to prevent leakage from auto-correlated entries by the same scanner.
- Outliers with |pnl_pct| > 1000% dropped (likely data errors).
- A 'win' is `pnl_pct > 0` (excludes flat closes from win-rate).
