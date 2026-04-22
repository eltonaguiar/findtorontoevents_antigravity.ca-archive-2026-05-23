# alpha_engine/integrations

Single-import facade for the 11 next-phase quant library integrations. All are opt-in; nothing in this package is called from production code paths yet.

## Quick start

```python
from alpha_engine.integrations import tsfresh, interpret, pyod, mlfinlab, purged_kfold

# 800+ auto-features from OHLCV
features = tsfresh.extract_ohlcv_features(ohlcv_long_df, profile='efficient')

# Interpretable edge model
ebm = interpret.fit_ebm_classifier(X, y)
top = interpret.global_importance(ebm).head(10)

# Regime-aware filter (fail-open)
skip_mask = pyod.regime_filter(ohlcv_df, feature_cols=['ret_1h','vol_1h'])

# Purged K-Fold CV (López de Prado, pure-Python — no mlfinlab dep)
for train_idx, test_idx in purged_kfold(n_splits=5, pct_embargo=0.02).split(X, y, times=times):
    ...

# Overfit guard
result = mlfinlab.prevent_overfitting_in_edge_calculation(features, target, times)
```

## Availability

```python
from alpha_engine.integrations import available_integrations
print(available_integrations())
# {'tsfresh': True, 'interpret': True, 'skforecast': True, 'flaml': True,
#  'pyod': True, 'bt': True, 'skfolio': True, 'feature_engine': True,
#  'imbalanced_learn': True, 'mlfinlab': True}
```

Every integrator has a `.available` flag and fail-safe fallbacks. If the underlying library can't import, methods return sensible no-ops (empty DataFrame, all-False mask, original input) rather than raising.

## Modules

| Name | Library | Purpose |
|---|---|---|
| `tsfresh` | tsfresh 0.21.1 | 800+ auto-feature extraction |
| `interpret` | interpret 0.7.8 | EBM glass-box + SHAP |
| `skforecast` | skforecast 0.21.0 | Walk-forward multi-step forecasting |
| `flaml` | FLAML 2.5.0 | Fast AutoML (complements Optuna) |
| `pyod` | pyod 3.2.1 | Anomaly / regime detection |
| `bt` | bt 1.1.5 | Portfolio-level backtesting |
| `skfolio` | skfolio 0.20.1 | Portfolio optimization + purged CV |
| `feature_engine` | feature-engine 1.9.4 | Production feature engineering |
| `imbalanced_learn` | imbalanced-learn 0.14.1 | SMOTE / ADASYN / under-sampling |
| `mlfinlab` | shim (no lib) | mlfinlab-compatible API via skfolio + pure-Python core |
| `purged_kfold` | pure-Python | Convenience factory for López de Prado PurgedKFold |

## Blocked libraries (Python 3.14)

| Library | Reason |
|---|---|
| `mlfinlab` | No py3.14 wheel on PyPI. Last release 2022. Replaced by `alpha_engine.purged_cv_core` + skfolio routing. |
| `sktime` / `statsforecast` / `pycaret` | Pin old scipy/pandas versions that need Fortran toolchain to build from source on py3.14. |

## Tests

```bash
py -m pytest tests/test_{tsfresh,interpret,skforecast,flaml,pyod,bt,skfolio,feature_engine,imbalanced_learn,purged_cv_core,mlfinlab}_integration.py -q
# 52 passed
```

## Demo

```bash
py tools/demo_next_phase_integrations.py
# Runs all 11 modules end-to-end on synthetic OHLCV (~18s)
```

## Full docs

See [`NEXT_PHASE_INTEGRATION_STATUS.md`](../../NEXT_PHASE_INTEGRATION_STATUS.md) at repo root for per-caller plug-in recipes, rollback, and blocked-library notes.
