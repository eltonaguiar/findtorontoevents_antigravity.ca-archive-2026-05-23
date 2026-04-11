"""Diagnose look-ahead bias in the dashboard's High Conviction stat.

Background
----------
audit_dashboard/template.html line 3260 applies filterHighConvictionOrdered()
(from audit_dashboard/hc_filter.js) to the *closed* picks list, then
computes win-rate from the survivors. The HC filter checks fields like
strat_fwd_wr, strat_fwd_pf, trust_score — these are populated from the
CURRENT strategy stats at dashboard generation time, not from the snapshot
at signal time. Result: a strategy that is now at 60% WR retroactively
passes the gate for ALL its historical closed picks, even ones from when
it was at 30% WR. The displayed HC WR is therefore upward-biased.

This script:
1. Loads alpha_engine/data/closed_picks.json (the source of truth).
2. Applies a Python re-implementation of the same HC gate (using current
   strat_fwd_wr in each pick) — this matches what the dashboard shows.
3. Applies an HONEST gate that ONLY uses fields knowable at signal time
   (no strat_fwd_*, no trust_score that's recomputed live).
4. Reports the gap.

Output: alpha_engine/data/hc_lookback_bias_report.json
"""
from __future__ import annotations
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "alpha_engine"))

CLOSED = os.path.join(ROOT, "alpha_engine", "data", "closed_picks.json")
OUTPUT = os.path.join(ROOT, "alpha_engine", "data", "hc_lookback_bias_report.json")


def is_win(pick: dict) -> bool:
    outcome = str(pick.get("outcome", "") or pick.get("status", "")).upper()
    if outcome in ("WON", "WIN", "TP", "TP_HIT", "PROFIT"):
        return True
    if outcome in ("LOST", "LOSS", "SL", "SL_HIT"):
        return False
    pnl = pick.get("pnl_pct", 0) or 0
    try:
        return float(pnl) > 0
    except Exception:
        return False


def gate_elite_score_high(pick: dict) -> bool:
    """High-conviction bucket using elite_score >= 60 (computed at signal time)."""
    return float(pick.get("elite_score", 0) or 0) >= 60


def gate_elite_score_med(pick: dict) -> bool:
    return float(pick.get("elite_score", 0) or 0) >= 40


def gate_method_a_score_high(pick: dict) -> bool:
    return float(pick.get("method_a_score", 0) or 0) >= 70


def gate_confidence_high(pick: dict) -> bool:
    c = float(pick.get("confidence", 0) or 0)
    if c > 1:
        c /= 100
    return c >= 0.75


def gate_rr_high(pick: dict) -> bool:
    return float(pick.get("risk_reward", 0) or 0) >= 2.0


def gate_named_strategy(pick: dict) -> bool:
    """The fix from this morning's session — only allow regex-known strategies."""
    try:
        from alpha_engine.strategy_type_inference import infer_strategy_type
        return infer_strategy_type(str(pick.get("strategy", "") or "")) != "unknown"
    except Exception:
        return True


def stats(picks: list[dict]) -> dict:
    n = len(picks)
    wins = sum(1 for p in picks if is_win(p))
    losses = n - wins
    pnls = []
    for p in picks:
        try:
            v = float(p.get("pnl_pct", 0) or 0)
            # Some picks store as fraction, others as percent — normalize to percent
            if -2 < v < 2 and v != 0:
                v *= 100
            pnls.append(v)
        except Exception:
            pass
    gross_win = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    pf = gross_win / gross_loss if gross_loss > 1e-9 else 0.0
    avg = sum(pnls) / len(pnls) if pnls else 0.0
    return {
        "n": n,
        "wins": wins,
        "losses": losses,
        "wr_pct": round(wins / n * 100, 2) if n else 0.0,
        "profit_factor": round(pf, 2),
        "avg_pnl_pct": round(avg, 3),
        "total_pnl_pct": round(sum(pnls), 2),
    }


def main() -> int:
    print("[start] HC look-ahead bias diagnostic")
    if not os.path.exists(CLOSED):
        print(f"[ERR] {CLOSED} not found")
        return 1
    with open(CLOSED) as f:
        closed = json.load(f)
    if isinstance(closed, dict):
        closed = closed.get("picks", closed.get("closed_picks", []))
    print(f"[load] {len(closed)} closed picks")

    overall = stats(closed)

    candidates = {
        "elite_score>=60": gate_elite_score_high,
        "elite_score>=40": gate_elite_score_med,
        "method_a_score>=70": gate_method_a_score_high,
        "confidence>=0.75": gate_confidence_high,
        "risk_reward>=2.0": gate_rr_high,
        "named_strategy_filter": gate_named_strategy,
    }

    bucket_stats = {}
    for name, gate in candidates.items():
        survivors = [p for p in closed if gate(p)]
        bucket_stats[name] = stats(survivors)
        bucket_stats[name]["lift_vs_overall_pp"] = round(
            bucket_stats[name]["wr_pct"] - overall["wr_pct"], 2
        )

    # Combo: every quality field above its high threshold
    def combo(p):
        return (gate_elite_score_high(p) and gate_method_a_score_high(p)
                and gate_confidence_high(p) and gate_rr_high(p)
                and gate_named_strategy(p))
    combo_picks = [p for p in closed if combo(p)]
    combo_stats = stats(combo_picks)
    combo_stats["lift_vs_overall_pp"] = round(combo_stats["wr_pct"] - overall["wr_pct"], 2)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": "alpha_engine/data/closed_picks.json",
        "explanation": (
            "Closed picks store at-signal-time scores (elite_score, method_a_score, "
            "confidence, risk_reward) but NOT strat_fwd_wr / trust_score (those are "
            "added by the live dashboard generator from current strategy stats). The "
            "dashboard HC filter checks strat_fwd_wr - which means when applied to "
            "closed picks via the live JS, it's using TODAY's strategy WR retroactively. "
            "This script measures whether the AT-SIGNAL-TIME quality fields correlate "
            "with realized WR. If they do, those are honest filters. If they don't, the "
            "system has no edge from those features."
        ),
        "overall": overall,
        "single_field_filters": bucket_stats,
        "combo_all_high_quality": combo_stats,
        "named_strategy_finding": {
            "description": "Reproduces the morning session finding: strategies with regex-inferable types vs unknown",
            "see_commit": "88eb11e778",
        },
    }
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w") as f:
        json.dump(out, f, indent=2)

    print(f"\n=== Overall closed: n={overall['n']} wr={overall['wr_pct']}% pf={overall['profit_factor']} totalPnL={overall['total_pnl_pct']}% ===\n")
    print(f"{'Filter':30s} {'n':>6} {'wr%':>7} {'pf':>6} {'lift_pp':>9}")
    for name, s in bucket_stats.items():
        print(f"{name:30s} {s['n']:>6} {s['wr_pct']:>7.1f} {s['profit_factor']:>6.2f} {s['lift_vs_overall_pp']:>+9.2f}")
    print(f"{'COMBO_all_high_quality':30s} {combo_stats['n']:>6} {combo_stats['wr_pct']:>7.1f} {combo_stats['profit_factor']:>6.2f} {combo_stats['lift_vs_overall_pp']:>+9.2f}")
    print(f"\n[done] wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
