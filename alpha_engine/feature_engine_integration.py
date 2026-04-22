"""feature_engine integration for alpha_engine ML pipelines.

Provides winsorization, rare-label encoding, Yeo-Johnson, correlated/constant
feature removal. Graceful fallback when feature_engine is unavailable.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, List, Optional, Tuple

import pandas as pd

logger = logging.getLogger(__name__)

try:
    from feature_engine.outliers import Winsorizer
    from feature_engine.encoding import RareLabelEncoder
    from feature_engine.transformation import YeoJohnsonTransformer
    from feature_engine.selection import DropCorrelatedFeatures, DropConstantFeatures
    _FE_AVAILABLE = True
except Exception as _exc:  # pragma: no cover - env without feature_engine
    logger.warning("feature_engine unavailable: %s", _exc)
    Winsorizer = None  # type: ignore
    RareLabelEncoder = None  # type: ignore
    YeoJohnsonTransformer = None  # type: ignore
    DropCorrelatedFeatures = None  # type: ignore
    DropConstantFeatures = None  # type: ignore
    _FE_AVAILABLE = False


def _numeric_cols(df: pd.DataFrame, variables: Optional[Iterable[str]]) -> List[str]:
    if variables is not None:
        return [v for v in variables if v in df.columns]
    return df.select_dtypes(include="number").columns.tolist()


def _categorical_cols(df: pd.DataFrame, variables: Optional[Iterable[str]]) -> List[str]:
    if variables is not None:
        return [v for v in variables if v in df.columns]
    return df.select_dtypes(include=["object", "category"]).columns.tolist()


class FeatureEngineIntegrator:
    """Thin wrapper around feature_engine transformers used by ML ranker."""

    def __init__(self) -> None:
        self.available: bool = _FE_AVAILABLE

    def winsorize_outliers(
        self,
        df: pd.DataFrame,
        variables: Optional[Iterable[str]] = None,
        capping_method: str = "iqr",
        tail: str = "both",
        fold: float = 1.5,
    ) -> Tuple[pd.DataFrame, Any]:
        """Winsorize numeric outliers; returns (df, fitted_transformer)."""
        if not self.available or df is None or df.empty:
            logger.warning("winsorize_outliers fallback: returning original df")
            return df, None
        try:
            cols = _numeric_cols(df, variables)
            if not cols:
                return df, None
            wz = Winsorizer(
                capping_method=capping_method,
                tail=tail,
                fold=fold,
                variables=cols,
                missing_values="ignore",
            )
            out = wz.fit_transform(df)
            return out, wz
        except Exception as exc:
            logger.warning("winsorize_outliers failed: %s", exc)
            return df, None

    def encode_rare_labels(
        self,
        df: pd.DataFrame,
        variables: Iterable[str],
        tol: float = 0.05,
        n_categories: int = 10,
    ) -> Tuple[pd.DataFrame, Any]:
        """Group infrequent labels into a Rare bucket; returns (df, transformer)."""
        if not self.available or df is None or df.empty:
            logger.warning("encode_rare_labels fallback: returning original df")
            return df, None
        try:
            cols = _categorical_cols(df, variables)
            if not cols:
                return df, None
            rle = RareLabelEncoder(
                tol=tol,
                n_categories=n_categories,
                variables=cols,
                missing_values="ignore",
            )
            out = rle.fit_transform(df)
            return out, rle
        except Exception as exc:
            logger.warning("encode_rare_labels failed: %s", exc)
            return df, None

    def yeojohnson_transform(
        self,
        df: pd.DataFrame,
        variables: Optional[Iterable[str]] = None,
    ) -> Tuple[pd.DataFrame, Any]:
        """Yeo-Johnson power transform for skewed numeric features."""
        if not self.available or df is None or df.empty:
            logger.warning("yeojohnson_transform fallback: returning original df")
            return df, None
        try:
            cols = _numeric_cols(df, variables)
            if not cols:
                return df, None
            yj = YeoJohnsonTransformer(variables=cols)
            out = yj.fit_transform(df)
            return out, yj
        except Exception as exc:
            logger.warning("yeojohnson_transform failed: %s", exc)
            return df, None

    def drop_correlated_features(
        self,
        df: pd.DataFrame,
        threshold: float = 0.95,
    ) -> Tuple[pd.DataFrame, List[str]]:
        """Drop highly-correlated numeric columns; returns (df, dropped_cols)."""
        if not self.available or df is None or df.empty:
            logger.warning("drop_correlated_features fallback: returning original df")
            return df, []
        try:
            numeric = df.select_dtypes(include="number").columns.tolist()
            if len(numeric) < 2:
                return df, []
            dcf = DropCorrelatedFeatures(
                variables=numeric,
                method="pearson",
                threshold=threshold,
            )
            out = dcf.fit_transform(df)
            dropped = sorted(set(numeric) - set(out.columns))
            return out, dropped
        except Exception as exc:
            logger.warning("drop_correlated_features failed: %s", exc)
            return df, []

    def drop_constant_features(
        self,
        df: pd.DataFrame,
        tol: float = 1.0,
    ) -> Tuple[pd.DataFrame, List[str]]:
        """Drop constant/quasi-constant features; returns (df, dropped_cols)."""
        if not self.available or df is None or df.empty:
            logger.warning("drop_constant_features fallback: returning original df")
            return df, []
        try:
            dcf = DropConstantFeatures(tol=tol, missing_values="ignore")
            out = dcf.fit_transform(df)
            dropped = sorted(set(df.columns) - set(out.columns))
            return out, dropped
        except Exception as exc:
            logger.warning("drop_constant_features failed: %s", exc)
            return df, []


_singleton: Optional[FeatureEngineIntegrator] = None


def get_feature_engine_integrator() -> FeatureEngineIntegrator:
    """Return process-wide FeatureEngineIntegrator singleton."""
    global _singleton
    if _singleton is None:
        _singleton = FeatureEngineIntegrator()
    return _singleton


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    integ = get_feature_engine_integrator()
    print(f"feature_engine available: {integ.available}")
