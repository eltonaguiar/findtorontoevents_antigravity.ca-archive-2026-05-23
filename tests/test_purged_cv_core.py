"""Tests for alpha_engine.purged_cv_core — mathematics, not just plumbing.

Validates PurgedKFold fold counts, train/test disjointness, overlap-purge,
embargo, no-times KFold fallback, MDA permutation importance, and
sample uniqueness weights.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


pcvc = pytest.importorskip("alpha_engine.purged_cv_core")
PurgedKFold = pcvc.PurgedKFold
mean_decrease_accuracy = pcvc.mean_decrease_accuracy
sample_weights_by_uniqueness = pcvc.sample_weights_by_uniqueness


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_times_series(n: int, freq: str = "h") -> pd.Series:
    """Datetime-indexed Series where index=label_start and values=label_end.

    PurgedKFold uses times.index as label start-times when it is datetime, and
    times.values as label end-times.
    """
    idx = pd.date_range("2026-01-01", periods=n, freq=freq)
    ends = idx + pd.Timedelta(hours=1)  # default 1-hour horizon
    return pd.Series(ends.values, index=idx)


# ---------------------------------------------------------------------------
# Test 1: fold count
# ---------------------------------------------------------------------------
def test_fold_count_equals_n_splits():
    rng = np.random.default_rng(seed=42)
    n = 100
    X = rng.standard_normal((n, 3))
    y = rng.integers(0, 2, size=n)
    times = _make_times_series(n)

    pkf = PurgedKFold(n_splits=3, pct_embargo=0.02)
    splits = list(pkf.split(X, y, times=times))
    assert len(splits) == 3, f"expected 3 splits, got {len(splits)}"
    assert pkf.get_n_splits() == 3


# ---------------------------------------------------------------------------
# Test 2: train/test disjoint
# ---------------------------------------------------------------------------
def test_train_test_disjoint():
    rng = np.random.default_rng(seed=42)
    n = 100
    X = rng.standard_normal((n, 3))
    y = rng.integers(0, 2, size=n)
    times = _make_times_series(n)

    pkf = PurgedKFold(n_splits=4, pct_embargo=0.03)
    for k, (train_idx, test_idx) in enumerate(pkf.split(X, y, times=times)):
        assert set(train_idx.tolist()) & set(test_idx.tolist()) == set(), (
            f"fold {k}: train/test overlap found"
        )
        # Also verify positional indices are valid
        assert train_idx.min() >= 0 and train_idx.max() < n
        assert test_idx.min() >= 0 and test_idx.max() < n


# ---------------------------------------------------------------------------
# Test 3: overlap purge — training labels may not extend into test window
# ---------------------------------------------------------------------------
def test_overlap_purge_excludes_label_spill():
    """Label end-times extend 3 hours past start. Any training sample whose
    label horizon [start, end] overlaps the test window's [t0, t1] must be
    purged."""
    rng = np.random.default_rng(seed=42)
    n = 60
    X = rng.standard_normal((n, 2))
    y = rng.integers(0, 2, size=n)

    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    ends = idx + pd.Timedelta(hours=3)  # 3h horizon => overlaps 3 future samples
    times = pd.Series(ends.values, index=idx)

    pkf = PurgedKFold(n_splits=3, pct_embargo=0.0)

    fold_size = n // 3
    for k, (train_idx, test_idx) in enumerate(pkf.split(X, y, times=times)):
        # Test window time range (inclusive on both ends, matching source)
        test_start_pos = test_idx[0]
        test_stop_pos = test_idx[-1]
        t0 = idx[test_start_pos]            # start-time of first test sample
        t1 = ends[test_stop_pos]            # end-time of last test sample

        for ti in train_idx:
            train_start = idx[ti]
            train_end = ends[ti]
            # No overlap: either train_end < t0 or train_start > t1
            no_overlap = (train_end < t0) or (train_start > t1)
            assert no_overlap, (
                f"fold {k}: train sample pos={ti} "
                f"[{train_start}..{train_end}] overlaps test [{t0}..{t1}]"
            )


# ---------------------------------------------------------------------------
# Test 4: embargo — first fold has a skip >= int(pct_embargo * n) after test
# ---------------------------------------------------------------------------
def test_embargo_skips_positional_samples_after_test_block():
    rng = np.random.default_rng(seed=42)
    n = 200
    X = rng.standard_normal((n, 2))
    y = rng.integers(0, 2, size=n)
    times = _make_times_series(n)

    pct_embargo = 0.05
    expected_skip = int(pct_embargo * n)  # 10
    pkf = PurgedKFold(n_splits=4, pct_embargo=pct_embargo)

    splits = list(pkf.split(X, y, times=times))
    # First fold: test is at the start; embargo + purge should exclude a chunk
    # immediately after test_stop from train.
    train_idx, test_idx = splits[0]
    test_stop = int(test_idx[-1]) + 1  # positional index just past test block

    # The smallest train index >= test_stop should be at least test_stop + 10
    train_after_test = train_idx[train_idx >= test_stop]
    assert train_after_test.size > 0, (
        "no training samples after the first test block; cannot check embargo"
    )
    first_train_after = int(train_after_test.min())
    skip = first_train_after - test_stop
    assert skip >= expected_skip, (
        f"embargo violated: skip={skip} < expected {expected_skip}"
    )


# ---------------------------------------------------------------------------
# Test 5: no-times fallback => sklearn KFold, 3 splits
# ---------------------------------------------------------------------------
def test_split_without_times_falls_back_to_kfold():
    rng = np.random.default_rng(seed=42)
    n = 90
    X = rng.standard_normal((n, 2))
    y = rng.integers(0, 2, size=n)

    pkf = PurgedKFold(n_splits=3, pct_embargo=0.01)
    splits = list(pkf.split(X, y))  # times=None
    assert len(splits) == 3
    # Standard KFold property: folds partition the samples
    all_test = np.concatenate([te for _, te in splits])
    assert sorted(all_test.tolist()) == list(range(n))


# ---------------------------------------------------------------------------
# Test 6: MDA returns per-feature importance; informative feature ranks top
# ---------------------------------------------------------------------------
def test_mean_decrease_accuracy_ranks_informative_feature():
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(seed=42)
    n = 120
    # Feature 0 is strongly correlated with y; features 1-4 are pure noise.
    y = rng.integers(0, 2, size=n)
    feat0 = y.astype(float) + 0.1 * rng.standard_normal(n)
    noise = rng.standard_normal((n, 4))
    X = pd.DataFrame(
        np.column_stack([feat0, noise]),
        columns=["signal", "n1", "n2", "n3", "n4"],
    )

    # PurgedKFold without times => sklearn KFold under the hood — MDA works.
    pkf = PurgedKFold(n_splits=3, pct_embargo=0.01)
    model = RandomForestClassifier(n_estimators=20, random_state=42)
    imp = mean_decrease_accuracy(model, X, y, cv=pkf)

    assert list(imp.columns) == ["feature", "importance_mean", "importance_std"]
    assert len(imp) == 5, f"expected 5 rows, got {len(imp)}"
    # Informative feature should have the strictly highest importance_mean.
    imp_sorted = imp.sort_values("importance_mean", ascending=False)
    top_feature = imp_sorted.iloc[0]["feature"]
    assert top_feature == "signal", (
        f"expected 'signal' to rank first; got {top_feature}\n{imp_sorted}"
    )


# ---------------------------------------------------------------------------
# Test 7: uniqueness weights
# ---------------------------------------------------------------------------
def test_sample_weights_uniform_when_no_event_end_times():
    n = 50
    times = pd.Series(pd.date_range("2026-01-01", periods=n, freq="h"))
    w = sample_weights_by_uniqueness(times, event_end_times=None)
    assert w.shape == (n,)
    assert np.allclose(w, 1.0), "expected uniform weights when no horizon given"


def test_sample_weights_variance_with_overlap():
    n = 40
    start = pd.date_range("2026-01-01", periods=n, freq="h")
    # Horizons overlap: each label ends 5 hours after it starts, so every
    # sample is concurrent with ~6 neighbors.
    ends = start + pd.Timedelta(hours=5)
    times = pd.Series(start)
    event_ends = pd.Series(ends)
    w = sample_weights_by_uniqueness(times, event_end_times=event_ends)

    assert w.shape == (n,)
    # Normalized so mean ~ 1.
    assert abs(float(w.mean()) - 1.0) < 1e-9
    # Variance > 0: edge samples have fewer neighbors => higher weight
    # than the middle => nonzero variance.
    assert float(w.var()) > 0.0, "expected nonzero variance under concurrency"
