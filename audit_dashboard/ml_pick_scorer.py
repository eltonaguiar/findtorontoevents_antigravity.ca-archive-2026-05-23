#!/usr/bin/env python3
"""
ML Pick Scorer — meta-model + EmpiricalBayesScorer from closed audit picks.

See audit_trail/empirical_bayes_scorer.py (aligned with Downloads/empirical_bayes_scorer.py).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from audit_trail.empirical_bayes_scorer import EmpiricalBayesScorer
META_MODEL_PATH = Path(__file__).resolve().parent / "data" / "meta_model_weights.json"
DASHBOARD_DATA_PATH = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"

HIGH_POTENTIAL_CRYPTO = {"BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"}


def load_meta_model():
    with open(META_MODEL_PATH, encoding="utf-8") as f:
        return json.load(f)


def _load_closed_trades_for_bayes():
    if not DASHBOARD_DATA_PATH.is_file():
        return []
    try:
        raw = json.loads(DASHBOARD_DATA_PATH.read_text(encoding="utf-8", errors="replace"))
    except (json.JSONDecodeError, OSError):
        return []
    picks = raw.get("picks") or {}
    closed = picks.get("recent_closed") or []
    return closed if isinstance(closed, list) else []


def compute_meta_win_prob(model, features):
    z = model["intercept"]
    for feat in model["features"]:
        raw = features.get(feat["name"], 0.0)
        std = feat["std"]
        mean = feat["mean"]
        standardized = (raw - mean) / std if std > 0 else 0
        z += feat["coef"] * standardized
    return 1 / (1 + np.exp(-z))


def simulate_skyrocket_potential(symbol, direction):
    base = 0.6 if symbol in HIGH_POTENTIAL_CRYPTO else 0.4
    if direction == "SHORT":
        base = 1 - base
    return float(np.clip(base, 0.1, 0.95))


def enhance_pick(pick, model, eb_scorer):
    features = {
        "entry_score": pick.get("score", 50),
        "comp_strategy": pick.get("strategy_score", 60),
        "comp_consensus": pick.get("consensus", 1),
    }
    meta_prob = compute_meta_win_prob(model, features)

    pick["eb_n_trades"] = 0
    if isinstance(eb_scorer, EmpiricalBayesScorer):
        eb = eb_scorer.win_prob(
            pick.get("symbol", ""),
            pick.get("strategy", ""),
            pick.get("direction", "LONG"),
            asset_class=str(pick.get("asset_class", "CRYPTO")),
        )
        h_prob = float(eb["win_prob"])
        pick["eb_tier"] = eb["tier"]
        pick["eb_n_trades"] = int(eb["n_trades"])
        pick["eb_ci_band"] = eb["confidence_band"]
        pick["hindsight_shrinkage"] = eb["shrinkage_applied"]
    else:
        h_prob = 0.55

    skyrocket_score = simulate_skyrocket_potential(
        pick.get("symbol", ""), pick.get("direction", "LONG")
    )
    ml_multiplier = meta_prob * h_prob * skyrocket_score * 1.1
    original_score = pick.get("score", 50)
    enhanced_score = min(100, float(original_score) * ml_multiplier)

    pick["ml_meta_prob"] = round(float(meta_prob), 3)
    pick["hindsight_win_prob"] = round(float(h_prob), 3)
    pick["skyrocket_potential"] = round(float(skyrocket_score), 3)
    pick["ml_multiplier"] = round(float(ml_multiplier), 3)
    pick["enhanced_score"] = round(float(enhanced_score), 1)
    pick["eb_kill_flag"] = h_prob < 0.35 and pick["eb_n_trades"] >= 10
    return pick


def main(input_path, output_path):
    model = load_meta_model()
    closed = _load_closed_trades_for_bayes()
    eb = EmpiricalBayesScorer(closed)

    with open(input_path, encoding="utf-8") as f:
        picks = json.load(f)
    if isinstance(picks, dict):
        picks = picks.get("picks", [])

    enhanced = [enhance_pick(dict(p), model, eb) for p in picks]
    enhanced.sort(key=lambda p: p["enhanced_score"], reverse=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(enhanced, f, indent=2)

    print("✅ Enhanced %d picks → %s" % (len(enhanced), output_path))
    print("   Empirical Bayes: %d closed rows loaded" % len(closed))


if __name__ == "__main__":
    input_file = "data/ag_top_picks.json"
    output_file = "data/ml_enhanced_ag_picks.json"
    main(input_file, output_file)
