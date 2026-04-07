#!/usr/bin/env python3
"""
ML Pick Scorer — meta-model + empirical Bayes hindsight from closed audit picks.

Loads closed trades from audit_dashboard/data/dashboard_data.json when present
(picks.recent_closed) to replace static hindsight heuristics with Beta–Binomial
shrinkage toward global and strategy means.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
META_MODEL_PATH = Path(__file__).resolve().parent / "data" / "meta_model_weights.json"
DASHBOARD_DATA_PATH = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"

PROVEN_STRATS = {
    "crypto_rsi_whaleconfirmed_v1",
    "funding_momentum",
    "crypto_keltner_compression_expansion",
    "crypto_vwap_deviation_reversion_vol",
    "multi_period_rsi_confluence",
    "drawdown_recovery_rsi",
}

HIGH_POTENTIAL_CRYPTO = {"BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"}

_PRIOR_STRENGTH = 20.0


def load_meta_model():
    with open(META_MODEL_PATH, encoding="utf-8") as f:
        return json.load(f)


def _load_closed_trades_for_bayes() -> list[dict]:
    if not DASHBOARD_DATA_PATH.is_file():
        return []
    try:
        raw = json.loads(DASHBOARD_DATA_PATH.read_text(encoding="utf-8", errors="replace"))
    except (json.JSONDecodeError, OSError):
        return []
    picks = raw.get("picks") or {}
    closed = picks.get("recent_closed") or []
    return closed if isinstance(closed, list) else []


def _trade_won(t: dict) -> bool | None:
    pnl = t.get("pnl_pct")
    if pnl is not None:
        try:
            return float(pnl) > 0
        except (TypeError, ValueError):
            pass
    w = t.get("won")
    if isinstance(w, bool):
        return w
    if w is not None:
        return str(w).lower() in ("1", "true", "yes", "win")
    return None


def build_empirical_bayes_tables(closed: list[dict]) -> dict:
    """Sufficient stats for shrinkage (computed from real closes only)."""
    global_wins = 0
    global_n = 0
    by_strat: dict[str, list[bool]] = {}
    by_ss: dict[tuple[str, str, str], list[bool]] = {}

    for t in closed:
        if not isinstance(t, dict):
            continue
        sym = str(t.get("symbol") or "").strip().upper()
        strat = str(t.get("strategy") or "").strip()
        direction = str(t.get("direction") or "LONG").upper()
        won = _trade_won(t)
        if won is None:
            continue
        global_n += 1
        if won:
            global_wins += 1
        by_strat.setdefault(strat, []).append(won)
        if sym and strat:
            by_ss.setdefault((sym, strat, direction), []).append(won)

    global_wr = (global_wins / global_n) if global_n > 0 else 0.45

    strat_wr: dict[str, float] = {}
    for s, outcomes in by_strat.items():
        w = sum(1 for x in outcomes if x)
        n = len(outcomes)
        strat_wr[s] = (w + _PRIOR_STRENGTH * global_wr) / (n + _PRIOR_STRENGTH)

    ss_wr: dict[tuple[str, str, str], float] = {}
    for key, outcomes in by_ss.items():
        sym, strat, direction = key
        w = sum(1 for x in outcomes if x)
        n = len(outcomes)
        s_prior = strat_wr.get(strat, global_wr)
        ss_wr[key] = (w + _PRIOR_STRENGTH * s_prior) / (n + _PRIOR_STRENGTH)

    return {
        "global_wr": global_wr,
        "global_n": global_n,
        "strat_wr": strat_wr,
        "ss_wr": ss_wr,
        "ss_n": {k: len(v) for k, v in by_ss.items()},
    }


def empirical_bayes_win_prob(
    symbol: str,
    strategy: str,
    direction: str,
    tables: dict,
) -> tuple[float, int, bool]:
    """
    Return (win_prob_0_1, n_dir_trades, shrinkage_heavy).

    Falls back to proven-strat / symbol heuristics only when no closed data loaded.
    """
    sym = str(symbol or "").strip().upper()
    strat = str(strategy or "").strip()
    direction = str(direction or "LONG").upper()

    if not tables.get("global_n"):
        base = 0.55
        if strat in PROVEN_STRATS:
            base += 0.12
        if sym in HIGH_POTENTIAL_CRYPTO:
            base += 0.08
        return float(np.clip(base, 0.2, 0.9)), 0, True

    global_wr = float(tables["global_wr"])
    strat_wr = tables["strat_wr"].get(strat, global_wr)
    key = (sym, strat, direction)
    n_dir = int(tables["ss_n"].get(key, 0))
    ss_wr = tables["ss_wr"].get(key, strat_wr)

    if n_dir >= 5:
        final = 0.6 * ss_wr + 0.4 * strat_wr
        heavy = n_dir < 20
    else:
        final = 0.25 * ss_wr + 0.75 * strat_wr
        heavy = True

    return float(np.clip(final, 0.08, 0.95)), n_dir, heavy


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
    """Deterministic heuristic only — no random noise."""
    base = 0.6 if symbol in HIGH_POTENTIAL_CRYPTO else 0.4
    if direction == "SHORT":
        base = 1 - base
    return float(np.clip(base, 0.1, 0.95))


def enhance_pick(pick, model, bayes_tables: dict):
    features = {
        "entry_score": pick.get("score", 50),
        "comp_strategy": pick.get("strategy_score", 60),
        "comp_consensus": pick.get("consensus", 1),
    }

    meta_prob = compute_meta_win_prob(model, features)

    h_prob, n_dir, shrunk = empirical_bayes_win_prob(
        pick.get("symbol", ""),
        pick.get("strategy", ""),
        pick.get("direction", "LONG"),
        bayes_tables,
    )
    skyrocket_score = simulate_skyrocket_potential(
        pick.get("symbol", ""), pick.get("direction", "LONG")
    )

    ml_multiplier = meta_prob * h_prob * skyrocket_score * 1.1

    original_score = pick.get("score", 50)
    enhanced_score = min(100, original_score * ml_multiplier)

    pick["ml_meta_prob"] = round(float(meta_prob), 3)
    pick["hindsight_win_prob"] = round(float(h_prob), 3)
    pick["hindsight_n_trades"] = int(n_dir)
    pick["hindsight_shrinkage"] = bool(shrunk)
    pick["skyrocket_potential"] = round(float(skyrocket_score), 3)
    pick["ml_multiplier"] = round(float(ml_multiplier), 3)
    pick["enhanced_score"] = round(float(enhanced_score), 1)

    return pick


def main(input_path, output_path):
    model = load_meta_model()
    bayes_tables = build_empirical_bayes_tables(_load_closed_trades_for_bayes())

    with open(input_path, encoding="utf-8") as f:
        picks = json.load(f)

    if isinstance(picks, dict):
        picks = picks.get("picks", [])

    enhanced = [enhance_pick(dict(p), model, bayes_tables) for p in picks]
    enhanced.sort(key=lambda p: p["enhanced_score"], reverse=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(enhanced, f, indent=2)

    print("✅ Enhanced %d picks → %s" % (len(enhanced), output_path))
    print(
        "   Empirical Bayes: global_n=%d closed rows used"
        % int(bayes_tables.get("global_n") or 0)
    )


if __name__ == "__main__":
    input_file = "data/ag_top_picks.json"
    output_file = "data/ml_enhanced_ag_picks.json"
    main(input_file, output_file)
