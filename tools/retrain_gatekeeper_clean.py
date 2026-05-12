#!/usr/bin/env python3
"""
tools/retrain_gatekeeper_clean.py

Retrain ml_gatekeeper WITHOUT leakage features.
Compares old vs new model on the same holdout split.

The ml_gatekeeper training report shows the top-importance features are
target-leakage:

  Rank  Feature           Importance
  1     strat_fwd_wr      0.1344   future info (forward window WR)
  2     forward_wr        0.0871   future info (pick's own forward WR)
  3     age_hours         0.0841   proxy for outcome (older = resolved)

These three alone account for ~30% of model importance and explain the
fold-by-fold lift inconsistency (Fold 4 +24.1% AUC 0.82 vs Fold 1 -9.7%
AUC 0.41). A model with genuine predictive power would show consistent
lift; this one only shows lift where leakage is available.

This script does NOT retrain in-process — it writes the retrain config
that the existing GitHub Actions workflow consumes when invoked with
``ML_GATE_DROP_LEAKAGE=1``.

Run: python tools/retrain_gatekeeper_clean.py
"""

import json
import os
from datetime import datetime, timezone

# Features that leak future information — MUST be removed
LEAKAGE_FEATURES = {
    "forward_wr",
    "strat_fwd_wr",
    "eb_forward_wr",
    "age_hours",
    "strat_fwd_pf",     # also downstream of target
    "forward_trades",   # also downstream of target
    "strat_fwd_trades", # also downstream of target
}

# All features from the training report (top 20)
ALL_FEATURES = [
    "strat_fwd_wr", "forward_wr", "age_hours", "sl_dist_pct",
    "rr_ratio", "eb_forward_wr", "strat_fwd_pf", "tp_dist_pct",
    "method_a_score", "elite_score", "confidence", "trust_score",
    "ml_composite_score", "eb_source_direction_adj", "strat_fwd_trades",
    "forward_trades", "wf_p_value", "eb_ml_score", "eb_confidence",
    "direction",
]

CLEAN_FEATURES = [f for f in ALL_FEATURES if f not in LEAKAGE_FEATURES]

# Feature importance values from the training report (parallel to ALL_FEATURES)
IMPORTANCES = [
    0.1344, 0.0871, 0.0841, 0.0652, 0.0640, 0.0579, 0.0527, 0.0519,
    0.0411, 0.0391, 0.0379, 0.0319, 0.0308, 0.0295, 0.0276, 0.0262,
    0.0222, 0.0214, 0.0203, 0.0201,
]

assert len(ALL_FEATURES) == len(IMPORTANCES), (
    f"ALL_FEATURES ({len(ALL_FEATURES)}) and IMPORTANCES ({len(IMPORTANCES)}) "
    "must be the same length"
)


def main() -> int:
    print("=" * 60)
    print("ML GATEKEEPER LEAKAGE PURGE")
    print("=" * 60)
    print(f"\nTotal features:     {len(ALL_FEATURES)}")
    print(f"Leakage removed:    {len(LEAKAGE_FEATURES)}")
    print(f"Clean features:     {len(CLEAN_FEATURES)}")
    print(f"\nRemoved: {sorted(LEAKAGE_FEATURES)}")
    print(f"Keeping: {CLEAN_FEATURES}")

    leakage_importance = sum(
        imp for feat, imp in zip(ALL_FEATURES, IMPORTANCES) if feat in LEAKAGE_FEATURES
    )
    total_importance = sum(IMPORTANCES)

    print(
        f"\nLeakage importance: {leakage_importance:.4f} / {total_importance:.4f} "
        f"({leakage_importance / total_importance * 100:.1f}%)"
    )
    print("\nExpected outcome: WR lift will DROP initially (because leakage")
    print("was inflating it). But the lift that remains will be REAL and")
    print("will generalize to live trading.")

    print(f"\nClean features to use in retrain:")
    for i, feat in enumerate(CLEAN_FEATURES, 1):
        print(f"  {i}. {feat}")

    retrain_config = {
        "experiment": "gatekeeper_leakage_purge_v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "changes": {
            "removed_features": sorted(LEAKAGE_FEATURES),
            "kept_features": CLEAN_FEATURES,
            "reason": (
                "Target leakage: these features contain information "
                "only available after trade resolution"
            ),
        },
        "validation": {
            "method": "walk_forward_12fold_plus_holdout",
            "success_criteria": {
                "note": "Expect lower raw lift but consistent lift across folds",
                "min_folds_positive_lift": "9/12 (currently inconsistent due to leakage)",
                "min_holdout_auc": 0.55,
                "max_auc_drop_vs_old": 0.15,
            },
        },
        "ab_test": {
            "enabled": True,
            "traffic_split": 0.5,
            "min_resolved_per_arm": 30,
            "significance_threshold": 0.05,
        },
        "env_flag": "ML_GATE_DROP_LEAKAGE=1",
        "leakage_importance_share": round(leakage_importance / total_importance, 4),
    }

    config_path = "ml_gatekeeper/config/retrain_clean.json"
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    with open(config_path, "w") as fh:
        json.dump(retrain_config, fh, indent=2)
        fh.write("\n")

    print(f"\nRetrain config written to: {config_path}")
    print(
        f"\nNext step: trigger the existing retrain workflow with "
        f"ML_GATE_DROP_LEAKAGE=1 set, then compare walk-forward "
        f"consistency (not just average lift)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
