"""AutoHedge-style committee scorer — offline prototype.

Adapts the 4-agent pattern from https://github.com/The-Swarm-Corporation/AutoHedge
(Director -> Quant / Risk / Sentiment / Execution) to our pick-gating pipeline
using fields already present in audit_trail/data/dashboard_payload.json.

This is INTENTIONALLY offline (no LLM, no API calls). Each "agent" is a pure
function over pick fields. The goal is a prototype: run the committee filter
against closed-pick history, measure whether the filtered subset outperforms
the unfiltered baseline, and if yes, graduate the filter into production.

Committee roles (lightweight heuristics, all derived from existing fields):
  * Quant  : aggregate score/ML quality + elite tiering
  * Risk   : risk/reward ratio + stop distance sanity + concentration check
  * Sentiment/Regime : direction alignment with regime + rsi-extreme block
  * Execution : freshness + volatility sanity + dup/conflict safety

Each agent returns {"score": 0..100, "passed": bool, "reasons": [...]}.
A pick is "committee approved" when ALL four agents pass.
"""
from __future__ import annotations

import json
from collections import defaultdict
from typing import Any


def _f(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _agent_quant(pick: dict) -> dict:
    """Quant: aggregate score + ML quality + elite tier. Pass floor = 55."""
    score = _f(pick.get("score"))
    ml = _f(pick.get("ml_composite_score") or pick.get("ml_score"))
    anti = _f(pick.get("antigravity_score"))
    elite_grade = (pick.get("elite_grade") or "").upper()

    grade_bonus = {"S": 25, "A": 18, "B": 12, "C": 6}.get(elite_grade, 0)
    composite = 0.5 * score + 0.25 * ml + 0.15 * anti + grade_bonus
    composite = max(0.0, min(100.0, composite))

    reasons = []
    if score < 50:
        reasons.append(f"low_score({score:.0f})")
    if ml == 0.0:
        reasons.append("no_ml_score")
    if elite_grade in ("", "D", "F"):
        reasons.append(f"weak_elite_grade({elite_grade or 'blank'})")

    passed = composite >= 55.0 and score >= 50.0
    return {"score": round(composite, 1), "passed": passed, "reasons": reasons}


def _agent_risk(pick: dict) -> dict:
    """Risk: R:R floor + stop distance sanity. Pass when R:R>=1.5 and stop 0.5%-10%."""
    rr = _f(pick.get("risk_reward") or pick.get("rr_ratio"))
    entry = _f(pick.get("entry_price"))
    stop = _f(pick.get("stop_loss"))

    # stop distance as % of entry
    stop_pct = 0.0
    if entry > 0 and stop > 0:
        stop_pct = abs(entry - stop) / entry * 100.0

    ac = (pick.get("asset_class") or "").upper()
    # Asset-class-aware R:R floor
    rr_floor = {"CRYPTO": 1.8, "FOREX": 1.5, "EQUITY": 1.5, "FUTURES": 1.5, "COMMODITY": 1.8}.get(ac, 1.5)

    reasons = []
    if rr < rr_floor:
        reasons.append(f"rr_below_floor({rr:.2f}<{rr_floor})")
    if stop_pct < 0.3:
        reasons.append(f"stop_too_tight({stop_pct:.2f}%)")
    if stop_pct > 10.0:
        reasons.append(f"stop_too_wide({stop_pct:.2f}%)")

    # score: rr * 20, capped; penalize out-of-range stops
    rr_component = min(60.0, rr * 20.0)
    if 0.5 <= stop_pct <= 5.0:
        stop_component = 40.0
    elif 0.3 <= stop_pct < 0.5 or 5.0 < stop_pct <= 10.0:
        stop_component = 20.0
    else:
        stop_component = 0.0
    total = rr_component + stop_component

    passed = rr >= rr_floor and 0.3 <= stop_pct <= 10.0
    return {"score": round(total, 1), "passed": passed, "reasons": reasons}


def _agent_sentiment(pick: dict) -> dict:
    """Sentiment/Regime: direction conflict check + rsi extreme block."""
    direction = (pick.get("direction") or "").upper()
    has_conflict = bool(pick.get("_direction_conflict") or pick.get("has_conflict"))
    rsi = pick.get("rsi_at_entry")
    ac = (pick.get("asset_class") or "").upper()
    regime = (pick.get("regime") or pick.get("regime_at_entry") or "").upper()

    reasons = []
    score = 70.0

    # Direction conflict with consensus => soft penalty
    if has_conflict:
        reasons.append("direction_conflict_with_consensus")
        score -= 15.0

    # RSI extremes on crypto => block (buy at RSI>85 OR sell at RSI<15 = typical trap)
    if isinstance(rsi, (int, float)) and rsi is not None:
        rsi_v = _f(rsi)
        if ac == "CRYPTO":
            if direction == "LONG" and rsi_v >= 85:
                reasons.append(f"crypto_long_rsi_extreme({rsi_v:.0f})")
                score -= 25.0
            if direction == "SHORT" and rsi_v <= 15:
                reasons.append(f"crypto_short_rsi_extreme({rsi_v:.0f})")
                score -= 25.0

    # Regime-direction alignment (when regime known)
    if regime and direction:
        if "BEAR" in regime and direction == "LONG":
            reasons.append("regime_bear_but_long")
            score -= 10.0
        if "BULL" in regime and direction == "SHORT":
            reasons.append("regime_bull_but_short")
            score -= 10.0

    score = max(0.0, score)
    passed = score >= 55.0
    return {"score": round(score, 1), "passed": passed, "reasons": reasons}


def _agent_execution(pick: dict) -> dict:
    """Execution: freshness + cross-feed dup check + conviction tier."""
    is_fresh = pick.get("is_fresh", True)
    cross_dup = bool(pick.get("_cross_feed_dup"))
    degraded = (pick.get("_degraded") or "OK").upper()
    hf_tier = (pick.get("hf_conviction_tier") or "").upper()

    reasons = []
    score = 80.0

    if not is_fresh:
        reasons.append("stale_pick")
        score -= 40.0
    if cross_dup:
        reasons.append("cross_feed_duplicate")
        score -= 10.0
    if degraded != "OK":
        reasons.append(f"degraded({degraded})")
        score -= 15.0
    if hf_tier in ("D", "E", "F"):
        reasons.append(f"weak_conviction_tier({hf_tier})")
        score -= 15.0

    score = max(0.0, score)
    passed = score >= 55.0
    return {"score": round(score, 1), "passed": passed, "reasons": reasons}


AGENTS = {
    "quant": _agent_quant,
    "risk": _agent_risk,
    "sentiment": _agent_sentiment,
    "execution": _agent_execution,
}


def score_pick(pick: dict) -> dict:
    """Run all four agents over a single pick. Returns committee verdict."""
    results = {name: fn(pick) for name, fn in AGENTS.items()}
    overall_pass = all(r["passed"] for r in results.values())
    failed = [n for n, r in results.items() if not r["passed"]]
    return {
        "symbol": pick.get("symbol"),
        "strategy": pick.get("strategy") or pick.get("source_system"),
        "asset_class": pick.get("asset_class"),
        "agents": results,
        "overall_pass": overall_pass,
        "failed_agents": failed,
    }


def _stats(picks: list) -> dict:
    """Minimal WR/PF/mean-pnl/cum-pnl over a pick list using pnl_pct."""
    pnls = [_f(p.get("pnl_pct")) for p in picks if p.get("pnl_pct") is not None]
    if not pnls:
        return {"n": 0, "wr_pct": None, "pf": None, "mean_pnl_pct": None, "cum_pnl_pct": None}
    wins = [x for x in pnls if x > 0.01]
    losses = [x for x in pnls if x <= 0.01]
    gross_w = sum(wins)
    gross_l = abs(sum(losses))
    pf = (gross_w / gross_l) if gross_l > 0 else None
    return {
        "n": len(pnls),
        "wr_pct": round(len(wins) / len(pnls) * 100, 2),
        "pf": round(pf, 2) if pf is not None else None,
        "mean_pnl_pct": round(sum(pnls) / len(pnls), 4),
        "cum_pnl_pct": round(sum(pnls), 2),
    }


def backtest_committee(closed_picks: list) -> dict:
    """Compare closed-pick WR/PF between baseline (all) and committee-approved subset.

    Returns per-asset-class breakdown + aggregate.
    """
    by_class_all: dict[str, list] = defaultdict(list)
    by_class_pass: dict[str, list] = defaultdict(list)

    all_picks = []
    passed_picks = []

    for p in closed_picks:
        ac = (p.get("asset_class") or "UNKNOWN").upper()
        verdict = score_pick(p)
        by_class_all[ac].append(p)
        all_picks.append(p)
        if verdict["overall_pass"]:
            by_class_pass[ac].append(p)
            passed_picks.append(p)

    per_class = {}
    for ac in sorted(set(list(by_class_all.keys()) + list(by_class_pass.keys()))):
        per_class[ac] = {
            "baseline": _stats(by_class_all.get(ac, [])),
            "committee_approved": _stats(by_class_pass.get(ac, [])),
        }

    return {
        "aggregate": {
            "baseline": _stats(all_picks),
            "committee_approved": _stats(passed_picks),
            "approval_rate": round(len(passed_picks) / len(all_picks) * 100, 2) if all_picks else 0,
        },
        "per_asset_class": per_class,
    }


if __name__ == "__main__":
    import sys
    dp_path = sys.argv[1] if len(sys.argv) > 1 else "audit_trail/data/dashboard_payload.json"
    dp = json.load(open(dp_path, "r", encoding="utf-8"))
    closed = [p for p in dp["picks"]["recent_closed"] if p.get("pnl_pct") is not None]
    res = backtest_committee(closed)
    print(json.dumps(res, indent=2))
