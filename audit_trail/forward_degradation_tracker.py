"""
Forward Degradation Tracker
===========================

Measures the gap between a strategy's upstream SOURCE win rate (reported by
the strategy itself via strat_fwd_wr) and its REALIZED forward win rate
(actual P&L of closed picks from that strategy).

A large negative delta means the strategy's reported edge doesn't hold up in
live forward trading — classic forward degradation / overfit signal.

Context (live data 2026-04-04T16:41Z):
  Source WR 59.2% vs Realized WR 49.7% = 9.5pp aggregate degradation
  Per-strategy analysis found catastrophic degradation:
    st_fear_greed_contrarian       -21.9pp, -19.39% PnL (17 trades)
    crypto_keltner_compression_v*  -38.2pp, -2.40% PnL (4 trades)
    crypto_bayesian_regime_trans   -25.2pp, -0.90% PnL (7 trades)
    quality-minus-junk             -23.8pp, -3.86% PnL (7 trades)

Usage
-----
    from audit_trail.forward_degradation_tracker import (
        compute_degradation_stats,
        flag_degraded_picks,
    )

    # Compute per-strategy degradation from closed picks
    stats = compute_degradation_stats(resolved_closed)

    # Apply degradation score penalty to active picks
    flagged = flag_degraded_picks(active_picks, stats)

Degradation Thresholds
----------------------
- SEVERE (-20pp or worse):  -30 score penalty, tag _degraded=SEVERE
- HIGH   (-15 to -20pp):    -20 score penalty, tag _degraded=HIGH
- MODERATE (-10 to -15pp):  -10 score penalty, tag _degraded=MODERATE
- OK (< -10pp):             no penalty
- LIFTING (+5pp or more):   +5 score bonus (strategy outperforming its history)

Min trade requirement: 5 forward-realized trades before flagging.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable


MIN_TRADES_FOR_FLAG = 5
SEVERE_DELTA = -20.0
HIGH_DELTA = -15.0
MODERATE_DELTA = -10.0
LIFTING_DELTA = 5.0

PENALTY_SEVERE = -30
PENALTY_HIGH = -20
PENALTY_MODERATE = -10
BONUS_LIFTING = 5


def _float(v) -> float:
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _int(v) -> int:
    try:
        return int(v) if v is not None else 0
    except (TypeError, ValueError):
        return 0


def _strategy_key(pick: dict) -> str:
    """Identify strategy for grouping."""
    s = pick.get("strategy") or pick.get("signal_type") or "unknown"
    return str(s).strip()


def _source_key(pick: dict) -> str:
    s = pick.get("source_system") or pick.get("source") or "unknown"
    return str(s).strip()


def compute_degradation_stats(closed_picks: Iterable[dict]) -> dict:
    """
    Aggregate source-vs-realized WR per (strategy, source) pair across all
    closed picks. Only includes picks with valid strat_fwd_wr.

    Returns
    -------
    dict with keys:
        by_strategy: dict[strategy_name, stats_dict]
        by_source:   dict[source_name, stats_dict]
        by_strategy_source: dict[(strategy, source), stats_dict]
        aggregate:   overall stats_dict

    Each stats_dict contains:
        trades, wins, losses, flat, resolved,
        source_wr (avg of strat_fwd_wr), realized_wr (wins/resolved*100),
        delta_pp (realized - source),
        total_pnl_pct, severity (SEVERE|HIGH|MODERATE|OK|LIFTING|NONE),
        penalty (int score adjustment to apply)
    """
    def _new_bucket() -> dict:
        return {
            "trades": 0,
            "wins": 0,
            "losses": 0,
            "flat": 0,
            "source_wr_sum": 0.0,
            "source_wr_count": 0,
            "total_pnl_pct": 0.0,
        }

    by_strategy: dict[str, dict] = defaultdict(_new_bucket)
    by_source: dict[str, dict] = defaultdict(_new_bucket)
    by_pair: dict[tuple, dict] = defaultdict(_new_bucket)
    overall = _new_bucket()

    for p in closed_picks or []:
        fwd_wr = p.get("strat_fwd_wr")
        if fwd_wr is None and p.get("forward_wr") is None:
            continue  # no source WR to compare against
        source_wr = _float(fwd_wr if fwd_wr is not None else p.get("forward_wr"))
        if source_wr <= 0:
            continue
        pnl = _float(p.get("pnl_pct") or p.get("net_pnl_pct"))
        strat = _strategy_key(p)
        src = _source_key(p)
        pair = (strat, src)

        for bucket in (by_strategy[strat], by_source[src], by_pair[pair], overall):
            bucket["trades"] += 1
            bucket["source_wr_sum"] += source_wr
            bucket["source_wr_count"] += 1
            bucket["total_pnl_pct"] += pnl
            if pnl > 0:
                bucket["wins"] += 1
            elif pnl < 0:
                bucket["losses"] += 1
            else:
                bucket["flat"] += 1

    def _finalize(bucket: dict) -> dict:
        resolved = bucket["wins"] + bucket["losses"] + bucket["flat"]
        bucket["resolved"] = resolved
        bucket["source_wr"] = round(
            bucket["source_wr_sum"] / max(1, bucket["source_wr_count"]), 1
        )
        bucket["realized_wr"] = round(bucket["wins"] / resolved * 100, 1) if resolved else None
        if bucket["realized_wr"] is None:
            bucket["delta_pp"] = None
            bucket["severity"] = "NONE"
            bucket["penalty"] = 0
        else:
            bucket["delta_pp"] = round(bucket["realized_wr"] - bucket["source_wr"], 1)
            delta = bucket["delta_pp"]
            if resolved < MIN_TRADES_FOR_FLAG:
                bucket["severity"] = "NONE"  # insufficient data
                bucket["penalty"] = 0
            elif delta <= SEVERE_DELTA:
                bucket["severity"] = "SEVERE"
                bucket["penalty"] = PENALTY_SEVERE
            elif delta <= HIGH_DELTA:
                bucket["severity"] = "HIGH"
                bucket["penalty"] = PENALTY_HIGH
            elif delta <= MODERATE_DELTA:
                bucket["severity"] = "MODERATE"
                bucket["penalty"] = PENALTY_MODERATE
            elif delta >= LIFTING_DELTA:
                bucket["severity"] = "LIFTING"
                bucket["penalty"] = BONUS_LIFTING
            else:
                bucket["severity"] = "OK"
                bucket["penalty"] = 0
        bucket["total_pnl_pct"] = round(bucket["total_pnl_pct"], 2)
        # Clean up internal accumulators
        bucket.pop("source_wr_sum", None)
        bucket.pop("source_wr_count", None)
        return bucket

    return {
        "by_strategy": {k: _finalize(v) for k, v in by_strategy.items()},
        "by_source": {k: _finalize(v) for k, v in by_source.items()},
        "by_strategy_source": {
            f"{k[0]}|{k[1]}": _finalize(v) for k, v in by_pair.items()
        },
        "aggregate": _finalize(overall),
    }


def flag_degraded_picks(
    active_picks: list[dict],
    stats: dict,
    apply_penalty: bool = True,
) -> list[dict]:
    """
    Tag active picks with their strategy's degradation severity and optionally
    apply a score penalty. Uses by_strategy stats (looser than by_pair).

    Tags added to each pick:
        _degraded: severity string (SEVERE|HIGH|MODERATE|OK|LIFTING|NONE)
        _degradation_delta_pp: float
        _degradation_penalty: int (score adjustment applied)

    If apply_penalty=True, pick["score"] is adjusted by the penalty
    (floor 0, no cap).
    """
    by_strat = stats.get("by_strategy", {})
    for p in active_picks or []:
        strat = _strategy_key(p)
        s = by_strat.get(strat)
        if not s or s.get("resolved", 0) < MIN_TRADES_FOR_FLAG:
            p["_degraded"] = "UNRATED"
            p["_degradation_delta_pp"] = None
            p["_degradation_penalty"] = 0
            continue
        p["_degraded"] = s["severity"]
        p["_degradation_delta_pp"] = s["delta_pp"]
        p["_degradation_penalty"] = s["penalty"]
        if apply_penalty and s["penalty"] != 0:
            cur = _float(p.get("score"))
            p["score"] = max(0, cur + s["penalty"])
            p["_original_score"] = cur
    return active_picks


def summarize_degradation(stats: dict, top_n: int = 10) -> str:
    """Return human-readable summary of worst decayed strategies."""
    by_strat = stats.get("by_strategy", {})
    # Sort by delta_pp ascending (most negative first)
    ranked = sorted(
        (
            (v["delta_pp"], k, v)
            for k, v in by_strat.items()
            if v.get("delta_pp") is not None
            and v.get("resolved", 0) >= MIN_TRADES_FOR_FLAG
        )
    )
    if not ranked:
        return "No strategies with enough forward data to evaluate degradation."
    lines = [f"Top {top_n} decayed strategies (delta <= {HIGH_DELTA}pp = HIGH/SEVERE):"]
    for delta, strat, s in ranked[:top_n]:
        marker = ""
        if s["severity"] in ("SEVERE", "HIGH"):
            marker = " [KILL CANDIDATE]"
        lines.append(
            f"  {strat[:50]:<50} "
            f"n={s['resolved']:>3} "
            f"src_wr={s['source_wr']:>5.1f}% "
            f"real_wr={s['realized_wr']:>5.1f}% "
            f"delta={delta:>+6.1f}pp "
            f"pnl={s['total_pnl_pct']:>+7.2f}%"
            f" [{s['severity']}]{marker}"
        )
    return "\n".join(lines)
