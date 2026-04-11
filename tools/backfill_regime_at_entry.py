#!/usr/bin/env python3
"""
backfill_regime_at_entry.py
===========================
Post-hoc regime tagging for closed picks.

MOTIVATION (feedback_long_source_bias.md):
  0 of 241 active picks carry the `regime_at_entry` tag. This blocks all
  post-hoc regime analysis and means Cursor's regime stats
  (TRENDING_UP 100% n=2, RANGING 10% n=10, TRENDING_DOWN 16.7% n=18)
  cannot be independently verified.

APPROACH:
  1. Load closed picks from audit_dashboard/data/dashboard_data.json
     (picks.recent_closed list).
  2. Load historical regime snapshots from alpha_engine/data/:
       - regime_performance_history.json  (148 timestamped entries, best source)
       - regime_report.json               (single current snapshot, fallback)
  3. For each closed pick, find the closest historical snapshot to the
     pick's entry timestamp (entry_time → opened_at → timestamp → created_at).
  4. If no snapshot is within MAX_SNAPSHOT_GAP_HOURS hours, tag as
     "UNKNOWN_NO_SNAPSHOT" — this preserves the information that the gap exists.
  5. Output:
       tools/data/regime_at_entry_backfill_report.json  — full summary + per-pick results
       audit_trail/data/regime_at_entry_patch.jsonl     — patch records (--write-patch only)

USAGE:
  python tools/backfill_regime_at_entry.py --dry-run      # print summary only
  python tools/backfill_regime_at_entry.py --write-patch  # also write JSONL patch

CONSTRAINTS:
  - Does NOT modify dashboard_data.json or any canonical store.
  - Produces a patch file that downstream tools can apply.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# -- Windows UTF-8 fix --
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
REGIME_HISTORY = REPO_ROOT / "alpha_engine" / "data" / "regime_performance_history.json"
REGIME_REPORT = REPO_ROOT / "alpha_engine" / "data" / "regime_report.json"
OUTPUT_REPORT = REPO_ROOT / "tools" / "data" / "regime_at_entry_backfill_report.json"
OUTPUT_PATCH = REPO_ROOT / "audit_trail" / "data" / "regime_at_entry_patch.jsonl"

# Maximum acceptable gap between pick entry and nearest snapshot
MAX_SNAPSHOT_GAP_HOURS = 24.0

# Sentinel value when no snapshot is close enough
UNKNOWN_SENTINEL = "UNKNOWN_NO_SNAPSHOT"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_ts(ts_str: str | None) -> datetime | None:
    """Parse an ISO-8601 timestamp string to a timezone-aware datetime (UTC)."""
    if not ts_str:
        return None
    for fmt in (
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            dt = datetime.strptime(ts_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def _pick_entry_ts(pick: dict) -> datetime | None:
    """Extract the best available entry timestamp from a pick dict."""
    for field in ("entry_time", "opened_at", "timestamp", "created_at"):
        dt = _parse_ts(pick.get(field))
        if dt is not None:
            return dt
    return None


def _abs_hours(a: datetime, b: datetime) -> float:
    """Return absolute hour difference between two timezone-aware datetimes."""
    return abs((a - b).total_seconds()) / 3600.0


# ---------------------------------------------------------------------------
# Load regime snapshots
# ---------------------------------------------------------------------------

def load_snapshots() -> list[dict]:
    """
    Load all available historical regime snapshots, sorted by timestamp.

    Primary:  alpha_engine/data/regime_performance_history.json
              Each entry has: timestamp, current_regime
    Fallback: alpha_engine/data/regime_report.json
              Has: timestamp (or regime_last_checked), regime

    Returns a list of dicts: [{ts: datetime, regime: str, source: str}]
    """
    snapshots: list[dict] = []

    # --- Primary: regime_performance_history.json ---
    if REGIME_HISTORY.exists():
        try:
            with open(REGIME_HISTORY, "r", encoding="utf-8") as f:
                history = json.load(f)
            if isinstance(history, list):
                for entry in history:
                    ts_str = entry.get("timestamp")
                    regime = entry.get("current_regime") or entry.get("regime")
                    dt = _parse_ts(ts_str)
                    if dt and regime:
                        snapshots.append({
                            "ts": dt,
                            "regime": str(regime),
                            "source": "regime_performance_history",
                        })
        except Exception as e:
            print(f"[backfill] WARNING: Could not load regime_performance_history.json: {e}")
    else:
        print(f"[backfill] NOTE: {REGIME_HISTORY} not found — skipping primary source.")

    # --- Fallback: regime_report.json (single snapshot) ---
    if REGIME_REPORT.exists():
        try:
            with open(REGIME_REPORT, "r", encoding="utf-8") as f:
                report = json.load(f)
            # Use timestamp or regime_last_checked
            ts_str = report.get("timestamp") or report.get("regime_last_checked")
            regime = report.get("regime")
            dt = _parse_ts(ts_str)
            if dt and regime:
                snapshots.append({
                    "ts": dt,
                    "regime": str(regime),
                    "source": "regime_report",
                })
        except Exception as e:
            print(f"[backfill] WARNING: Could not load regime_report.json: {e}")

    if not snapshots:
        print("[backfill] WARNING: No regime snapshots found at all.")
        return []

    snapshots.sort(key=lambda s: s["ts"])
    print(f"[backfill] Loaded {len(snapshots)} regime snapshots "
          f"({snapshots[0]['ts'].isoformat()} → {snapshots[-1]['ts'].isoformat()})")
    return snapshots


# ---------------------------------------------------------------------------
# Load closed picks
# ---------------------------------------------------------------------------

def load_closed_picks() -> list[dict]:
    """
    Load closed picks from audit_dashboard/data/dashboard_data.json.
    Returns the recent_closed list (up to 3500 picks).
    """
    if not DASHBOARD_DATA.exists():
        print(f"[backfill] ERROR: {DASHBOARD_DATA} not found.")
        return []
    try:
        with open(DASHBOARD_DATA, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"[backfill] ERROR: Failed to load dashboard_data.json: {e}")
        return []

    picks_section = data.get("picks", {})
    if isinstance(picks_section, dict):
        closed = picks_section.get("recent_closed", [])
    elif isinstance(picks_section, list):
        # Older schema: flat list
        closed = [p for p in picks_section
                  if isinstance(p, dict) and
                  p.get("status", "").upper() in ("CLOSED", "EXPIRED", "LOST", "WON")]
    else:
        closed = []

    print(f"[backfill] Loaded {len(closed)} closed picks from dashboard_data.json")
    return closed


# ---------------------------------------------------------------------------
# Core tagging logic
# ---------------------------------------------------------------------------

def find_nearest_snapshot(
    entry_dt: datetime,
    snapshots: list[dict],
) -> tuple[str, float, str | None]:
    """
    Binary search for the snapshot closest in time to entry_dt.

    Returns:
        (regime, gap_hours, source_ts_iso)
        regime = UNKNOWN_SENTINEL if gap > MAX_SNAPSHOT_GAP_HOURS or no snapshots
    """
    if not snapshots:
        return UNKNOWN_SENTINEL, float("inf"), None

    # Linear scan is fine for 148 snapshots; use bisect for clarity
    best_gap = float("inf")
    best_idx = 0
    for i, snap in enumerate(snapshots):
        gap = _abs_hours(entry_dt, snap["ts"])
        if gap < best_gap:
            best_gap = gap
            best_idx = i

    best_snap = snapshots[best_idx]
    if best_gap > MAX_SNAPSHOT_GAP_HOURS:
        return UNKNOWN_SENTINEL, best_gap, best_snap["ts"].isoformat()

    return best_snap["regime"], best_gap, best_snap["ts"].isoformat()


def backfill(closed_picks: list[dict], snapshots: list[dict]) -> list[dict]:
    """
    Tag each closed pick with regime_at_entry.

    Returns a list of result dicts, one per pick.
    """
    results: list[dict] = []

    for pick in closed_picks:
        pick_id = pick.get("id") or pick.get("symbol", "UNKNOWN")
        entry_dt = _pick_entry_ts(pick)

        if entry_dt is None:
            regime_tag = "UNKNOWN_NO_TIMESTAMP"
            gap_hours = None
            source_ts = None
        else:
            regime_tag, gap_hours, source_ts = find_nearest_snapshot(entry_dt, snapshots)

        results.append({
            "pick_id": pick_id,
            "symbol": pick.get("symbol", ""),
            "entry_ts": entry_dt.isoformat() if entry_dt else None,
            "regime_at_entry": regime_tag,
            "source_snapshot_ts": source_ts,
            "gap_hours": round(gap_hours, 2) if gap_hours is not None and gap_hours != float("inf") else None,
            "status": pick.get("status", ""),
            "pnl_pct": pick.get("pnl_pct"),
            "strategy": pick.get("strategy", ""),
            "source_system": pick.get("source_system", ""),
        })

    return results


# ---------------------------------------------------------------------------
# Summary statistics
# ---------------------------------------------------------------------------

def build_summary(results: list[dict], snapshots: list[dict]) -> dict:
    """Compute summary statistics over the tagged results."""
    total = len(results)
    tagged = sum(1 for r in results if r["regime_at_entry"] not in
                 (UNKNOWN_SENTINEL, "UNKNOWN_NO_TIMESTAMP"))
    unknown_no_snap = sum(1 for r in results if r["regime_at_entry"] == UNKNOWN_SENTINEL)
    unknown_no_ts = sum(1 for r in results if r["regime_at_entry"] == "UNKNOWN_NO_TIMESTAMP")

    regime_dist: Counter = Counter()
    for r in results:
        if r["regime_at_entry"] not in (UNKNOWN_SENTINEL, "UNKNOWN_NO_TIMESTAMP"):
            regime_dist[r["regime_at_entry"]] += 1

    # Win-rate per regime (for picks with pnl_pct available)
    regime_pnl: dict[str, list[float]] = {}
    for r in results:
        rr = r["regime_at_entry"]
        pnl = r.get("pnl_pct")
        if pnl is not None and rr not in (UNKNOWN_SENTINEL, "UNKNOWN_NO_TIMESTAMP"):
            regime_pnl.setdefault(rr, []).append(float(pnl))

    regime_wr: dict[str, dict] = {}
    for regime, pnls in regime_pnl.items():
        wins = sum(1 for p in pnls if p > 0)
        regime_wr[regime] = {
            "n": len(pnls),
            "win_rate_pct": round(wins / len(pnls) * 100, 1) if pnls else None,
            "avg_pnl_pct": round(sum(pnls) / len(pnls), 2) if pnls else None,
        }

    snapshot_ts_range = None
    if snapshots:
        snapshot_ts_range = {
            "earliest": snapshots[0]["ts"].isoformat(),
            "latest": snapshots[-1]["ts"].isoformat(),
            "count": len(snapshots),
        }

    taggable_pct = round(tagged / total * 100, 1) if total > 0 else 0.0

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_picks": total,
        "tagged": tagged,
        "taggable_pct": taggable_pct,
        "unknown_no_snapshot": unknown_no_snap,
        "unknown_no_timestamp": unknown_no_ts,
        "max_snapshot_gap_hours": MAX_SNAPSHOT_GAP_HOURS,
        "regime_distribution": dict(regime_dist.most_common()),
        "regime_win_rates": regime_wr,
        "snapshot_source": snapshot_ts_range,
        "blocker_note": (
            "regime_performance_history spans 2026-03-23 to 2026-04-05 only. "
            "Picks outside this window cannot be tagged and are marked "
            "UNKNOWN_NO_SNAPSHOT. To improve coverage, schedule regime_flip_detector.py "
            "to append snapshots at least every 6h and re-run this backfill."
        ) if unknown_no_snap > 0 else None,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Backfill regime_at_entry for closed picks from historical snapshots."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print summary only; do not write any output files.",
    )
    parser.add_argument(
        "--write-patch",
        action="store_true",
        help="Write the JSONL patch file to audit_trail/data/regime_at_entry_patch.jsonl.",
    )
    args = parser.parse_args()

    # If neither flag, default to dry-run with a warning
    if not args.dry_run and not args.write_patch:
        print("[backfill] No flag specified. Use --dry-run or --write-patch.")
        print("[backfill] Defaulting to --dry-run.")
        args.dry_run = True

    print("=" * 65)
    print("  Regime-at-Entry Backfill Tool")
    print(f"  Max snapshot gap: {MAX_SNAPSHOT_GAP_HOURS}h")
    print("=" * 65)

    snapshots = load_snapshots()
    closed_picks = load_closed_picks()

    if not closed_picks:
        print("[backfill] ERROR: No closed picks to process. Aborting.")
        sys.exit(1)

    results = backfill(closed_picks, snapshots)
    summary = build_summary(results, snapshots)

    # --- Print summary ---
    print("\n--- SUMMARY ---")
    print(f"  Total closed picks:      {summary['total_picks']}")
    print(f"  Successfully tagged:     {summary['tagged']}  ({summary['taggable_pct']}%)")
    print(f"  UNKNOWN_NO_SNAPSHOT:     {summary['unknown_no_snapshot']}")
    print(f"  UNKNOWN_NO_TIMESTAMP:    {summary['unknown_no_timestamp']}")
    print(f"\n  Regime distribution:")
    for regime, count in summary["regime_distribution"].items():
        wr_info = summary["regime_win_rates"].get(regime, {})
        wr_str = f"  WR={wr_info.get('win_rate_pct')}% n={wr_info.get('n')}" if wr_info else ""
        print(f"    {regime:<22} {count:>5} picks{wr_str}")

    if summary.get("blocker_note"):
        print(f"\n  BLOCKER: {summary['blocker_note']}")

    if args.dry_run:
        print("\n[backfill] Dry-run complete. No files written.")
        return

    # --- Write full report ---
    OUTPUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "summary": summary,
        "picks": results,
    }
    with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\n[backfill] Report written → {OUTPUT_REPORT}")

    # --- Write JSONL patch (if --write-patch) ---
    if args.write_patch:
        OUTPUT_PATCH.parent.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_PATCH, "w", encoding="utf-8") as f:
            for r in results:
                patch_record = {
                    "pick_id": r["pick_id"],
                    "regime_at_entry": r["regime_at_entry"],
                    "source_snapshot_ts": r["source_snapshot_ts"],
                }
                f.write(json.dumps(patch_record) + "\n")
        print(f"[backfill] Patch written   → {OUTPUT_PATCH}  ({len(results)} records)")
    else:
        print("[backfill] JSONL patch NOT written (use --write-patch to produce it).")

    print("[backfill] Done.")


if __name__ == "__main__":
    main()
