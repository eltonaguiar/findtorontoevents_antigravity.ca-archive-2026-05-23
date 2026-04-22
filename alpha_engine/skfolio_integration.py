"""skfolio integration wrapper (Python 3.14 replacement for mlfinlab).

Exposes purged/combinatorial CV splitters plus MeanRisk / HRP portfolio
optimizers as a singleton with graceful fallback when skfolio is missing.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

try:
    from skfolio import RiskMeasure  # type: ignore
    from skfolio.model_selection import (  # type: ignore
        CombinatorialPurgedCV,
        WalkForward,
        cross_val_predict,
    )
    from skfolio.optimization import (  # type: ignore
        HierarchicalRiskParity,
        MeanRisk,
    )
    from skfolio.optimization.convex._mean_risk import (  # type: ignore
        ObjectiveFunction,
    )
    _SKFOLIO_AVAILABLE = True
except Exception as exc:  # pragma: no cover
    logger.warning("skfolio import failed: %s", exc)
    RiskMeasure = None  # type: ignore
    CombinatorialPurgedCV = None  # type: ignore
    WalkForward = None  # type: ignore
    cross_val_predict = None  # type: ignore
    HierarchicalRiskParity = None  # type: ignore
    MeanRisk = None  # type: ignore
    ObjectiveFunction = None  # type: ignore
    _SKFOLIO_AVAILABLE = False


_RISK_MEASURE_MAP: Dict[str, str] = {
    "variance": "VARIANCE",
    "semivariance": "SEMI_VARIANCE",
    "semi_variance": "SEMI_VARIANCE",
    "cvar": "CVAR",
    "evar": "EVAR",
    "cdar": "CDAR",
    "max_drawdown": "MAX_DRAWDOWN",
    "mad": "MEAN_ABSOLUTE_DEVIATION",
}

_OBJECTIVE_MAP: Dict[str, str] = {
    "minimize_risk": "MINIMIZE_RISK",
    "maximize_return": "MAXIMIZE_RETURN",
    "maximize_ratio": "MAXIMIZE_RATIO",
    "maximize_utility": "MAXIMIZE_UTILITY",
}


class SkfolioIntegrator:
    """Singleton wrapper for skfolio CV splitters and portfolio optimizers."""

    def __init__(self) -> None:
        self.available = _SKFOLIO_AVAILABLE

    # ----------------------------------------------------------- enum resolvers
    @staticmethod
    def _resolve_risk(name: str) -> Optional[Any]:
        if RiskMeasure is None:
            return None
        key = _RISK_MEASURE_MAP.get((name or "variance").lower(), "VARIANCE")
        return getattr(RiskMeasure, key, RiskMeasure.VARIANCE)

    @staticmethod
    def _resolve_objective(name: str) -> Optional[Any]:
        if ObjectiveFunction is None:
            return None
        key = _OBJECTIVE_MAP.get(
            (name or "maximize_ratio").lower(), "MAXIMIZE_RATIO"
        )
        return getattr(ObjectiveFunction, key, ObjectiveFunction.MAXIMIZE_RATIO)

    # ------------------------------------------------------------- CV splitters
    def purged_walk_forward_split(
        self,
        n_samples: int,
        n_folds: int = 5,
        test_size: Optional[int] = None,
        purged_size: Optional[int] = None,
        embargo_size: Optional[int] = None,
    ) -> Optional[Any]:
        """Build a skfolio WalkForward splitter sized for the sample count."""
        if not self.available:
            logger.warning("purged_walk_forward_split: skfolio unavailable")
            return None
        try:
            n_samples = int(max(2, n_samples))
            n_folds = int(max(1, n_folds))
            ts = int(test_size) if test_size else max(1, n_samples // (n_folds + 1))
            train_size = max(1, n_samples - ts * n_folds)
            kwargs: Dict[str, Any] = {
                "test_size": ts,
                "train_size": train_size,
                "purged_size": int(purged_size or 0),
            }
            return WalkForward(**kwargs)
        except Exception as exc:
            logger.warning("purged_walk_forward_split failed: %s", exc)
            return None

    def combinatorial_purged_cv(
        self,
        n_folds: int = 10,
        n_test_folds: int = 2,
        purged_size: int = 0,
        embargo_size: int = 0,
    ) -> Optional[Any]:
        """Build a skfolio CombinatorialPurgedCV for deep backtest evaluation."""
        if not self.available:
            logger.warning("combinatorial_purged_cv: skfolio unavailable")
            return None
        try:
            return CombinatorialPurgedCV(
                n_folds=int(n_folds),
                n_test_folds=int(n_test_folds),
                purged_size=int(purged_size),
                embargo_size=int(embargo_size),
            )
        except Exception as exc:
            logger.warning("combinatorial_purged_cv failed: %s", exc)
            return None

    # ----------------------------------------------------------- optimizer APIs
    def mean_risk_portfolio(
        self,
        returns_df: Any,
        risk_measure: str = "variance",
        objective: str = "maximize_ratio",
    ) -> Optional[Any]:
        """Fit a MeanRisk estimator on a returns DataFrame with given risk/obj."""
        if not self.available or returns_df is None:
            logger.warning("mean_risk_portfolio: skfolio unavailable or empty input")
            return None
        try:
            rm = self._resolve_risk(risk_measure)
            obj = self._resolve_objective(objective)
            estimator = MeanRisk(
                objective_function=obj,
                risk_measure=rm,
            )
            estimator.fit(returns_df)
            return estimator
        except Exception as exc:
            logger.warning("mean_risk_portfolio failed: %s", exc)
            return None

    def hierarchical_risk_parity(self, returns_df: Any) -> Optional[Any]:
        """Fit a HierarchicalRiskParity estimator on a returns DataFrame."""
        if not self.available or returns_df is None:
            logger.warning("hierarchical_risk_parity: skfolio unavailable or empty")
            return None
        try:
            estimator = HierarchicalRiskParity()
            estimator.fit(returns_df)
            return estimator
        except Exception as exc:
            logger.warning("hierarchical_risk_parity failed: %s", exc)
            return None

    # ----------------------------------------------------------- CV convenience
    def score_cross_validation(
        self, estimator: Any, X: Any, cv: Any
    ) -> Optional[Any]:
        """Run skfolio.cross_val_predict and return the predicted Population."""
        if not self.available or estimator is None or X is None or cv is None:
            logger.warning("score_cross_validation: missing arg or skfolio unavailable")
            return None
        try:
            return cross_val_predict(estimator, X, cv=cv)
        except Exception as exc:
            logger.warning("score_cross_validation failed: %s", exc)
            return None


_INSTANCE: Optional[SkfolioIntegrator] = None


def get_skfolio_integrator() -> SkfolioIntegrator:
    """Return the process-wide SkfolioIntegrator singleton."""
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = SkfolioIntegrator()
    return _INSTANCE


available = _SKFOLIO_AVAILABLE


if __name__ == "__main__":
    inst = get_skfolio_integrator()
    print(f"skfolio_integration available: {inst.available}")
