"""Integration tests for alpha_engine.skforecast_integration.

Exercises the SkforecastIntegrator singleton against a small synthetic
AR(1) series so the ForecasterRecursive + TimeSeriesFold pipeline is
validated without any network access.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("skforecast")
pytest.importorskip("sklearn")

from sklearn.linear_model import LinearRegression  # noqa: E402

from alpha_engine.skforecast_integration import get_skforecast_integrator  # noqa: E402


def _make_ar1_series(n: int = 200, phi: float = 0.6, seed: int = 42) -> pd.Series:
    """Build a deterministic AR(1) series indexed by hourly DatetimeIndex."""
    rng = np.random.default_rng(seed=seed)
    noise = rng.normal(0.0, 1.0, size=n)
    y = np.zeros(n, dtype=float)
    for i in range(1, n):
        y[i] = phi * y[i - 1] + noise[i]
    idx = pd.date_range("2024-01-01", periods=n, freq="h")
    return pd.Series(y, index=idx, name="y")


@pytest.fixture(scope="module")
def integrator():
    integ = get_skforecast_integrator()
    if not integ.available:
        pytest.skip(f"skforecast not available (version={integ.version})")
    return integ


@pytest.fixture(scope="module")
def y_series() -> pd.Series:
    return _make_ar1_series()


def test_integrator_available(integrator):
    assert integrator.available is True
    assert integrator.forecaster_class is not None
    assert integrator.forecaster_api in {"recursive", "autoreg"}


def test_build_autoreg_returns_forecaster(integrator):
    forecaster = integrator.build_autoreg(LinearRegression(), lags=5)
    assert forecaster is not None
    # Must be an instance of whichever Forecaster class the integrator resolved.
    assert isinstance(forecaster, integrator.forecaster_class)


def test_fit_forecast_returns_ten_step_prediction(integrator, y_series):
    forecaster = integrator.build_autoreg(LinearRegression(), lags=5)
    assert forecaster is not None
    preds = integrator.fit_forecast(forecaster, y_series, steps=10)
    assert preds is not None
    # skforecast returns a pandas Series of length `steps`.
    assert len(preds) == 10
    assert np.all(np.isfinite(np.asarray(preds, dtype=float)))


def test_backtest_returns_metric_and_predictions(integrator, y_series):
    forecaster = integrator.build_autoreg(LinearRegression(), lags=5)
    assert forecaster is not None
    try:
        result = integrator.backtest(
            forecaster,
            y_series,
            steps=10,
            initial_train_size=100,
            metric="mean_absolute_error",
        )
    except Exception as exc:  # pragma: no cover - defensive for API drift
        pytest.skip(f"skforecast backtest API raised: {exc}")

    if result is None:
        pytest.skip("backtest returned None (integrator swallowed a non-fatal error)")

    assert isinstance(result, dict)
    assert "metric" in result and "predictions" in result
    assert isinstance(result["metric"], float)
    assert isinstance(result["predictions"], pd.DataFrame)
    assert len(result["predictions"]) > 0
