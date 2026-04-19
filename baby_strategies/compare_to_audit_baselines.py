#!/usr/bin/env python3
"""
Compare baby-strategy backtest JSON to published /audit baselines.

The live audit book (findtorontoevents.ca/audit) is NOT the same universe as
yfinance daily backtests — use this as a **parallel metric screen** only.

Source for baseline numbers: docs/AUDIT_EDGE_REVIEW_2026-04-15.md (validated
`recent_closed` slice, n=3500 unless noted).

Run after: `python backtest_asset_class_baby_strategies.py`
Input default: `new_asset_class_backtest_results.json`
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]

# --- Audit reference cohorts (see AUDIT_EDGE_REVIEW_2026-04-15.md §5) ---
AUDIT = {
    "validated_closed_n3500": {
        "win_rate_pct": 42.74,
        "mean_pnl_pct": -0.046,
        "description": "All recent_closed rows passing _is_valid_resolved_pick",
    },
    "passes_smart_gate_OPEN_counterfactual": {
        "n": 263,
        "win_rate_pct": 60.46,
        "mean_pnl_pct": 0.59,
        "description": "OPEN rows that would pass smart gate (counterfactual)",
    },
    "high_conviction_node_eval": {
        "n": 291,
        "win_rate_pct": 65.98,
        "mean_pnl_pct": 0.97,
        "description": "passesHighConvictionPick (hc_batch_eval.js)",
    },
}


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _aggregate_by_strategy(rows: list[dict]) -> dict[str, dict[str, float]]:
    """Weighted by trade count."""
    by_strat: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_strat[r["strategy"]].append(r)

    out: dict[str, dict[str, float]] = {}
    for name, items in by_strat.items():
        trades = sum(int(x["trades"]) for x in items)
        if trades <= 0:
            continue
        w_wr = sum(float(x["win_rate"]) * int(x["trades"]) for x in items)
        w_pf = sum(float(x["profit_factor"]) * int(x["trades"]) for x in items)
        w_avg = sum(float(x["avg_trade_pct"]) * int(x["trades"]) for x in items)
        out[name] = {
            "symbols": len(items),
            "trades": trades,
            "win_rate_pct": round(w_wr / trades, 2),
            "profit_factor": round(w_pf / trades, 2),
            "avg_trade_pct": round(w_avg / trades, 4),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).resolve().parent / "new_asset_class_backtest_results.json",
        help="Backtest JSON from backtest_asset_class_baby_strategies.py",
    )
    ap.add_argument("--json", action="store_true", help="Print machine-readable summary")
    args = ap.parse_args()

    if not args.input.is_file():
        print(f"Missing {args.input}; run backtest_asset_class_baby_strategies.py first.", file=sys.stderr)
        return 2

    payload = _load_json(args.input)
    rows = payload.get("results") or []
    agg = _aggregate_by_strategy(rows)

    baseline_wr = AUDIT["validated_closed_n3500"]["win_rate_pct"]
    baseline_m = AUDIT["validated_closed_n3500"]["mean_pnl_pct"]
    smart_wr = AUDIT["passes_smart_gate_OPEN_counterfactual"]["win_rate_pct"]
    smart_m = AUDIT["passes_smart_gate_OPEN_counterfactual"]["mean_pnl_pct"]

    beats_pool: list[str] = []
    beats_smart: list[str] = []

    for name, m in sorted(agg.items(), key=lambda x: -x[1]["profit_factor"]):
        wr_ok = m["win_rate_pct"] >= baseline_wr and m["avg_trade_pct"] >= baseline_m
        pf_ok = m["profit_factor"] >= 1.0
        if wr_ok and pf_ok and m["trades"] >= 20:
            beats_pool.append(name)
        if (
            m["win_rate_pct"] >= smart_wr
            and m["avg_trade_pct"] >= smart_m
            and m["profit_factor"] >= 1.0
            and m["trades"] >= 20
        ):
            beats_smart.append(name)

    report = {
        "audit_baseline_source": "docs/AUDIT_EDGE_REVIEW_2026-04-15.md §5",
        "audit_baselines": AUDIT,
        "strategies_aggregated": agg,
        "beats_validated_pool_wr_and_mean_vs_baseline_pf_ge_1_min20_trades": beats_pool,
        "beats_smart_gate_counterfactual_wr_mean_pf_min20_trades": beats_smart,
        "disclaimer": "Backtest universe != audit pick universe; use for screening only.",
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print("=== Audit baseline (validated closed pool) ===")
    print(f"  Win rate {baseline_wr}%  |  mean PnL {baseline_m}% per trade\n")
    print("=== Smart-gate counterfactual (stretch target) ===")
    print(
        f"  Win rate {smart_wr}%  |  mean PnL {smart_m}%  (n={AUDIT['passes_smart_gate_OPEN_counterfactual']['n']})\n"
    )
    print("=== Baby strategies (weighted by trades across symbols) ===")
    for name, m in sorted(agg.items(), key=lambda x: -x[1]["profit_factor"]):
        print(
            f"  {name}: trades={m['trades']}  WR={m['win_rate_pct']}%  "
            f"PF={m['profit_factor']}  avgTrade={m['avg_trade_pct']}%"
        )

    print("\n--- Screen: beat validated pool (WR + avg trade vs baseline, PF>=1, min 20 trades) ---")
    if beats_pool:
        for n in beats_pool:
            print(f"  [+] {n}")
    else:
        print("  (none)")

    print("\n--- Stretch: beat smart-gate counterfactual WR + mean (same gates) ---")
    if beats_smart:
        for n in beats_smart:
            print(f"  [*] {n}")
    else:
        print("  (none)")

    print("\n" + report["disclaimer"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
