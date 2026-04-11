"""Audit the confidence>=0.85 inversion in dashboard_data.json picks.recent_closed.

Closes open question D from `SESSION_INSIGHTS_2026-04-11.md` (tgt115vn /
claude-opus-4-6).

Background: tgt115vn found that the `confidence` field has a non-monotonic
relationship with realized WR. Picks with `confidence >= 0.75` give a +6.4pp
lift over baseline, but picks with `confidence >= 0.85` invert to -3.7pp.
Hypothesis: a small set of overconfident strategies (overfit ML models, or
strategies that cap their confidence output at 0.85 by convention) dominate
the high-confidence bucket and drag down the WR.

This tool tests the hypothesis by:

  1. Computing per-band WR / PF / PnL across confidence bands [0, 0.5),
     [0.5, 0.6), ..., [0.85, 0.9), [0.9, 0.95), [0.95, 1.0]
  2. Bucketing the high-confidence (>=0.85) picks by source_system, strategy,
     and direction
  3. Identifying the strategies that drag the bucket negative
  4. Cross-checking each drain against the Gate 10 v3 score>=70 / elite>=60 /
     method_a>=70 paths to determine whether the drains are admitted purely
     via the conf>=0.75 path (in which case excluding them is a clean fix)
  5. Showing the conf>=0.75 bucket WR / PnL before and after blocking the
     drain strategies

Read-only on `audit_dashboard/data/dashboard_data.json`. Output written to
`alpha_engine/data/confidence_inversion_audit.json`. Prints summary to stdout.

Usage:
    python tools/audit_confidence_inversion.py
    python tools/audit_confidence_inversion.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

REPO = Path(__file__).resolve().parents[1]
DASH = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
OUT = REPO / "alpha_engine" / "data" / "confidence_inversion_audit.json"

# Confidence bands to evaluate
BANDS = [
    ("<0.50", 0.0, 0.50),
    ("0.50-0.60", 0.50, 0.60),
    ("0.60-0.70", 0.60, 0.70),
    ("0.70-0.75", 0.70, 0.75),
    ("0.75-0.80", 0.75, 0.80),
    ("0.80-0.85", 0.80, 0.85),
    ("0.85-0.90", 0.85, 0.90),
    ("0.90-0.95", 0.90, 0.95),
    (">=0.95", 0.95, 1.0001),
]

# Cutoffs for "drain strategy" — must have n >= MIN_N and avg_pnl < 0
HIGH_CONF_THRESHOLD = 0.85
DRAIN_MIN_N = 4  # require at least 4 picks before flagging a strategy as a drain
DRAIN_AVG_PNL_MAX = 0.0  # avg pnl below this counts as a drain


def _conf(p: dict) -> float:
    v = float(p.get("confidence") or 0)
    return v / 100.0 if v > 1 else v


def _pnl(p: dict) -> float:
    try:
        return float(p.get("pnl_pct") or 0)
    except (TypeError, ValueError):
        return 0.0


def _stat(picks: List[dict]) -> Dict[str, float]:
    n = len(picks)
    if n == 0:
        return {"n": 0, "wr_pct": 0.0, "tot_pnl_pct": 0.0, "avg_pnl_pct": 0.0, "pf": 0.0}
    pnls = [_pnl(p) for p in picks]
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x < 0]
    gross_w = sum(wins)
    gross_l = -sum(losses)
    if gross_l > 0:
        pf = gross_w / gross_l
    elif gross_w > 0:
        pf = 99.99  # all-wins sentinel (matches strategy_prover convention)
    else:
        pf = 0.0
    return {
        "n": n,
        "wr_pct": round(len(wins) / n * 100, 3),
        "tot_pnl_pct": round(sum(pnls), 3),
        "avg_pnl_pct": round(sum(pnls) / n, 4),
        "pf": round(pf, 3),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    d = json.loads(DASH.read_text(encoding="utf-8"))
    rc = d["picks"]["recent_closed"]
    n_total = len(rc)

    # ------------------------------------------------------------------
    # 1. Per-band WR breakdown
    # ------------------------------------------------------------------
    band_results = []
    for label, lo, hi in BANDS:
        sub = [p for p in rc if lo <= _conf(p) < hi]
        s = _stat(sub)
        s["band"] = label
        s["lo"] = lo
        s["hi"] = hi
        band_results.append(s)

    # ------------------------------------------------------------------
    # 2. High-confidence bucket breakdown by source / strategy / direction
    # ------------------------------------------------------------------
    high = [p for p in rc if _conf(p) >= HIGH_CONF_THRESHOLD]
    high_overall = _stat(high)
    high_overall["confidence_threshold"] = HIGH_CONF_THRESHOLD

    by_source: Dict[str, List[dict]] = defaultdict(list)
    by_strategy: Dict[str, List[dict]] = defaultdict(list)
    by_direction: Dict[str, List[dict]] = defaultdict(list)
    for p in high:
        by_source[(p.get("source_system") or "<empty>")].append(p)
        by_strategy[(p.get("strategy") or "<empty>")].append(p)
        d_str = (p.get("direction") or p.get("signal_type") or "").upper()
        by_direction[d_str or "<empty>"].append(p)

    src_rows = sorted(
        ({"source_system": s, **_stat(picks)} for s, picks in by_source.items()),
        key=lambda r: -r["n"],
    )
    strat_rows = sorted(
        ({"strategy": s, **_stat(picks)} for s, picks in by_strategy.items()),
        key=lambda r: -r["n"],
    )
    dir_rows = sorted(
        ({"direction": d, **_stat(picks)} for d, picks in by_direction.items()),
        key=lambda r: -r["n"],
    )

    # ------------------------------------------------------------------
    # 3. Identify drain strategies — n >= DRAIN_MIN_N and avg_pnl < 0
    # ------------------------------------------------------------------
    drain_strategies = [
        r for r in strat_rows if r["n"] >= DRAIN_MIN_N and r["avg_pnl_pct"] < DRAIN_AVG_PNL_MAX
    ]
    drain_strategy_names = [r["strategy"] for r in drain_strategies]

    # ------------------------------------------------------------------
    # 4. Cross-check drains against Gate 10 v3 paths
    # ------------------------------------------------------------------
    gate10_check = []
    for s in drain_strategy_names:
        all_strat_picks = [p for p in rc if (p.get("strategy") or "") == s]
        admitted_score70 = [p for p in all_strat_picks if (p.get("score") or 0) >= 70]
        admitted_elite60 = [p for p in all_strat_picks if (p.get("elite_score") or 0) >= 60]
        admitted_methodA70 = [p for p in all_strat_picks if (p.get("method_a_score") or 0) >= 70]
        admitted_conf75 = [p for p in all_strat_picks if _conf(p) >= 0.75]
        admitted_any = [
            p for p in all_strat_picks
            if (p.get("score") or 0) >= 70
            or (p.get("elite_score") or 0) >= 60
            or _conf(p) >= 0.75
        ]
        gate10_check.append({
            "strategy": s,
            "total_picks": len(all_strat_picks),
            "admitted_score70": _stat(admitted_score70),
            "admitted_elite60": _stat(admitted_elite60),
            "admitted_methodA70": _stat(admitted_methodA70),
            "admitted_conf75_only": _stat(admitted_conf75),
            "net_admitted_gate10v3": _stat(admitted_any),
            "exclusively_via_conf_path": (
                len(admitted_score70) == 0
                and len(admitted_elite60) == 0
                and len(admitted_methodA70) == 0
                and len(admitted_conf75) > 0
            ),
        })

    # ------------------------------------------------------------------
    # 5. Effect of blocking the drains from the conf>=0.75 path
    # ------------------------------------------------------------------
    all_conf75 = [p for p in rc if _conf(p) >= 0.75]
    cleaned_conf75 = [
        p for p in all_conf75 if (p.get("strategy") or "") not in set(drain_strategy_names)
    ]
    fix_impact = {
        "before": _stat(all_conf75),
        "after_blocking_drains": _stat(cleaned_conf75),
        "drains_blocked": drain_strategy_names,
    }
    fix_impact["delta_n"] = fix_impact["after_blocking_drains"]["n"] - fix_impact["before"]["n"]
    fix_impact["delta_wr_pp"] = round(
        fix_impact["after_blocking_drains"]["wr_pct"] - fix_impact["before"]["wr_pct"], 3
    )
    fix_impact["delta_total_pnl_pct"] = round(
        fix_impact["after_blocking_drains"]["tot_pnl_pct"] - fix_impact["before"]["tot_pnl_pct"], 3
    )

    # ------------------------------------------------------------------
    # 6. Verdict
    # ------------------------------------------------------------------
    if (
        fix_impact["delta_wr_pp"] > 0
        and fix_impact["delta_total_pnl_pct"] > 0
        and len(drain_strategy_names) > 0
    ):
        verdict = (
            f"INVERSION SOURCE IDENTIFIED: {len(drain_strategy_names)} drain strategies "
            f"({', '.join(drain_strategy_names[:5])}) admitted to the conf>=0.75 path with "
            f"net negative PnL. Blocking them improves the conf>=0.75 bucket by "
            f"{fix_impact['delta_wr_pp']:+.2f}pp WR / "
            f"{fix_impact['delta_total_pnl_pct']:+.2f}% PnL. Recommended: add an "
            f"exclude_strategies list to the Gate 10 v3 confidence-path check, OR drop "
            f"the conf>=0.75 path entirely (since the lift comes mainly from the 0.75-0.80 "
            f"sub-band and the 0.85+ tail inverts)."
        )
    else:
        verdict = "No clean inversion source found — the metric itself may be broken or the bucket is too small."

    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "data_source": str(DASH.relative_to(REPO)),
        "n_picks_total": n_total,
        "high_conf_threshold": HIGH_CONF_THRESHOLD,
        "drain_min_n": DRAIN_MIN_N,
        "drain_avg_pnl_max": DRAIN_AVG_PNL_MAX,
        "confidence_band_breakdown": band_results,
        "high_conf_bucket": {
            "overall": high_overall,
            "by_source_system": src_rows,
            "by_strategy_top": strat_rows[:20],
            "by_direction": dir_rows,
        },
        "drain_strategies": drain_strategies,
        "gate10v3_cross_check": gate10_check,
        "fix_impact": fix_impact,
        "verdict": verdict,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print(f"\nConfidence Inversion Audit - {payload['ts']}")
    print(f"  data: {DASH.relative_to(REPO)}    picks: {n_total}    output: {OUT.relative_to(REPO)}\n")

    print(f"VERDICT: {verdict}\n")

    print("=== Confidence band WR breakdown ===")
    print(f"  {'band':>10}  {'n':>5}  {'WR%':>7}  {'TotPnL%':>10}  {'avgPnL%':>9}  {'PF':>6}")
    for r in band_results:
        if r["n"] == 0:
            continue
        print(f"  {r['band']:>10}  {r['n']:>5}  {r['wr_pct']:>6.1f}%  {r['tot_pnl_pct']:>9.2f}%  {r['avg_pnl_pct']:>8.3f}%  {r['pf']:>6.2f}")
    print()

    print(f"=== High-confidence bucket (conf>={HIGH_CONF_THRESHOLD}, n={high_overall['n']}) ===")
    print(f"  WR: {high_overall['wr_pct']:.1f}%  TotPnL: {high_overall['tot_pnl_pct']:.2f}%  avgPnL: {high_overall['avg_pnl_pct']:.3f}%  PF: {high_overall['pf']:.2f}")
    print()

    print(f"=== Drain strategies (n>={DRAIN_MIN_N}, avg_pnl<{DRAIN_AVG_PNL_MAX}) — {len(drain_strategies)} found ===")
    print(f"  {'strategy':40}  {'n':>4}  {'WR%':>6}  {'avgPnL%':>9}  {'TotPnL%':>10}")
    for r in drain_strategies:
        print(f"  {r['strategy'][:40]:40}  {r['n']:>4}  {r['wr_pct']:>5.1f}%  {r['avg_pnl_pct']:>8.3f}%  {r['tot_pnl_pct']:>9.2f}%")
    print()

    print("=== Gate 10 v3 cross-check (does score>=70 / elite>=60 / method_a>=70 already exclude these?) ===")
    print(f"  {'strategy':35}  {'tot':>4}  {'s>=70':>6}  {'e>=60':>6}  {'mA>=70':>7}  {'cnf75':>6}  {'conf-only?':>11}")
    for r in gate10_check:
        excl = "YES" if r["exclusively_via_conf_path"] else "no"
        print(
            f"  {r['strategy'][:35]:35}  {r['total_picks']:>4}  "
            f"{r['admitted_score70']['n']:>6}  {r['admitted_elite60']['n']:>6}  "
            f"{r['admitted_methodA70']['n']:>7}  {r['admitted_conf75_only']['n']:>6}  {excl:>11}"
        )
    print()

    print("=== Fix impact: block drains from conf>=0.75 path ===")
    print(f"  {'metric':>20}  {'before':>10}  {'after':>10}  {'delta':>10}")
    b = fix_impact["before"]
    a = fix_impact["after_blocking_drains"]
    print(f"  {'n picks':>20}  {b['n']:>10}  {a['n']:>10}  {fix_impact['delta_n']:>+10}")
    print(f"  {'WR %':>20}  {b['wr_pct']:>9.2f}%  {a['wr_pct']:>9.2f}%  {fix_impact['delta_wr_pp']:>+9.2f}pp")
    print(f"  {'TotPnL %':>20}  {b['tot_pnl_pct']:>9.2f}%  {a['tot_pnl_pct']:>9.2f}%  {fix_impact['delta_total_pnl_pct']:>+9.2f}%")
    print(f"  {'avg PnL %':>20}  {b['avg_pnl_pct']:>9.3f}%  {a['avg_pnl_pct']:>9.3f}%  {a['avg_pnl_pct']-b['avg_pnl_pct']:>+9.3f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
