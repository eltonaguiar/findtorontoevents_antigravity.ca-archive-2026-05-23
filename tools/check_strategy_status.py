#!/usr/bin/env python3
"""Check the current status of any strategy across the repo's classification stack.

Reads:
  - audit_trail/data/strategy_stats_rollup.json (nightly forward stats + tier)
  - alpha_engine/data/incubator.db (SQLite incubator candidate state, if present)
  - cross_asset_edge_finder_results.json (backtest candidate evidence, if present)

Outputs a human-readable summary of:
  - rollup tier (PROVEN / WATCH / MONITOR / AVOID / UNKNOWN) per asset class
  - forward stats (n, WR, PF, Wilson floor, halves stability)
  - incubator status (INCUBATOR / READY_FOR_PAPER / etc) and composite score
  - cross-asset backtest hits (if the strategy appears in any recommended combo)
  - graduation recommendation for the operator

Usage:
    python tools/check_strategy_status.py <strategy_name>
    python tools/check_strategy_status.py "A_SuperTrend_VWMA"
    python tools/check_strategy_status.py "st_fear_greed_contrarian" --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROLLUP_PATH = ROOT / "audit_trail" / "data" / "strategy_stats_rollup.json"
INCUBATOR_DB = ROOT / "alpha_engine" / "data" / "incubator.db"
CROSS_ASSET_PATH = ROOT / "cross_asset_edge_finder_results.json"


def _load_rollup(strategy: str) -> list[dict]:
    if not ROLLUP_PATH.exists():
        return []
    try:
        d = json.loads(ROLLUP_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    rows = d.get("rows", [])
    return [r for r in rows if str(r.get("strategy", "")).strip().lower() == strategy.strip().lower()]


def _load_incubator(strategy: str) -> list[dict]:
    if not INCUBATOR_DB.exists():
        return []
    try:
        conn = sqlite3.connect(str(INCUBATOR_DB))
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT perm_id, archetype, status, composite_score, combined_sharpe, "
            "combined_pf, combined_wr, combined_trades, ready_for_paper, "
            "rejection_reasons, updated_at "
            "FROM incubator_strategies WHERE archetype LIKE ? OR perm_id LIKE ?",
            (f"%{strategy}%", f"%{strategy}%"),
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows
    except sqlite3.Error:
        return []


def _load_cross_asset(strategy: str) -> list[tuple[str, dict]]:
    if not CROSS_ASSET_PATH.exists():
        return []
    try:
        d = json.loads(CROSS_ASSET_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    recs = d.get("recommended", {})
    if not isinstance(recs, dict):
        return []
    out: list[tuple[str, dict]] = []
    for key, val in recs.items():
        # key format: ASSET_CLASS|STRATEGY|SYMBOL|TIMEFRAME
        parts = key.split("|")
        if len(parts) >= 2 and strategy.lower() in parts[1].lower():
            out.append((key, val))
    return sorted(out, key=lambda kv: -float(kv[1].get("sharpe", 0)))


def _recommendation(rollup_rows: list[dict], cross_asset_hits: list, incubator_rows: list[dict]) -> str:
    if not rollup_rows and not cross_asset_hits and not incubator_rows:
        return "NOT FOUND. Strategy not in rollup, incubator, or cross-asset backtest results."

    proven = [r for r in rollup_rows if r.get("tier") == "PROVEN"]
    watch = [r for r in rollup_rows if r.get("tier") == "WATCH"]

    if proven:
        n = sum(r.get("fwd_trades", 0) for r in proven)
        wr = sum(r.get("fwd_wr", 0) * r.get("fwd_trades", 0) for r in proven) / max(n, 1)
        return (
            f"PROVEN — n={n} weighted WR={wr*100:.1f}%. "
            f"Pick this strategy under 'High Conviction' on /audit. "
            f"Real-money deployment is justified subject to position sizing and DD caps."
        )

    if watch:
        return (
            "WATCH — has live forward picks but not yet enough to clear all PROVEN gates. "
            "Continue monitoring; do not promote to real money yet. "
            "Check Wilson lower bound + halves stability for graduation eligibility."
        )

    if rollup_rows:
        tiers = sorted({r.get("tier", "?") for r in rollup_rows})
        return (
            f"FORWARD-VALIDATED LOSER OR INSUFFICIENT — tiers in rollup: {tiers}. "
            f"Strategy has live forward data but is below WATCH thresholds. "
            f"Do not deploy real money."
        )

    if cross_asset_hits:
        n_hits = len(cross_asset_hits)
        best = cross_asset_hits[0][1]
        return (
            f"CANDIDATE — backtest only ({n_hits} cross-asset combos passed, "
            f"best Sharpe {best.get('sharpe', 0):.2f}). "
            f"Has NOT been forward-tested in this repo. Treat as exploration only. "
            f"See docs/CANDIDATES_FORWARD_VALIDATION_2026-04-11.md for promotion criteria."
        )

    if incubator_rows:
        statuses = sorted({r.get("status", "?") for r in incubator_rows})
        return (
            f"INCUBATOR ONLY — present in incubator with statuses {statuses}. "
            f"Not yet visible to the rollup. Wait for paper/forward graduation."
        )

    return "UNKNOWN STATE — unexpected combination, check inputs manually."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strategy", help="Strategy name to check (case-insensitive substring for incubator/cross-asset)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of human text")
    args = parser.parse_args()

    rollup_rows = _load_rollup(args.strategy)
    incubator_rows = _load_incubator(args.strategy)
    cross_asset_hits = _load_cross_asset(args.strategy)
    recommendation = _recommendation(rollup_rows, cross_asset_hits, incubator_rows)

    if args.json:
        out = {
            "strategy": args.strategy,
            "rollup_rows": rollup_rows,
            "incubator_rows": incubator_rows,
            "cross_asset_hits": [
                {"key": k, **v} for k, v in cross_asset_hits
            ],
            "recommendation": recommendation,
        }
        print(json.dumps(out, indent=2, default=str))
        return 0

    print(f"=== Strategy status: {args.strategy} ===")
    print()
    print("Rollup (forward stats + tier):")
    if rollup_rows:
        for r in rollup_rows:
            wilson = r.get("fwd_wr_wilson_lower_95", "-")
            stable = r.get("fwd_halves_stable", "-")
            window = r.get("fwd_window_days", "-")
            print(
                f"  {r.get('asset_class', '?'):10} tier={r.get('tier', '?')} "
                f"n={r.get('fwd_trades', 0)} wr={r.get('fwd_wr', 0)*100:5.1f}% "
                f"pf={r.get('fwd_pf', 0):6.2f} wilson={wilson} window={window}d stable={stable}"
            )
    else:
        print("  (no rollup rows — strategy has no forward picks in the ledger)")
    print()
    print("Incubator (SQLite candidate state):")
    if incubator_rows:
        for r in incubator_rows[:5]:
            print(
                f"  perm_id={r.get('perm_id', '?')[:24]:24} status={r.get('status', '?'):20} "
                f"score={r.get('composite_score', 0):6.2f} sharpe={r.get('combined_sharpe', 0):5.2f} "
                f"trades={r.get('combined_trades', 0)}"
            )
    else:
        print("  (no incubator rows)")
    print()
    print(f"Cross-asset backtest hits ({len(cross_asset_hits)}):")
    for k, v in cross_asset_hits[:10]:
        print(
            f"  {k:55} n={v.get('trades', 0):3} wr={v.get('win_rate', 0):5.1f}% "
            f"pf={v.get('pf', 0):5.2f} sharpe={v.get('sharpe', 0):5.2f} dd={v.get('max_dd_pct', 0):5.1f}%"
        )
    if not cross_asset_hits:
        print("  (no cross-asset recommendations include this strategy)")
    print()
    print("Recommendation:")
    for line in [recommendation[i:i+78] for i in range(0, len(recommendation), 78)]:
        print(f"  {line}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
