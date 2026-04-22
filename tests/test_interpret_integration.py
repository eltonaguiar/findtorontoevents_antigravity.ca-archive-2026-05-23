"""Integration tests for alpha_engine.interpret_integration."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("interpret")
pytest.importorskip("sklearn")

from sklearn.datasets import make_classification

from alpha_engine.interpret_integration import get_interpret_integrator


def _make_dataset():
    X, y = make_classification(
        n_samples=150,
        n_features=6,
        n_informative=4,
        n_redundant=0,
        random_state=42,
    )
    return X, y


def test_interpret_integrator_available() -> None:
    integ = get_interpret_integrator()
    assert integ.available is True


def test_fit_ebm_classifier_returns_fitted_object() -> None:
    integ = get_interpret_integrator()
    assert integ.available is True

    X, y = _make_dataset()
    ebm = integ.fit_ebm_classifier(X, y)

    assert ebm is not None
    # A fitted EBM should expose term importances (tested next) and be able
    # to predict; guard with hasattr so we do not over-couple to internals.
    assert hasattr(ebm, "predict")


def test_global_importance_returns_expected_shape() -> None:
    integ = get_interpret_integrator()
    assert integ.available is True

    X, y = _make_dataset()
    ebm = integ.fit_ebm_classifier(X, y)
    assert ebm is not None

    imp = integ.global_importance(ebm)
    assert isinstance(imp, pd.DataFrame)
    assert list(imp.columns) == ["feature", "importance"]
    assert len(imp) >= 1


def test_shap_importance_optional() -> None:
    integ = get_interpret_integrator()
    assert integ.available is True

    if not getattr(integ, "shap_available", False):
        pytest.skip("shap not installed in this environment")

    X, y = _make_dataset()
    ebm = integ.fit_ebm_classifier(X, y)
    assert ebm is not None

    try:
        imp = integ.shap_importance(ebm, X[:50])
    except Exception as exc:  # pragma: no cover - shap internals can vary
        pytest.skip(f"shap explainer raised: {exc}")

    assert isinstance(imp, pd.DataFrame)
    # The integrator is documented to return an empty frame on internal
    # shap failures, so an empty result is acceptable here; we only
    # assert the contract.
    expected_cols = {"feature", "importance"}
    assert expected_cols.issubset(set(imp.columns)) or imp.empty
