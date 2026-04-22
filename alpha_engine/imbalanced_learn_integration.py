"""imbalanced-learn integration for alpha_engine ML ranker.

SMOTE / ADASYN / under-sampling / combined resampling helpers plus an
imblearn Pipeline factory. Used to rebalance the 52% WR target class.
"""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger(__name__)

try:
    from imblearn.over_sampling import SMOTE, ADASYN
    from imblearn.under_sampling import RandomUnderSampler
    from imblearn.combine import SMOTETomek
    from imblearn.pipeline import Pipeline as ImbPipeline
    _IMB_AVAILABLE = True
except Exception as _exc:  # pragma: no cover - env without imbalanced-learn
    logger.warning("imbalanced-learn unavailable: %s", _exc)
    SMOTE = None  # type: ignore
    ADASYN = None  # type: ignore
    RandomUnderSampler = None  # type: ignore
    SMOTETomek = None  # type: ignore
    ImbPipeline = None  # type: ignore
    _IMB_AVAILABLE = False


ArrayLike = Union[np.ndarray, "object"]


def _passthrough(X: ArrayLike, y: ArrayLike) -> Tuple[ArrayLike, ArrayLike]:
    logger.warning("imbalanced-learn fallback: returning original X, y")
    return X, y


class ImbalancedLearnIntegrator:
    """Thin wrapper around imbalanced-learn samplers used by the ranker."""

    def __init__(self) -> None:
        self.available: bool = _IMB_AVAILABLE

    def smote_oversample(
        self,
        X: ArrayLike,
        y: ArrayLike,
        sampling_strategy: Any = "auto",
        random_state: int = 42,
        k_neighbors: int = 5,
    ) -> Tuple[ArrayLike, ArrayLike]:
        """SMOTE synthetic minority oversampling; returns (X_res, y_res)."""
        if not self.available:
            return _passthrough(X, y)
        try:
            # k_neighbors must be < min class count; degrade gracefully.
            min_count = min(Counter(np.asarray(y)).values())
            k = max(1, min(int(k_neighbors), int(min_count) - 1))
            sm = SMOTE(
                sampling_strategy=sampling_strategy,
                random_state=random_state,
                k_neighbors=k,
            )
            return sm.fit_resample(X, y)
        except Exception as exc:
            logger.warning("smote_oversample failed: %s", exc)
            return _passthrough(X, y)

    def adasyn_oversample(
        self,
        X: ArrayLike,
        y: ArrayLike,
        sampling_strategy: Any = "auto",
        random_state: int = 42,
    ) -> Tuple[ArrayLike, ArrayLike]:
        """ADASYN adaptive synthetic oversampling; returns (X_res, y_res)."""
        if not self.available:
            return _passthrough(X, y)
        try:
            ada = ADASYN(
                sampling_strategy=sampling_strategy,
                random_state=random_state,
            )
            return ada.fit_resample(X, y)
        except Exception as exc:
            logger.warning("adasyn_oversample failed: %s", exc)
            return _passthrough(X, y)

    def random_undersample(
        self,
        X: ArrayLike,
        y: ArrayLike,
        sampling_strategy: Any = "auto",
        random_state: int = 42,
    ) -> Tuple[ArrayLike, ArrayLike]:
        """Random majority-class undersampling; returns (X_res, y_res)."""
        if not self.available:
            return _passthrough(X, y)
        try:
            rus = RandomUnderSampler(
                sampling_strategy=sampling_strategy,
                random_state=random_state,
            )
            return rus.fit_resample(X, y)
        except Exception as exc:
            logger.warning("random_undersample failed: %s", exc)
            return _passthrough(X, y)

    def smote_tomek(
        self,
        X: ArrayLike,
        y: ArrayLike,
        sampling_strategy: Any = "auto",
        random_state: int = 42,
    ) -> Tuple[ArrayLike, ArrayLike]:
        """Combined SMOTE + Tomek-link cleaning; returns (X_res, y_res)."""
        if not self.available:
            return _passthrough(X, y)
        try:
            st = SMOTETomek(
                sampling_strategy=sampling_strategy,
                random_state=random_state,
            )
            return st.fit_resample(X, y)
        except Exception as exc:
            logger.warning("smote_tomek failed: %s", exc)
            return _passthrough(X, y)

    def class_distribution(self, y: ArrayLike) -> Dict[str, Any]:
        """Return per-class counts plus imbalance ratio (majority/minority)."""
        try:
            counts = {str(k): int(v) for k, v in Counter(np.asarray(y)).items()}
            if not counts:
                return {"counts": {}, "ratio": 1.0, "n": 0}
            vals = list(counts.values())
            ratio = (max(vals) / min(vals)) if min(vals) > 0 else float("inf")
            return {"counts": counts, "ratio": float(ratio), "n": int(sum(vals))}
        except Exception as exc:
            logger.warning("class_distribution failed: %s", exc)
            return {"counts": {}, "ratio": 1.0, "n": 0}

    def balanced_pipeline(self, estimator: Any, sampler: str = "smote") -> Any:
        """Build imblearn Pipeline(sampler -> estimator). Returns estimator on fallback."""
        if not self.available:
            logger.warning("balanced_pipeline fallback: returning bare estimator")
            return estimator
        try:
            key = (sampler or "smote").lower()
            mapping = {
                "smote": ("smote", SMOTE(random_state=42)),
                "adasyn": ("adasyn", ADASYN(random_state=42)),
                "under": ("under", RandomUnderSampler(random_state=42)),
                "smote_tomek": ("smote_tomek", SMOTETomek(random_state=42)),
            }
            if key not in mapping:
                logger.warning("unknown sampler %r; defaulting to smote", sampler)
                key = "smote"
            step_name, step_obj = mapping[key]
            return ImbPipeline(steps=[(step_name, step_obj), ("estimator", estimator)])
        except Exception as exc:
            logger.warning("balanced_pipeline failed: %s", exc)
            return estimator


_singleton: Optional[ImbalancedLearnIntegrator] = None


def get_imbalanced_learn_integrator() -> ImbalancedLearnIntegrator:
    """Return process-wide ImbalancedLearnIntegrator singleton."""
    global _singleton
    if _singleton is None:
        _singleton = ImbalancedLearnIntegrator()
    return _singleton


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    integ = get_imbalanced_learn_integrator()
    print(f"imbalanced-learn available: {integ.available}")
