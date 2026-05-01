"""
Source Liveness Watchdog (B12, 2026-05-01)
==========================================

Per Fix 4 of the silent_failure_investigation plan. Scans every source file
registered in JSON_PICK_SOURCES and emits a warn-only artifact at
`reports/source_liveness_<date>.json` with:

  - mtime_hours_ago : float  — file modification age in hours
  - row_count       : int    — current pick count
  - row_delta       : int    — change vs previous run (from state file)
  - stale           : bool   — True if mtime_hours_ago > stale_threshold_hours
  - dropped         : bool   — True if row_delta < -row_drop_threshold

Produces a dashboard-grade JSON artifact suitable for display on /audit.
Does NOT exit non-zero; this is a warn-only tool.

Run:
    python tools/source_liveness_watchdog.py [--stale-hours 36] [--drop-pct 50]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STATE_FILE = ROOT / "reports" / "source_liveness_state.json"
REPORTS_DIR = ROOT / "reports"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _count_picks(path: Path) -> int:
    """Return number of picks in a JSON source file. Returns -1 if unreadable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return -1

    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for key in ("picks", "active_picks", "activePicks", "open_picks",
                    "signals", "forward_picks", "trades", "predictions"):
            val = data.get(key)
            if isinstance(val, list):
                return len(val)
    return 0


def _mtime_hours_ago(path: Path) -> float | None:
    """Return file age in hours, or None if file not found."""
    try:
        mtime = path.stat().st_mtime
        return round((time.time() - mtime) / 3600, 2)
    except FileNotFoundError:
        return None


def load_previous_state() -> dict[str, int]:
    """Load previous row counts from state file."""
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state: dict[str, int]) -> None:
    """Persist current row counts for next run delta check."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def scan_sources(
    stale_threshold_hours: float = 36.0,
    row_drop_threshold_pct: float = 50.0,
    previous_state: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """
    Scan all JSON_PICK_SOURCES entries and return (results_list, new_state).

    Avoids importing dashboard_generator (14k lines) by reading the source
    list directly from the file as text and parsing the tuple entries.
    """
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES  # type: ignore

    if previous_state is None:
        previous_state = {}

    results = []
    new_state: dict[str, int] = {}

    for entry in JSON_PICK_SOURCES:
        if not isinstance(entry, tuple) or len(entry) < 2:
            continue
        sys_name = str(entry[0])
        active_path_str = str(entry[1]) if entry[1] else None
        if not active_path_str:
            continue

        path = ROOT / active_path_str
        mtime_h = _mtime_hours_ago(path)
        row_count = _count_picks(path) if path.exists() else 0
        prev_count = previous_state.get(sys_name, row_count)
        row_delta = row_count - prev_count

        stale = mtime_h is None or mtime_h > stale_threshold_hours
        dropped = (
            prev_count > 0
            and row_count >= 0
            and row_count < prev_count * (1 - row_drop_threshold_pct / 100)
        )

        result: dict[str, Any] = {
            "source_system": sys_name,
            "path": active_path_str,
            "exists": path.exists(),
            "mtime_hours_ago": mtime_h,
            "row_count": row_count,
            "prev_row_count": prev_count,
            "row_delta": row_delta,
            "stale": stale,
            "dropped": dropped,
        }
        if stale:
            mtime_str = f"{mtime_h:.1f}h ago" if mtime_h is not None else "MISSING"
            result["warn"] = f"STALE: last modified {mtime_str} (threshold {stale_threshold_hours}h)"
        if dropped:
            result["warn"] = (result.get("warn", "") +
                              f" | DROPPED: {prev_count} → {row_count} picks").lstrip(" | ")

        results.append(result)
        new_state[sys_name] = max(row_count, 0)

    return results, new_state


def build_report(
    stale_threshold_hours: float = 36.0,
    row_drop_threshold_pct: float = 50.0,
    previous_state: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Build and return the liveness report dict."""
    if previous_state is None:
        previous_state = load_previous_state()

    results, new_state = scan_sources(
        stale_threshold_hours=stale_threshold_hours,
        row_drop_threshold_pct=row_drop_threshold_pct,
        previous_state=previous_state,
    )

    stale_sources = [r["source_system"] for r in results if r["stale"]]
    dropped_sources = [r["source_system"] for r in results if r["dropped"]]
    missing_sources = [r["source_system"] for r in results if not r["exists"]]

    report = {
        "generated_at": _now_iso(),
        "stale_threshold_hours": stale_threshold_hours,
        "row_drop_threshold_pct": row_drop_threshold_pct,
        "total_sources": len(results),
        "stale_count": len(stale_sources),
        "dropped_count": len(dropped_sources),
        "missing_count": len(missing_sources),
        "stale_sources": stale_sources,
        "dropped_sources": dropped_sources,
        "missing_sources": missing_sources,
        "sources": results,
    }
    return report, new_state


def main(args: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Source Liveness Watchdog")
    parser.add_argument("--stale-hours", type=float, default=36.0,
                        help="Hours before a source is flagged stale (default 36)")
    parser.add_argument("--drop-pct", type=float, default=50.0,
                        help="Row-count drop %% that triggers a warning (default 50)")
    parser.add_argument("--out", type=str, default=None,
                        help="Output JSON path (default: reports/source_liveness_<date>.json)")
    parser.add_argument("--no-save-state", action="store_true",
                        help="Skip persisting state for delta tracking")
    parsed = parser.parse_args(args)

    previous_state = load_previous_state()
    report, new_state = build_report(
        stale_threshold_hours=parsed.stale_hours,
        row_drop_threshold_pct=parsed.drop_pct,
        previous_state=previous_state,
    )

    if not parsed.no_save_state:
        save_state(new_state)

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_path = Path(parsed.out) if parsed.out else REPORTS_DIR / f"source_liveness_{date_str}.json"
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    stale = report["stale_count"]
    dropped = report["dropped_count"]
    missing = report["missing_count"]
    total = report["total_sources"]
    print(f"[source_liveness_watchdog] {total} sources checked: "
          f"{stale} stale, {dropped} dropped, {missing} missing → {out_path}")
    if report["stale_sources"]:
        print(f"  STALE: {', '.join(report['stale_sources'][:10])}"
              f"{'...' if len(report['stale_sources']) > 10 else ''}")
    if report["dropped_sources"]:
        print(f"  DROPPED: {', '.join(report['dropped_sources'])}")


if __name__ == "__main__":
    main()
