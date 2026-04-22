"""Integration smoke tests for alpha_engine.imbalanced_learn_integration.

Exercises class_distribution, SMOTE oversample, RandomUnderSampler,
balanced_pipeline, and the tiny-minority clamp claim. Deterministic,
no network, <=5s total.
"""
from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

pytest.importorskip("imblearn")
pytest.importorskip("sklearn")

from sklearn.datasets import make_classification  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

from alpha_engine.imbalanced_learn_integration import (  # noqa: E402
    get_imbalanced_learn_integrator,
)


@pytest.fixture(scope="module")
def imb_xy():
    """Binary-imbalanced classification set, 90/10, seed=42."""
    X, y = make_classification(
        n_samples=300,
        n_features=6,
        n_informative=4,
        n_redundant=0,
        n_classes=2,
        weights=[0.9, 0.1],
        random_state=42,
    )
    return X, y


@pytest.fixture(scope="module")
def integrator():
    inst = get_imbalanced_learn_integrator()
    assert inst.available is True, "imblearn integrator must be available"
    return inst


def test_integrator_singleton_available(integrator):
    assert integrator.available is True
    assert get_imbalanced_learn_integrator() is integrator


def test_class_distribution(integrator, imb_xy):
    _, y = imb_xy
    dist = integrator.class_distribution(y)
    assert isinstance(dist, dict)
    assert "counts" in dist and "ratio" in dist and "n" in dist
    counts = dist["counts"]
    assert len(counts) == 2
    vals = sorted(int(v) for v in counts.values())
    # minority count strictly < majority count
    assert vals[0] < vals[1], f"expected imbalance; counts={counts}"
    assert dist["n"] == len(y)
    assert dist["ratio"] > 1.0


def test_smote_oversample_balances(integrator, imb_xy):
    X, y = imb_xy
    X_res, y_res = integrator.smote_oversample(X, y)
    assert X_res.shape[0] == y_res.shape[0]
    assert X_res.shape[0] >= X.shape[0]  # oversampling never shrinks
    # SMOTE default sampling_strategy='auto' balances minority to majority
    bc = np.bincount(np.asarray(y_res).astype(int))
    assert bc[0] == bc[1], f"SMOTE should balance classes; bincount={bc}"


def test_random_undersample_balances(integrator, imb_xy):
    X, y = imb_xy
    X_res, y_res = integrator.random_undersample(X, y)
    assert X_res.shape[0] == y_res.shape[0]
    bc = np.bincount(np.asarray(y_res).astype(int))
    assert bc[0] == bc[1], (
        f"RandomUnderSampler should balance classes; bincount={bc}"
    )
    # Undersampling: total <= original
    assert X_res.shape[0] <= X.shape[0]


def test_balanced_pipeline_fits_and_predicts(integrator, imb_xy):
    X, y = imb_xy
    pipe = integrator.balanced_pipeline(
        LogisticRegression(max_iter=200), sampler="smote"
    )
    # Should be imblearn Pipeline, not bare estimator
    assert type(pipe).__name__ == "Pipeline"
    pipe.fit(X, y)
    preds = pipe.predict(X[:5])
    assert preds.shape == (5,)
    # Predictions should be valid class labels
    assert set(np.unique(preds)).issubset({0, 1})


def test_smote_tiny_minority_autoclamp(integrator):
    """With ~1 minority sample, smote_oversample must NOT crash.

    The integrator claims to auto-clamp k_neighbors to min_count-1; verify
    it either succeeds (ideal) or falls back to passthrough (acceptable).
    If it raises, report the exception — the module advertises this as
    handled behavior.
    """
    X, y = make_classification(
        n_samples=50,
        n_features=4,
        n_informative=3,
        n_redundant=0,
        n_classes=2,
        weights=[0.98, 0.02],
        random_state=42,
    )
    minority_count = min(Counter(y).values())
    # Precondition: extreme imbalance created
    assert minority_count <= 2, (
        f"fixture precondition: expected tiny minority, got {minority_count}"
    )

    try:
        X_res, y_res = integrator.smote_oversample(X, y)
    except Exception as exc:  # pragma: no cover - behavioural claim failure
        pytest.fail(
            f"smote_oversample crashed on tiny minority "
            f"(n_minority={minority_count}); integrator claims auto-clamp: {exc!r}"
        )

    # Must return aligned arrays; whether balanced or passthrough is acceptable.
    assert X_res.shape[0] == y_res.shape[0]
    assert X_res.shape[0] >= X.shape[0]  # no shrinkage
