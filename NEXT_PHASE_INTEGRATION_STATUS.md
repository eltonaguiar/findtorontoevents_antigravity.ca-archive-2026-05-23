# Next-Phase Repositories — Integration Status

**Date:** 2026-04-22
**Author:** Claude Code (opus-4-7)
**Scope:** 15 candidate libraries from two analysis rounds (original 10-pack + next 10-pack)
**Python:** 3.14.2 on Windows
**Companion doc (recommendations):** `NEXT_PHASE_REPOSITORIES.md`

---

## Executive Summary

| # | Library | Status | Module |
|---|---|---|---|
| 1 | tsfresh | installed 0.21.1 | [alpha_engine/tsfresh_integration.py](alpha_engine/tsfresh_integration.py) |
| 2 | interpret | installed 0.7.8 | [alpha_engine/interpret_integration.py](alpha_engine/interpret_integration.py) |
| 3 | skforecast | installed 0.21.0 | [alpha_engine/skforecast_integration.py](alpha_engine/skforecast_integration.py) |
| 4 | FLAML | installed 2.5.0 | [alpha_engine/flaml_integration.py](alpha_engine/flaml_integration.py) |
| 5 | pyod | installed 3.2.1 | [alpha_engine/pyod_integration.py](alpha_engine/pyod_integration.py) |
| 6 | bt | installed 1.1.5 | [alpha_engine/bt_integration.py](alpha_engine/bt_integration.py) |
| 7 | skfolio | installed 0.20.1 | [alpha_engine/skfolio_integration.py](alpha_engine/skfolio_integration.py) |
| 8 | feature-engine | installed 1.9.4 | [alpha_engine/feature_engine_integration.py](alpha_engine/feature_engine_integration.py) |
| 9 | imbalanced-learn | installed 0.14.1 | [alpha_engine/imbalanced_learn_integration.py](alpha_engine/imbalanced_learn_integration.py) |
| 10 | optuna | pre-installed 4.7.0 | (in use by genome_evolution_v2) |
| 11 | TA-Lib | pre-installed 0.6.8 | (in use by technical_features) |
| 12 | vectorbt | pre-installed 0.28.5 | (in use) |
| 13 | mlfinlab | replaced by skfolio+core | [alpha_engine/mlfinlab_integration.py](alpha_engine/mlfinlab_integration.py) + [alpha_engine/purged_cv_core.py](alpha_engine/purged_cv_core.py) |
| 14 | sktime | BLOCKED | — |
| 15 | statsforecast | BLOCKED | — |
| 16 | pycaret | BLOCKED | — |

**11 new integration modules written, 2,362 lines total, all compile-clean and import-clean on Python 3.14.2.**

---

## Blocked Libraries

### mlfinlab
- **Reason:** No Python 3.14 wheel on PyPI. Last release 1.6.0 (2022) predates Python 3.12+.
- **Dry-run evidence:** `py -m pip install mlfinlab --dry-run` → *"No matching distribution found for mlfinlab"*.
- **Replacement:** [alpha_engine/purged_cv_core.py](alpha_engine/purged_cv_core.py) (pure-Python López de Prado PurgedKFold + embargo + MDA + uniqueness weights) plus opportunistic routing to `skfolio.model_selection.CombinatorialPurgedCV`. The mlfinlab-compatible API is preserved at [alpha_engine/mlfinlab_integration.py](alpha_engine/mlfinlab_integration.py), so callers that expect `MLFinLabIntegrator` / `get_mlfinlab_integrator()` / `prevent_overfitting_in_edge_calculation()` work unchanged.

### sktime, statsforecast, pycaret
- **Reason:** These pin old scipy/pandas versions that have no Python 3.14 wheels and must compile from source. The compile requires a Fortran toolchain (flang/gfortran/pgfortran) that isn't on this Windows box; scipy/pandas builds fail at metadata generation.
- **Options to unblock (if/when needed):**
  1. Install a Python 3.12 sidecar env and run these libraries there.
  2. Wait for upstream Python 3.14 wheels.
  3. Use equivalents already installed: `statsmodels` (ARIMA/ETS) + `scikit-learn` + `skforecast` cover most of the sktime/statsforecast/pycaret surface.
- **Decision:** Not blocking anything critical. Deferred.

### freqtrade (from original 10-pack)
- **Reason:** Original analysis listed as MEDIUM priority; flagged as "skip or defer — redundant with existing infrastructure". 200MB+ clone avoided.

---

## New Modules — Uniform Contract

```python
from alpha_engine.<name>_integration import get_<name>_integrator
i = get_<name>_integrator()
if i.available:
    ...  # use it
```

- Singleton accessor.
- `.available` is True iff the underlying library imported cleanly.
- All public methods return sensible falsy values (None / empty DataFrame / all-False mask) when `available=False`. **Never raises from import.**
- `logging.getLogger(__name__)` only.
- `py alpha_engine/<name>_integration.py` runs a `__main__` diagnostic (no compute).

Per-module highlights:

- **tsfresh_integration** — `extract_ohlcv_features(df, profile='efficient')` with `'minimal'|'efficient'|'comprehensive'` tiers; `select_relevant(feature_df, target)` for FDR-filtered relevance. Uses `n_jobs=0` to avoid Windows subprocess-spawn issues.
- **interpret_integration** — `fit_ebm_classifier / fit_ebm_regressor`, `global_importance`, `explain_local`, `shap_importance` (TreeExplainer fast path).
- **skforecast_integration** — Modern 0.14+ API (`ForecasterRecursive` + `TimeSeriesFold`) with legacy fallback. Version-detected at import.
- **flaml_integration** — `autotune_classifier / autotune_regressor / quick_tune`. Complementary to existing Optuna, not a replacement.
- **pyod_integration** — IForest, LOF, ECOD, ensemble voting, `regime_filter()`. **Fail-open semantics**: if pyod breaks, returns all-False so trading is not halted. The other gates (HMM regime terminal, quality gate, DD circuit breaker) remain active.
- **bt_integration** — `equal_weight_strategy / momentum_strategy / run_backtest / compare / extract_stats` (CAGR/Sharpe/MaxDD/TotalReturn/WinRate). Smoke-tested end-to-end.
- **skfolio_integration** — `purged_walk_forward_split` → `WalkForward` (forecasting), `combinatorial_purged_cv` → `CombinatorialPurgedCV` (deep eval), `mean_risk_portfolio`, `hierarchical_risk_parity`, `score_cross_validation`.
- **feature_engine_integration** — Winsorizer, RareLabelEncoder, YeoJohnson, DropCorrelated, DropConstant. Uniform `(DataFrame, aux)` return tuple.
- **imbalanced_learn_integration** — SMOTE / ADASYN / RandomUnderSampler / SMOTETomek + `balanced_pipeline`. SMOTE `k_neighbors` auto-clamps to `min_class_count-1` to survive tiny minority classes.
- **purged_cv_core** — `PurgedKFold(n_splits, pct_embargo)` with label-overlap purge (stricter than embargo-only). `mean_decrease_accuracy(model, X, y, cv)`. `sample_weights_by_uniqueness(times, event_end_times)`.
- **mlfinlab_integration** — Preserves mlfinlab API; routes `purged_cross_validation` through `purged_cv_core`, `calculate_feature_importance(method='mda')` through MDA. Reports `backend='skfolio+core'` when skfolio is present.

---

## Plug-In Recipes (Per Existing Caller)

Every recipe is **opt-in**. The existing file is untouched until a caller wires it in explicitly behind a feature flag.

### [alpha_engine/ml_ranker.py](alpha_engine/ml_ranker.py) — existing CV at line 285

`ml_ranker.py` already has its own embargo-only purged CV at [ml_ranker.py:285](alpha_engine/ml_ranker.py#L285) (`_purged_time_series_cv`). It works and the model is trained against it. **Do not swap blindly.** If you want the stricter overlap-purge + MDA:

```python
# Optional replacement for the cross_val_score block around ml_ranker.py:868
from alpha_engine.mlfinlab_integration import get_mlfinlab_integrator
mli = get_mlfinlab_integrator()
if mli.available and label_end_times is not None:
    cv = list(mli.purged_cross_validation(X_train, y_train, times=label_end_times, n_splits=5, pct_embargo=0.02))
    cv_scores = cross_val_score(model, X_train, y_train, cv=cv, scoring='roc_auc')
else:
    cv_scores = cross_val_score(model, X_train, y_train, cv=_purged_time_series_cv(len(X_train)), scoring='roc_auc')
```

Gate behind `alpha_engine/feature_flags.py`; run `threshold_overfit_validator` side-by-side before switching default.

### [alpha_engine/crypto_feature_pipeline.py](alpha_engine/crypto_feature_pipeline.py) — tsfresh
```python
from alpha_engine.tsfresh_integration import get_tsfresh_integrator
tsi = get_tsfresh_integrator()
features = tsi.extract_ohlcv_features(ohlcv_long_df, profile='efficient')
features = tsi.select_relevant(features, target_series, fdr_level=0.05)
```
Start with `'minimal'` profile on a single symbol; `'efficient'` on full universe can take tens of minutes.

### [alpha_engine/walk_forward_validator.py](alpha_engine/walk_forward_validator.py) / [walk_forward_backtester.py](alpha_engine/walk_forward_backtester.py) — skforecast + skfolio
```python
from alpha_engine.skforecast_integration import get_skforecast_integrator
from alpha_engine.skfolio_integration import get_skfolio_integrator
# skforecast for multi-step forecasts; skfolio.WalkForward for portfolio-level CV
```

### [alpha_engine/feature_health.py](alpha_engine/feature_health.py) / [non_crypto_quality_gate.py](alpha_engine/non_crypto_quality_gate.py) — pyod
```python
from alpha_engine.pyod_integration import get_pyod_integrator
pi = get_pyod_integrator()
skip_mask = pi.regime_filter(ohlcv_df, feature_cols=['ret_1h','vol_1h','spread'], contamination=0.05)
# skip_mask[i]==True → skip this bar. Fail-open: all-False when pyod unavailable.
```

### [alpha_engine/edge_analysis.py](alpha_engine/edge_analysis.py) — interpret
```python
from alpha_engine.interpret_integration import get_interpret_integrator
ii = get_interpret_integrator()
ebm = ii.fit_ebm_classifier(X, y)
importance = ii.global_importance(ebm)      # which features drive the edge?
local = ii.explain_local(ebm, X.iloc[[0]])  # why was this pick scored high?
```

### [alpha_engine/threshold_overfit_validator.py](alpha_engine/threshold_overfit_validator.py) / [genome_evolution_v2.py](alpha_engine/genome_evolution_v2.py) — FLAML
```python
from alpha_engine.flaml_integration import get_flaml_integrator
fi = get_flaml_integrator()
result = fi.autotune_classifier(X, y, time_budget=60, metric='roc_auc')
# result['best_estimator'], result['best_config'], result['model']
```

### [alpha_engine/ideal_portfolio_backtest.py](alpha_engine/ideal_portfolio_backtest.py) — bt + skfolio
```python
from alpha_engine.bt_integration import get_bt_integrator
from alpha_engine.skfolio_integration import get_skfolio_integrator
bi, si = get_bt_integrator(), get_skfolio_integrator()
ew = bi.equal_weight_strategy("ew", rebalance='monthly')
stats = bi.extract_stats(bi.run_backtest(ew, prices_df))
hrp = si.hierarchical_risk_parity(returns_df)
```

### [alpha_engine/technical_features.py](alpha_engine/technical_features.py) — feature-engine
```python
from alpha_engine.feature_engine_integration import get_feature_engine_integrator
fe = get_feature_engine_integrator()
clean_df, _wins = fe.winsorize_outliers(raw_features, capping_method='iqr', fold=1.5)
clean_df, dropped = fe.drop_correlated_features(clean_df, threshold=0.95)
```

### [alpha_engine/ml_ranker.py](alpha_engine/ml_ranker.py) — class imbalance (imbalanced-learn)
```python
from alpha_engine.imbalanced_learn_integration import get_imbalanced_learn_integrator
imb = get_imbalanced_learn_integrator()
X_res, y_res = imb.smote_oversample(X_train, y_train)  # auto-clamps k_neighbors
```

---

## Verification

Every new module compile-checked and import-checked on Python 3.14.2:

```bash
py -m py_compile \
  alpha_engine/tsfresh_integration.py \
  alpha_engine/interpret_integration.py \
  alpha_engine/skforecast_integration.py \
  alpha_engine/flaml_integration.py \
  alpha_engine/pyod_integration.py \
  alpha_engine/bt_integration.py \
  alpha_engine/skfolio_integration.py \
  alpha_engine/feature_engine_integration.py \
  alpha_engine/imbalanced_learn_integration.py \
  alpha_engine/purged_cv_core.py \
  alpha_engine/mlfinlab_integration.py
```

All 11 modules: exit 0. Each `get_*_integrator().available` returns True. `bt` smoke-tested end-to-end (equal-weight backtest → Sharpe/CAGR/MaxDD extracted). `purged_cv_core` smoke-tested (100 samples → 3 folds with proper embargo).

---

## Production Impact

**Zero until a caller is wired.** The 11 new modules:

- Do not modify any existing file.
- Do not mutate any shared state on import.
- Do not make network calls.
- Do not run any backtests, generators, or scheduled tasks.
- Do not touch `audit_dashboard/`, `updates/`, `index.html`, or any live HTML.

The recipes above are the full list of sanctioned integration points.

---

## Rollback

Each module is standalone and opt-in.

```bash
rm alpha_engine/{tsfresh,interpret,skforecast,flaml,pyod,bt,skfolio,feature_engine,imbalanced_learn}_integration.py
rm alpha_engine/purged_cv_core.py alpha_engine/mlfinlab_integration.py
py -m pip uninstall -y tsfresh interpret skforecast flaml pyod bt skfolio feature-engine imbalanced-learn
```

No migrations, no state, nothing to undo in existing code.

---

## Next Steps (not executed)

1. Wire **tsfresh** into `crypto_feature_pipeline.py` behind a feature flag — smallest risk, biggest visibility win (800+ new features).
2. Wire **interpret** into `edge_analysis.py` — diagnostic-only, no scoring change.
3. Wire **pyod.regime_filter** into `non_crypto_quality_gate.py` — fail-open, can only reduce losses.
4. A/B the `purged_cv_core.PurgedKFold` against the existing `_purged_time_series_cv` on a held-out forward window before swapping default.
5. Revisit sktime/statsforecast/pycaret when upstream ships Python 3.14 wheels, or add a Python 3.12 sidecar env.
