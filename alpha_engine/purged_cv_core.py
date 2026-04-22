"""Purged K-Fold CV + embargo + sample uniqueness weights (López de Prado).

Pure-Python implementation; depends only on numpy/pandas/sklearn. Provides an
sklearn-compatible PurgedKFold whose split() accepts label end-times to purge
overlap and then embargo a fraction of samples after each test fold.
"""
from __future__ import annotations

import logging
from typing import Iterator, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

try:
    from sklearn.model_selection import KFold
    from sklearn.metrics import accuracy_score, r2_score
    _SKLEARN_OK = True
except Exception as _e:  # pragma: no cover
    logger.warning("sklearn unavailable in purged_cv_core: %s", _e)
    KFold = None  # type: ignore
    accuracy_score = None  # type: ignore
    r2_score = None  # type: ignore
    _SKLEARN_OK = False


class PurgedKFold:
    """López de Prado's Purged K-Fold with embargo.

    split(X, y, groups, times) yields (train_idx, test_idx) where overlapping
    label horizons are purged from train and pct_embargo samples after each
    test block are dropped. Falls back to KFold when times is None.
    """

    def __init__(self, n_splits: int = 5, pct_embargo: float = 0.01):
        if n_splits < 2:
            raise ValueError("n_splits must be >= 2")
        if pct_embargo < 0 or pct_embargo >= 1:
            raise ValueError("pct_embargo must be in [0, 1)")
        self.n_splits = int(n_splits)
        self.pct_embargo = float(pct_embargo)

    def get_n_splits(self, X=None, y=None, groups=None) -> int:
        return self.n_splits

    def split(
        self,
        X,
        y=None,
        groups=None,
        times: Optional[pd.Series] = None,
    ) -> Iterator[Tuple[np.ndarray, np.ndarray]]:
        """Yield purged (train_idx, test_idx). Positional-index based."""
        n = len(X)
        if n < self.n_splits:
            raise ValueError(f"n_samples={n} < n_splits={self.n_splits}")

        # Fallback to plain KFold when we have no horizon info.
        if times is None:
            if not _SKLEARN_OK:
                # Minimal KFold fallback.
                fold_size = n // self.n_splits
                for i in range(self.n_splits):
                    start = i * fold_size
                    stop = (i + 1) * fold_size if i < self.n_splits - 1 else n
                    test_idx = np.arange(start, stop)
                    train_idx = np.setdiff1d(np.arange(n), test_idx, assume_unique=True)
                    yield train_idx, test_idx
                return
            yield from KFold(n_splits=self.n_splits, shuffle=False).split(X)
            return

        # times-based purging.
        if not isinstance(times, pd.Series):
            times = pd.Series(times)
        if len(times) != n:
            raise ValueError(f"len(times)={len(times)} != n_samples={n}")

        # Per-sample start is its own (positional) index in `times.index`.
        # We operate on positional indices [0..n-1] so callers can pass plain
        # arrays X/y while times carries the label end-timestamps.
        starts = pd.Series(times.index.values, index=np.arange(n))  # sample -> label start key
        ends = pd.Series(times.values, index=np.arange(n))          # sample -> label end time

        # Infer per-sample start times: assume the Series index itself encodes the
        # label start time (typical LdP convention). If times.index is RangeIndex,
        # approximate by shifting ends by one slot.
        if pd.api.types.is_datetime64_any_dtype(times.index):
            start_times = pd.Series(pd.DatetimeIndex(times.index).values, index=np.arange(n))
        else:
            start_times = ends.shift(1).fillna(ends.iloc[0])

        embargo = int(self.pct_embargo * n)
        fold_size = n // self.n_splits
        indices = np.arange(n)

        for k in range(self.n_splits):
            test_start = k * fold_size
            test_stop = (k + 1) * fold_size if k < self.n_splits - 1 else n
            test_idx = indices[test_start:test_stop]
            if test_idx.size == 0:
                continue

            t0 = start_times.iloc[test_start]
            t1 = ends.iloc[test_stop - 1]

            # Purge: drop any train sample whose [start,end] overlaps [t0,t1].
            train_mask = np.ones(n, dtype=bool)
            train_mask[test_start:test_stop] = False
            try:
                overlap = (ends.values >= t0) & (start_times.values <= t1)
                train_mask &= ~overlap
                # Re-include test slot removal (overlap set test indices False too).
            except Exception as e:
                logger.debug("overlap comparison failed, skipping purge: %s", e)

            # Embargo: drop `embargo` samples immediately after test block.
            if embargo > 0:
                emb_stop = min(n, test_stop + embargo)
                train_mask[test_stop:emb_stop] = False

            train_idx = indices[train_mask]
            if train_idx.size == 0:
                logger.warning("PurgedKFold fold %d has empty train set", k)
                continue
            yield train_idx, test_idx


def _infer_scoring(y) -> str:
    """Classification if y is integer/bool/object with <=20 unique, else regression."""
    try:
        arr = np.asarray(y)
        if arr.dtype.kind in ("i", "u", "b", "O"):
            if np.unique(arr).size <= 20:
                return "accuracy"
        return "r2"
    except Exception:
        return "r2"


def mean_decrease_accuracy(
    model,
    X,
    y,
    cv,
    scoring: Optional[str] = None,
) -> pd.DataFrame:
    """Permutation-per-feature importance across CV folds.

    For each fold: fit model on train, score on test, then shuffle each feature
    in the test set and re-score. importance = baseline - permuted.
    """
    if not _SKLEARN_OK:
        return pd.DataFrame(columns=["feature", "importance_mean", "importance_std"])

    X_df = X if isinstance(X, pd.DataFrame) else pd.DataFrame(np.asarray(X))
    y_arr = np.asarray(y)
    feature_names = list(X_df.columns)
    scoring = scoring or _infer_scoring(y_arr)
    score_fn = accuracy_score if scoring == "accuracy" else r2_score

    fold_importances: list[dict] = []
    rng = np.random.default_rng(42)

    try:
        split_iter = list(cv.split(X_df, y_arr))
    except TypeError:
        split_iter = list(cv.split(X_df))

    for train_idx, test_idx in split_iter:
        try:
            X_tr = X_df.iloc[train_idx]
            X_te = X_df.iloc[test_idx]
            y_tr = y_arr[train_idx]
            y_te = y_arr[test_idx]

            m = model
            try:
                from sklearn.base import clone
                m = clone(model)
            except Exception:
                pass
            m.fit(X_tr, y_tr)

            base_pred = m.predict(X_te)
            baseline = score_fn(y_te, base_pred)

            fold_row: dict = {}
            for col in feature_names:
                X_perm = X_te.copy()
                X_perm[col] = rng.permutation(X_perm[col].values)
                perm_pred = m.predict(X_perm)
                perm_score = score_fn(y_te, perm_pred)
                fold_row[col] = baseline - perm_score
            fold_importances.append(fold_row)
        except Exception as e:
            logger.debug("MDA fold failed: %s", e)
            continue

    if not fold_importances:
        return pd.DataFrame(
            {"feature": feature_names,
             "importance_mean": [0.0] * len(feature_names),
             "importance_std": [0.0] * len(feature_names)}
        )

    imp_df = pd.DataFrame(fold_importances)
    return pd.DataFrame({
        "feature": feature_names,
        "importance_mean": [imp_df[c].mean() for c in feature_names],
        "importance_std": [imp_df[c].std(ddof=0) for c in feature_names],
    })


def sample_weights_by_uniqueness(
    times: pd.Series,
    event_end_times: Optional[pd.Series] = None,
) -> np.ndarray:
    """Approximate LdP concurrency weights: 1 / mean concurrency over horizon.

    Uniform weights when event_end_times is None or identical to times.
    """
    try:
        n = len(times)
        if n == 0:
            return np.array([], dtype=float)
        if event_end_times is None:
            return np.ones(n, dtype=float)
        ev = event_end_times
        if isinstance(ev, pd.Series) and isinstance(times, pd.Series):
            if len(ev) == len(times) and ev.equals(times):
                return np.ones(n, dtype=float)

        t0 = pd.to_datetime(pd.Series(times).reset_index(drop=True))
        t1 = pd.to_datetime(pd.Series(event_end_times).reset_index(drop=True))
        if len(t1) != n:
            logger.warning("event_end_times length mismatch; returning uniform weights")
            return np.ones(n, dtype=float)

        # Build a per-sample "active" count: number of samples whose horizon
        # covers any part of sample i's horizon.
        starts = t0.values.astype("datetime64[ns]")
        ends = t1.values.astype("datetime64[ns]")
        weights = np.zeros(n, dtype=float)
        for i in range(n):
            si, ei = starts[i], ends[i]
            if ei < si:
                ei = si
            # Overlap with every other sample's [s,e].
            overlap = (ends >= si) & (starts <= ei)
            concurrency = max(1, int(overlap.sum()))
            weights[i] = 1.0 / concurrency
        # Normalize so mean weight == 1 (keeps loss scale comparable).
        mean_w = weights.mean() if weights.mean() > 0 else 1.0
        return weights / mean_w
    except Exception as e:
        logger.warning("sample_weights_by_uniqueness failed (%s); returning uniform", e)
        try:
            return np.ones(len(times), dtype=float)
        except Exception:
            return np.array([], dtype=float)


__all__ = ["PurgedKFold", "mean_decrease_accuracy", "sample_weights_by_uniqueness"]
