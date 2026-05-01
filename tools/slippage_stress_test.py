#!/usr/bin/env python3
"""
Liquidity / Slippage Stress Test (B14)
=======================================
Offline analysis tool: simulates realistic + stressed slippage on
CRYPTO (and other class) closed picks to measure true profitability
before any live-capital flip.

Addresses the gap noted in reports/REMAINING_ACTION_ITEMS_2026_04_30.md §B14:
  "Currently zero slippage realism in the backtest."

Usage:
  python tools/slippage_stress_test.py                 # CRYPTO, stdout
  python tools/slippage_stress_test.py --asset-class EQUITY
  python tools/slippage_stress_test.py --save          # write to reports/
  python tools/slippage_stress_test.py --json          # raw JSON
  python tools/slippage_stress_test.py --all-classes   # run all classes

Data sources (tried in order until one is found):
  1. audit_trail/data/universal_resolved_picks.json  (flat list, ~1 MB)
  2. alpha_engine/data/closed_picks.json             (flat list, small)
  3. audit_dashboard/data/dashboard_data.json        (picks.closed key, ~8 MB)

Schema note: pnl_pct values are in PERCENT UNITS (e.g. -2.0 means -2%,
5.55 means +5.55%).  Cost is converted from basis-points to percent:
  30 bp = 30 / 100 = 0.30 percent.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parent.parent
_COSTS_FILE = Path(__file__).resolve().parent / "data" / "transaction_costs.json"

_DATA_SOURCES = [
    _REPO_ROOT / "audit_trail" / "data" / "universal_resolved_picks.json",
    _REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json",
    _REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json",
]

# ---------------------------------------------------------------------------
# Cost defaults (overridden by transaction_costs.json if present)
# ---------------------------------------------------------------------------
_DEFAULT_COSTS_BPS: dict[str, int] = {
    "CRYPTO": 30,
    "EQUITY": 10,
    "FOREX": 8,
    "COMMODITY": 15,
    "ETF": 7,
    "BOND": 4,
    "FUTURES": 8,
}

# 2x volume-spike scenario (can be overridden via --stress-multiplier)
DEFAULT_STRESS_MULTIPLIER = 2.0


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
def _picks_from_file(path: Path, asset_class: Optional[str]) -> list[dict]:
    """Load closed picks from one data file, normalising schema differences."""
    with open(path) as f:
        raw = json.load(f)

    # Accept: flat list, {picks:[...]}, {picks:{closed:[...]}}
    if isinstance(raw, list):
        picks = raw
    elif isinstance(raw, dict):
        if "picks" in raw:
            sub = raw["picks"]
            if isinstance(sub, list):
                picks = sub
            elif isinstance(sub, dict):
                picks = sub.get("closed", [])
            else:
                picks = []
        else:
            picks = []
    else:
        picks = []

    # Filter to closed status
    picks = [
        p for p in picks
        if str(p.get("status", "")).upper() in {"CLOSED", "TP_HIT", "SL_HIT",
                                                  "TIME_EXPIRED", "EXPIRED"}
        or "pnl_pct" in p and p["pnl_pct"] is not None
    ]

    if asset_class:
        ac_upper = asset_class.upper()
        picks = [
            p for p in picks
            if (
                p.get("asset_class", "").upper() == ac_upper
                or p.get("category", "").upper() == ac_upper
                or (ac_upper == "CRYPTO" and p.get("category", "").lower() == "crypto")
            )
        ]
    return picks


def load_closed_picks(
    asset_class: Optional[str] = None,
    data_paths: Optional[list[Path]] = None,
) -> tuple[list[dict], str]:
    """
    Load closed picks, trying data sources in order.

    Returns
    -------
    (picks, source_path_used)
    """
    sources = data_paths or _DATA_SOURCES
    for path in sources:
        if not path.exists():
            continue
        try:
            picks = _picks_from_file(path, asset_class)
            return picks, str(path)
        except Exception:
            continue
    raise FileNotFoundError(
        "No closed-pick data file found. Tried:\n"
        + "\n".join(f"  {p}" for p in sources)
    )


# ---------------------------------------------------------------------------
# Cost application  (pnl_pct is in PERCENT units: 5.0 = 5%)
# ---------------------------------------------------------------------------
def apply_cost(pnl_pct: float, cost_bps: float) -> float:
    """
    Subtract round-trip transaction cost from a raw PnL percentage.

    Both values are in percent units:
      pnl_pct = 5.0  -> 5%
      cost_bps = 30  -> 30bp = 0.30%
      result   = 4.70%
    """
    return pnl_pct - (cost_bps / 100.0)  # 1 bp = 0.01%


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
def compute_strategy_stats(
    picks: list[dict],
    cost_bps: float,
    min_n: int = 0,
) -> dict[str, dict]:
    """
    Aggregate picks per strategy, computing paper + after-cost metrics.

    pnl_pct values are expected in PERCENT units (e.g. -2.0 = -2%).

    Parameters
    ----------
    picks     : list of closed pick dicts
    cost_bps  : round-trip cost in basis points
    min_n     : skip strategies with fewer than this many picks

    Returns
    -------
    dict keyed by strategy name; each value contains:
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
        if n < min_n:
            continue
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
    data_paths: Optional[list[Path]] = None,
    costs: Optional[dict[str, int]] = None,
    stress_multiplier: float = DEFAULT_STRESS_MULTIPLIER,
    min_n: int = 0,
) -> dict:
    """Run base + stressed slippage analysis for one asset class."""
    if costs is None:
        costs = _load_costs()
    picks, source = load_closed_picks(asset_class, data_paths)
    base_bps = costs.get(asset_class.upper(), _DEFAULT_COSTS_BPS.get(asset_class.upper(), 30))
    stress_bps = int(base_bps * stress_multiplier)

    return {
        "asset_class": asset_class,
        "n_picks": len(picks),
        "source_file": source,
        "base_bps": base_bps,
        "stress_bps": stress_bps,
        "stress_multiplier": stress_multiplier,
        "base_stats": compute_strategy_stats(picks, base_bps, min_n),
        "stress_stats": compute_strategy_stats(picks, stress_bps, min_n),
    }


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------
def format_markdown_report(results: dict) -> str:
    """Render stress-test results as human-readable markdown."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ac = results["asset_class"]
    n = results["n_picks"]

    base = results["base_stats"]
    stress = results["stress_stats"]
    stress_survivors = [s for s, d in stress.items() if d.get("after_cost_sum_pnl", -999) > 0]

    lines = [
        f"# Slippage Stress Test — {ac} ({now})",
        "",
        f"**Asset class:** {ac}  ",
        f"**Closed picks analysed:** {n}  ",
        f"**Data source:** `{results.get('source_file', 'unknown')}`  ",
        f"**Base cost:** {results['base_bps']}bp round-trip "
        f"(= {results['base_bps'] / 100:.2f}% of notional)  ",
        f"**Stress cost ({results['stress_multiplier']:.0f}× vol-spike):** "
        f"{results['stress_bps']}bp  ",
        "",
    ]

    if len(stress_survivors) == 0 and len(base) > 0:
        lines += [
            "> ⚠️ **DANGER: Zero strategies survive 2× volume-spike slippage.**",
            "> Do **NOT** flip CRYPTO sidecars to live capital until WR improves.",
            "",
        ]

    lines += [
        "## Per-Strategy Results",
        "",
        "| Strategy | n | Paper WR | Paper ΣPnL% | Base WR | Base ΣPnL% "
        "| Stress WR | Stress ΣPnL% | Survives? |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]

    for strat in sorted(base.keys(), key=lambda s: stress.get(s, {}).get("after_cost_sum_pnl", -999), reverse=True):
        b = base[strat]
        s = stress.get(strat, {})
        survives = "✅" if s.get("after_cost_sum_pnl", -999) > 0 else "❌"
        pf_str = f"{b['paper_pf']:.2f}" if b["paper_pf"] != float("inf") else "∞"
        lines.append(
            f"| {strat} | {b['n']} "
            f"| {b['paper_wr']:.0%} "
            f"| {b['paper_sum_pnl']:+.1f}% "
            f"| {b['after_cost_wr']:.0%} "
            f"| {b['after_cost_sum_pnl']:+.1f}% "
            f"| {s.get('after_cost_wr', 0):.0%} "
            f"| {s.get('after_cost_sum_pnl', 0):+.1f}% "
            f"| {survives} |"
        )

    lines += [
        "",
        "## Summary",
        "",
        f"- **Strategies analysed:** {len(base)}",
        f"- **Surviving base cost:** {sum(1 for d in base.values() if d['after_cost_sum_pnl'] > 0)}/{len(base)}",
        f"- **Surviving 2× stress:** {len(stress_survivors)}/{len(base)}",
    ]
    if stress_survivors:
        lines.append(f"- **Stress survivors:** {', '.join(sorted(stress_survivors))}")

    lines += [
        "",
        "## Methodology",
        "",
        "- **pnl_pct units:** percent (e.g. `-2.0` = -2%, `5.55` = +5.55%).",
        "- **Cost conversion:** 1 bp = 0.01%, so 30bp = 0.30% per round-trip.",
        "- **Stress test:** multiply base cost by the stress multiplier "
        "(default 2×) to simulate wide spreads on high-volatility days.",
        "- **Profit Factor:** gross_win / gross_loss on after-cost PnL list.",
        "- **Survives:** after-cost ΣPnL > 0 under the stress scenario.",
        "- **Config:** `tools/data/transaction_costs.json` (tunable per class).",
        "",
        "*Generated by `tools/slippage_stress_test.py`*",
    ]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Offline slippage stress test for asset-class pick pools (B14)"
    )
    parser.add_argument(
        "--asset-class",
        default="CRYPTO",
        choices=list(_DEFAULT_COSTS_BPS.keys()),
        help="Asset class to analyse (default: CRYPTO)",
    )
    parser.add_argument(
        "--all-classes",
        action="store_true",
        help="Run all asset classes and print a combined report",
    )
    parser.add_argument(
        "--stress-multiplier",
        type=float,
        default=DEFAULT_STRESS_MULTIPLIER,
        help=f"Cost multiplier for stress scenario (default: {DEFAULT_STRESS_MULTIPLIER})",
    )
    parser.add_argument(
        "--min-n",
        type=int,
        default=0,
        help="Minimum closed picks per strategy to include (default: 0)",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Write markdown report to reports/slippage_stress_<class>_<date>.md",
    )
    parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directory for --save output (default: reports/)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print raw JSON to stdout instead of markdown",
    )
    args = parser.parse_args(argv)

    classes = list(_DEFAULT_COSTS_BPS.keys()) if args.all_classes else [args.asset_class]

    for ac in classes:
        results = run_stress_test(
            ac,
            stress_multiplier=args.stress_multiplier,
            min_n=args.min_n,
        )
        if args.json:
            print(json.dumps(results, indent=2, default=str))
        else:
            report = format_markdown_report(results)
            if args.save:
                from pathlib import Path as _P
                out_dir = _P(args.output_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                date_str = datetime.now(timezone.utc).strftime("%Y_%m_%d")
                out_path = out_dir / f"slippage_stress_{ac.lower()}_{date_str}.md"
                out_path.write_text(report, encoding="utf-8")
                print(f"[{ac}] Report written to {out_path}")
            else:
                print(report)
                if len(classes) > 1:
                    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    main()
