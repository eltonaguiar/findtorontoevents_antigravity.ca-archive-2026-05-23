"""PyOD integration for anomaly / outlier detection on market features.

Used by `alpha_engine/feature_health.py` and
`alpha_engine/non_crypto_quality_gate.py` to flag anomalous market regimes
(flash crashes, volatility explosions) so the trading system can pause or
filter picks.

Design notes:
- Singleton `PyODIntegrator` accessed via `get_pyod_integrator()`.
- Graceful import fallback: if `pyod` is missing, every method returns None
  or a falsy default. Callers must tolerate this.
- Only `logging.getLogger(__name__)` for logging.
- `regime_filter` uses FAIL-OPEN semantics: if pyod is unavailable we return
  an all-False mask so trading is NOT blocked by a missing dependency.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# --- optional pyod import -------------------------------------------------
try:
    from pyod.models.iforest import IForest  # type: ignore
    from pyod.models.lof import LOF  # type: ignore
    from pyod.models.ecod import ECOD  # type: ignore

    _PYOD_AVAILABLE = True
except Exception as exc:  # pragma: no cover - exercised only when pyod missing
    IForest = None  # type: ignore
    LOF = None  # type: ignore
    ECOD = None  # type: ignore
    _PYOD_AVAILABLE = False
    logger.warning("pyod unavailable, anomaly detection disabled: %s", exc)


def _as_array(X: Any) -> Optional[np.ndarray]:
    """Coerce input into a 2D float numpy array; return None on failure."""
    if X is None:
        return None
    try:
        if isinstance(X, pd.DataFrame):
            arr = X.to_numpy(dtype=float, copy=False)
        elif isinstance(X, pd.Series):
            arr = X.to_numpy(dtype=float, copy=False).reshape(-1, 1)
        else:
            arr = np.asarray(X, dtype=float)
        if arr.ndim == 1:
            arr = arr.reshape(-1, 1)
        if arr.size == 0:
            return None
        if not np.isfinite(arr).all():
            col_med = np.nanmedian(np.where(np.isfinite(arr), arr, np.nan), axis=0)
            col_med = np.where(np.isfinite(col_med), col_med, 0.0)
            inds = np.where(~np.isfinite(arr))
            arr = arr.copy()
            arr[inds] = np.take(col_med, inds[1])
        return arr
    except Exception as exc:
        logger.warning("failed to coerce input to array: %s", exc)
        return None


class PyODIntegrator:
    """Thin wrapper over a handful of pyod detectors with a unified API."""

    def __init__(self) -> None:
        self.available: bool = _PYOD_AVAILABLE

    # ---- fitters --------------------------------------------------------
    def fit_isolation_forest(self, X: Any, contamination: float = 0.05,
                             random_state: int = 42) -> Optional[Any]:
        if not self.available:
            return None
        arr = _as_array(X)
        if arr is None:
            return None
        try:
            model = IForest(contamination=contamination, random_state=random_state)
            model.fit(arr)
            return model
        except Exception as exc:
            logger.warning("IForest fit failed: %s", exc)
            return None

    def fit_lof(self, X: Any, contamination: float = 0.05,
                n_neighbors: int = 20) -> Optional[Any]:
        if not self.available:
            return None
        arr = _as_array(X)
        if arr is None:
            return None
        try:
            k = max(1, min(int(n_neighbors), max(1, arr.shape[0] - 1)))
            model = LOF(contamination=contamination, n_neighbors=k)
            model.fit(arr)
            return model
        except Exception as exc:
            logger.warning("LOF fit failed: %s", exc)
            return None

    def fit_ensemble(self, X: Any, contamination: float = 0.05,
                     random_state: int = 42) -> Optional[Dict[str, Any]]:
        if not self.available:
            return None
        arr = _as_array(X)
        if arr is None:
            return None
        out: Dict[str, Any] = {}
        try:
            iforest = IForest(contamination=contamination, random_state=random_state)
            iforest.fit(arr)
            out["iforest"] = iforest
        except Exception as exc:
            logger.warning("ensemble IForest fit failed: %s", exc)
        try:
            ecod = ECOD(contamination=contamination)
            ecod.fit(arr)
            out["ecod"] = ecod
        except Exception as exc:
            logger.warning("ensemble ECOD fit failed: %s", exc)
        return out or None

    # ---- scoring --------------------------------------------------------
    def score(self, model: Any, X: Any) -> Optional[Dict[str, np.ndarray]]:
        """Return {'labels': 0/1 array, 'scores': raw decision scores}."""
        if not self.available or model is None:
            return None
        arr = _as_array(X)
        if arr is None:
            return None
        try:
            labels = np.asarray(model.predict(arr), dtype=int)
            # pyod exposes decision_function (higher = more anomalous).
            if hasattr(model, "decision_function"):
                scores = np.asarray(model.decision_function(arr), dtype=float)
            else:
                scores = labels.astype(float)
            return {"labels": labels, "scores": scores}
        except Exception as exc:
            logger.warning("score failed on %s: %s", type(model).__name__, exc)
            return None

    # ---- ensemble voting -----------------------------------------------
    def is_anomalous(self, models_dict: Optional[Dict[str, Any]], X: Any,
                     agree_count: Optional[int] = None) -> Optional[np.ndarray]:
        """Boolean array: True where >= `agree_count` models flag the row."""
        if not self.available or not models_dict:
            return None
        arr = _as_array(X)
        if arr is None:
            return None
        votes = np.zeros(arr.shape[0], dtype=int)
        active = 0
        for name, m in models_dict.items():
            res = self.score(m, arr)
            if res is None:
                continue
            votes += (res["labels"] == 1).astype(int)
            active += 1
        if active == 0:
            return None
        threshold = active if agree_count is None else int(agree_count)
        threshold = max(1, min(threshold, active))
        return votes >= threshold

    # ---- convenience ----------------------------------------------------
    def regime_filter(self, ohlcv_df: pd.DataFrame, feature_cols: Sequence[str],
                      contamination: float = 0.05) -> pd.Series:
        # CRITICAL: if pyod unavailable, returns all-False (do not block
        # trading) -- fail-open semantics.
        if ohlcv_df is None or len(ohlcv_df) == 0:
            return pd.Series(dtype=bool)
        idx = ohlcv_df.index
        false_mask = pd.Series(False, index=idx)
        if not self.available:
            return false_mask
        cols: List[str] = [c for c in feature_cols if c in ohlcv_df.columns]
        if not cols:
            logger.warning("regime_filter: no feature_cols present in df")
            return false_mask
        arr = _as_array(ohlcv_df[cols])
        if arr is None:
            return false_mask
        try:
            model = ECOD(contamination=contamination)
            model.fit(arr)
            labels = np.asarray(model.predict(arr), dtype=int)
            return pd.Series(labels == 1, index=idx)
        except Exception as exc:
            logger.warning("regime_filter ECOD failed, fail-open: %s", exc)
            return false_mask


# --- singleton ------------------------------------------------------------
_singleton: Optional[PyODIntegrator] = None


def get_pyod_integrator() -> PyODIntegrator:
    global _singleton
    if _singleton is None:
        _singleton = PyODIntegrator()
    return _singleton


available = _PYOD_AVAILABLE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    integ = get_pyod_integrator()
    print("pyod available:", integ.available)
    print("exposed models: IForest, LOF, ECOD, ensemble(IForest+ECOD)")
