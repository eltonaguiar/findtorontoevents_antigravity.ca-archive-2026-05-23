#!/usr/bin/env python3
"""ALPHA_ENGINE -- Drift-aware scoring primitives.

Three salvaged concepts from the Mercury 2 / Ollama edge-monitoring
playbook, ported as runnable code (not doc).

WHAT THIS IS:
  1. detect_simple_drift(recent, historical, alpha) -> severity
     KS-test-based drift detection between two PnL distributions.
     Returns one of: "none", "monitor", "retrain", "urgent_retrain".

  2. apply_drift_conservatism(pick, severity) -> pick
     Reduces a pick's `confidence` and stamps a `position_size_multiplier`
     so downstream sizing can shrink exposure under detected drift.
     1.0x at "none"/"monitor", 0.7x at "retrain", 0.5x at "urgent_retrain".

  3. ShadowPredictor(production_fn, shadow_fn, log_path)
     Wraps two prediction functions. Returns the PRODUCTION result every
     time, but logs both side-by-side to a JSONL file so divergence
     can be analyzed offline. Lets a candidate model run alongside the
     active model for >=N predictions before promotion.

  4. format_drift_alert(severity, drifted_features=None, **extra) -> dict
     Structured alert payload with severity emoji, summary, action.
     CALLER decides where to send (Discord/Slack/log/no-op).
     Project memory: Discord channel is currently quiet, so this just
     returns the dict; wire to an actual notifier when Discord revives.

WHAT THIS IS NOT:
  - No FastAPI service, no MLflow, no deployment-controller HTTP calls,
    no Kubernetes integration. The Ollama playbook proposed those; we
    don't run that infra.
  - No Prometheus exporter. We're on GitHub Actions, not pull-based metrics.

Tested via tests/test_drift_aware_scoring.py.
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

# scipy is already a transitive dependency (used in monte_carlo, etc.).
# Fall back gracefully if it ever becomes unavailable so this module
# stays importable in minimal environments.
try:
    from scipy import stats as _scipy_stats  # type: ignore
    _HAVE_SCIPY = True
except Exception:  # pragma: no cover - scipy missing in container
    _scipy_stats = None  # type: ignore
    _HAVE_SCIPY = False


# ---------------------------------------------------------------------------
# 1. Drift detection
# ---------------------------------------------------------------------------

# Severity ladder (ordered by escalation)
SEVERITY_NONE = "none"
SEVERITY_MONITOR = "monitor"
SEVERITY_RETRAIN = "retrain"
SEVERITY_URGENT = "urgent_retrain"

_SEVERITY_RANK = {
    SEVERITY_NONE: 0,
    SEVERITY_MONITOR: 1,
    SEVERITY_RETRAIN: 2,
    SEVERITY_URGENT: 3,
}


def detect_simple_drift(
    recent: list[float],
    historical: list[float],
    *,
    monitor_ks: float = 0.10,
    retrain_ks: float = 0.20,
    urgent_ks: float = 0.30,
    min_n: int = 30,
    alpha: float = 0.05,
) -> str:
    """Return drift severity comparing recent vs historical distributions.

    Uses the two-sample Kolmogorov-Smirnov test. Severity escalates with
    the KS statistic; the p-value gates whether the observed gap is
    statistically distinguishable from sampling noise.

    Falls back to "none" when scipy is unavailable, sample sizes are below
    `min_n`, or both distributions are constant.
    """
    # Validate that inputs are numeric sequences
    if not all(isinstance(x, (int, float)) for x in recent):
        raise ValueError("All elements in 'recent' must be numeric")
    if not all(isinstance(x, (int, float)) for x in historical):
        raise ValueError("All elements in 'historical' must be numeric")
    if not _HAVE_SCIPY:
        return SEVERITY_NONE
    if len(recent) < min_n or len(historical) < min_n:
        return SEVERITY_NONE
    try:
        ks_stat, p_value = _scipy_stats.ks_2samp(recent, historical)
    except Exception:
        return SEVERITY_NONE
    # If we cannot reject the null (no detectable difference), say "none".
    if p_value > alpha:
        return SEVERITY_NONE
    if ks_stat >= urgent_ks:
        return SEVERITY_URGENT
    if ks_stat >= retrain_ks:
        return SEVERITY_RETRAIN
    if ks_stat >= monitor_ks:
        return SEVERITY_MONITOR
    return SEVERITY_NONE


def severity_at_least(observed: str, threshold: str) -> bool:
    """True if `observed` severity is at or above `threshold`."""
    return _SEVERITY_RANK.get(observed, 0) >= _SEVERITY_RANK.get(threshold, 0)


# ---------------------------------------------------------------------------
# 2. Conservative pick adjustment
# ---------------------------------------------------------------------------

# Multipliers per severity level. Caller's sizing logic applies these.
_CONFIDENCE_MULT = {
    SEVERITY_NONE: 1.0,
    SEVERITY_MONITOR: 1.0,
    SEVERITY_RETRAIN: 0.7,
    SEVERITY_URGENT: 0.5,
}

_POSITION_MULT = {
    SEVERITY_NONE: 1.0,
    SEVERITY_MONITOR: 1.0,
    SEVERITY_RETRAIN: 0.7,
    SEVERITY_URGENT: 0.5,
}


def apply_drift_conservatism(
    pick: Mapping[str, Any], severity: str
) -> dict[str, Any]:
    """Return a copy of `pick` with confidence + position_size_multiplier
    adjusted for drift severity.

    The original pick dict is NOT mutated. Always returns a new dict so
    callers can safely keep both versions side-by-side for shadow logging.

    Adds:
      - position_size_multiplier (float) -- to be consumed by sizing logic
      - drift_severity (str)
      - drift_warning (bool) -- True when severity >= "retrain"

    Modifies (in the returned copy):
      - confidence -- multiplied by per-severity factor (capped at [0,1])
    """
    out = dict(pick)
    sev = severity if severity in _SEVERITY_RANK else SEVERITY_NONE
    cmult = _CONFIDENCE_MULT[sev]
    pmult = _POSITION_MULT[sev]
    try:
        cf = float(out.get("confidence", 0.0))
    except (TypeError, ValueError):
        cf = 0.0
    out["confidence"] = max(0.0, min(1.0, cf * cmult))
    out["position_size_multiplier"] = pmult
    out["drift_severity"] = sev
    out["drift_warning"] = severity_at_least(sev, SEVERITY_RETRAIN)
    return out


# ---------------------------------------------------------------------------
# 3. Shadow predictor wrapper
# ---------------------------------------------------------------------------

@dataclass
class _ShadowEntry:
    timestamp: str
    inputs_summary: dict[str, Any]
    production: Any
    shadow: Any
    diverged: bool


class ShadowPredictor:
    """Wrap two predict-callable functions; return production, log both.

    Use case: you ship a v_next model and want to compare it against the
    current production model on real inputs for N predictions before
    deciding whether to promote. Production result is what callers see;
    the shadow result is logged but never affects decisions.

    Usage::

        sp = ShadowPredictor(prod_predict, shadow_predict,
                             log_path="alpha_engine/data/shadow_log.jsonl")
        result = sp.predict({"symbol": "BTCUSDT", ...})

    Logging is best-effort: failure to write the JSONL line is swallowed
    (noted via `last_log_error`) so a broken disk never block predictions.
    """

    def __init__(
        self,
        production_fn: Callable[..., Any],
        shadow_fn: Callable[..., Any],
        log_path: str | Path | None = None,
        diverge_key: Callable[[Any, Any], bool] | None = None,
        inputs_summary_keys: tuple[str, ...] = ("symbol", "strategy", "direction"),
        divergence_tolerance: float = 0.0,
    ):
        self.production_fn = production_fn
        self.shadow_fn = shadow_fn
        self.log_path = Path(log_path) if log_path else None
        self._diverge_key = diverge_key or self._default_diverge
        self._summary_keys = inputs_summary_keys
        self._divergence_tolerance = divergence_tolerance
        self._lock = threading.Lock()
        self.last_log_error: str | None = None
        self.calls = 0
        self.divergence_count = 0

    @staticmethod
    def _default_diverge(prod: Any, shadow: Any) -> bool:
        # Compare by repr to handle dicts/lists/numerics uniformly.
        # Caller can pass a custom callable for nuanced comparisons
        # (e.g., "diverge if abs(prod_score - shadow_score) > 5").
        return repr(prod) != repr(shadow)

    def predict(self, *args: Any, **kwargs: Any) -> Any:
        prod = self.production_fn(*args, **kwargs)
        try:
            shadow = self.shadow_fn(*args, **kwargs)
            shadow_error: str | None = None
        except Exception as e:
            shadow = None
            shadow_error = f"{type(e).__name__}: {e}"
        diverged = (
            shadow_error is None
            and self._diverge_key(prod, shadow)
        )
        if shadow_error is None and diverged:
            self.divergence_count += 1
        self.calls += 1
        if self.log_path is not None:
            self._append_log(
                args=args,
                kwargs=kwargs,
                prod=prod,
                shadow=shadow,
                shadow_error=shadow_error,
                diverged=diverged,
            )
        return prod

    def _summary(self, args: tuple[Any, ...], kwargs: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for src in (kwargs,) + tuple(a for a in args if isinstance(a, dict)):
            for k in self._summary_keys:
                if k in src and k not in out:
                    out[k] = src[k]
        return out

    def _append_log(
        self,
        *,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        prod: Any,
        shadow: Any,
        shadow_error: str | None,
        diverged: bool,
    ) -> None:
        try:
            entry: dict[str, Any] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "inputs_summary": self._summary(args, kwargs),
                "production": _safe_repr(prod),
                "shadow": _safe_repr(shadow),
                "diverged": diverged,
            }
            if shadow_error is not None:
                entry["shadow_error"] = shadow_error
            line = json.dumps(entry, default=str) + "\n"
            with self._lock:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(line)
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except OSError:
                        pass
        except Exception as e:  # pragma: no cover - defensive
            # Log the error for visibility; do not raise to avoid breaking predictions
            logger.error("Failed to append shadow log: %s", e)
            self.last_log_error = f"{type(e).__name__}: {e}"


def _safe_repr(v: Any) -> Any:
    """Return a JSON-serializable version of v, falling back to repr."""
    if v is None or isinstance(v, (str, int, float, bool, list, dict, tuple)):
        try:
            json.dumps(v, default=str)
            return v
        except Exception:
            return repr(v)
    return repr(v)


# ---------------------------------------------------------------------------
# 4. Drift alert format (no transport — caller decides destination)
# ---------------------------------------------------------------------------

_SEVERITY_EMOJI = {
    SEVERITY_NONE: "OK",
    SEVERITY_MONITOR: "[watch]",
    SEVERITY_RETRAIN: "[retrain]",
    SEVERITY_URGENT: "[URGENT]",
}

_SEVERITY_ACTION = {
    SEVERITY_NONE: "no_action",
    SEVERITY_MONITOR: "watch_next_window",
    SEVERITY_RETRAIN: "schedule_retrain",
    SEVERITY_URGENT: "halt_picks_pending_retrain",
}


def format_drift_alert(
    severity: str,
    *,
    drifted_features: list[str] | None = None,
    asset_class: str | None = None,
    summary: str | None = None,
    drift_score: float | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured alert dict ready for any notifier.

    Returned shape:
        {
          "severity": "retrain",
          "tag": "[retrain]",
          "asset_class": "CRYPTO",
          "summary": "...",
          "drifted_features": ["rsi_at_entry", "volume_ratio"],
          "drift_score": 0.23,
          "action": "schedule_retrain",
          "timestamp": "2026-04-22T01:23:45+00:00"
        }

    No HTTP calls. No Discord/Slack/PagerDuty integration. The caller
    pipes this into whatever transport is appropriate; today, that may
    be just a log line until Discord traffic resumes.
    """
    sev = severity if severity in _SEVERITY_RANK else SEVERITY_NONE
    out: dict[str, Any] = {
        "severity": sev,
        "tag": _SEVERITY_EMOJI[sev],
        "action": _SEVERITY_ACTION[sev],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if asset_class:
        out["asset_class"] = asset_class
    if summary:
        out["summary"] = summary
    elif sev != SEVERITY_NONE:
        out["summary"] = f"Drift severity {sev} detected"
    if drifted_features:
        out["drifted_features"] = list(drifted_features)
    if drift_score is not None:
        out["drift_score"] = float(drift_score)
    if extra:
        for k, v in extra.items():
            if k not in out:
                out[k] = v
    return out


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":  # pragma: no cover
    import random
    random.seed(42)
    historical = [random.gauss(0.001, 0.02) for _ in range(500)]
    # Three test windows: identical, mild shift, big shift
    cases = [
        ("identical", [random.gauss(0.001, 0.02) for _ in range(100)]),
        ("mild_shift", [random.gauss(-0.003, 0.025) for _ in range(100)]),
        ("big_shift", [random.gauss(-0.02, 0.04) for _ in range(100)]),
    ]
    for name, recent in cases:
        sev = detect_simple_drift(recent, historical)
        pick_in = {
            "symbol": "BTCUSDT",
            "strategy": "demo",
            "direction": "LONG",
            "confidence": 0.85,
        }
        pick_out = apply_drift_conservatism(pick_in, sev)
        alert = format_drift_alert(
            sev, drifted_features=["pnl_pct"], asset_class="CRYPTO"
        )
        print(f"--- {name} ---")
        print(f"  severity:      {sev}")
        print(f"  pick.conf:     {pick_in['confidence']} -> {pick_out['confidence']:.3f}")
        print(f"  pos_size_mult: {pick_out['position_size_multiplier']}")
        print(f"  alert.tag:     {alert['tag']}  action={alert['action']}")
