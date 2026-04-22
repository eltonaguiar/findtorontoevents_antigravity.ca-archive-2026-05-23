"""Integration smoke tests for alpha_engine.skfolio_integration.

Verifies purged-walk-forward / combinatorial-purged CV splitters plus
MeanRisk and HierarchicalRiskParity portfolio optimizers on a tiny
synthetic returns panel. Deterministic, no network, <=5s total.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("skfolio")

from alpha_engine.skfolio_integration import get_skfolio_integrator  # noqa: E402


@pytest.fixture(scope="module")
def returns_df() -> pd.DataFrame:
    """200-day synthetic daily returns for 5 assets, seed=42."""
    rng = np.random.default_rng(seed=42)
    idx = pd.date_range("2024-01-01", periods=200, freq="D")
    data = rng.normal(loc=0.0005, scale=0.01, size=(200, 5))
    cols = [f"ASSET_{i}" for i in range(5)]
    return pd.DataFrame(data, index=idx, columns=cols)


@pytest.fixture(scope="module")
def integrator():
    inst = get_skfolio_integrator()
    assert inst.available is True, "skfolio integrator must be available"
    return inst


def test_integrator_singleton_available(integrator):
    assert integrator.available is True
    # singleton: same instance on repeat call
    assert get_skfolio_integrator() is integrator


def test_purged_walk_forward_split(integrator):
    cv = integrator.purged_walk_forward_split(n_samples=200, n_folds=5)
    assert cv is not None
    # skfolio WalkForward class name sanity check
    assert type(cv).__name__ == "WalkForward"


def test_combinatorial_purged_cv(integrator):
    cv = integrator.combinatorial_purged_cv(
        n_folds=6, n_test_folds=2, purged_size=1
    )
    assert cv is not None
    assert type(cv).__name__ == "CombinatorialPurgedCV"


def test_mean_risk_portfolio(integrator, returns_df):
    est = integrator.mean_risk_portfolio(
        returns_df, risk_measure="variance", objective="minimize_risk"
    )
    assert est is not None
    assert hasattr(est, "weights_"), "fitted MeanRisk must expose weights_"
    w = np.asarray(est.weights_, dtype=float).ravel()
    assert w.size == returns_df.shape[1]
    # Long-only mean-variance weights should sum to ~1
    assert abs(w.sum() - 1.0) < 1e-3, f"weights sum={w.sum()}"


def test_hierarchical_risk_parity(integrator, returns_df):
    est = integrator.hierarchical_risk_parity(returns_df)
    assert est is not None
    assert hasattr(est, "weights_"), "fitted HRP must expose weights_"
    w = np.asarray(est.weights_, dtype=float).ravel()
    assert w.size == returns_df.shape[1]
    assert abs(w.sum() - 1.0) < 1e-3, f"HRP weights sum={w.sum()}"
    # HRP is long-only: every weight >= 0 (allow tiny numerical noise)
    assert (w >= -1e-9).all(), f"HRP produced negative weight: {w}"
