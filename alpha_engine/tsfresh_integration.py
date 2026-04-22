"""tsfresh feature extraction integrator for the alpha_engine pipeline."""

from __future__ import annotations

import logging
from threading import Lock
from typing import Iterable, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

try:
    from tsfresh import extract_features
    from tsfresh.feature_extraction import (
        ComprehensiveFCParameters,
        EfficientFCParameters,
        MinimalFCParameters,
    )
    from tsfresh.feature_selection.relevance import calculate_relevance_table
    from tsfresh.utilities.dataframe_functions import impute as _tsfresh_impute

    _TSFRESH_OK = True
    _TSFRESH_IMPORT_ERR: Optional[BaseException] = None
except Exception as _exc:  # pragma: no cover - depends on env
    extract_features = None  # type: ignore[assignment]
    ComprehensiveFCParameters = None  # type: ignore[assignment]
    EfficientFCParameters = None  # type: ignore[assignment]
    MinimalFCParameters = None  # type: ignore[assignment]
    calculate_relevance_table = None  # type: ignore[assignment]
    _tsfresh_impute = None  # type: ignore[assignment]
    _TSFRESH_OK = False
    _TSFRESH_IMPORT_ERR = _exc


_SUPPORTED_PROFILES = ("minimal", "efficient", "comprehensive")


class TsfreshIntegrator:
    """Thin wrapper around tsfresh with graceful fallback."""

    def __init__(self) -> None:
        self.available: bool = _TSFRESH_OK
        if not self.available:
            logger.warning(
                "tsfresh unavailable (%s); TsfreshIntegrator will no-op.",
                _TSFRESH_IMPORT_ERR,
            )

    @staticmethod
    def supported_profiles() -> tuple[str, ...]:
        """Return the profile keys accepted by extract_ohlcv_features."""
        return _SUPPORTED_PROFILES

    def _resolve_profile(self, profile: str):
        """Map a profile string to a tsfresh FCParameters instance."""
        key = (profile or "efficient").strip().lower()
        if key == "minimal":
            return MinimalFCParameters()
        if key == "comprehensive":
            return ComprehensiveFCParameters()
        if key == "efficient":
            return EfficientFCParameters()
        logger.warning("Unknown tsfresh profile '%s'; falling back to efficient.", profile)
        return EfficientFCParameters()

    @staticmethod
    def _auto_value_cols(
        df: pd.DataFrame, id_col: str, time_col: str
    ) -> list[str]:
        """Pick numeric columns excluding id/time."""
        out: list[str] = []
        for col in df.columns:
            if col in (id_col, time_col):
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                out.append(col)
        return out

    def extract_ohlcv_features(
        self,
        df: pd.DataFrame,
        id_col: str = "symbol",
        time_col: str = "timestamp",
        value_cols: Optional[Iterable[str]] = None,
        profile: str = "efficient",
    ) -> pd.DataFrame:
        """Extract wide tsfresh features from a long-format OHLCV frame."""
        if not self.available:
            logger.warning("tsfresh not available; returning empty feature frame.")
            return pd.DataFrame()
        if df is None or df.empty:
            logger.warning("extract_ohlcv_features: empty input frame.")
            return pd.DataFrame()
        if id_col not in df.columns or time_col not in df.columns:
            logger.error(
                "extract_ohlcv_features: missing id_col=%s or time_col=%s.",
                id_col,
                time_col,
            )
            return pd.DataFrame()

        cols = list(value_cols) if value_cols is not None else self._auto_value_cols(
            df, id_col, time_col
        )
        if not cols:
            logger.warning("extract_ohlcv_features: no numeric value columns detected.")
            return pd.DataFrame()

        keep = [id_col, time_col, *cols]
        sub = df[keep].copy()
        sub = sub.replace([np.inf, -np.inf], np.nan).dropna(subset=[id_col, time_col])
        if sub.empty:
            logger.warning("extract_ohlcv_features: frame empty after cleaning.")
            return pd.DataFrame()

        fc_params = self._resolve_profile(profile)
        try:
            feats = extract_features(
                sub,
                column_id=id_col,
                column_sort=time_col,
                default_fc_parameters=fc_params,
                disable_progressbar=True,
                n_jobs=0,
            )
        except Exception as exc:
            logger.exception("tsfresh extract_features failed: %s", exc)
            return pd.DataFrame()

        try:
            _tsfresh_impute(feats)
        except Exception as exc:
            logger.warning("tsfresh impute failed (%s); continuing with raw feats.", exc)
        return feats

    def select_relevant(
        self,
        feature_df: pd.DataFrame,
        target_series: pd.Series,
        fdr_level: float = 0.05,
    ) -> pd.DataFrame:
        """Filter features by tsfresh relevance p-value threshold."""
        if feature_df is None or feature_df.empty:
            return feature_df if feature_df is not None else pd.DataFrame()
        if not self.available or calculate_relevance_table is None:
            return feature_df
        if target_series is None or len(target_series) == 0:
            return feature_df
        try:
            aligned = feature_df.join(
                target_series.rename("__tsfresh_target__"), how="inner"
            )
            if aligned.empty:
                return feature_df
            y = aligned["__tsfresh_target__"]
            X = aligned.drop(columns=["__tsfresh_target__"])
            table = calculate_relevance_table(X, y)
            keep = table.loc[table["p_value"] < float(fdr_level), "feature"].tolist()
            if not keep:
                logger.info("select_relevant: no features below fdr_level=%s.", fdr_level)
                return feature_df.iloc[:, 0:0]
            return feature_df[keep]
        except Exception as exc:
            logger.warning("select_relevant failed (%s); returning input unchanged.", exc)
            return feature_df


_SINGLETON: Optional[TsfreshIntegrator] = None
_SINGLETON_LOCK = Lock()


def get_tsfresh_integrator() -> TsfreshIntegrator:
    """Return the process-wide TsfreshIntegrator singleton."""
    global _SINGLETON
    if _SINGLETON is None:
        with _SINGLETON_LOCK:
            if _SINGLETON is None:
                _SINGLETON = TsfreshIntegrator()
    return _SINGLETON


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    integ = get_tsfresh_integrator()
    logger.info("tsfresh available: %s", integ.available)
    logger.info("supported profiles: %s", integ.supported_profiles())
