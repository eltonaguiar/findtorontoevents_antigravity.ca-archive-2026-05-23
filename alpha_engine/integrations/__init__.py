"""Facade for the 11 next-phase integration modules.

Exposes each integrator singleton as a module-level attribute so callers can do:

    from alpha_engine.integrations import tsfresh, interpret, pyod
    features = tsfresh.extract_ohlcv_features(df, profile='efficient')
    ebm = interpret.fit_ebm_classifier(X, y)
    mask = pyod.regime_filter(ohlcv_df, feature_cols=['ret_1h','vol_1h'])

Each attribute returns the actual integrator instance (not the accessor), so
`.available` and all methods are reachable directly. Underlying library failures
are absorbed by the integrators themselves — attribute access never raises.

See NEXT_PHASE_INTEGRATION_STATUS.md for per-module API, plug-in recipes,
blocked-library notes, and rollback.
"""
from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any, Callable, Dict

logger = logging.getLogger(__name__)

_LAZY_ACCESSORS: Dict[str, str] = {
    "tsfresh": "alpha_engine.tsfresh_integration:get_tsfresh_integrator",
    "interpret": "alpha_engine.interpret_integration:get_interpret_integrator",
    "skforecast": "alpha_engine.skforecast_integration:get_skforecast_integrator",
    "flaml": "alpha_engine.flaml_integration:get_flaml_integrator",
    "pyod": "alpha_engine.pyod_integration:get_pyod_integrator",
    "bt": "alpha_engine.bt_integration:get_bt_integrator",
    "skfolio": "alpha_engine.skfolio_integration:get_skfolio_integrator",
    "feature_engine": "alpha_engine.feature_engine_integration:get_feature_engine_integrator",
    "imbalanced_learn": "alpha_engine.imbalanced_learn_integration:get_imbalanced_learn_integrator",
    "mlfinlab": "alpha_engine.mlfinlab_integration:get_mlfinlab_integrator",
}

_CACHE: Dict[str, Any] = {}


def _resolve(name: str) -> Any:
    """Import the accessor, call it, cache the singleton. Fail-soft."""
    if name in _CACHE:
        return _CACHE[name]
    spec = _LAZY_ACCESSORS.get(name)
    if spec is None:
        raise AttributeError(f"alpha_engine.integrations has no attribute {name!r}")
    module_path, func_name = spec.split(":")
    try:
        import importlib
        mod = importlib.import_module(module_path)
        accessor: Callable[[], Any] = getattr(mod, func_name)
        obj = accessor()
    except Exception as exc:
        logger.warning("integration %s unavailable: %s", name, exc)
        obj = SimpleNamespace(available=False, _error=str(exc))
    _CACHE[name] = obj
    return obj


def __getattr__(name: str) -> Any:
    # PEP 562 — lazy module attributes. Resolves on first access, cached after.
    return _resolve(name)


def available_integrations() -> Dict[str, bool]:
    """Return {name: .available} for all 10 integrators (forces resolution)."""
    return {name: bool(getattr(_resolve(name), "available", False)) for name in _LAZY_ACCESSORS}


def purged_kfold(n_splits: int = 5, pct_embargo: float = 0.01):
    """Convenience: return a López de Prado PurgedKFold (pure-Python, no mlfinlab dep)."""
    from alpha_engine.purged_cv_core import PurgedKFold
    return PurgedKFold(n_splits=n_splits, pct_embargo=pct_embargo)


__all__ = [
    "tsfresh", "interpret", "skforecast", "flaml", "pyod",
    "bt", "skfolio", "feature_engine", "imbalanced_learn", "mlfinlab",
    "available_integrations", "purged_kfold",
]


if __name__ == "__main__":
    print("alpha_engine.integrations facade")
    for name, ok in available_integrations().items():
        print(f"  {name:20s} {'OK' if ok else 'unavailable'}")
