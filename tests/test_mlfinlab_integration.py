"""Tests for alpha_engine.mlfinlab_integration shim.

The real `mlfinlab` PyPI package is absent on Python 3.14; the shim reports
`available=True` by delegating to `purged_cv_core`. `skfolio` 0.20.1 is
installed and should be detected.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


mlfi = pytest.importorskip("alpha_engine.mlfinlab_integration")
get_mlfinlab_integrator = mlfi.get_mlfinlab_integrator
MLFinLabIntegrator = mlfi.MLFinLabIntegrator


# ---------------------------------------------------------------------------
# Test 1: availability flags
# ---------------------------------------------------------------------------
def test_integrator_available_and_skfolio_detected():
    integ = get_mlfinlab_integrator()
    assert isinstance(integ, MLFinLabIntegrator)
    assert integ.available is True, "core shim must advertise available=True"
    assert integ.skfolio_available is True, (
        "skfolio 0.20.1 is installed on this box; expected True"
    )
    # backend string reflects routing
    assert integ.backend in {"mlfinlab", "skfolio+core", "purged_cv_core"}


# ---------------------------------------------------------------------------
# Test 2: purged_cross_validation yields splits
# ---------------------------------------------------------------------------
def test_purged_cross_validation_yields_disjoint_splits():
    rng = np.random.default_rng(seed=42)
    n = 150
    X = pd.DataFrame(rng.standard_normal((n, 3)), columns=["a", "b", "c"])
    y = rng.integers(0, 2, size=n)
    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    times = pd.Series((idx + pd.Timedelta(hours=1)).values, index=idx)

    integ = get_mlfinlab_integrator()
    splits = list(
        integ.purged_cross_validation(X, y, times=times, n_splits=5, pct_embargo=0.01)
    )
    assert len(splits) == 5, f"expected 5 splits, got {len(splits)}"
    for k, (tr, te) in enumerate(splits):
        assert set(tr.tolist()) & set(te.tolist()) == set(), (
            f"fold {k}: train/test overlap"
        )


# ---------------------------------------------------------------------------
# Test 3: calculate_feature_importance method='mda'
# ---------------------------------------------------------------------------
def test_calculate_feature_importance_mda():
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(seed=42)
    n = 120
    X = pd.DataFrame(rng.standard_normal((n, 4)), columns=["f0", "f1", "f2", "f3"])
    y = rng.integers(0, 2, size=n)
    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    times = pd.Series((idx + pd.Timedelta(hours=1)).values, index=idx)

    integ = get_mlfinlab_integrator()
    model = RandomForestClassifier(n_estimators=20, random_state=42)
    imp = integ.calculate_feature_importance(model, X, y, times=times, method="mda")

    assert isinstance(imp, pd.DataFrame)
    assert list(imp.columns) == ["feature", "importance_mean", "importance_std"]
    assert len(imp) == 4
    assert set(imp["feature"].tolist()) == {"f0", "f1", "f2", "f3"}


# ---------------------------------------------------------------------------
# Test 4: get_sample_weights returns array of length n
# ---------------------------------------------------------------------------
def test_get_sample_weights_length_matches_n():
    n = 80
    rng = np.random.default_rng(seed=42)
    X = pd.DataFrame(rng.standard_normal((n, 2)), columns=["x0", "x1"])
    times = pd.Series(pd.date_range("2026-01-01", periods=n, freq="h"))

    integ = get_mlfinlab_integrator()
    w = integ.get_sample_weights(X, times, event_times=None)
    assert isinstance(w, np.ndarray)
    assert w.shape == (n,), f"expected ({n},), got {w.shape}"


# ---------------------------------------------------------------------------
# Test 5: prevent_overfitting_in_edge_calculation end-to-end
# ---------------------------------------------------------------------------
def test_prevent_overfitting_returns_full_diagnostic_dict():
    rng = np.random.default_rng(seed=42)
    n = 200
    features = pd.DataFrame(
        rng.standard_normal((n, 4)), columns=["f0", "f1", "f2", "f3"]
    )
    target = rng.integers(0, 2, size=n)
    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    times = pd.Series((idx + pd.Timedelta(hours=1)).values, index=idx)

    integ = get_mlfinlab_integrator()
    out = integ.prevent_overfitting_in_edge_calculation(features, target, times)

    required = {
        "cv_scores",
        "mean_cv_score",
        "std_cv_score",
        "overfitting_detected",
        "feature_importance",
    }
    assert required.issubset(out.keys()), (
        f"missing keys: {required - set(out.keys())}"
    )
    assert isinstance(out["overfitting_detected"], bool)
    assert isinstance(out["cv_scores"], list)
    assert isinstance(out["feature_importance"], pd.DataFrame)


# ---------------------------------------------------------------------------
# Test 6: singleton identity
# ---------------------------------------------------------------------------
def test_integrator_is_singleton():
    a = get_mlfinlab_integrator()
    b = get_mlfinlab_integrator()
    assert a is b, "expected process-wide singleton"
