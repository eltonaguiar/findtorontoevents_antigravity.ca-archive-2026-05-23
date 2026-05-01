#!/usr/bin/env python3
"""
Liquidity / Slippage Stress Test (B14)
=======================================
Offline analysis tool: simulates realistic + stressed slippage on
CRYPTO sidecar picks to measure true profitability before any live flip.

Addresses the gap noted in reports/REMAINING_ACTION_ITEMS_2026_04_30.md §B14:
  "Currently zero slippage realism in the backtest."

Usage:
  python tools/slippage_stress_test.py                 # CRYPTO, markdown report
  python tools/slippage_stress_test.py --asset-class EQUITY
  python tools/slippage_stress_test.py --json          # raw JSON output
  python tools/slippage_stress_test.py --output-dir reports/

Methodology:
  1. Load closed picks from audit_dashboard/data/dashboard_data.json.
  2. Apply class-specific base round-trip cost from tools/data/transaction_costs.json.
  3. Stress-test with STRESS_MULTIPLIER × base cost to simulate thin-market
     fills during 2× average-volume spike days.
  4. Report per-strategy: paper WR/PF/ΣPnL → base-cost → stress.
  5. Flag strategies that flip negative under stress (candidate kill list).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parent.parent
_DASHBOARD_DATA = _REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
_COSTS_FILE = Path(__file__).resolve().parent / "data" / "transaction_costs.json"

# ---------------------------------------------------------------------------
# Cost defaults (overridden by transaction_costs.json if present)
# ---------------------------------------------------------------------------
_DEFAULT_COSTS_BPS = {
    "CRYPTO": 30,
    "EQUITY": 10,
    "FOREX": 8,
    "COMMODITY": 15,
    "ETF": 7,
    "BOND": 4,
    "FUTURES": 8,
}

STRESS_MULTIPLIER = 2.0  # 2x volume-spike scenario


# ---------------------------------------------------------------------------
# Cost loader
# ---------------------------------------------------------------------------
def _load_costs() -> dict[str, int]:
    """Load per-class round-trip bps from transaction_costs.json."""
    if not _COSTS_FILE.exists():
        return dict(_DEFAULT_COSTS_BPS)
    try:
        with open(_COSTS_FILE) as f:
            data = json.load(f)
        return {cls: int(v["round_trip_bps"]) for cls, v in data.items()}
    except Exception:
        return dict(_DEFAULT_COSTS_BPS)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_closed_picks(
    asset_class: Optional[str] = None,
    data_path: Optional[Path] = None,
) -> list[dict]:
    """Load closed picks from dashboard_data.json."""
    path = data_path or _DASHBOARD_DATA
    if not path.exists():
        raise FileNotFoundError(f"dashboard_data.json not found at {path}")
    with open(path) as f:
        data = json.load(f)
    closed = data.get("picks", {}).get("closed", [])
    if asset_class:
        closed = [
            p for p in closed
            if p.get("asset_class", "").upper() == asset_class.upper()
        ]
    return closed


# ---------------------------------------------------------------------------
# Cost application
# ---------------------------------------------------------------------------
def apply_cost(pnl_pct: float, cost_bps: float) -> float:
    """Subtract round-trip transaction cost from a raw PnL percentage."""
    return pnl_pct - (cost_bps / 10_000.0)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
def compute_strategy_stats(picks: list[dict], cost_bps: float) -> dict[str, dict]:
    """
    Aggregate picks per strategy, computing paper + after-cost metrics.

    Parameters
    ----------
    picks     : list of closed pick dicts
    cost_bps  : round-trip cost in basis points

    Returns
    -------
    dict keyed by strategy name, each value containing:
        n, paper_wr, paper_sum_pnl, paper_pf,
        after_cost_wr, after_cost_sum_pnl, after_cost_pf
    """
    buckets: dict[str, list[float]] = defaultdict(list)
    for p in picks:
        raw = p.get("pnl_pct")
        if raw is None:
            continue
        strat = p.get("strategy") or p.get("source_system") or "unknown"
        buckets[strat].append(float(raw))

    results: dict[str, dict] = {}
    for strat, pnl_list in buckets.items():
        n = len(pnl_list)
        wins = sum(1 for p in pnl_list if p > 0)
        paper_wr = wins / n
        paper_sum = sum(pnl_list)
        gross_win = sum(p for p in pnl_list if p > 0)
        gross_loss = abs(sum(p for p in pnl_list if p < 0))
        paper_pf = gross_win / gross_loss if gross_loss > 0 else float("inf")

        adj = [apply_cost(p, cost_bps) for p in pnl_list]
        adj_wins = sum(1 for p in adj if p > 0)
        adj_wr = adj_wins / n
        adj_sum = sum(adj)
        adj_gw = sum(p for p in adj if p > 0)
        adj_gl = abs(sum(p for p in adj if p < 0))
        adj_pf = adj_gw / adj_gl if adj_gl > 0 else float("inf")

        results[strat] = {
            "n": n,
            "paper_wr": paper_wr,
            "paper_sum_pnl": paper_sum,
            "paper_pf": paper_pf,
            "after_cost_wr": adj_wr,
            "after_cost_sum_pnl": adj_sum,
            "after_cost_pf": adj_pf,
        }
    return results


# ---------------------------------------------------------------------------
# Stress runner
# ---------------------------------------------------------------------------
def run_stress_test(
    asset_class: str = "CRYPTO",
    data_path: Optional[Path] = None,
    costs: Optional[dict[str, int]] = None,
) -> dict:
    """Run base + 2x-stressed slippage analysis for one asset class."""
    if costs is None:
        costs = _load_costs()
    picks = load_closed_picks(asset_class, data_path)
    base_bps = costs.get(asset_class, _DEFAULT_COSTS_BPS.get(asset_class, 30))
    stress_bps = int(base_bps * STRESS_MULTIPLIER)

    return {
        "asset_class": asset_class,
        "n_picks": len(picks),
        "base_bps": base_bps,
        "stress_bps": stress_bps,
        "base_stats": compute_strategy_stats(picks, base_bps),
        "stress_stats": compute_strategy_stats(picks, stress_bps),
    }


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------
def format_markdown_report(results: dict) -> str:
    """Render stress-test results as a human-readable markdown table."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ac = results["asset_class"]

    header = [
        f"# Slippage Stress Test — {ac} ({now})",
        "",
        f"**Asset class:** {ac}  ",
        f"**Closed picks analysed:** {results['n_picks']}  ",
        f"**Base cost:** {results['base_bps']}bp round-trip  ",
        f"**Stress cost (2× vol-spike):** {results['stress_bps']}bp round-trip  ",
        "",
        "## Per-Strategy Results",
        "",
        "| Strategy | n | Paper WR | Paper PF | Paper ΣPnL"
        " | Base WR | Base ΣPnL | Stress WR | Stress ΣPnL | Survives? |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]

    base = results["base_stats"]
    stress = results["stress_stats"]
    rows = []
    for strat in sorted(base.keys(), key=lambda s: base[s]["paper_sum_pnl"], reverse=True):
        b = base[strat]
        s = stress.get(strat, {})
        survives = "✅" if s.get("after_cost_sum_pnl", -999) > 0 else "❌"
        pf_str = f"{b['paper_pf']:.2f}" if b["paper_pf"] != float("inf") else "∞"
        rows.append(
            f"| {strat} | {b['n']} "
            f"| {b['paper_wr']:.0%} | {pf_str} | {b['paper_sum_pnl']:+.2%} "
            f"| {b['after_cost_wr']:.0%} | {b['after_cost_sum_pnl']:+.2%} "
            f"| {s.get('after_cost_wr', 0):.0%} "
            f"| {s.get('after_cost_sum_pnl', 0):+.2%} "
            f"| {survives} |"
        )

    stress_survivors = [s for s, d in stress.items() if d.get("after_cost_sum_pnl", -999) > 0]
    summary = [
        "",
        "## Summary",
        "",
        f"- **Strategies surviving 2× stress:** {len(stress_survivors)}/{len(base)}",
    ]
    if stress_survivors:
        summary.append(f"- **Survivors:** {', '.join(sorted(stress_survivors))}")
    else:
        summary.append(
            "- ⚠ **No strategies survive 2× volume-spike slippage.** "
            "Do NOT flip CRYPTO sidecars to live until WR improves."
        )

    methodology = [
        "",
        "## Methodology",
        "",
        "- Base cost: round-trip spread + commission (class-specific bps from "
        "`tools/data/transaction_costs.json`).",
        "- Stress test: 2× base cost — simulates wide bid-ask spreads on "
        "high-volatility / thin-market days.",
        "- A strategy 'survives stress' if after-cost ΣPnL > 0 under the 2× scenario.",
        "- Profit Factor = gross_win / gross_loss computed on after-cost PnL list.",
        "",
        "*Generated by `tools/slippage_stress_test.py`*",
    ]

    return "\n".join(header + rows + summary + methodology)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Offline slippage stress test for pick classes (B14)"
    )
    parser.add_argument(
        "--asset-class",
        default="CRYPTO",
        choices=list(_DEFAULT_COSTS_BPS.keys()),
        help="Asset class to analyse (default: CRYPTO)",
    )
    parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directory for markdown report (default: reports/)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print raw JSON to stdout instead of writing markdown",
    )
    args = parser.parse_args(argv)

    results = run_stress_test(args.asset_class)

    if args.json:
        print(json.dumps(results, indent=2, default=str))
        return

    report = format_markdown_report(results)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now(timezone.utc).strftime("%Y_%m_%d")
    out_path = out_dir / f"slippage_stress_{args.asset_class.lower()}_{date_str}.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"Report written to {out_path}")


if __name__ == "__main__":
    main()
