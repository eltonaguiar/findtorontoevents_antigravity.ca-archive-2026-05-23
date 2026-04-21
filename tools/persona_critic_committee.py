"""Persona-critic committee — 5 deterministic investor personas.

Pattern harvested from `virattt/ai-hedge-fund` (56,768 ⭐, 2026's dominant
AI-hedge-fund reference). Their repo runs 17 LLM-backed persona agents
(Buffett, Munger, Taleb, Burry, Damodaran, ...). Each persona evaluates
a ticker via its own investment philosophy.

We adapt the pattern to OUR pick schema and run it WITHOUT an LLM — pure
deterministic heuristics over fields already in `dashboard_payload.json`.
Each persona returns {score, passed, reasons}; a pick passes committee
when k-of-N personas agree.

Why deterministic, not LLM
--------------------------
Cost + latency + reproducibility. Our pick dict has all the numeric
signal fields we need (score, ml_composite_score, trust_score,
confidence, risk_reward, direction, asset_class, rsi_at_entry,
direction conflicts). LLM persona agents would add cost without
beating pure heuristic filters on our shorter-horizon technical picks.

Personas implemented (trading style, not fundamental analysis — since we
don't have P/E / FCF data per pick):

  BuffettCritic     : value, trust, mean-revert bias, no-conflict
  DruckenmillerCritic: macro trend-follower, high R:R, strong convict
  MungerCritic      : anti-stupidity, requires multi-confirmations
  TalebCritic       : antifragility, demands asymmetric R:R >= 3
  BurryCritic       : contrarian/short bias in crowded LONGs

Committee mode: pass when >= threshold_k of N personas vote 'passed=True'.

Wires as a 5th+ agent onto PR #298 AutoHedge committee.
"""
from __future__ import annotations

from typing import Any


def _f(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _str(v: Any) -> str:
    return str(v) if v is not None else ""


# ==========================================================================
# Individual persona critics
# ==========================================================================


def buffett_critic(pick: dict) -> dict:
    """Warren Buffett: conservative value + trust + mean-reversion bias.

    "Be fearful when others are greedy; be greedy when others are fearful."
    Rejects: high-vol asset classes, direction conflicts, weak trust,
             crowded-consensus LONG picks.
    """
    score = 50.0
    reasons = []
    passed = True

    ac = (pick.get("asset_class") or "").upper()
    trust_score = _f(pick.get("trust_score"))
    has_conflict = bool(pick.get("_direction_conflict") or pick.get("has_conflict"))
    elite_grade = (pick.get("elite_grade") or "").upper()
    direction = (pick.get("direction") or "").upper()

    # Buffett avoids high-vol / speculative
    if ac in ("CRYPTO", "FUTURES"):
        reasons.append(f"avoids_volatile_class({ac})")
        score -= 20.0
    elif ac in ("EQUITY", "ETF", "BOND"):
        reasons.append(f"prefers_quality_class({ac})")
        score += 15.0

    # Requires high trust
    if trust_score >= 8:
        score += 15.0
    elif trust_score >= 6:
        score += 5.0
    elif trust_score < 4:
        reasons.append(f"low_trust({trust_score})")
        score -= 20.0

    # Hates direction conflicts
    if has_conflict:
        reasons.append("direction_conflict_rejected")
        score -= 30.0
        passed = False

    # Likes S/A grades (he buys quality)
    if elite_grade in ("S", "A"):
        score += 10.0
    elif elite_grade in ("C", "D", "F"):
        reasons.append(f"weak_quality({elite_grade})")
        score -= 10.0

    # Crowded LONG on commodity/crypto is when Buffett stays on sidelines
    if direction == "LONG" and ac == "CRYPTO":
        reasons.append("crypto_long_bias_avoided")
        score -= 10.0

    score = max(0.0, min(100.0, score))
    passed = passed and score >= 55.0
    return {
        "persona": "Buffett",
        "score": round(score, 1),
        "passed": passed,
        "reasons": reasons,
        "philosophy": "quality + trust + no consensus chasing",
    }


def druckenmiller_critic(pick: dict) -> dict:
    """Stanley Druckenmiller: macro trend-follower, concentrated, high-R:R.

    "When you see something, make it your own." Rejects weak trends,
    low R:R, mean-reversion setups. Loves strong directional confidence.
    """
    score = 55.0
    reasons = []
    passed = True

    confidence = _f(pick.get("confidence"))
    rr = _f(pick.get("risk_reward") or pick.get("rr_ratio"))
    strategy = (pick.get("strategy") or pick.get("source_system") or "").lower()
    ml_score = _f(pick.get("ml_composite_score") or pick.get("ml_score"))

    # R:R floor 2.5
    if rr >= 2.5:
        score += 15.0
    elif rr >= 2.0:
        score += 5.0
    else:
        reasons.append(f"rr_too_small({rr:.2f})")
        score -= 15.0

    # High confidence is a positive (Druckenmiller is a concentrated trader)
    if confidence >= 0.85:
        score += 15.0
    elif confidence < 0.65:
        reasons.append(f"weak_conviction({confidence})")
        score -= 15.0

    # Rejects mean-reversion strategies
    mean_rev_markers = ("mean_reversion", "rsi2", "bollinger_mr", "reversion",
                        "fear_greed_contrarian", "vwap_deviation")
    if any(m in strategy for m in mean_rev_markers):
        reasons.append("mean_reversion_strategy_rejected")
        score -= 20.0
        passed = False

    # Prefers trend / momentum / breakout
    trend_markers = ("momentum", "breakout", "trend", "tsmom", "macd_crossover",
                     "donchian", "ema_stack")
    if any(m in strategy for m in trend_markers):
        score += 10.0
        reasons.append("trend_following_preferred")

    # ML score helps validate the macro thesis
    if ml_score >= 60:
        score += 5.0

    score = max(0.0, min(100.0, score))
    passed = passed and score >= 55.0
    return {
        "persona": "Druckenmiller",
        "score": round(score, 1),
        "passed": passed,
        "reasons": reasons,
        "philosophy": "macro trend + high R:R + strong conviction",
    }


def munger_critic(pick: dict) -> dict:
    """Charlie Munger: anti-stupidity, requires multi-confirmations.

    "Invert, always invert." Rejects anything with even one red flag;
    requires ALL quality signals aligned.
    """
    score = 50.0
    reasons = []
    passed = True

    elite_grade = (pick.get("elite_grade") or "").upper()
    ml_score = _f(pick.get("ml_composite_score") or pick.get("ml_score"))
    anti_score = _f(pick.get("antigravity_score"))
    has_conflict = bool(pick.get("_direction_conflict") or pick.get("has_conflict"))
    is_fresh = pick.get("is_fresh", True)
    degraded = (pick.get("_degraded") or "OK").upper()

    # Elite grade must be S or A — Munger has no patience for B/C/D/F
    if elite_grade in ("S", "A"):
        score += 20.0
    else:
        reasons.append(f"weak_grade({elite_grade or 'blank'})")
        score -= 20.0
        passed = False

    # Both ML and antigravity must agree
    if ml_score >= 55 and anti_score >= 55:
        score += 15.0
        reasons.append("multi_score_aligned")
    elif ml_score < 50 or anti_score < 50:
        reasons.append(f"score_disagreement(ml={ml_score},ag={anti_score})")
        score -= 15.0

    # ANY conflict is disqualifying
    if has_conflict:
        reasons.append("conflict_rejected(invert_the_invert)")
        score -= 25.0
        passed = False

    # Staleness is stupidity
    if not is_fresh or degraded != "OK":
        reasons.append(f"quality_degraded(fresh={is_fresh},deg={degraded})")
        score -= 15.0
        passed = False

    score = max(0.0, min(100.0, score))
    passed = passed and score >= 65.0  # Munger is strictest
    return {
        "persona": "Munger",
        "score": round(score, 1),
        "passed": passed,
        "reasons": reasons,
        "philosophy": "multi-confirmation + zero tolerance for red flags",
    }


def taleb_critic(pick: dict) -> dict:
    """Nassim Taleb: antifragility, fat tails, demands asymmetric payoffs.

    "What does not kill you makes you stronger." Requires R:R >= 3
    (convex payoff), rejects overconfidence, LIKES contrarian direction.
    """
    score = 50.0
    reasons = []
    passed = True

    rr = _f(pick.get("risk_reward") or pick.get("rr_ratio"))
    confidence = _f(pick.get("confidence"))
    has_conflict = bool(pick.get("_direction_conflict"))

    # Asymmetric R:R is EVERYTHING for Taleb
    if rr >= 3.5:
        score += 25.0
        reasons.append(f"convex_payoff({rr:.2f})")
    elif rr >= 3.0:
        score += 15.0
    elif rr >= 2.0:
        score += 0.0
    else:
        reasons.append(f"no_convexity(rr={rr:.2f}<3)")
        score -= 25.0
        passed = False

    # Overconfidence is a red flag — points to hidden tail risk
    if confidence >= 0.95:
        reasons.append(f"overconfidence_warning({confidence})")
        score -= 10.0
    elif confidence >= 0.85:
        reasons.append(f"high_confidence_concern({confidence})")
        score -= 5.0

    # Direction conflict is GOOD for Taleb (anti-consensus)
    if has_conflict:
        score += 10.0
        reasons.append("contrarian_bonus")

    score = max(0.0, min(100.0, score))
    passed = passed and score >= 55.0
    return {
        "persona": "Taleb",
        "score": round(score, 1),
        "passed": passed,
        "reasons": reasons,
        "philosophy": "convex R:R + beware overconfidence + contrarian",
    }


def burry_critic(pick: dict) -> dict:
    """Michael Burry: deep-value contrarian, short the crowded trade.

    "When the facts change, I change my mind." Favors SHORT when everything
    says LONG; hunts for over-hyped asset classes to fade.
    """
    score = 50.0
    reasons = []
    passed = True

    direction = (pick.get("direction") or "").upper()
    ac = (pick.get("asset_class") or "").upper()
    confidence = _f(pick.get("confidence"))
    strategy = (pick.get("strategy") or "").lower()

    # SHORT bias on CRYPTO (Burry famously shorts bubbles)
    if direction == "SHORT" and ac == "CRYPTO":
        score += 20.0
        reasons.append("short_crypto_bubble_thesis")
    elif direction == "LONG" and ac == "CRYPTO":
        reasons.append("long_crypto_bubble_avoid")
        score -= 10.0

    # LONG on EQUITY/BOND with low confidence = value territory
    if direction == "LONG" and ac in ("EQUITY", "BOND") and confidence < 0.75:
        score += 15.0
        reasons.append("value_long_uncrowded")

    # Contrarian strategies are good
    contrarian_markers = ("contrarian", "reversal", "divergence", "fade")
    if any(m in strategy for m in contrarian_markers):
        score += 10.0
        reasons.append("contrarian_strategy")

    # Crowded LONG on consensus (high conf + no contrarian element) = sell-the-news
    if direction == "LONG" and confidence >= 0.85 and not any(m in strategy for m in contrarian_markers):
        reasons.append("crowded_long_consensus_fade")
        score -= 10.0

    score = max(0.0, min(100.0, score))
    passed = passed and score >= 55.0
    return {
        "persona": "Burry",
        "score": round(score, 1),
        "passed": passed,
        "reasons": reasons,
        "philosophy": "fade crowded trades + short bubbles + value LONG",
    }


# ==========================================================================
# Committee aggregator
# ==========================================================================


PERSONAS = {
    "Buffett": buffett_critic,
    "Druckenmiller": druckenmiller_critic,
    "Munger": munger_critic,
    "Taleb": taleb_critic,
    "Burry": burry_critic,
}


def critique_pick(pick: dict) -> dict:
    """Run ALL personas on a pick. Returns per-persona verdicts + aggregate."""
    verdicts = {name: fn(pick) for name, fn in PERSONAS.items()}
    n_passed = sum(1 for v in verdicts.values() if v["passed"])
    avg_score = sum(v["score"] for v in verdicts.values()) / len(verdicts) if verdicts else 0
    return {
        "symbol": pick.get("symbol"),
        "strategy": pick.get("strategy") or pick.get("source_system"),
        "asset_class": pick.get("asset_class"),
        "direction": pick.get("direction"),
        "verdicts": verdicts,
        "n_passed": n_passed,
        "n_total": len(verdicts),
        "avg_score": round(avg_score, 1),
        "majority_opinion": "PASS" if n_passed > len(verdicts) // 2 else "FAIL",
    }


def passes_committee(pick: dict, threshold_k: int = 3) -> dict:
    """Committee gate: pick passes when >= threshold_k of 5 personas vote pass.

    threshold_k=3 (majority)   : 3/5 — balanced gate
    threshold_k=4 (super-majority): 4/5 — conservative
    threshold_k=5 (unanimity)  : 5/5 — extreme
    """
    result = critique_pick(pick)
    gate_passed = result["n_passed"] >= threshold_k
    result["gate_threshold_k"] = threshold_k
    result["gate_passed"] = gate_passed
    return result


def backtest_committee(closed_picks: list[dict], threshold_k: int = 3) -> dict:
    """Compare baseline vs committee-approved WR/PF on a closed-pick dataset."""
    passed_pnls = []
    baseline_pnls = []
    for p in closed_picks:
        if p.get("pnl_pct") is None:
            continue
        baseline_pnls.append(_f(p["pnl_pct"]))
        verdict = passes_committee(p, threshold_k=threshold_k)
        if verdict["gate_passed"]:
            passed_pnls.append(_f(p["pnl_pct"]))

    def stats(pnls):
        if not pnls:
            return {"n": 0}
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

    return {
        "threshold_k": threshold_k,
        "baseline": stats(baseline_pnls),
        "committee_approved": stats(passed_pnls),
        "approval_rate_pct": round(len(passed_pnls) / len(baseline_pnls) * 100, 2) if baseline_pnls else 0,
    }


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Persona-critic committee on live closed picks.")
    ap.add_argument("--dashboard", default="audit_trail/data/dashboard_payload.json")
    ap.add_argument("--threshold-k", type=int, default=3)
    args = ap.parse_args()

    dp = json.load(open(args.dashboard, "r", encoding="utf-8"))
    closed = dp["picks"]["recent_closed"]
    out = backtest_committee(closed, threshold_k=args.threshold_k)

    # Also show per-class breakdown
    from collections import defaultdict
    by_class_baseline = defaultdict(list)
    by_class_passed = defaultdict(list)
    for p in closed:
        if p.get("pnl_pct") is None:
            continue
        ac = (p.get("asset_class") or "UNKNOWN").upper()
        by_class_baseline[ac].append(_f(p["pnl_pct"]))
        if passes_committee(p, threshold_k=args.threshold_k)["gate_passed"]:
            by_class_passed[ac].append(_f(p["pnl_pct"]))

    per_class = {}
    for ac in sorted(set(list(by_class_baseline.keys()) + list(by_class_passed.keys()))):
        base = by_class_baseline.get(ac, [])
        pas = by_class_passed.get(ac, [])
        per_class[ac] = {
            "baseline_n": len(base),
            "baseline_wr_pct": round(sum(1 for x in base if x > 0.01) / len(base) * 100, 2) if base else None,
            "baseline_cum_pct": round(sum(base), 2),
            "approved_n": len(pas),
            "approved_wr_pct": round(sum(1 for x in pas if x > 0.01) / len(pas) * 100, 2) if pas else None,
            "approved_cum_pct": round(sum(pas), 2),
        }
    out["per_asset_class"] = per_class
    print(json.dumps(out, indent=2))
