#!/usr/bin/env python3
"""FOREX Unblock Tracker — monitors resolved FOREX picks and alerts when threshold met."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from edge_filter_engine_v3 import compute_filter_metrics, classify_strategy_asset_class

DASHBOARD_JSON = Path("audit_dashboard/data/dashboard_data.json")


def load_dashboard() -> dict:
    return json.loads(DASHBOARD_JSON.read_text(encoding="utf-8"))


def run_tracker():
    dashboard = load_dashboard()
    recent_closed = dashboard["picks"].get("recent_closed", [])
    forex = [p for p in recent_closed if p.get("asset_class") == "FOREX"]

    if not forex:
        print("No FOREX picks found.")
        return

    total = len(forex)
    by_strat = {}
    for p in forex:
        s = p.get("strategy", "unknown")
        by_strat.setdefault(s, []).append(p)

    print(f"=== FOREX Unblock Tracker ===  total resolved={total}")
    print(f"{'Strategy':<40s} {'n':>4s} {'WR':>6s} {'PF':>6s}")
    print("-" * 60)

    best = None
    for strat, picks in sorted(by_strat.items(), key=lambda x: -len(x[1])):
        m = compute_filter_metrics(picks)
        print(f"{strat:<40s} {m['n']:>4d} {m['wr']:>5.1%} {m['pf']:>6.2f}")
        if m["n"] >= 20 and m["pf"] >= 1.3 and m["wr"] >= 0.50:
            if best is None or m["n"] > best["n"]:
                best = {"strategy": strat, **m}

    print("-" * 60)
    if best and best["n"] >= 30:
        print(f"\n✅ UNBLOCK RECOMMENDED: {best['strategy']}")
        print(f"   n={best['n']} WR={best['wr']:.1%} PF={best['pf']:.2f}")
    else:
        need = 30 - (best["n"] if best else 0)
        print(f"\n❌ BLOCKED: need {need} more picks (closest strategy: {best['strategy'] if best else 'none'}, n={best['n'] if best else 0})")


if __name__ == "__main__":
    run_tracker()
