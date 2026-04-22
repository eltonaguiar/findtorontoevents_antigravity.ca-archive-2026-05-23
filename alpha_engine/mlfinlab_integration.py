"""mlfinlab-compatible shim routing through purged_cv_core (+ skfolio optional).

mlfinlab has no Python 3.14 wheel on PyPI, so this shim exposes a subset of the
mlfinlab API by delegating to our pure-Python PurgedKFold. When skfolio is
installed, CombinatorialPurgedCV is advertised as an optional backend.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Core (always expected to be present alongside this module).
try:
    from alpha_engine.purged_cv_core import (
        PurgedKFold,
        mean_decrease_accuracy,
        sample_weights_by_uniqueness,
    )
    _CORE_OK = True
except Exception:
    # Fall back to a sibling import for direct-script invocation.
    try:
        import os as _os, sys as _sys
        _here = _os.path.dirname(_os.path.abspath(__file__))
        _repo = _os.path.dirname(_here)
        if _repo not in _sys.path:
            _sys.path.insert(0, _repo)
        from alpha_engine.purged_cv_core import (  # type: ignore  # noqa: E402
            PurgedKFold,
            mean_decrease_accuracy,
            sample_weights_by_uniqueness,
        )
        _CORE_OK = True
    except Exception as _e:
        logger.warning("purged_cv_core import failed: %s", _e)
        PurgedKFold = None  # type: ignore
        mean_decrease_accuracy = None  # type: ignore
        sample_weights_by_uniqueness = None  # type: ignore
        _CORE_OK = False

# Real mlfinlab (expected to fail on Python 3.14 — kept for diagnostics only).
try:
    import mlfinlab  # type: ignore  # noqa: F401
    _MLFINLAB_PYPI_OK = True
except Exception:
    _MLFINLAB_PYPI_OK = False

# Optional: skfolio's CombinatorialPurgedCV.
try:
    from skfolio.model_selection import CombinatorialPurgedCV, WalkForward  # type: ignore  # noqa: F401
    _SKFOLIO_OK = True
except Exception as _e:
    logger.debug("skfolio not available: %s", _e)
    CombinatorialPurgedCV = None  # type: ignore
    WalkForward = None  # type: ignore
    _SKFOLIO_OK = False


class MLFinLabIntegrator:
    """mlfinlab-like facade; routes to purged_cv_core with optional skfolio."""

    def __init__(self):
        self.mlfinlab_pypi_available = _MLFINLAB_PYPI_OK
        self.core_available = _CORE_OK
        self.skfolio_available = _SKFOLIO_OK
        self.available = _CORE_OK  # usable iff our core is importable
        if _MLFINLAB_PYPI_OK:
            self.backend = "mlfinlab"
        elif _SKFOLIO_OK and _CORE_OK:
            self.backend = "skfolio+core"
        elif _CORE_OK:
            self.backend = "purged_cv_core"
        else:
            self.backend = "unavailable"

    # ---- Cross-validation ------------------------------------------------
    def purged_cross_validation(
        self,
        X,
        y,
        times: Optional[pd.Series] = None,
        n_splits: int = 5,
        pct_embargo: float = 0.01,
    ) -> Iterator[Tuple[np.ndarray, np.ndarray]]:
        """Yield (train_idx, test_idx) arrays using PurgedKFold."""
        if not _CORE_OK or PurgedKFold is None:
            logger.error("purged_cross_validation unavailable: core missing")
            return
            yield  # pragma: no cover
        pkf = PurgedKFold(n_splits=n_splits, pct_embargo=pct_embargo)
        try:
            for tr, te in pkf.split(X, y, times=times):
                yield tr, te
        except Exception as e:
            logger.error("purged_cross_validation failed: %s", e)
            return

    # ---- Feature importance ---------------------------------------------
    def calculate_feature_importance(
        self,
        model,
        X,
        y,
        times: Optional[pd.Series] = None,
        method: str = "mda",
    ) -> pd.DataFrame:
        """MDA via permutation per fold, or MDI via model.feature_importances_."""
        if not _CORE_OK:
            return pd.DataFrame(columns=["feature", "importance_mean", "importance_std"])
        X_df = X if isinstance(X, pd.DataFrame) else pd.DataFrame(np.asarray(X))
        try:
            if method.lower() == "mda":
                cv = PurgedKFold(n_splits=min(5, max(2, len(X_df) // 20 or 2)), pct_embargo=0.01)
                try:
                    # Prime cv.split with times via a thin wrapper.
                    class _CV:
                        def __init__(self, inner, t): self._i, self._t = inner, t
                        def split(self, X, y=None, groups=None):
                            return self._i.split(X, y, times=self._t)
                        def get_n_splits(self, *_a, **_k): return self._i.get_n_splits()
                    wrapped = _CV(cv, times)
                    return mean_decrease_accuracy(model, X_df, y, wrapped)
                except Exception as e:
                    logger.warning("MDA failed, falling back: %s", e)
            # MDI fallback.
            try:
                from sklearn.base import clone
                m = clone(model)
            except Exception:
                m = model
            m.fit(X_df, y)
            if hasattr(m, "feature_importances_"):
                imps = np.asarray(m.feature_importances_, dtype=float)
                return pd.DataFrame({
                    "feature": list(X_df.columns),
                    "importance_mean": imps,
                    "importance_std": np.zeros_like(imps),
                })
        except Exception as e:
            logger.error("calculate_feature_importance failed: %s", e)
        return pd.DataFrame({
            "feature": list(X_df.columns),
            "importance_mean": [0.0] * X_df.shape[1],
            "importance_std": [0.0] * X_df.shape[1],
        })

    # ---- Sample weights --------------------------------------------------
    def get_sample_weights(
        self,
        X,
        times: pd.Series,
        event_times: Optional[pd.Series] = None,
    ) -> np.ndarray:
        if not _CORE_OK or sample_weights_by_uniqueness is None:
            try:
                return np.ones(len(X), dtype=float)
            except Exception:
                return np.array([], dtype=float)
        try:
            return sample_weights_by_uniqueness(times, event_times)
        except Exception as e:
            logger.warning("get_sample_weights failed (%s); uniform", e)
            return np.ones(len(X), dtype=float)

    # ---- Overfitting guard ----------------------------------------------
    def prevent_overfitting_in_edge_calculation(
        self,
        features,
        target,
        times: pd.Series,
        model=None,
    ) -> Dict[str, Any]:
        """Run purged CV, collect fold scores, flag overfit, compute importance."""
        out: Dict[str, Any] = {
            "cv_scores": [],
            "mean_cv_score": float("nan"),
            "std_cv_score": float("nan"),
            "overfitting_detected": False,
            "feature_importance": pd.DataFrame(),
            "sample_weights": np.array([], dtype=float),
            "backend": self.backend,
        }
        if not _CORE_OK or PurgedKFold is None:
            logger.error("prevent_overfitting: core unavailable")
            return out

        X_df = features if isinstance(features, pd.DataFrame) else pd.DataFrame(np.asarray(features))
        y_arr = np.asarray(target)

        if model is None:
            try:
                from sklearn.ensemble import RandomForestClassifier
                model = RandomForestClassifier(n_estimators=100, random_state=42)
            except Exception as e:
                logger.error("default model unavailable: %s", e)
                return out

        try:
            from sklearn.base import clone
            from sklearn.metrics import accuracy_score, r2_score
        except Exception as e:
            logger.error("sklearn missing: %s", e)
            return out

        scores: list[float] = []
        is_clf = y_arr.dtype.kind in ("i", "u", "b", "O") and np.unique(y_arr).size <= 20
        score_fn = accuracy_score if is_clf else r2_score

        for tr, te in self.purged_cross_validation(X_df, y_arr, times=times, n_splits=5, pct_embargo=0.01):
            try:
                m = clone(model)
                m.fit(X_df.iloc[tr], y_arr[tr])
                pred = m.predict(X_df.iloc[te])
                scores.append(float(score_fn(y_arr[te], pred)))
            except Exception as e:
                logger.debug("fold eval failed: %s", e)

        out["cv_scores"] = scores
        if scores:
            out["mean_cv_score"] = float(np.mean(scores))
            out["std_cv_score"] = float(np.std(scores))
            out["overfitting_detected"] = bool(out["std_cv_score"] > 0.1)

        try:
            out["feature_importance"] = self.calculate_feature_importance(
                model, X_df, y_arr, times=times, method="mda"
            )
        except Exception as e:
            logger.warning("importance calc failed: %s", e)

        try:
            out["sample_weights"] = self.get_sample_weights(X_df, times, event_times=None)
        except Exception as e:
            logger.warning("weight calc failed: %s", e)

        return out


_SINGLETON: Optional[MLFinLabIntegrator] = None


def get_mlfinlab_integrator() -> MLFinLabIntegrator:
    """Return process-wide MLFinLabIntegrator singleton."""
    global _SINGLETON
    if _SINGLETON is None:
        _SINGLETON = MLFinLabIntegrator()
    return _SINGLETON


__all__ = ["MLFinLabIntegrator", "get_mlfinlab_integrator"]


if __name__ == "__main__":
    integ = get_mlfinlab_integrator()
    print(f"mlfinlab_pypi_available: {integ.mlfinlab_pypi_available}")
    print(f"skfolio_available:       {integ.skfolio_available}")
    print(f"core_available:          {integ.core_available}")
    print(f"backend:                 {integ.backend}")
