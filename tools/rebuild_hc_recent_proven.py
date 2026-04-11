#!/usr/bin/env python3
"""Rebuild config/hc_gate_params.json recentProvenStrategies from leaderboard.

What this script does
---------------------
Reads audit_dashboard/data/dashboard_data.json, pulls its leaderboard, filters
rows to strategies that are currently "recent proven" (fresh, healthy, positive
last-10 trades, strong PF, adequate sample size), sorts them by a decay-aware
score (fwd_pf * fwd_last10_wr/100), caps at 30, and rewrites the
`recentProvenStrategies` array in config/hc_gate_params.json in place.

The existing list shipped with commit e3a8f9670d ("HC filter Gate 10 v3.4") was
hand-built. This script makes it rebuildable so the HC filter v3.4 4th-path
(recent-proven) gate stays in sync with leaderboard reality.

When to run
-----------
Nightly. Suggested triggers:
  - cron: 0 6 * * *  (after the nightly audit dashboard refresh)
  - GitHub Actions workflow (separate followup)

How the thresholds map to the HC filter v3.4 gate path
------------------------------------------------------
HC filter v3.4 admits a pick if its strategy is in `recentProvenStrategies`
AND strat_fwd_last10_wr >= recentProvenMinLast10Wr (60)
AND strat_fwd_pf >= recentProvenMinPf (3)
AND strat_fwd_trades >= recentProvenMinTrades (10).

To qualify a strategy for the LIST, this script requires a stricter version:
  - health == 'healthy'
  - fwd_wr > 70         (stronger than the gate's 60 last-10 floor)
  - fwd_pf > 3          (matches recentProvenMinPf)
  - fwd_last10_wr >= 50 (looser than the gate — we want strategies whose
                         last-10 is not yet collapsing, the gate itself
                         re-checks >= 60 on the pick's own features)
  - fwd_trades >= 10    (matches recentProvenMinTrades)

pnl_pct in dashboard_data.json is in PERCENT form — do NOT normalize.

Exit code: 0 on success, 1 on error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MAX_STRATEGIES = 30

# Filter thresholds (see module docstring for rationale)
MIN_FWD_WR = 70.0          # strict: fwd_wr > 70
MIN_FWD_PF = 3.0           # strict: fwd_pf > 3
MIN_FWD_LAST10_WR = 50.0   # inclusive: fwd_last10_wr >= 50
MIN_FWD_TRADES = 10        # inclusive: fwd_trades >= 10
REQUIRED_HEALTH = "healthy"


def _safe_num(val: Any, default: float = 0.0) -> float:
    try:
        if val is None:
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def filter_and_rank(leaderboard: list[dict]) -> list[str]:
    """Return the list of recent-proven strategies (capped, sorted)."""
    candidates: list[tuple[float, str]] = []
    for row in leaderboard:
        strategy = (row.get("strategy") or "").strip()
        if not strategy or strategy == "unknown":
            continue
        health = (row.get("health") or "").strip().lower()
        if health != REQUIRED_HEALTH:
            continue
        fwd_wr = _safe_num(row.get("fwd_wr"))
        fwd_pf = _safe_num(row.get("fwd_pf"))
        fwd_last10_wr = _safe_num(row.get("fwd_last10_wr"))
        fwd_trades = _safe_num(row.get("fwd_trades"))
        if fwd_wr <= MIN_FWD_WR:
            continue
        if fwd_pf <= MIN_FWD_PF:
            continue
        if fwd_last10_wr < MIN_FWD_LAST10_WR:
            continue
        if fwd_trades < MIN_FWD_TRADES:
            continue
        score = fwd_pf * (fwd_last10_wr / 100.0)
        candidates.append((score, strategy))
    # Sort: score desc, then strategy name asc for determinism on ties
    candidates.sort(key=lambda t: (-t[0], t[1]))
    # Dedupe preserving order (leaderboard can have duplicate strategy entries)
    seen: set[str] = set()
    out: list[str] = []
    for _, name in candidates:
        if name in seen:
            continue
        seen.add(name)
        out.append(name)
        if len(out) >= MAX_STRATEGIES:
            break
    return out


def compute_diff(old: list[str], new: list[str]) -> tuple[list[str], list[str], list[str]]:
    old_set = set(old)
    new_set = set(new)
    added = sorted(new_set - old_set)
    removed = sorted(old_set - new_set)
    kept = sorted(old_set & new_set)
    return added, removed, kept


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", default="audit_dashboard/data/dashboard_data.json",
                        help="Path to dashboard_data.json (leaderboard source)")
    parser.add_argument("--config", default="config/hc_gate_params.json",
                        help="Path to hc_gate_params.json (config to rewrite)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print would-be list and diff but do not write config")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    config_path = Path(args.config)

    try:
        with input_path.open("r", encoding="utf-8") as fh:
            dashboard = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: failed to read leaderboard input {input_path}: {exc}", file=sys.stderr)
        return 1

    leaderboard = dashboard.get("leaderboard") or []
    if not isinstance(leaderboard, list):
        print(f"ERROR: dashboard leaderboard is not a list (got {type(leaderboard).__name__})", file=sys.stderr)
        return 1

    try:
        with config_path.open("r", encoding="utf-8") as fh:
            config = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: failed to read config {config_path}: {exc}", file=sys.stderr)
        return 1

    old_list = list(config.get("recentProvenStrategies") or [])
    new_list = filter_and_rank(leaderboard)
    added, removed, kept = compute_diff(old_list, new_list)

    print(f"Scanned {len(leaderboard)} leaderboard rows")
    print(f"Qualifying strategies (capped at {MAX_STRATEGIES}): {len(new_list)}")
    print(f"Added {len(added)} strategies, removed {len(removed)} strategies, kept {len(kept)}")
    if added:
        print("  + " + "\n  + ".join(added))
    if removed:
        print("  - " + "\n  - ".join(removed))
    print("New recentProvenStrategies (in rank order):")
    for i, name in enumerate(new_list, 1):
        print(f"  {i:2d}. {name}")

    if args.dry_run:
        print("[dry-run] config not written")
        return 0

    config["recentProvenStrategies"] = new_list
    try:
        with config_path.open("w", encoding="utf-8") as fh:
            fh.write(json.dumps(config, indent=2))
            fh.write("\n")
    except OSError as exc:
        print(f"ERROR: failed to write config {config_path}: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {config_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
