#!/usr/bin/env python3
"""
Liquidity / Slippage Stress Test — B14

Answers: "Would these strategies still be profitable if slippage doubled
(e.g., during a vol spike or thin-market episode)?"

For each (strategy, asset_class) pocket with n >= min_n closed picks:
  BASE:   subtract round-trip cost_pct per trade (from transaction_costs.json)
  STRESS: subtract cost_pct * stress_multiplier per trade

Emits:
  reports/slippage_stress_<YYYYMMDD>.md  — human-readable report
  tools/data/slippage_stress_latest.json — machine-readable artifact

Wire-Up Rule: OPT-IN SIDECAR — no production caller in this PR.
Wiring plan: tools/forward_edge_audit.py will call run_stress_test() as a
sub-step to include stress results alongside its after-cost audit
(follow-up PR, target function: forward_edge_audit.run_audit).

Usage:
  python tools/slippage_stress_test.py [--all-classes] [--min-n N]
    [--stress-multiplier M] [--save] [--date YYYY-MM-DD]
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
TX_COSTS_FILE = REPO_ROOT / "tools" / "data" / "transaction_costs.json"
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
CLOSED_PICKS_FILE = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"
OUTPUT_DIR = REPO_ROOT / "reports"
ARTIFACT_PATH = REPO_ROOT / "tools" / "data" / "slippage_stress_latest.json"

DEFAULT_STRESS_MULTIPLIER = 2.0
DEFAULT_MIN_N = 10


def load_tx_costs() -> dict:
    """Return {asset_class: cost_pct} from transaction_costs.json."""
    with open(TX_COSTS_FILE) as f:
        data = json.load(f)
    return {k: v["cost_pct"] for k, v in data["costs"].items()}


def load_closed_picks(path: str | None = None) -> list:
    """
    Load closed picks from best available source.
    Priority: dashboard_data.json (percent pnl_pct + asset_class) >
              alpha_engine/data/closed_picks.json (fractional pnl_pct).
    Returns list of dicts with normalised pnl_pct in PERCENT form.
    """
    # Primary: dashboard_data recent_closed
    if path is None or path == str(DASHBOARD_DATA):
        src = DASHBOARD_DATA
        if src.exists():
            with open(src) as f:
                d = json.load(f)
            picks = d.get("picks", {}).get("recent_closed", [])
            if picks:
                return picks  # pnl_pct already in percent form

    # Fallback: closed_picks.json (pnl_pct fractional → multiply by 100)
    fallback = Path(path) if path else CLOSED_PICKS_FILE
    if fallback.exists():
        with open(fallback) as f:
            picks = json.load(f)
        if isinstance(picks, list):
            normalised = []
            for p in picks:
                p2 = dict(p)
                if p2.get("pnl_pct") is not None:
                    # Detect fractional form: if abs value < 0.5 treat as fraction
                    v = p2["pnl_pct"]
                    if isinstance(v, (int, float)) and abs(v) < 0.5:
                        p2["pnl_pct"] = v * 100
                normalised.append(p2)
            return normalised
        return picks

    return []


def apply_cost(pnl_pct: float, cost_pct: float) -> float:
    """Subtract round-trip cost from a single trade's PnL (percent form)."""
    return pnl_pct - cost_pct


def compute_strategy_stats(
    picks: list, costs: dict, stress_multiplier: float = 1.0
) -> list:
    """
    Aggregate per-(strategy, asset_class) pocket stats with stress applied.

    pnl_pct is expected in PERCENT form (e.g., 2.5 = 2.5%).
    cost_pct from costs dict is also in percent form (e.g., 0.30 = 30bp).
    stress_multiplier scales the cost; 2.0 = 2× cost per trade.
    """
    buckets: dict = defaultdict(list)
    for p in picks:
        strat = (p.get("strategy") or "unknown").strip()
        ac = (p.get("asset_class") or "UNKNOWN").upper()
        pnl = p.get("pnl_pct")
        if pnl is None:
            continue
        buckets[(strat, ac)].append((p, float(pnl)))

    rows = []
    for (strat, ac), bucket_entries in buckets.items():
        n = len(bucket_entries)
        pnls = [pnl for _, pnl in bucket_entries]
        wins = sum(1 for p, _ in bucket_entries if str(p.get("status", "")).upper() == "WON")

        cost_pct = costs.get(ac, costs.get("UNKNOWN", 0.20))
        stressed_cost_pct = cost_pct * stress_multiplier

        sum_pnl = sum(pnls)
        after_cost_sum = sum_pnl - (n * cost_pct)
        after_stress_sum = sum_pnl - (n * stressed_cost_pct)

        rows.append({
            "strategy": strat,
            "asset_class": ac,
            "n": n,
            "wins": wins,
            "wr_pct": round(100.0 * wins / n, 1) if n > 0 else 0.0,
            "sum_pnl_pct": round(sum_pnl, 2),
            "after_cost_sum_pct": round(after_cost_sum, 2),
            "after_stress_sum_pct": round(after_stress_sum, 2),
            "cost_pct": cost_pct,
            "stressed_cost_pct": round(stressed_cost_pct, 4),
            "survives_base": after_cost_sum > 0,
            "survives_stress": after_stress_sum > 0,
        })
    return rows


def run_stress_test(
    picks: list | None = None,
    stress_multiplier: float = DEFAULT_STRESS_MULTIPLIER,
    min_n: int = DEFAULT_MIN_N,
    asset_classes: list | None = None,
) -> dict:
    """
    Run base + stress analysis. Returns a result dict with:
      base_survivors, stress_survivors, stress_victims (pass base, fail stress),
      and all strategy rows.
    """
    costs = load_tx_costs()
    if picks is None:
        picks = load_closed_picks()

    if asset_classes:
        ac_upper = [a.upper() for a in asset_classes]
        picks = [p for p in picks if (p.get("asset_class") or "UNKNOWN").upper() in ac_upper]

    rows = compute_strategy_stats(picks, costs, stress_multiplier=stress_multiplier)
    rows = [r for r in rows if r["n"] >= min_n]
    rows.sort(key=lambda r: (-r["n"], r["strategy"]))

    base_survivors = [r for r in rows if r["survives_base"]]
    stress_survivors = [r for r in rows if r["survives_stress"]]
    stress_victims = [r for r in rows if r["survives_base"] and not r["survives_stress"]]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stress_multiplier": stress_multiplier,
        "min_n": min_n,
        "total_pockets": len(rows),
        "base_survivors_count": len(base_survivors),
        "stress_survivors_count": len(stress_survivors),
        "stress_victims_count": len(stress_victims),
        "danger": len(stress_survivors) == 0,
        "strategies": rows,
        "base_survivors": [f"{r['strategy']}@{r['asset_class']}" for r in base_survivors],
        "stress_survivors": [f"{r['strategy']}@{r['asset_class']}" for r in stress_survivors],
        "stress_victims": [f"{r['strategy']}@{r['asset_class']}" for r in stress_victims],
    }


def format_markdown_report(results: dict) -> str:
    """Format the stress test results as a Markdown report."""
    lines = [
        "# Slippage Stress Test Report",
        f"Generated: {results['generated_at']}  ",
        f"Stress multiplier: **{results['stress_multiplier']}×** base round-trip cost  ",
        f"Min n per pocket: {results['min_n']}  ",
        "",
    ]

    if results.get("danger"):
        lines += [
            "⚠️ **DANGER: ZERO strategies survive the stress scenario.**",
            "No pocket has positive after-cost PnL at the stress multiplier.",
            "All positive paper PnL is consumed by realistic adverse slippage.",
            "",
        ]

    rows = results.get("strategies", [])
    lines += [
        f"**{results['total_pockets']} pockets** (strategy × asset-class) with n ≥ {results['min_n']}  ",
        f"Base survivors: **{results['base_survivors_count']}** (positive after base cost)  ",
        f"Stress survivors: **{results['stress_survivors_count']}** (positive after {results['stress_multiplier']}× cost)  ",
        f"Stress victims: **{results['stress_victims_count']}** (pass base, fail stress)  ",
        "",
    ]

    if rows:
        lines += [
            "## Strategy × Class Results",
            "",
            "| Strategy | Class | n | WR% | Paper ΣPnL | After-Base ΣPnL | After-Stress ΣPnL | Base✓ | Stress✓ |",
            "|---|---|---:|---:|---:|---:|---:|:---:|:---:|",
        ]
        for r in rows:
            base_icon = "✅" if r["survives_base"] else "❌"
            stress_icon = "✅" if r["survives_stress"] else "❌"
            lines.append(
                f"| {r['strategy']} | {r['asset_class']} | {r['n']} | {r['wr_pct']}% "
                f"| {r['sum_pnl_pct']:+.1f}% | {r['after_cost_sum_pct']:+.1f}% "
                f"| {r['after_stress_sum_pct']:+.1f}% | {base_icon} | {stress_icon} |"
            )
        lines.append("")

    if results.get("stress_victims"):
        lines += [
            "## ⚠ Stress Victims (pass base, fail stress)",
            "These pockets appear profitable at base cost but are wiped out by 2× slippage:",
            "",
        ]
        for sv in results["stress_victims"]:
            lines.append(f"- {sv}")
        lines.append("")

    if results.get("stress_survivors"):
        lines += [
            "## ✅ Stress Survivors",
            f"These pockets remain profitable even at {results['stress_multiplier']}× cost:",
            "",
        ]
        for ss in results["stress_survivors"]:
            lines.append(f"- {ss}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Liquidity / Slippage Stress Test (B14)")
    parser.add_argument("--stress-multiplier", type=float, default=DEFAULT_STRESS_MULTIPLIER,
                        help="Cost multiplier for stress scenario (default: 2.0)")
    parser.add_argument("--min-n", type=int, default=DEFAULT_MIN_N,
                        help="Minimum closed picks per (strategy, class) pocket (default: 10)")
    parser.add_argument("--all-classes", action="store_true",
                        help="Include all asset classes (default: all)")
    parser.add_argument("--asset-class", nargs="+", metavar="CLASS",
                        help="Limit to specific asset class(es)")
    parser.add_argument("--save", action="store_true",
                        help="Save report + JSON artifact to disk")
    parser.add_argument("--date", default=None,
                        help="Date string for output filenames (default: today)")
    args = parser.parse_args()

    asset_classes = args.asset_class if args.asset_class else None
    results = run_stress_test(
        stress_multiplier=args.stress_multiplier,
        min_n=args.min_n,
        asset_classes=asset_classes,
    )

    report = format_markdown_report(results)
    print(report)

    if args.save:
        date_str = args.date or datetime.now(timezone.utc).strftime("%Y%m%d")
        md_path = OUTPUT_DIR / f"slippage_stress_{date_str}.md"
        OUTPUT_DIR.mkdir(exist_ok=True)
        md_path.write_text(report)
        ARTIFACT_PATH.parent.mkdir(exist_ok=True)
        ARTIFACT_PATH.write_text(json.dumps(results, indent=2))
        print(f"\nSaved: {md_path}", file=sys.stderr)
        print(f"Saved: {ARTIFACT_PATH}", file=sys.stderr)


if __name__ == "__main__":
    main()
