#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Elite Scorer
==============================
Computes a composite quality score (0-100) for each pick that combines:
  - ML ranker probability (0-25 pts)
  - Forward-validated win rate (0-25 pts)
  - Strategy confluence (0-15 pts)
  - Risk:Reward ratio (0-10 pts)
  - Monte Carlo validation (0-15 pts)
  - Volume confirmation (0-5 pts)
  - Regime compatibility (0-5 pts)

Top picks (90+) should be genuinely elite: proven strategy, high confluence,
strong R:R, statistically validated by Monte Carlo simulation.

Usage:
  from elite_scorer import compute_elite_score, enrich_picks_with_elite_score
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional


def load_monte_carlo_results(data_dir: Optional[str | Path] = None) -> dict:
    """
    Load Monte Carlo results and build a strategy -> results lookup.

    Returns dict mapping strategy_name -> {verdict, p_value, n_trades, ...}
    """
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent / "data"
    else:
        data_dir = Path(data_dir)

    mc_results = {}
    try:
        mc_path = data_dir / "monte_carlo_results.json"
        if mc_path.exists():
            with open(mc_path) as f:
                mc_data = json.load(f)
            # Primary: strategies dict (keyed by name)
            strategies = mc_data.get("strategies", {})
            for name, info in strategies.items():
                mc_results[name] = info
            # Also check strategy_rankings list (some entries may only be here)
            for r in mc_data.get("strategy_rankings", []):
                name = r.get("strategy", "")
                if name and name not in mc_results:
                    mc_results[name] = r
    except Exception as e:
        print(f"  [ELITE] Monte Carlo load warning: {e}")

    return mc_results


def load_strategy_performance(data_dir: Optional[str | Path] = None) -> dict:
    """Load strategy_performance.json for forward-test stats."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent / "data"
    else:
        data_dir = Path(data_dir)

    try:
        perf_path = data_dir / "strategy_performance.json"
        if perf_path.exists():
            with open(perf_path) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def compute_elite_score(
    pick: dict,
    monte_carlo_results: Optional[dict] = None,
    strategy_perf: Optional[dict] = None,
) -> dict:
    """
    Compute elite quality score for a pick.

    Score 0-100. Weights calibrated from score-vs-PnL audit (2026-03-16):
      - ml_score and forward_wr are the only components that meaningfully
        separate winners from losers (+3.23 and +1.74 pts respectively)
      - regime and volume showed near-zero predictive signal
      - risk_reward showed +0.23 (weak)

    Component weights (data-driven, total=100):
      ML Score:     35 pts (was 25 — best predictor)
      Forward WR:   30 pts (was 25 — second best)
      Confluence:   15 pts (unchanged — agreement count ≥3 = 87% WR)
      Monte Carlo:  10 pts (was 15 — weak but directionally useful)
      Risk:Reward:   5 pts (was 10 — near-zero signal)
      Volume:        3 pts (was 5 — near-useless)
      Regime:        2 pts (was 5 — was constant 5.0 for all picks = zero signal)

    Returns dict with:
      - elite_score: int (0-100)
      - elite_breakdown: dict with component scores
      - elite_grade: str (S/A/B/C/D/F)
    """
    score = 0.0
    breakdown = {}

    # =========================================================================
    # 1. ML ranker score (0-35 points) — BEST predictor per audit
    # =========================================================================
    ml_score = pick.get("ml_score", 0)
    if ml_score is None:
        ml_score = pick.get("confidence", 0.5) or 0.5
    ml_pts = float(ml_score) * 35
    breakdown["ml_score"] = round(ml_pts, 1)
    score += ml_pts

    # =========================================================================
    # 2. Strategy forward-validated win rate (0-30 points) — 2nd best predictor
    #    Strategies with >55% WR on 10+ trades get full marks.
    #    Also considers profit factor from strategy_performance.json.
    # =========================================================================
    fw_wr = pick.get("forward_wr", 0) or 0
    fw_trades = pick.get("forward_trades", 0) or 0
    strategy_name = pick.get("strategy", "")

    # Enrich from strategy_performance if available
    if strategy_perf and strategy_name in strategy_perf:
        sp = strategy_perf[strategy_name]
        if fw_trades == 0:
            fw_trades = sp.get("closed_picks", 0)
        if fw_wr == 0:
            fw_wr = sp.get("win_rate", 0)
        profit_factor = sp.get("profit_factor", 0) or 0
    else:
        profit_factor = 0

    # For ml_enhanced strategies, extract base strategy name for perf lookup
    if fw_trades == 0 and strategy_name.startswith("ml_enhanced_") and strategy_perf:
        # Try partial match — e.g., look up "ml_enhanced_FETUSDT" or "ml_enhanced"
        for sp_name, sp_data in strategy_perf.items():
            if sp_name.startswith("ml_enhanced") and sp_data.get("closed_picks", 0) >= 3:
                fw_trades = sp_data.get("closed_picks", 0)
                fw_wr = sp_data.get("win_rate", 0)
                profit_factor = sp_data.get("profit_factor", 0) or 0
                break

    fwd_pts = 0.0
    if fw_trades >= 10 and fw_wr > 0.55:
        # Scale: 40% WR = 0 pts, 65%+ WR = 30 pts
        fwd_pts = min(30, (fw_wr - 0.40) * 120)
        # Bonus for strong profit factor
        if profit_factor >= 2.0:
            fwd_pts = min(30, fwd_pts * 1.15)
    elif fw_trades >= 5 and fw_wr > 0.45:
        fwd_pts = min(22, (fw_wr - 0.35) * 73)
        if profit_factor >= 1.5:
            fwd_pts = min(22, fwd_pts * 1.1)
    elif fw_trades >= 3 and fw_wr > 0.40:
        fwd_pts = min(12, (fw_wr - 0.30) * 48)
    elif fw_trades >= 1:
        fwd_pts = min(6, fw_wr * 12)

    breakdown["forward_wr"] = round(max(0, fwd_pts), 1)
    score += max(0, fwd_pts)

    # =========================================================================
    # 3. Confluence bonus (0-15 points)
    #    Multiple strategies agreeing on the same symbol/direction.
    #    Graduated scale: 2→8, 3→12, 4→14, 5+→15
    #    Diversity bonus: mixed strategy types (TA + statistical + structural)
    # =========================================================================
    confluence = pick.get("confluence_score", 0) or 0
    confluence_strategies = pick.get("confluence_strategies", [])
    n_strategies = len(confluence_strategies)
    convergence = pick.get("convergence", 0) or 0

    confl_pts = 0.0
    if n_strategies >= 5:
        confl_pts = 15
    elif n_strategies >= 4:
        confl_pts = 14
    elif n_strategies >= 3:
        confl_pts = 12
    elif n_strategies >= 2:
        confl_pts = 8
    elif convergence >= 2:
        confl_pts = 8
    elif convergence >= 1:
        confl_pts = 5
    elif confluence > 1.0:
        confl_pts = 3

    # Strategy type diversity bonus: +2 if mix of different categories
    # (e.g., TA + statistical arb + regime + structural = more robust signal)
    if n_strategies >= 2 and confl_pts > 0:
        strategy_types = set()
        type_keywords = {
            "ta": ["ema", "rsi", "macd", "bollinger", "keltner", "vwap", "hoffman", "ichimoku", "supertrend"],
            "statistical": ["zscore", "reversion", "pairs", "arb", "connors", "kalman"],
            "structural": ["liquidation", "cascade", "sweep", "order_block", "volume_imbal"],
            "regime": ["regime", "sentinel", "hurst", "adaptive"],
            "ml": ["ml_", "ensemble", "lgbm", "ai_", "rl_"],
        }
        for strat_name in confluence_strategies:
            sn = strat_name.lower()
            for t, keywords in type_keywords.items():
                if any(kw in sn for kw in keywords):
                    strategy_types.add(t)
        if len(strategy_types) >= 3:
            confl_pts = min(15, confl_pts + 3)
        elif len(strategy_types) >= 2:
            confl_pts = min(15, confl_pts + 1)

    breakdown["confluence"] = round(confl_pts, 1)
    score += confl_pts

    # =========================================================================
    # 4. Risk:Reward ratio (0-5 points) — weak predictor per audit (+0.23 sep)
    # =========================================================================
    rr = pick.get("risk_reward", 0) or 0
    # Also compute from entry/tp/sl if not provided
    if rr == 0:
        entry = float(pick.get("entry_price", 0) or 0)
        tp = float(pick.get("take_profit", 0) or 0)
        sl = float(pick.get("stop_loss", 0) or 0)
        if entry > 0 and tp > 0 and sl > 0 and abs(entry - sl) > 0:
            rr = abs(tp - entry) / abs(entry - sl)

    if rr >= 3.0:
        rr_pts = 5
    elif rr >= 2.0:
        rr_pts = 3
    elif rr >= 1.5:
        rr_pts = 2
    elif rr >= 1.0:
        rr_pts = 1
    else:
        rr_pts = 0

    breakdown["risk_reward"] = rr_pts
    score += rr_pts

    # =========================================================================
    # 5. Monte Carlo validation (0-10 points) — weak but directionally useful
    # =========================================================================
    mc_pts = 0.0
    if monte_carlo_results and strategy_name:
        mc = monte_carlo_results.get(strategy_name, {})
        verdict = mc.get("verdict", "INSUFFICIENT_DATA")
        p_value = mc.get("p_value", 1.0)

        if verdict == "PROVEN":
            mc_pts = 10
        elif verdict == "LIKELY_VALID":
            mc_pts = 7
        elif verdict == "INCONCLUSIVE":
            if p_value is not None and p_value < 0.3:
                mc_pts = 4
            else:
                mc_pts = 2
        elif verdict == "INSUFFICIENT_DATA":
            mc_n_trades = mc.get("n_trades", 0) or 0
            mc_actual = mc.get("actual", {})
            mc_actual_wr = mc_actual.get("win_rate", 0) if mc_actual else 0
            if mc_n_trades >= 5 and mc_actual_wr > 0.50:
                mc_pts = 2
            elif mc_n_trades >= 3:
                mc_pts = 1
        # LIKELY_RANDOM gets 0

        mc_sharpe = mc.get("sharpe", 0) or 0
        if mc_sharpe > 1.5 and mc_pts > 0:
            mc_pts = min(10, mc_pts + 1)

    breakdown["monte_carlo"] = round(mc_pts, 1)
    score += mc_pts

    # =========================================================================
    # 6. Volume confirmation (0-3 points) — near-useless per audit (+0.03 sep)
    # =========================================================================
    # Check multiple possible locations for volume_ratio
    vol_ratio = pick.get("volume_ratio", None)
    if vol_ratio is None:
        extra = pick.get("extra", {})
        if isinstance(extra, dict):
            vol_ratio = extra.get("volume_ratio", None)
    # Extract from reason text if still missing (e.g., "vol=1.5x")
    if vol_ratio is None:
        import re
        reason = pick.get("reason", "")
        vol_match = re.search(r'vol[ume]*[=:]\s*([\d.]+)x?', reason, re.IGNORECASE)
        if vol_match:
            try:
                vol_ratio = float(vol_match.group(1))
            except (ValueError, TypeError):
                pass
    if vol_ratio is None:
        vol_ratio = 1.0
    vol_ratio = float(vol_ratio)

    if vol_ratio > 2.0:
        vol_pts = 3
    elif vol_ratio > 1.5:
        vol_pts = 2
    elif vol_ratio > 1.2:
        vol_pts = 1
    else:
        vol_pts = 0

    breakdown["volume"] = vol_pts
    score += vol_pts

    # =========================================================================
    # 7. Regime compatibility (0-2 points) — was constant 5.0 = zero signal
    #    Audit showed regime component had 0.00 winner/loser separation.
    #    Root cause: regime_compatible defaulted True, current_regime was empty.
    #    Fix: only award points when regime is ACTUALLY known and aligned.
    # =========================================================================
    regime_pts = 0.0
    regime_compatible = pick.get("regime_compatible", None)  # None = unknown, not True
    regime_penalty = pick.get("regime_penalty", 0)
    current_regime = pick.get("current_regime", "").upper()
    direction = pick.get("direction", "").upper()

    # Directional regime scoring — only when regime is actually known
    regime_direction_map = {
        "ACCUMULATION": "BUY",
        "MARKUP": "BUY",
        "DISTRIBUTION": "SELL",
        "MARKDOWN": "SELL",
    }

    if current_regime in regime_direction_map:
        favoured = regime_direction_map[current_regime]
        if direction == favoured:
            regime_pts = 2  # Aligned with known regime
        elif direction and direction != favoured:
            regime_pts = 0  # Counter-regime = no points
        else:
            regime_pts = 1  # Direction unclear
    elif regime_compatible is True and regime_penalty == 0 and current_regime:
        regime_pts = 1  # Compatible but not strongly aligned
    # Unknown regime (default) = 0 points — no free points

    breakdown["regime"] = round(regime_pts, 1)
    score += regime_pts

    # =========================================================================
    # Final score and grade
    # =========================================================================
    final_score = max(0, min(100, round(score)))

    # Grade: S (90+), A (75+), B (60+), C (45+), D (30+), F (<30)
    if final_score >= 90:
        grade = "S"
    elif final_score >= 75:
        grade = "A"
    elif final_score >= 60:
        grade = "B"
    elif final_score >= 45:
        grade = "C"
    elif final_score >= 30:
        grade = "D"
    else:
        grade = "F"

    return {
        "elite_score": final_score,
        "elite_breakdown": breakdown,
        "elite_grade": grade,
    }


def enrich_picks_with_elite_score(
    picks: list[dict],
    data_dir: Optional[str | Path] = None,
) -> list[dict]:
    """
    Compute and attach elite_score to every pick in the list.
    Loads Monte Carlo results and strategy performance once,
    then scores all picks.

    Modifies picks in-place and returns them.
    """
    if not picks:
        return picks

    mc_results = load_monte_carlo_results(data_dir)
    strat_perf = load_strategy_performance(data_dir)

    scored_count = 0
    for pick in picks:
        result = compute_elite_score(pick, mc_results, strat_perf)
        pick["elite_score"] = result["elite_score"]
        pick["elite_breakdown"] = result["elite_breakdown"]
        pick["elite_grade"] = result["elite_grade"]
        scored_count += 1

    if scored_count > 0:
        # Sort by elite_score descending
        picks.sort(key=lambda p: p.get("elite_score", 0), reverse=True)

        top = picks[0]
        top_score = top.get("elite_score", 0)
        top_grade = top.get("elite_grade", "?")
        print(f"  [ELITE] Scored {scored_count} picks. "
              f"Top: {top.get('symbol', '?')} ({top.get('strategy', '?')}) "
              f"= {top_score}/100 [{top_grade}]")

        # Distribution summary
        s_count = sum(1 for p in picks if p.get("elite_grade") == "S")
        a_count = sum(1 for p in picks if p.get("elite_grade") == "A")
        b_count = sum(1 for p in picks if p.get("elite_grade") == "B")
        rest = scored_count - s_count - a_count - b_count
        print(f"  [ELITE] Distribution: {s_count}S / {a_count}A / {b_count}B / {rest} other")

    return picks


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Test with a mock pick
    test_pick = {
        "strategy": "rsi_macd_confluence",
        "symbol": "BTC-USD",
        "ml_score": 0.82,
        "confidence": 0.75,
        "forward_wr": 0.65,
        "forward_trades": 20,
        "forward_validated": True,
        "risk_reward": 2.5,
        "volume_ratio": 1.8,
        "convergence": 2,
        "regime_compatible": True,
        "regime_penalty": 0,
        "entry_price": 80000,
        "take_profit": 85000,
        "stop_loss": 78000,
    }

    mc = load_monte_carlo_results()
    sp = load_strategy_performance()

    result = compute_elite_score(test_pick, mc, sp)
    print(f"\nTest pick score: {result['elite_score']}/100 [{result['elite_grade']}]")
    print(f"Breakdown: {json.dumps(result['elite_breakdown'], indent=2)}")

    # Test with a weak pick
    weak_pick = {
        "strategy": "unknown_strategy_xyz",
        "symbol": "SHIB-USD",
        "ml_score": 0.35,
        "confidence": 0.40,
        "forward_wr": 0,
        "forward_trades": 0,
        "risk_reward": 0.8,
        "volume_ratio": 0.5,
        "regime_compatible": False,
        "regime_penalty": 0.30,
    }

    result2 = compute_elite_score(weak_pick, mc, sp)
    print(f"\nWeak pick score: {result2['elite_score']}/100 [{result2['elite_grade']}]")
    print(f"Breakdown: {json.dumps(result2['elite_breakdown'], indent=2)}")
    print(f"\nElite scoring differentiates: {result['elite_score']} vs {result2['elite_score']} "
          f"(delta={result['elite_score'] - result2['elite_score']})")
