"""skforecast integration for walk-forward validation and backtesting.

Singleton wrapper that normalizes the skforecast API across versions so
callers in alpha_engine/walk_forward_validator.py and
alpha_engine/walk_forward_backtester.py get clean, leakage-free multi-step
forecasts plus walk-forward eval regardless of which skforecast release is
installed.

Targets skforecast >=0.14 (ForecasterRecursive + TimeSeriesFold) with a
graceful fallback to the legacy ForecasterAutoreg API when only older
versions are available. If skforecast itself is missing, methods return
None and emit a warning.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# API detection at import time
# ---------------------------------------------------------------------------
_AVAILABLE = False
_FORECASTER_CLASS = None
_FORECASTER_API: Optional[str] = None  # "recursive" (>=0.14) or "autoreg"
_BACKTEST_FN = None
_GRID_SEARCH_FN = None
_TIMESERIESFOLD = None
_VERSION = "unknown"

try:
    import skforecast  # type: ignore

    _VERSION = getattr(skforecast, "__version__", "unknown")
    try:
        from skforecast.recursive import ForecasterRecursive as _FR  # type: ignore

        _FORECASTER_CLASS = _FR
        _FORECASTER_API = "recursive"
    except ImportError:
        try:
            from skforecast.ForecasterAutoreg import ForecasterAutoreg as _FA  # type: ignore

            _FORECASTER_CLASS = _FA
            _FORECASTER_API = "autoreg"
        except ImportError:
            _FORECASTER_CLASS = None

    try:
        from skforecast.model_selection import (  # type: ignore
            backtesting_forecaster as _BT,
            grid_search_forecaster as _GS,
        )

        _BACKTEST_FN = _BT
        _GRID_SEARCH_FN = _GS
    except ImportError:
        pass

    try:
        from skforecast.model_selection import TimeSeriesFold as _TSF  # type: ignore

        _TIMESERIESFOLD = _TSF
    except ImportError:
        _TIMESERIESFOLD = None

    if _FORECASTER_CLASS is not None and _BACKTEST_FN is not None:
        _AVAILABLE = True
    else:
        logger.warning(
            "skforecast %s imported but required classes unavailable", _VERSION
        )
except ImportError as exc:
    logger.warning("skforecast not importable: %s. Integration disabled.", exc)


class SkforecastIntegrator:
    """Singleton facade over skforecast for walk-forward callers."""

    _instance: Optional["SkforecastIntegrator"] = None

    def __init__(self) -> None:
        self.available: bool = _AVAILABLE
        self.forecaster_class = _FORECASTER_CLASS
        self.forecaster_api: Optional[str] = _FORECASTER_API
        self.version: str = _VERSION
        self._timeseriesfold = _TIMESERIESFOLD
        self._backtest_fn = _BACKTEST_FN
        self._grid_search_fn = _GRID_SEARCH_FN

    def build_autoreg(
        self, regressor: Any, lags: Union[int, List[int]]
    ) -> Optional[Any]:
        """Construct a recursive autoregressive forecaster."""
        if not self.available or self.forecaster_class is None:
            logger.warning("skforecast unavailable; build_autoreg returning None")
            return None
        try:
            try:
                return self.forecaster_class(estimator=regressor, lags=lags)
            except TypeError:
                return self.forecaster_class(regressor=regressor, lags=lags)
        except Exception as exc:
            logger.exception("build_autoreg failed: %s", exc)
            return None

    def fit_forecast(
        self, forecaster: Any, y: Any, steps: int = 24, exog: Any = None
    ) -> Optional[Any]:
        """Fit forecaster on y (+ optional exog) and return steps-ahead preds."""
        if not self.available or forecaster is None:
            logger.warning("skforecast unavailable; fit_forecast returning None")
            return None
        try:
            if exog is not None:
                forecaster.fit(y=y, exog=exog)
                return forecaster.predict(steps=steps, exog=exog)
            forecaster.fit(y=y)
            return forecaster.predict(steps=steps)
        except Exception as exc:
            logger.exception("fit_forecast failed: %s", exc)
            return None

    def backtest(
        self,
        forecaster: Any,
        y: Any,
        steps: int,
        initial_train_size: int,
        refit: bool = False,
        metric: Union[str, Any] = "mean_absolute_error",
        exog: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """Walk-forward backtest; returns {'metric': float, 'predictions': DF}."""
        if not self.available or self._backtest_fn is None or forecaster is None:
            logger.warning("skforecast unavailable; backtest returning None")
            return None
        try:
            if self._timeseriesfold is not None:
                cv = self._timeseriesfold(
                    steps=steps,
                    initial_train_size=initial_train_size,
                    refit=refit,
                    fixed_train_size=True,
                    allow_incomplete_fold=True,
                    verbose=False,
                )
                result = self._backtest_fn(
                    forecaster=forecaster, y=y, cv=cv, metric=metric,
                    exog=exog, show_progress=False, verbose=False,
                )
            else:
                result = self._backtest_fn(
                    forecaster=forecaster, y=y, steps=steps,
                    initial_train_size=initial_train_size, refit=refit,
                    metric=metric, exog=exog, verbose=False,
                )
            metric_obj, predictions = result
            metric_value: Any = metric_obj
            try:
                import pandas as pd
                if isinstance(metric_obj, pd.DataFrame) and not metric_obj.empty:
                    metric_value = float(metric_obj.iloc[0, -1])
                elif isinstance(metric_obj, (list, tuple)) and metric_obj:
                    metric_value = float(metric_obj[0])
                else:
                    metric_value = float(metric_obj)
            except Exception:
                pass
            return {"metric": metric_value, "predictions": predictions}
        except Exception as exc:
            logger.exception("backtest failed: %s", exc)
            return None

    def grid_search(
        self,
        forecaster: Any,
        y: Any,
        param_grid: Dict[str, List[Any]],
        lags_grid: List[Any],
        steps: int,
        initial_train_size: int,
        metric: Union[str, Any] = "mean_absolute_error",
        exog: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """Grid search over param_grid x lags_grid; returns best params dict."""
        if not self.available or self._grid_search_fn is None or forecaster is None:
            logger.warning("skforecast unavailable; grid_search returning None")
            return None
        try:
            if self._timeseriesfold is not None:
                cv = self._timeseriesfold(
                    steps=steps,
                    initial_train_size=initial_train_size,
                    refit=False,
                    fixed_train_size=True,
                    allow_incomplete_fold=True,
                    verbose=False,
                )
                results = self._grid_search_fn(
                    forecaster=forecaster, y=y, cv=cv, param_grid=param_grid,
                    lags_grid=lags_grid, metric=metric, exog=exog,
                    return_best=True, verbose=False, show_progress=False,
                )
            else:
                results = self._grid_search_fn(
                    forecaster=forecaster, y=y, param_grid=param_grid,
                    lags_grid=lags_grid, steps=steps, metric=metric,
                    initial_train_size=initial_train_size, refit=False,
                    return_best=True, exog=exog, verbose=False,
                )
            try:
                best = results.iloc[0].to_dict()
                key = metric if isinstance(metric, str) else "metric"
                return {
                    "best_params": best.get("params", {}),
                    "best_lags": best.get("lags", None),
                    "best_metric": best.get(key, None),
                    "results": results,
                }
            except Exception:
                return {"results": results}
        except Exception as exc:
            logger.exception("grid_search failed: %s", exc)
            return None


def get_skforecast_integrator() -> SkforecastIntegrator:
    """Return the process-wide SkforecastIntegrator singleton."""
    if SkforecastIntegrator._instance is None:
        SkforecastIntegrator._instance = SkforecastIntegrator()
    return SkforecastIntegrator._instance


available = _AVAILABLE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    integ = get_skforecast_integrator()
    print(f"skforecast available: {integ.available}")
    print(f"skforecast version:   {integ.version}")
    print(f"forecaster API:       {integ.forecaster_api}")
    print(f"forecaster class:     {integ.forecaster_class}")
    print(f"TimeSeriesFold:       {integ._timeseriesfold}")
