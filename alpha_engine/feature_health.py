"""
ALPHA_ENGINE -- Feature Health Reporter
=========================================
Analyzes feature health across closed and active picks, generates a daily
report flagging dead, stale, or mostly-zero features.

Called by:
  - ml_ranker.py: before training (gate at health_score < 0.3)
  - forward_validator.py: once per generation cycle (monitoring)

Output: data/feature_health_report.json
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_ENGINE_DIR = Path(__file__).resolve().parent
_DATA_DIR = _ENGINE_DIR / "data"
_SCHEMA_PATH = _DATA_DIR / "features_schema.json"
_REPORT_PATH = _DATA_DIR / "feature_health_report.json"
_CLOSED_PICKS_PATH = _DATA_DIR / "closed_picks.json"
_ACTIVE_PICKS_PATH = _DATA_DIR / "active_picks.json"


def _load_schema() -> dict:
    """Load the feature schema from features_schema.json."""
    if not _SCHEMA_PATH.exists():
        logger.warning("Feature schema not found at %s", _SCHEMA_PATH)
        return {}
    try:
        with open(_SCHEMA_PATH, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error("Failed to load feature schema: %s", e)
        return {}


def _load_picks(path: Path) -> list[dict]:
    """Load picks from a JSON file."""
    if not path.exists():
        return []
    try:
        with open(path, "r") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, IOError):
        return []


def _extract_ml_features(pick: dict) -> Optional[dict]:
    """Extract ml_features_at_entry from a pick, or reconstruct from top-level fields."""
    # First check for embedded ml_features_at_entry (newer picks)
    ml_feat = pick.get("ml_features_at_entry")
    if isinstance(ml_feat, dict) and ml_feat:
        return ml_feat

    # Reconstruct from top-level pick fields (older picks)
    feat = {}
    # Map pick fields to feature names where possible
    _FIELD_MAP = {
        "rsi_at_entry": "rsi_at_entry",
        "volume_ratio": "volume_ratio",
        "risk_reward": "risk_reward",
        "atr_at_entry": "atr_at_entry",
        "confidence": "confidence",
        "mfe": "mfe_pct",
        "mae": "mae_pct",
        "hold_days": "hold_duration_hours",
    }
    for pick_key, feat_key in _FIELD_MAP.items():
        val = pick.get(pick_key)
        if val is not None:
            try:
                feat[feat_key] = float(val)
            except (TypeError, ValueError):
                pass

    # Direction
    direction = (pick.get("direction") or pick.get("signal_type") or "").upper()
    if direction in ("BUY", "LONG"):
        feat["direction_encoded"] = 1.0
    elif direction in ("SELL", "SHORT"):
        feat["direction_encoded"] = -1.0

    # Category
    cat_map = {"crypto": 0, "forex": 1, "stock": 2, "penny": 3, "meme": 4}
    cat = (pick.get("category") or "").lower()
    if cat in cat_map:
        feat["category_encoded"] = float(cat_map[cat])

    # Regime
    regime_map = {"bull": 1, "neutral": 0, "bear": -1, "risk_on": 1, "risk_off": -1}
    regime = (pick.get("regime_at_entry") or pick.get("regime_encoded") or "neutral")
    if isinstance(regime, str):
        feat["regime_encoded"] = float(regime_map.get(regime.lower(), 0))
    elif isinstance(regime, (int, float)):
        feat["regime_encoded"] = float(regime)

    # SL/TP distances
    entry = float(pick.get("entry_price", 0) or 0)
    tp = float(pick.get("take_profit", 0) or 0)
    sl = float(pick.get("stop_loss", 0) or 0)
    if entry > 0:
        if sl > 0:
            feat["sl_distance_pct"] = abs(entry - sl) / entry
        if tp > 0:
            feat["tp_distance_pct"] = abs(tp - entry) / entry

    return feat if feat else None


def generate_health_report(
    closed_picks_path: Optional[str] = None,
    active_picks_path: Optional[str] = None,
) -> dict:
    """Analyze feature health across recent picks and generate report.

    Returns:
        dict with keys: generated_at, total_features, alive_features,
        dead_features, health_score, features (per-feature stats),
        recommendations.
    """
    cp_path = Path(closed_picks_path) if closed_picks_path else _CLOSED_PICKS_PATH
    ap_path = Path(active_picks_path) if active_picks_path else _ACTIVE_PICKS_PATH

    closed = _load_picks(cp_path)
    active = _load_picks(ap_path)
    all_picks = closed + active

    schema = _load_schema()
    feature_defs = schema.get("features", {})
    feature_names = list(feature_defs.keys())

    if not feature_names:
        # Fallback: use hardcoded list from MLSignalRanker
        try:
            from ml_ranker import MLSignalRanker
            feature_names = list(MLSignalRanker.FEATURES)
        except ImportError:
            feature_names = []

    if not feature_names:
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_features": 0,
            "alive_features": 0,
            "dead_features": 0,
            "health_score": 0.0,
            "features": {},
            "recommendations": ["No feature schema found — create features_schema.json"],
        }
        _save_report(report)
        return report

    # Collect per-feature values across all picks
    feature_values: dict[str, list[float]] = {name: [] for name in feature_names}

    for pick in all_picks:
        ml_feat = _extract_ml_features(pick)
        if ml_feat is None:
            continue
        for name in feature_names:
            val = ml_feat.get(name)
            if val is not None:
                try:
                    feature_values[name].append(float(val))
                except (TypeError, ValueError):
                    pass

    # Analyze each feature
    now = datetime.now(timezone.utc)
    total = len(feature_names)
    alive = 0
    dead = 0
    per_feature: dict[str, dict] = {}
    recommendations: list[str] = []

    for name in feature_names:
        values = feature_values[name]
        n_samples = len(values)
        fdef = feature_defs.get(name, {})
        is_critical = fdef.get("critical", False)

        if n_samples == 0:
            status = "no_data"
            dead += 1
            per_feature[name] = {
                "status": "no_data",
                "n_samples": 0,
                "variance": 0.0,
                "pct_zero": 1.0,
                "pct_constant": 1.0,
                "critical": is_critical,
            }
            if is_critical:
                recommendations.append(
                    f"CRITICAL: '{name}' has no data — check extraction pipeline"
                )
            else:
                recommendations.append(
                    f"'{name}' has no data — may need extraction or removal"
                )
            continue

        # Compute statistics
        mean_val = sum(values) / n_samples
        variance = sum((v - mean_val) ** 2 for v in values) / max(n_samples - 1, 1)
        n_zero = sum(1 for v in values if abs(v) < 1e-10)
        pct_zero = n_zero / n_samples
        # Check if constant (all same value)
        is_constant = variance < 1e-8
        pct_constant = 1.0 if is_constant else 0.0

        # Check staleness: last 24h of picks all identical
        is_stale = False
        if n_samples >= 5:
            last_vals = values[-min(20, n_samples):]
            if len(set(round(v, 8) for v in last_vals)) <= 1:
                is_stale = True

        # Determine status
        if is_constant:
            status = "dead_constant"
            dead += 1
        elif pct_zero > 0.80:
            status = "mostly_zero"
            dead += 1
        elif is_stale:
            status = "stale"
            # Stale features still count as alive but with a warning
            alive += 1
        else:
            status = "healthy"
            alive += 1

        per_feature[name] = {
            "status": status,
            "n_samples": n_samples,
            "mean": round(mean_val, 6),
            "variance": round(variance, 8),
            "pct_zero": round(pct_zero, 4),
            "pct_constant": round(pct_constant, 4),
            "is_stale": is_stale,
            "critical": is_critical,
        }

        # Generate recommendations
        if status == "dead_constant" and is_critical:
            recommendations.append(
                f"CRITICAL: '{name}' is constant (var={variance:.2e}) — "
                f"check data source '{fdef.get('source', 'unknown')}'"
            )
        elif status == "dead_constant":
            recommendations.append(
                f"'{name}' is constant — consider removing or fixing data source"
            )
        elif status == "mostly_zero":
            recommendations.append(
                f"'{name}' is {pct_zero:.0%} zero — extraction may be broken"
            )
        elif is_stale:
            recommendations.append(
                f"'{name}' appears stale (last {min(20, n_samples)} values identical)"
            )

    # Check for range violations
    for name in feature_names:
        fdef = feature_defs.get(name, {})
        expected_range = fdef.get("range")
        values = feature_values[name]
        if expected_range and values:
            lo, hi = expected_range
            out_of_range = sum(1 for v in values if v < lo - 0.01 or v > hi + 0.01)
            if out_of_range > 0:
                pct_oor = out_of_range / len(values)
                per_feature[name]["pct_out_of_range"] = round(pct_oor, 4)
                if pct_oor > 0.05:
                    recommendations.append(
                        f"'{name}' has {pct_oor:.0%} values outside expected range "
                        f"[{lo}, {hi}]"
                    )

    health_score = alive / total if total > 0 else 0.0

    report = {
        "generated_at": now.isoformat(),
        "total_features": total,
        "alive_features": alive,
        "dead_features": dead,
        "health_score": round(health_score, 4),
        "total_picks_analyzed": len(all_picks),
        "picks_with_features": sum(
            1 for p in all_picks if _extract_ml_features(p) is not None
        ),
        "features": per_feature,
        "recommendations": recommendations,
    }

    _save_report(report)
    return report


def validate_pick_features(
    pick: dict, schema: Optional[dict] = None
) -> tuple[bool, list[str], list[str]]:
    """Validate a single pick's ml_features_at_entry against the schema.

    Args:
        pick: A pick dict (active or closed).
        schema: Optional pre-loaded schema dict. Loaded from disk if None.

    Returns:
        (is_valid, missing_features, out_of_range_features)
        - is_valid: True if all critical features present and in range.
        - missing_features: list of feature names not found in the pick.
        - out_of_range_features: list of feature names outside expected range.
    """
    if schema is None:
        schema = _load_schema()

    feature_defs = schema.get("features", {})
    if not feature_defs:
        return True, [], []

    ml_feat = _extract_ml_features(pick)
    if ml_feat is None:
        # No features at all — all are missing
        return False, list(feature_defs.keys()), []

    missing: list[str] = []
    out_of_range: list[str] = []

    for name, fdef in feature_defs.items():
        val = ml_feat.get(name)
        if val is None:
            missing.append(name)
            continue

        try:
            fval = float(val)
        except (TypeError, ValueError):
            missing.append(name)
            continue

        expected_range = fdef.get("range")
        if expected_range:
            lo, hi = expected_range
            if fval < lo - 0.01 or fval > hi + 0.01:
                out_of_range.append(name)

    # is_valid = no critical features missing or out of range
    critical_missing = [
        name for name in missing if feature_defs.get(name, {}).get("critical", False)
    ]
    critical_oor = [
        name for name in out_of_range
        if feature_defs.get(name, {}).get("critical", False)
    ]
    is_valid = len(critical_missing) == 0 and len(critical_oor) == 0

    return is_valid, missing, out_of_range


def _save_report(report: dict) -> None:
    """Save report to data/feature_health_report.json."""
    try:
        _REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_REPORT_PATH, "w") as f:
            json.dump(report, f, indent=2)
        logger.info(
            "Feature health report saved: score=%.2f (%d/%d alive)",
            report.get("health_score", 0),
            report.get("alive_features", 0),
            report.get("total_features", 0),
        )
    except IOError as e:
        logger.error("Failed to save feature health report: %s", e)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    report = generate_health_report()
    print(f"\n=== Feature Health Report ===")
    print(f"Generated: {report['generated_at']}")
    print(f"Total features: {report['total_features']}")
    print(f"Alive: {report['alive_features']}")
    print(f"Dead: {report['dead_features']}")
    print(f"Health score: {report['health_score']:.2%}")
    print(f"Picks analyzed: {report.get('total_picks_analyzed', '?')}")
    print(f"Picks with features: {report.get('picks_with_features', '?')}")

    if report["recommendations"]:
        print(f"\nRecommendations ({len(report['recommendations'])}):")
        for rec in report["recommendations"]:
            print(f"  - {rec}")

    # Per-feature summary
    print(f"\nPer-feature status:")
    for name, stats in report.get("features", {}).items():
        status = stats.get("status", "?")
        marker = "X" if status in ("dead_constant", "mostly_zero", "no_data") else "~" if status == "stale" else "+"
        crit = " [CRITICAL]" if stats.get("critical") else ""
        print(f"  [{marker}] {name:30s} {status:15s} (n={stats.get('n_samples', 0)}, "
              f"var={stats.get('variance', 0):.6f}, %zero={stats.get('pct_zero', 0):.0%}){crit}")

    sys.exit(0 if report["health_score"] >= 0.5 else 1)
