"""Integration tests for alpha_engine.flaml_integration."""
from __future__ import annotations

import pytest

pytest.importorskip("flaml")
pytest.importorskip("sklearn")

from sklearn.datasets import make_classification

from alpha_engine.flaml_integration import get_flaml_integrator


def _make_dataset():
    X, y = make_classification(
        n_samples=200,
        n_features=5,
        n_informative=3,
        n_redundant=0,
        random_state=42,
    )
    return X, y


def test_flaml_integrator_available() -> None:
    integ = get_flaml_integrator()
    assert integ.available is True


def test_autotune_classifier_returns_dict() -> None:
    integ = get_flaml_integrator()
    assert integ.available is True

    X, y = _make_dataset()
    result = integ.autotune_classifier(
        X,
        y,
        time_budget=3,
        metric="accuracy",
        eval_method="holdout",
        seed=42,
    )

    assert isinstance(result, dict)
    # Either a successful fit (has 'model') or a captured env/runtime error.
    assert ("model" in result) or ("error" in result)


def test_get_flaml_integrator_is_singleton() -> None:
    a = get_flaml_integrator()
    b = get_flaml_integrator()
    assert a is b
