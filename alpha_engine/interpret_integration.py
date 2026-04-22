"""Interpret (EBM) glass-box integration for alpha_engine.

Provides a singleton `InterpretIntegrator` that wraps InterpretML's
ExplainableBoosting models plus SHAP fallbacks, so that `ml_ranker.py`
and `edge_analysis.py` can swap opaque scorers for interpretable ones.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---- graceful optional imports -------------------------------------------
try:
    from interpret.glassbox import (
        ExplainableBoostingClassifier,
        ExplainableBoostingRegressor,
    )
    _EBM_AVAILABLE = True
except Exception as _ebm_err:  # pragma: no cover - environment dependent
    ExplainableBoostingClassifier = None  # type: ignore[assignment]
    ExplainableBoostingRegressor = None  # type: ignore[assignment]
    _EBM_AVAILABLE = False
    logger.warning("interpret EBM unavailable: %s", _ebm_err)

try:
    import shap  # type: ignore
    _SHAP_AVAILABLE = True
except Exception as _shap_err:  # pragma: no cover - environment dependent
    shap = None  # type: ignore[assignment]
    _SHAP_AVAILABLE = False
    logger.warning("shap unavailable: %s", _shap_err)


def _to_dataframe(X: Any, feature_names: Optional[Iterable[str]]) -> pd.DataFrame:
    """Coerce X into a DataFrame with stable column names."""
    if isinstance(X, pd.DataFrame):
        return X if feature_names is None else X.rename(
            columns=dict(zip(X.columns, list(feature_names)))
        )
    arr = np.asarray(X)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    cols: List[str]
    if feature_names is not None:
        cols = list(feature_names)
    else:
        cols = [f"f{i}" for i in range(arr.shape[1])]
    return pd.DataFrame(arr, columns=cols)


class InterpretIntegrator:
    """Thin, defensive wrapper around EBMs and SHAP.

    Every method returns a safe empty value instead of raising when the
    underlying library is missing, so callers can stay branch-free.
    """

    def __init__(self) -> None:
        self.available: bool = _EBM_AVAILABLE
        self.shap_available: bool = _SHAP_AVAILABLE
        if not self.available:
            logger.info("InterpretIntegrator initialized without EBM support")

    # ---- fit ------------------------------------------------------------
    def fit_ebm_classifier(
        self,
        X: Any,
        y: Any,
        feature_names: Optional[Iterable[str]] = None,
        interactions: int = 10,
        random_state: int = 42,
    ):
        """Train an ExplainableBoostingClassifier; return None on failure."""
        if not self.available or ExplainableBoostingClassifier is None:
            logger.warning("EBM classifier requested but interpret is unavailable")
            return None
        df = _to_dataframe(X, feature_names)
        try:
            model = ExplainableBoostingClassifier(
                interactions=interactions,
                random_state=random_state,
                feature_names=list(df.columns),
            )
            model.fit(df, np.asarray(y))
            return model
        except Exception as exc:
            logger.exception("fit_ebm_classifier failed: %s", exc)
            return None

    def fit_ebm_regressor(
        self,
        X: Any,
        y: Any,
        feature_names: Optional[Iterable[str]] = None,
        interactions: int = 10,
        random_state: int = 42,
    ):
        """Train an ExplainableBoostingRegressor; return None on failure."""
        if not self.available or ExplainableBoostingRegressor is None:
            logger.warning("EBM regressor requested but interpret is unavailable")
            return None
        df = _to_dataframe(X, feature_names)
        try:
            model = ExplainableBoostingRegressor(
                interactions=interactions,
                random_state=random_state,
                feature_names=list(df.columns),
            )
            model.fit(df, np.asarray(y))
            return model
        except Exception as exc:
            logger.exception("fit_ebm_regressor failed: %s", exc)
            return None

    # ---- global importance ---------------------------------------------
    def global_importance(self, ebm: Any) -> pd.DataFrame:
        """Return term importances as a descending DataFrame."""
        empty = pd.DataFrame(columns=["feature", "importance"])
        if ebm is None:
            return empty
        importances: Optional[np.ndarray] = None
        names: Optional[List[str]] = None
        try:
            if hasattr(ebm, "term_importances"):
                importances = np.asarray(ebm.term_importances())
                if hasattr(ebm, "term_names_"):
                    names = list(ebm.term_names_)
                elif hasattr(ebm, "feature_names_in_"):
                    names = list(ebm.feature_names_in_)
            elif hasattr(ebm, "feature_importances_"):
                importances = np.asarray(ebm.feature_importances_)
                if hasattr(ebm, "feature_names_in_"):
                    names = list(ebm.feature_names_in_)
        except Exception as exc:
            logger.warning("global_importance extraction failed: %s", exc)
            return empty
        if importances is None or len(importances) == 0:
            return empty
        if names is None or len(names) != len(importances):
            names = [f"f{i}" for i in range(len(importances))]
        out = pd.DataFrame({"feature": names, "importance": importances})
        return out.sort_values("importance", ascending=False).reset_index(drop=True)

    # ---- local explanation ---------------------------------------------
    def explain_local(self, ebm: Any, X_row: Any) -> dict:
        """Return per-feature contributions for a single row."""
        blank = {"feature": [], "contribution": []}
        if ebm is None or not hasattr(ebm, "explain_local"):
            return blank
        row_df = _to_dataframe(X_row, getattr(ebm, "feature_names_in_", None))
        if len(row_df) > 1:
            row_df = row_df.iloc[[0]]
        try:
            expl = ebm.explain_local(row_df)
            data = expl.data(0) if hasattr(expl, "data") else None
            if not data:
                return blank
            names = list(data.get("names", []))
            scores = list(data.get("scores", []))
            return {"feature": names, "contribution": scores}
        except Exception as exc:
            logger.warning("explain_local failed: %s", exc)
            return blank

    # ---- shap fallback --------------------------------------------------
    def shap_importance(
        self, model: Any, X: Any, max_samples: int = 500
    ) -> pd.DataFrame:
        """Mean absolute SHAP values per feature, descending."""
        empty = pd.DataFrame(columns=["feature", "importance"])
        if not self.shap_available or shap is None or model is None:
            return empty
        df = _to_dataframe(X, getattr(model, "feature_names_in_", None))
        if len(df) > max_samples:
            df = df.sample(n=max_samples, random_state=0).reset_index(drop=True)
        shap_values = None
        try:
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(df)
        except Exception as tree_err:
            logger.info("TreeExplainer failed (%s); falling back to Explainer", tree_err)
            try:
                explainer = shap.Explainer(model, df)
                shap_values = explainer(df).values
            except Exception as exc:
                logger.warning("shap fallback failed: %s", exc)
                return empty
        try:
            arr = np.asarray(shap_values)
            if arr.ndim == 3:  # multiclass: (classes, rows, features) or (rows, features, classes)
                arr = np.mean(np.abs(arr), axis=tuple(range(arr.ndim - 1)))
            else:
                arr = np.mean(np.abs(arr), axis=0)
            if arr.ndim > 1:
                arr = arr.flatten()
            out = pd.DataFrame({"feature": list(df.columns), "importance": arr[: len(df.columns)]})
            return out.sort_values("importance", ascending=False).reset_index(drop=True)
        except Exception as exc:
            logger.warning("shap aggregation failed: %s", exc)
            return empty


# ---- singleton ------------------------------------------------------------
_INSTANCE: Optional[InterpretIntegrator] = None


def get_interpret_integrator() -> InterpretIntegrator:
    """Return the process-wide InterpretIntegrator singleton."""
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = InterpretIntegrator()
    return _INSTANCE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    integ = get_interpret_integrator()
    print(f"InterpretIntegrator available: {integ.available}")
    print(f"SHAP available: {integ.shap_available}")
    print("Public methods:")
    for name in (
        "fit_ebm_classifier",
        "fit_ebm_regressor",
        "global_importance",
        "explain_local",
        "shap_importance",
    ):
        print(f"  - {name}")
