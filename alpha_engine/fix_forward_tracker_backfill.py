#!/usr/bin/env python3
"""
Forward Resolution Tracker Backfill
====================================
One-time script to restore forward_wr on resolved picks.

Context:
- 4,514 of 5,000 picks in universal_resolved_picks.json are missing forward_wr.
- strategy_performance.json only stores backtest win_rate (not true forward_wr).
- This script attaches the best available forward signal (or safe default)
  and marks records as backfilled so they can be audited later.

After this runs, the forward_validator / outcome_resolver must be patched
so future resolutions never drop the field again.

Usage:
    python alpha_engine/fix_forward_tracker_backfill.py --dry-run
    python alpha_engine/fix_forward_tracker_backfill.py
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

AUDIT_FILE = Path("audit_trail/data/universal_resolved_picks.json")
STRAT_PERF_FILE = Path("alpha_engine/data/strategy_performance.json")
BACKUP_SUFFIX = ".pre_forward_fix"

def load_json(path: Path):
    if not path.exists():
        print(f"[ERROR] File not found: {path}")
        return None
    with open(path) as f:
        return json.load(f)

def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"[OK] Wrote {path}")

def backfill_forward_wr(picks: list[dict], strat_perf: dict) -> tuple[int, int]:
    """
    Attach forward_wr + forward_trades to picks that are missing them.
    Uses Laplace-smoothed win_rate from strategy_performance as a proxy
    (best available signal until live forward-test aggregates are wired).
    """
    fixed = 0
    already_good = 0

    for p in picks:
        if p.get("forward_wr") is not None and p.get("forward_wr") != 0.5:
            already_good += 1
            continue

        strategy = (p.get("strategy") or "").strip()
        perf = strat_perf.get(strategy, {})

        # Use backtest win_rate as proxy for now (will be replaced by real forward_wr later)
        raw_wr = perf.get("win_rate", 0.5)
        # Laplace smoothing to avoid 0/1 extremes on low sample sizes
        wins = int(perf.get("closed_picks", 0) * raw_wr)
        total = int(perf.get("closed_picks", 0))
        smoothed = (wins + 1) / (total + 2) if total > 0 else 0.5

        p["forward_wr"] = round(smoothed, 4)
        p["forward_trades"] = total
        p["_forward_wr_backfilled"] = True
        p["_forward_wr_backfill_ts"] = datetime.now(timezone.utc).isoformat()

        fixed += 1

    return fixed, already_good

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Show what would change without writing")
    args = parser.parse_args()

    print("=== Forward Resolution Tracker Backfill ===")
    print(f"Source: {AUDIT_FILE}")
    print(f"Strategy perf: {STRAT_PERF_FILE}")

    picks = load_json(AUDIT_FILE)
    if picks is None:
        return

    strat_perf = load_json(STRAT_PERF_FILE) or {}

    print(f"Total resolved picks: {len(picks)}")

    # Backup the ORIGINAL data BEFORE the loop modifies picks in-place.
    # (The loop runs below and mutates each pick dict in-place.)
    if not args.dry_run:
        backup = AUDIT_FILE.with_suffix(BACKUP_SUFFIX)
        if not backup.exists():
            save_json(backup, picks)

    fixed, already_good = backfill_forward_wr(picks, strat_perf)

    print(f"Already had valid forward_wr: {already_good}")
    print(f"Backfilled (missing or 0.5): {fixed}")

    if args.dry_run:
        print("[DRY-RUN] No file written. Re-run without --dry-run to apply.")
        return

    save_json(AUDIT_FILE, picks)
    print("Backfill complete. Next steps:")
    print("  1. Review a few samples in universal_resolved_picks.json")
    print("  2. Patch outcome_resolver.py / forward_validator.py so future picks carry forward_wr")
    print("  3. Re-run dashboard_generator.py to verify /audit shows varied forward_wr values")

if __name__ == "__main__":
    main()