"""
Pre-entry gates for forward-test capture so tracked picks mirror quality-gated book.

Uses only fields present on normalized forward-test dicts; missing optional fields
do not fail the pick.
"""

from __future__ import annotations

from typing import Any

# Align with audit quality_gates spirit — expand as needed
BLOCKED_STRATEGIES = frozenset(
    {
        "vol_spike_backfill",
        "winner_pattern",
        "ml_crypto_predictor",
    }
)

MIN_RR = 1.2
MIN_ML_SCORE = 0.50


def _f(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def forward_pick_passes_gates(pick: dict) -> tuple[bool, str]:
    """
    pick: normalized dict with entry_price, tp_price, sl_price, direction, optional strategy/ml_score.
    """
    entry = _f(pick.get("entry_price"))
    tp = _f(pick.get("tp_price"))
    sl = _f(pick.get("sl_price"))
    direction = str(pick.get("direction") or "").upper()
    if entry <= 0 or tp <= 0 or sl <= 0:
        return False, "missing_levels"

    if direction in ("LONG", "BUY"):
        risk = entry - sl
        reward = tp - entry
    elif direction in ("SHORT", "SELL"):
        risk = sl - entry
        reward = entry - tp
    else:
        return False, "bad_direction"

    if risk <= 0 or reward <= 0:
        return False, "invalid_risk_reward_geometry"

    rr = reward / risk
    if rr < MIN_RR:
        return False, "rr_below_%.1f" % MIN_RR

    strat = str(pick.get("strategy") or "").strip()
    if strat and strat in BLOCKED_STRATEGIES:
        return False, "blocked_strategy"

    ml = pick.get("ml_score")
    if ml is not None and str(ml).strip() != "":
        if _f(ml) < MIN_ML_SCORE:
            return False, "ml_below_%.2f" % MIN_ML_SCORE

    sc = pick.get("score")
    if sc is not None and _f(sc) > 85:
        n = pick.get("strat_closed_n")
        if n is not None:
            try:
                if int(n) < 10:
                    return False, "high_score_low_sample"
            except (TypeError, ValueError):
                pass

    return True, "ok"
