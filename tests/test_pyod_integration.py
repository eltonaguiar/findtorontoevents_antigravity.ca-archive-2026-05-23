"""Integration tests for alpha_engine.pyod_integration.

Validates the PyODIntegrator singleton on a small synthetic OHLCV frame
with injected spikes, and confirms the fail-open semantics of
regime_filter when the `pyod` dependency is unavailable.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("pyod")

from alpha_engine import pyod_integration  # noqa: E402
from alpha_engine.pyod_integration import (  # noqa: E402
    PyODIntegrator,
    get_pyod_integrator,
)


N_ROWS = 150
SPIKE_IDX = [20, 55, 90, 120, 140]  # ~5 injected anomalies


def _make_ohlcv(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed=seed)
    close = 100.0 + np.cumsum(rng.normal(0.0, 0.5, size=N_ROWS))
    # open a tiny tick below close, high/low within small range around close
    open_ = close - rng.normal(0.0, 0.1, size=N_ROWS)
    high = np.maximum(open_, close) + np.abs(rng.normal(0.0, 0.2, size=N_ROWS))
    low = np.minimum(open_, close) - np.abs(rng.normal(0.0, 0.2, size=N_ROWS))
    volume = np.abs(rng.normal(1_000.0, 100.0, size=N_ROWS))
    ret_1h = np.diff(close, prepend=close[0]) / np.maximum(np.abs(close), 1e-9)
    vol_1h = pd.Series(ret_1h).rolling(10, min_periods=1).std().fillna(0.0).to_numpy()

    # inject hard spikes into ret_1h / vol_1h so the detector has real outliers
    for i in SPIKE_IDX:
        ret_1h[i] = 0.25  # 25% bar
        vol_1h[i] = 0.25

    idx = pd.date_range("2024-01-01", periods=N_ROWS, freq="h")
    df = pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "ret_1h": ret_1h,
            "vol_1h": vol_1h,
        },
        index=idx,
    )
    return df


@pytest.fixture(scope="module")
def integrator():
    integ = get_pyod_integrator()
    if not integ.available:
        pytest.skip("pyod not available")
    return integ


@pytest.fixture(scope="module")
def ohlcv() -> pd.DataFrame:
    return _make_ohlcv()


def test_integrator_available(integrator):
    assert integrator.available is True


def test_fit_isolation_forest(integrator, ohlcv):
    X = ohlcv[["ret_1h", "vol_1h"]]
    model = integrator.fit_isolation_forest(X, contamination=0.05)
    assert model is not None
    # pyod detectors expose predict + decision_function once fitted.
    assert hasattr(model, "predict")
    assert hasattr(model, "decision_function")


def test_score_returns_labels_and_scores(integrator, ohlcv):
    X = ohlcv[["ret_1h", "vol_1h"]]
    model = integrator.fit_isolation_forest(X, contamination=0.05)
    assert model is not None
    scored = integrator.score(model, X)
    assert scored is not None
    assert set(scored.keys()) == {"labels", "scores"}
    assert len(scored["labels"]) == N_ROWS
    assert len(scored["scores"]) == N_ROWS
    # labels are 0/1 ints, scores are floats
    assert scored["labels"].dtype.kind in {"i", "u"}
    assert set(np.unique(scored["labels"])).issubset({0, 1})
    assert scored["scores"].dtype.kind == "f"


def test_regime_filter_flags_reasonable_count(integrator, ohlcv):
    mask = integrator.regime_filter(
        ohlcv, feature_cols=["ret_1h", "vol_1h"], contamination=0.05
    )
    assert isinstance(mask, pd.Series)
    assert len(mask) == N_ROWS
    assert mask.dtype == bool
    # With ~5% contamination on 150 rows the detector should flag a small
    # but non-empty subset. Accept a generous band.
    flagged = int(mask.sum())
    assert 1 <= flagged <= 30, f"flagged count {flagged} outside [1, 30]"


def test_regime_filter_fails_open_when_pyod_missing(monkeypatch, ohlcv):
    """When pyod is unavailable, regime_filter MUST return all-False."""
    # The module-level sentinel is `_PYOD_AVAILABLE`; a fresh PyODIntegrator
    # reads it at __init__ time, so flipping the sentinel and building a
    # new instance exercises the fail-open branch.
    monkeypatch.setattr(pyod_integration, "_PYOD_AVAILABLE", False)
    fresh = PyODIntegrator()
    assert fresh.available is False
    mask = fresh.regime_filter(
        ohlcv, feature_cols=["ret_1h", "vol_1h"], contamination=0.05
    )
    assert isinstance(mask, pd.Series)
    assert len(mask) == N_ROWS
    assert mask.dtype == bool
    assert bool(mask.any()) is False, "fail-open must return all-False mask"
