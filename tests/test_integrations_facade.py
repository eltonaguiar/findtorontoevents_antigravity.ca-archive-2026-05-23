"""Tests for the alpha_engine.integrations facade (PEP 562 lazy imports)."""
from __future__ import annotations

import pytest


def test_available_integrations_returns_all_ten():
    from alpha_engine.integrations import available_integrations
    status = available_integrations()
    expected = {
        "tsfresh", "interpret", "skforecast", "flaml", "pyod",
        "bt", "skfolio", "feature_engine", "imbalanced_learn", "mlfinlab",
    }
    assert set(status.keys()) == expected
    assert all(isinstance(v, bool) for v in status.values())


def test_all_ten_are_available_on_this_env():
    from alpha_engine.integrations import available_integrations
    missing = [name for name, ok in available_integrations().items() if not ok]
    assert not missing, f"expected all integrations available, missing: {missing}"


def test_lazy_attribute_resolves_singleton():
    from alpha_engine import integrations
    first = integrations.tsfresh
    second = integrations.tsfresh
    assert first is second, "facade must cache lazy imports"
    assert hasattr(first, "available")


def test_unknown_attribute_raises_attribute_error():
    from alpha_engine import integrations
    with pytest.raises(AttributeError):
        integrations.this_integrator_does_not_exist  # noqa: B018


def test_purged_kfold_factory_returns_working_splitter():
    import numpy as np
    import pandas as pd
    from alpha_engine.integrations import purged_kfold

    rng = np.random.default_rng(42)
    n = 100
    X = rng.normal(size=(n, 3))
    y = rng.integers(0, 2, size=n)
    times = pd.Series(pd.date_range("2024-01-01", periods=n, freq="h"))

    pkf = purged_kfold(n_splits=3, pct_embargo=0.02)
    splits = list(pkf.split(X, y, times=times))
    assert len(splits) == 3
    for train_idx, test_idx in splits:
        assert set(train_idx).isdisjoint(set(test_idx))


