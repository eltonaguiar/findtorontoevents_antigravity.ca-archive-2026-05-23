"""FLAML integration for fast AutoML tuning.

Complementary to Optuna: use FLAML when the tuning budget is small
(seconds to a few minutes) and the caller wants reasonable defaults
without hand-crafted search spaces. Callers:
    - alpha_engine/threshold_overfit_validator.py
    - alpha_engine/genome_evolution_v2.py

All public methods degrade gracefully to {'error': ...} when FLAML
is unavailable or a run fails, so callers never need try/except.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_FLAML_AVAILABLE = False
_IMPORTED_SUBMODULES: list[str] = []
_IMPORT_ERROR: Optional[str] = None

try:
    from flaml import AutoML  # type: ignore
    _IMPORTED_SUBMODULES.append("flaml.AutoML")
    _FLAML_AVAILABLE = True
except Exception as _e:  # pragma: no cover - defensive
    AutoML = None  # type: ignore
    _IMPORT_ERROR = f"flaml.AutoML: {_e}"

try:
    from flaml import tune as flaml_tune  # type: ignore
    _IMPORTED_SUBMODULES.append("flaml.tune")
except Exception as _e:  # pragma: no cover
    flaml_tune = None  # type: ignore
    if _IMPORT_ERROR is None:
        _IMPORT_ERROR = f"flaml.tune: {_e}"


class FlamlIntegrator:
    """Thin wrapper around flaml.AutoML and flaml.tune.

    Instantiate via :func:`get_flaml_integrator` to reuse a single
    instance across the process.
    """

    def __init__(self) -> None:
        self.available = _FLAML_AVAILABLE
        self.imported_submodules = list(_IMPORTED_SUBMODULES)
        self.import_error = _IMPORT_ERROR
        # Quiet FLAML's own loggers so callers see only our messages.
        for name in ("flaml", "flaml.automl", "flaml.tune", "flaml.default"):
            try:
                logging.getLogger(name).setLevel(logging.WARNING)
            except Exception:
                pass
        if self.available:
            logger.debug("FlamlIntegrator ready (submodules=%s)", self.imported_submodules)
        else:
            logger.warning("FLAML unavailable: %s", self.import_error)

    # ------------------------------------------------------------------
    # AutoML helpers
    # ------------------------------------------------------------------
    def _run_automl(
        self,
        task: str,
        X: Any,
        y: Any,
        time_budget: int,
        metric: str,
        eval_method: str,
        n_splits: int,
        seed: int,
    ) -> Dict[str, Any]:
        if not self.available or AutoML is None:
            return {"error": self.import_error or "flaml not available"}
        try:
            model = AutoML()
            settings: Dict[str, Any] = {
                "time_budget": int(time_budget),
                "metric": metric,
                "task": task,
                "eval_method": eval_method,
                "seed": int(seed),
                "verbose": 0,
            }
            if eval_method == "cv":
                settings["n_splits"] = int(n_splits)
            model.fit(X_train=X, y_train=y, **settings)
            return {
                "best_estimator": getattr(model, "best_estimator", ""),
                "best_config": dict(getattr(model, "best_config", {}) or {}),
                "best_loss": float(getattr(model, "best_loss", float("nan"))),
                "model": model,
            }
        except Exception as e:
            logger.exception("FLAML AutoML (%s) failed", task)
            return {"error": f"{type(e).__name__}: {e}"}

    def autotune_classifier(self, X, y, time_budget=60, metric="roc_auc",
                            eval_method="cv", n_splits=5, seed=42) -> Dict[str, Any]:
        return self._run_automl("classification", X, y, time_budget, metric,
                                eval_method, n_splits, seed)

    def autotune_regressor(self, X, y, time_budget=60, metric="rmse",
                           eval_method="cv", n_splits=5, seed=42) -> Dict[str, Any]:
        return self._run_automl("regression", X, y, time_budget, metric,
                                eval_method, n_splits, seed)

    # ------------------------------------------------------------------
    # Single-estimator tune
    # ------------------------------------------------------------------
    def quick_tune(self, estimator, X, y, param_space: Dict[str, Any],
                   time_budget: int = 30, metric: str = "roc_auc",
                   task: str = "classification") -> Dict[str, Any]:
        """Tune a single estimator family with flaml.tune.run.

        ``estimator`` is a callable taking ``**config`` and returning an
        unfitted sklearn-compatible model, or an already-constructed
        estimator whose hyperparameters will be overridden via ``set_params``.
        """
        if not self.available or flaml_tune is None:
            return {"error": self.import_error or "flaml.tune not available"}
        try:
            from sklearn.model_selection import cross_val_score
        except Exception as e:
            return {"error": f"sklearn.model_selection unavailable: {e}"}

        scoring = metric if task == "classification" else ("neg_" + metric if not metric.startswith("neg_") else metric)

        def _trainable(config: Dict[str, Any]) -> Dict[str, float]:
            try:
                if callable(estimator) and not hasattr(estimator, "fit"):
                    est = estimator(**config)
                else:
                    est = estimator.__class__(**{**estimator.get_params(), **config})
                scores = cross_val_score(est, X, y, cv=5, scoring=scoring, n_jobs=1)
                mean = float(scores.mean())
                # flaml minimises loss; invert for score-like metrics.
                loss = -mean if task == "classification" else -mean
                return {"loss": loss, "score": mean}
            except Exception as inner:
                logger.debug("quick_tune trial failed: %s", inner)
                return {"loss": float("inf"), "score": float("-inf")}

        try:
            analysis = flaml_tune.run(
                _trainable,
                config=param_space,
                metric="loss",
                mode="min",
                time_budget_s=int(time_budget),
                verbose=0,
            )
            best_trial = analysis.best_trial
            best_config = dict(getattr(best_trial, "config", {}) or {}) if best_trial else {}
            best_loss = float(getattr(best_trial, "last_result", {}).get("loss", float("nan"))) if best_trial else float("nan")
            return {"best_config": best_config, "best_loss": best_loss, "analysis": analysis}
        except Exception as e:
            logger.exception("FLAML quick_tune failed")
            return {"error": f"{type(e).__name__}: {e}"}


_SINGLETON: Optional[FlamlIntegrator] = None


def get_flaml_integrator() -> FlamlIntegrator:
    """Return a process-wide :class:`FlamlIntegrator` singleton."""
    global _SINGLETON
    if _SINGLETON is None:
        _SINGLETON = FlamlIntegrator()
    return _SINGLETON


available = _FLAML_AVAILABLE


if __name__ == "__main__":
    integ = get_flaml_integrator()
    print(f"FLAML available: {integ.available}")
    print(f"Imported submodules: {integ.imported_submodules}")
    if integ.import_error:
        print(f"Import error: {integ.import_error}")
