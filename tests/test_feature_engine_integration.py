"""Integration smoke tests for alpha_engine.feature_engine_integration.

Exercises winsorize / drop-correlated / drop-constant transforms on a
tiny synthetic DataFrame with injected outliers, strong correlation,
and a constant column. Deterministic, no network, <=5s total.

Module contract (verified by reading feature_engine_integration.py):
  winsorize_outliers      -> (pd.DataFrame, transformer)
  drop_correlated_features -> (pd.DataFrame, list[str])
  drop_constant_features  -> (pd.DataFrame, list[str])
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("feature_engine")

from alpha_engine.feature_engine_integration import (  # noqa: E402
    get_feature_engine_integrator,
)


@pytest.fixture(scope="module")
def df_synth() -> pd.DataFrame:
    """100x4 frame: a (outliers), b (~=a), c (constant), d (chi2 skewed)."""
    rng = np.random.default_rng(seed=42)
    a = rng.normal(0.0, 1.0, size=100)
    # Inject 5 large outliers at fixed positions (deterministic)
    outlier_idx = [5, 20, 37, 58, 81]
    a[outlier_idx] = [12.0, -11.5, 13.7, -14.2, 15.9]
    # b: strongly correlated with a (rho > 0.95)
    noise = rng.normal(0.0, 0.05, size=100)
    b = a + noise
    c = np.full(100, 7.0)
    d = rng.chisquare(df=2, size=100)
    df = pd.DataFrame({"a": a, "b": b, "c": c, "d": d})
    return df


@pytest.fixture(scope="module")
def integrator():
    inst = get_feature_engine_integrator()
    assert inst.available is True, "feature_engine integrator must be available"
    return inst


def test_integrator_singleton_available(integrator):
    assert integrator.available is True
    assert get_feature_engine_integrator() is integrator


def test_winsorize_outliers_tightens_range(integrator, df_synth):
    original_max = df_synth["a"].abs().max()
    out, transformer = integrator.winsorize_outliers(
        df_synth, variables=["a"], capping_method="iqr"
    )
    assert isinstance(out, pd.DataFrame)
    assert transformer is not None  # fitted Winsorizer returned
    assert "a" in out.columns
    new_max = out["a"].abs().max()
    assert new_max < original_max, (
        f"winsorize should tighten 'a'; before={original_max}, after={new_max}"
    )
    # Shape preserved
    assert out.shape == df_synth.shape


def test_drop_correlated_features(integrator, df_synth):
    # Sanity: 'a' and 'b' are >0.95 correlated
    rho = df_synth[["a", "b"]].corr().iloc[0, 1]
    assert rho > 0.95, f"fixture precondition: rho(a,b)={rho}"

    out, dropped = integrator.drop_correlated_features(df_synth, threshold=0.95)
    assert isinstance(out, pd.DataFrame)
    assert isinstance(dropped, list)
    # At least one of the correlated pair must be removed
    assert ("a" in dropped) or ("b" in dropped), (
        f"expected 'a' or 'b' dropped; got {dropped}"
    )
    # And the kept one remains
    assert ("a" in out.columns) or ("b" in out.columns)


def test_drop_constant_features_removes_c(integrator, df_synth):
    out, dropped = integrator.drop_constant_features(df_synth)
    assert isinstance(out, pd.DataFrame)
    assert "c" in dropped, f"constant col 'c' should be dropped; dropped={dropped}"
    assert "c" not in out.columns
    # Non-constant columns preserved
    for col in ("a", "b", "d"):
        assert col in out.columns, f"non-constant col {col!r} lost"
