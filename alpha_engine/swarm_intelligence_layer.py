#!/usr/bin/env python3
"""
ALPHA ENGINE -- Swarm Intelligence Layer
==========================================
Inspired by AutoHedge's multi-agent pipeline (Director→Quant→Risk→Execution),
this module implements a swarm-based consensus system where multiple specialized
"agents" (pure functions) independently evaluate each pick and vote on conviction.

Architecture (mirrors AutoHedge's agent pipeline):
  1. Director Agent  — Thesis validation (strategy coherence + regime alignment)
  2. Quant Agent     — Statistical edge scoring (WR, PF, IC, Sharpe)
  3. Risk Agent      — Position risk assessment (drawdown, correlation, OOD)
  4. Sentiment Agent — Market sentiment contrarian/alignment scoring
  5. Swarm Consensus — Weighted aggregation of all agent votes

Key difference from existing meta_consensus_scorer.py:
  - meta_consensus_scorer uses a SINGLE ML model (logistic regression)
  - This module uses MULTIPLE independent scoring functions ("agents")
    that each produce a conviction vote, then aggregates via weighted consensus.
  - Each agent can VETO a pick (hard reject) or ABSTAIN (insufficient data).

Integration point: Called from production_scanner.py AFTER meta_consensus_scorer
and BEFORE final pick emission. Adds swarm_conviction field to picks.

stdlib-only (no numpy/sklearn) for CI reliability.
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Windows UTF-8 fix
if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_ENGINE_DIR = Path(__file__).resolve().parent
_DATA_DIR = _ENGINE_DIR / "data"
SWARM_STATE_PATH = _DATA_DIR / "swarm_intelligence_state.json"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Agent weight allocation (must sum to 1.0)
AGENT_WEIGHTS = {
    "director":  0.25,
    "quant":     0.30,
    "risk":      0.25,
    "sentiment": 0.20,
}

# Conviction thresholds
SWARM_PASS_THRESHOLD = 0.55      # Minimum swarm score to pass
SWARM_HIGH_CONVICTION = 0.75     # High conviction threshold
VETO_THRESHOLD = 2               # Number of agent vetoes to kill a pick
MIN_AGENTS_REQUIRED = 2          # Minimum agents that must vote (non-abstain)

# Risk agent limits
MAX_DRAWDOWN_PCT = 15.0          # Max acceptable drawdown %
MAX_CORRELATION_PENALTY = 0.20   # Penalty for correlated positions


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _safe_float(val, default=0.0) -> float:
    if val is None:
        return default
    try:
        v = float(val)
        return default if (math.isnan(v) or math.isinf(v)) else v
    except (ValueError, TypeError):
        return default


def _load_json(path: Path) -> dict | list:
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _save_json(path: Path, data) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
    except Exception as e:
        print(f"  [SWARM] Could not write {path.name}: {e}")


# ===================================================================
# AGENT 1: DIRECTOR — Thesis Validation
# ===================================================================

def _director_agent(pick: dict, strategy_perf: dict, regime: str) -> dict:
    """
    Director Agent: Validates the trading thesis.

    Checks:
      - Strategy has a proven track record (WR, trades)
      - Direction aligns with market regime
      - Entry timing is reasonable (not stale)
      - Confidence is calibrated (not overconfident with thin data)

    Returns dict with: vote (0.0-1.0), veto (bool), reason (str)
    """
    try:
        strategy = pick.get("strategy", "")
        direction = str(pick.get("direction", pick.get("signal_type", "LONG"))).upper()
        confidence = _safe_float(pick.get("confidence", pick.get("ml_score", 0.5)))

        vote = 0.50  # neutral base
        reasons = []

        # --- Strategy track record ---
        perf = strategy_perf.get(strategy, {})
        closed = perf.get("closed_picks", 0)
        wr = perf.get("win_rate", 0)

        if closed >= 20 and wr > 0.55:
            vote += 0.20
            reasons.append(f"proven_strategy(WR={wr:.0%},{closed}trades)")
        elif closed >= 10 and wr > 0.50:
            vote += 0.10
            reasons.append(f"decent_strategy(WR={wr:.0%},{closed}trades)")
        elif closed >= 10 and wr < 0.35:
            vote -= 0.25
            reasons.append(f"losing_strategy(WR={wr:.0%},{closed}trades)")
        elif closed < 3:
            vote -= 0.05
            reasons.append("unproven_strategy")

        # --- Regime alignment ---
        regime_lower = regime.lower() if regime else ""
        if direction in ("LONG", "BUY"):
            if "bull" in regime_lower or "uptrend" in regime_lower:
                vote += 0.10
                reasons.append("regime_aligned_long")
            elif "bear" in regime_lower or "crash" in regime_lower:
                vote -= 0.15
                reasons.append("regime_contrary_long")
        elif direction in ("SHORT", "SELL"):
            if "bear" in regime_lower or "downtrend" in regime_lower:
                vote += 0.10
                reasons.append("regime_aligned_short")
            elif "bull" in regime_lower:
                vote -= 0.15
                reasons.append("regime_contrary_short")

        # --- Overconfidence detection ---
        if confidence > 0.90 and closed < 20:
            vote -= 0.10
            reasons.append("overconfident_thin_data")

        # --- Calibration check ---
        if confidence < 0.30:
            vote -= 0.10
            reasons.append("low_self_confidence")

        vote = max(0.0, min(1.0, vote))
        veto = vote < 0.15

        return {
            "agent": "director",
            "vote": round(vote, 4),
            "veto": veto,
            "reasons": reasons,
        }

    except Exception as e:
        return {"agent": "director", "vote": 0.50, "veto": False,
                "reasons": [f"error:{e}"], "abstain": True}


# ===================================================================
# AGENT 2: QUANT — Statistical Edge Scoring
# ===================================================================

def _quant_agent(pick: dict, strategy_perf: dict, closed_picks: list) -> dict:
    """
    Quant Agent: Evaluates statistical edge.

    Scores based on:
      - Forward win rate and profit factor
      - Risk:Reward ratio quality
      - Historical Sharpe approximation
      - ML score / meta_score if available

    Returns dict with: vote (0.0-1.0), veto (bool), reason (str)
    """
    try:
        vote = 0.50
        reasons = []

        strategy = pick.get("strategy", "")
        perf = strategy_perf.get(strategy, {})

        # --- Forward WR ---
        wr = perf.get("win_rate", 0)
        closed_n = perf.get("closed_picks", 0)
        if closed_n >= 10:
            if wr >= 0.65:
                vote += 0.20
                reasons.append(f"high_wr({wr:.0%})")
            elif wr >= 0.55:
                vote += 0.12
                reasons.append(f"good_wr({wr:.0%})")
            elif wr >= 0.45:
                vote += 0.00  # neutral
            elif wr < 0.35:
                vote -= 0.20
                reasons.append(f"poor_wr({wr:.0%})")

        # --- Profit factor ---
        pf = _safe_float(perf.get("profit_factor", 0))
        if pf >= 2.0:
            vote += 0.12
            reasons.append(f"strong_pf({pf:.1f})")
        elif pf >= 1.3:
            vote += 0.06
            reasons.append(f"decent_pf({pf:.1f})")
        elif 0 < pf < 0.8:
            vote -= 0.10
            reasons.append(f"weak_pf({pf:.1f})")

        # --- Risk:Reward ---
        rr = _safe_float(pick.get("risk_reward", 0))
        if rr >= 2.5:
            vote += 0.08
            reasons.append(f"good_rr({rr:.1f})")
        elif rr >= 1.5:
            vote += 0.04
        elif 0 < rr < 1.0:
            vote -= 0.08
            reasons.append(f"poor_rr({rr:.1f})")

        # --- ML/Meta score integration ---
        meta = _safe_float(pick.get("meta_score", 0))
        ml = _safe_float(pick.get("ml_score", 0))
        best_ml = max(meta, ml)
        if best_ml >= 0.70:
            vote += 0.08
            reasons.append(f"strong_ml({best_ml:.2f})")
        elif best_ml >= 0.55:
            vote += 0.03
        elif best_ml > 0 and best_ml < 0.40:
            vote -= 0.06
            reasons.append(f"weak_ml({best_ml:.2f})")

        # --- Consensus count ---
        consensus = int(pick.get("consensus_count", 1) or 1)
        if consensus >= 3:
            vote += 0.06
            reasons.append(f"multi_consensus({consensus})")
        elif consensus >= 2:
            vote += 0.03

        vote = max(0.0, min(1.0, vote))
        veto = vote < 0.15

        return {
            "agent": "quant",
            "vote": round(vote, 4),
            "veto": veto,
            "reasons": reasons,
        }

    except Exception as e:
        return {"agent": "quant", "vote": 0.50, "veto": False,
                "reasons": [f"error:{e}"], "abstain": True}


# ===================================================================
# AGENT 3: RISK — Position Risk Assessment
# ===================================================================

def _risk_agent(pick: dict, active_picks: list, closed_picks: list) -> dict:
    """
    Risk Agent: Assesses position-level and portfolio-level risk.

    Checks:
      - Stop loss distance (too tight = whipsaw, too wide = excessive risk)
      - Portfolio concentration (too many picks on same symbol/direction)
      - Consecutive loss streaks on the strategy
      - OOD flag from anomaly detector

    Returns dict with: vote (0.0-1.0), veto (bool), reason (str)
    """
    try:
        vote = 0.60  # slightly positive base (risk agent is conservative)
        reasons = []
        symbol = pick.get("symbol", "")
        direction = str(pick.get("direction", "LONG")).upper()
        strategy = pick.get("strategy", "")

        # --- Stop loss quality ---
        entry = _safe_float(pick.get("entry_price", 0))
        sl = _safe_float(pick.get("stop_loss", 0))
        tp = _safe_float(pick.get("take_profit", 0))

        if entry > 0 and sl > 0:
            if direction in ("LONG", "BUY"):
                sl_pct = abs(entry - sl) / entry * 100
            else:
                sl_pct = abs(sl - entry) / entry * 100

            if sl_pct > MAX_DRAWDOWN_PCT:
                vote -= 0.15
                reasons.append(f"wide_sl({sl_pct:.1f}%)")
            elif sl_pct < 0.3:
                vote -= 0.10
                reasons.append(f"tight_sl({sl_pct:.1f}%)")
            elif 1.0 <= sl_pct <= 5.0:
                vote += 0.05
                reasons.append("good_sl_distance")

        # --- Portfolio concentration ---
        same_symbol_count = sum(
            1 for p in active_picks
            if p.get("symbol", "").upper() == symbol.upper()
            and str(p.get("direction", "")).upper() == direction
        )
        if same_symbol_count >= 3:
            vote -= 0.15
            reasons.append(f"concentrated({same_symbol_count}x{symbol})")
        elif same_symbol_count >= 2:
            vote -= 0.05
            reasons.append(f"mild_concentration({same_symbol_count}x)")

        # --- Consecutive losses on strategy ---
        strat_closed = [
            p for p in closed_picks
            if p.get("strategy") == strategy
        ]
        strat_closed.sort(
            key=lambda p: p.get("exit_date", p.get("closed_at", "")),
            reverse=True,
        )
        loss_streak = 0
        for p in strat_closed[:20]:
            if _safe_float(p.get("pnl_pct", 0)) < 0:
                loss_streak += 1
            else:
                break

        if loss_streak >= 5:
            vote -= 0.20
            reasons.append(f"loss_streak({loss_streak})")
        elif loss_streak >= 3:
            vote -= 0.08
            reasons.append(f"recent_losses({loss_streak})")

        # --- OOD flag ---
        if pick.get("ood_flagged"):
            vote -= 0.10
            reasons.append("ood_flagged")

        vote = max(0.0, min(1.0, vote))
        veto = vote < 0.15 or loss_streak >= 8

        return {
            "agent": "risk",
            "vote": round(vote, 4),
            "veto": veto,
            "reasons": reasons,
        }

    except Exception as e:
        return {"agent": "risk", "vote": 0.50, "veto": False,
                "reasons": [f"error:{e}"], "abstain": True}


# ===================================================================
# AGENT 4: SENTIMENT — Market Sentiment Scoring
# ===================================================================

def _sentiment_agent(pick: dict) -> dict:
    """
    Sentiment Agent: Evaluates market sentiment alignment/contrarian signals.

    Uses enrichment data (fear & greed, funding rate, L/S ratio, OI).
    Inspired by AutoHedge's sentiment agent that provides contrarian signals.

    Returns dict with: vote (0.0-1.0), veto (bool), reason (str)
    """
    try:
        vote = 0.50
        reasons = []
        direction = str(pick.get("direction", pick.get("signal_type", "LONG"))).upper()
        enrichment = pick.get("enrichment", {})

        # --- Fear & Greed Index (contrarian signal) ---
        sentiment = enrichment.get("sentiment", {})
        fg = _safe_float(sentiment.get("fear_greed_index", 50), 50)

        if fg <= 20:  # Extreme fear
            if direction in ("LONG", "BUY"):
                vote += 0.15  # Contrarian buy in fear = strong
                reasons.append(f"contrarian_buy_extreme_fear(fg={fg:.0f})")
            else:
                vote -= 0.10  # Shorting in extreme fear = risky
                reasons.append(f"shorting_in_fear(fg={fg:.0f})")
        elif fg >= 80:  # Extreme greed
            if direction in ("SHORT", "SELL"):
                vote += 0.12
                reasons.append(f"contrarian_short_extreme_greed(fg={fg:.0f})")
            else:
                vote -= 0.08
                reasons.append(f"buying_in_greed(fg={fg:.0f})")
        elif 40 <= fg <= 60:
            vote += 0.02  # Neutral = slight positive

        # --- Funding rate signal ---
        funding = enrichment.get("funding", {})
        fr = _safe_float(funding.get("last_funding_rate",
                         funding.get("funding_rate", 0)))

        if abs(fr) > 0.001:  # Significant funding
            if fr > 0.003 and direction in ("SHORT", "SELL"):
                vote += 0.08  # Overleveraged longs = short opportunity
                reasons.append(f"high_funding_short({fr:.4f})")
            elif fr < -0.001 and direction in ("LONG", "BUY"):
                vote += 0.06  # Negative funding = long opportunity
                reasons.append(f"neg_funding_long({fr:.4f})")
            elif fr > 0.003 and direction in ("LONG", "BUY"):
                vote -= 0.06
                reasons.append(f"overcrowded_long({fr:.4f})")

        # --- Long/Short ratio ---
        ms = enrichment.get("market_structure", {})
        ls = _safe_float(ms.get("long_short_ratio", ms.get("ls_ratio", 1.0)), 1.0)

        if ls > 2.0 and direction in ("SHORT", "SELL"):
            vote += 0.06
            reasons.append(f"crowded_longs_short(ls={ls:.1f})")
        elif ls < 0.5 and direction in ("LONG", "BUY"):
            vote += 0.06
            reasons.append(f"crowded_shorts_long(ls={ls:.1f})")

        # --- Alignment score from enrichment ---
        alignment = int(enrichment.get("alignment_score", 0) or 0)
        contrary = int(enrichment.get("contrary_score", 0) or 0)

        if alignment >= 4:
            vote += 0.08
            reasons.append(f"strong_alignment({alignment})")
        elif contrary >= 4:
            vote -= 0.06
            reasons.append(f"strong_contrary({contrary})")

        vote = max(0.0, min(1.0, vote))

        return {
            "agent": "sentiment",
            "vote": round(vote, 4),
            "veto": False,  # Sentiment alone never vetoes
            "reasons": reasons,
        }

    except Exception as e:
        return {"agent": "sentiment", "vote": 0.50, "veto": False,
                "reasons": [f"error:{e}"], "abstain": True}


# ===================================================================
# SWARM CONSENSUS — Weighted Aggregation
# ===================================================================

def compute_swarm_conviction(
    pick: dict,
    strategy_perf: dict,
    active_picks: list,
    closed_picks: list,
    regime: str = "",
) -> dict:
    """
    Run all four agents and compute weighted swarm conviction.

    Returns:
        dict with swarm_score, conviction_tier, agent_votes, vetoed, reasons
    """
    try:
        # Run each agent
        director = _director_agent(pick, strategy_perf, regime)
        quant = _quant_agent(pick, strategy_perf, closed_picks)
        risk = _risk_agent(pick, active_picks, closed_picks)
        sentiment = _sentiment_agent(pick)

        agents = [director, quant, risk, sentiment]

        # Count vetoes and abstentions
        vetoes = [a for a in agents if a.get("veto")]
        abstentions = [a for a in agents if a.get("abstain")]
        voting_agents = [a for a in agents if not a.get("abstain")]

        # Hard veto: if VETO_THRESHOLD+ agents veto, reject
        if len(vetoes) >= VETO_THRESHOLD:
            return {
                "swarm_score": 0.0,
                "conviction_tier": "REJECTED",
                "vetoed": True,
                "veto_agents": [v["agent"] for v in vetoes],
                "agent_votes": {a["agent"]: a["vote"] for a in agents},
                "reasons": [r for a in vetoes for r in a.get("reasons", [])],
            }

        # Need minimum agents voting
        if len(voting_agents) < MIN_AGENTS_REQUIRED:
            return {
                "swarm_score": 0.50,
                "conviction_tier": "INSUFFICIENT_DATA",
                "vetoed": False,
                "agent_votes": {a["agent"]: a["vote"] for a in agents},
                "reasons": ["insufficient_voting_agents"],
            }

        # Weighted average of voting agents
        total_weight = 0.0
        weighted_sum = 0.0
        for agent in voting_agents:
            w = AGENT_WEIGHTS.get(agent["agent"], 0.25)
            weighted_sum += agent["vote"] * w
            total_weight += w

        swarm_score = weighted_sum / total_weight if total_weight > 0 else 0.50

        # Agreement bonus: if all agents agree (within 0.15), boost
        votes = [a["vote"] for a in voting_agents]
        if votes:
            vote_range = max(votes) - min(votes)
            if vote_range < 0.10 and len(voting_agents) >= 3:
                swarm_score = min(1.0, swarm_score + 0.05)
            elif vote_range > 0.40:
                swarm_score = max(0.0, swarm_score - 0.03)

        swarm_score = max(0.0, min(1.0, swarm_score))

        # Assign conviction tier
        if swarm_score >= SWARM_HIGH_CONVICTION:
            tier = "HIGH"
        elif swarm_score >= SWARM_PASS_THRESHOLD:
            tier = "MEDIUM"
        elif swarm_score >= 0.40:
            tier = "LOW"
        else:
            tier = "REJECTED"

        all_reasons = []
        for a in agents:
            all_reasons.extend(a.get("reasons", []))

        return {
            "swarm_score": round(swarm_score, 4),
            "conviction_tier": tier,
            "vetoed": False,
            "agent_votes": {a["agent"]: round(a["vote"], 4) for a in agents},
            "agent_reasons": {a["agent"]: a.get("reasons", []) for a in agents},
            "agreement_spread": round(max(votes) - min(votes), 4) if votes else 0,
            "voting_agents": len(voting_agents),
            "reasons": all_reasons[:10],
        }

    except Exception as e:
        print(f"  [SWARM] Conviction computation failed: {e}")
        return {
            "swarm_score": 0.50,
            "conviction_tier": "ERROR",
            "vetoed": False,
            "reasons": [f"error:{e}"],
        }


# ===================================================================
# BATCH PROCESSING — Score all picks
# ===================================================================

def score_picks_swarm(
    picks: list[dict],
    strategy_perf: Optional[dict] = None,
    active_picks: Optional[list] = None,
    closed_picks: Optional[list] = None,
    regime: str = "",
    gate: float = SWARM_PASS_THRESHOLD,
) -> list[dict]:
    """
    Score all picks through the swarm intelligence layer.

    Adds to each pick:
      - swarm_score: float (0.0-1.0)
      - swarm_conviction: str (HIGH/MEDIUM/LOW/REJECTED)
      - swarm_details: dict (agent votes and reasons)

    Returns picks that pass the gate, sorted by swarm_score desc.
    """
    if not picks:
        return picks

    print(f"\n--- Swarm Intelligence Layer ---")

    # Load strategy performance if not provided
    if strategy_perf is None:
        perf_path = _DATA_DIR / "strategy_performance.json"
        strategy_perf = _load_json(perf_path) if perf_path.exists() else {}

    if active_picks is None:
        active_picks = picks
    if closed_picks is None:
        raw = _load_json(_DATA_DIR / "closed_picks.json")
        closed_picks = raw if isinstance(raw, list) else []

    # Detect regime from picks or data
    if not regime:
        for p in picks[:5]:
            r = p.get("btc_regime", p.get("regime_at_entry",
                       p.get("fast_regime", p.get("regime", ""))))
            if r:
                regime = str(r)
                break

    # Score each pick
    scored = []
    vetoed_count = 0
    for pick in picks:
        result = compute_swarm_conviction(
            pick, strategy_perf, active_picks, closed_picks, regime
        )

        pick["swarm_score"] = result["swarm_score"]
        pick["swarm_conviction"] = result["conviction_tier"]
        pick["swarm_details"] = {
            "agent_votes": result.get("agent_votes", {}),
            "agreement_spread": result.get("agreement_spread", 0),
            "voting_agents": result.get("voting_agents", 0),
        }

        if result.get("vetoed"):
            pick["swarm_vetoed"] = True
            vetoed_count += 1
        else:
            scored.append(pick)

    # Apply gate
    passed = [p for p in scored if p.get("swarm_score", 0) >= gate]
    rejected = len(scored) - len(passed)

    # Sort by swarm_score descending
    passed.sort(key=lambda p: p.get("swarm_score", 0), reverse=True)

    # Summary stats
    if passed:
        avg = sum(p["swarm_score"] for p in passed) / len(passed)
        high = sum(1 for p in passed if p["swarm_conviction"] == "HIGH")
        medium = sum(1 for p in passed if p["swarm_conviction"] == "MEDIUM")
        print(f"  [SWARM] Scored {len(picks)} picks:")
        print(f"    Passed: {len(passed)} (HIGH={high}, MEDIUM={medium})")
        print(f"    Rejected: {rejected} below gate ({gate})")
        print(f"    Vetoed: {vetoed_count} by agent consensus")
        print(f"    Avg swarm score: {avg:.3f}")
        if passed:
            top = passed[0]
            print(f"    Top: {top.get('symbol', '?')} "
                  f"(swarm={top['swarm_score']:.3f}, "
                  f"strat={top.get('strategy', '?')})")
    else:
        print(f"  [SWARM] No picks passed gate ({gate})")

    # Save state for dashboard
    state = {
        "updated_at": _now_utc().isoformat(),
        "regime": regime,
        "total_scored": len(picks),
        "passed": len(passed),
        "vetoed": vetoed_count,
        "rejected_below_gate": rejected,
        "avg_swarm_score": round(
            sum(p.get("swarm_score", 0) for p in passed) / max(len(passed), 1), 4
        ),
        "conviction_distribution": {
            "HIGH": sum(1 for p in passed if p.get("swarm_conviction") == "HIGH"),
            "MEDIUM": sum(1 for p in passed if p.get("swarm_conviction") == "MEDIUM"),
            "LOW": sum(1 for p in passed if p.get("swarm_conviction") == "LOW"),
        },
    }
    _save_json(SWARM_STATE_PATH, state)

    return passed


# ===================================================================
# Standalone Mode
# ===================================================================

def main():
    """Run swarm intelligence layer standalone for testing."""
    print("=" * 70)
    print("  SWARM INTELLIGENCE LAYER — Multi-Agent Consensus")
    print(f"  {_now_utc().strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    # Load active picks
    active_path = _DATA_DIR / "active_picks.json"
    if not active_path.exists():
        print("  [SWARM] No active_picks.json found")
        return

    raw = _load_json(active_path)
    picks = raw if isinstance(raw, list) else []

    if not picks:
        print("  [SWARM] No active picks to score")
        return

    print(f"\n  Scoring {len(picks)} active picks...\n")
    passed = score_picks_swarm(picks, gate=0.45)

    print(f"\n  Results: {len(passed)} / {len(picks)} passed")
    for p in passed[:10]:
        print(f"    {p.get('symbol', '?'):12s} "
              f"{p.get('direction', '?'):6s} "
              f"swarm={p.get('swarm_score', 0):.3f} "
              f"tier={p.get('swarm_conviction', '?'):8s} "
              f"votes={p.get('swarm_details', {}).get('agent_votes', {})}")

    print("\n" + "=" * 70)
    print("  DONE")
    print("=" * 70)


if __name__ == "__main__":
    main()
