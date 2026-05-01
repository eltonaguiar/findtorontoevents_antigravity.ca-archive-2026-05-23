#!/usr/bin/env python3
"""Source-liveness watchdog — Fix 4 from reports/silent_failure_investigation_2026_04_29.md.

Measures each registered pick-source file's modification time and row count,
compares against a persisted snapshot, and emits a warn-only liveness report.

Prevents false-positive SEV-1 dashboard alerts caused by measuring volume
drops at the dashboard aggregation layer rather than the source-file layer.

Outputs:
  tools/data/source_liveness_report.json   — machine-readable (consumed by B13 quality gates)
  tools/data/source_liveness_snapshot.json — rolling baseline for next run
  stdout — human-readable summary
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


REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = REPO_ROOT / "tools" / "data" / "source_liveness_snapshot.json"
REPORT_PATH = REPO_ROOT / "tools" / "data" / "source_liveness_report.json"
CONFIG_PATH = REPO_ROOT / "tools" / "data" / "source_liveness_config.json"


def _load_config() -> dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"defaults": {"expected_update_hours": 26, "row_drop_threshold_pct": 70}, "overrides": {}}


def _load_snapshot(path: Path | None = None) -> dict[str, Any]:
    p = path or SNAPSHOT_PATH
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _count_rows(path: Path) -> int | None:
    """Return number of picks in a JSON pick file, or None on error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for key in ("picks", "active_picks", "closed_picks", "signals"):
            val = data.get(key)
            if isinstance(val, list):
                return len(val)
        for val in data.values():
            if isinstance(val, list):
                return len(val)
        return len(data)
    return None


def _get_source_paths() -> list[tuple[str, Path]]:
    """Collect (source_name, file_path) for all registered pick sources.

    Attempts to import JSON_PICK_SOURCES from dashboard_generator; falls back
    to a curated list if the import fails.
    """
    sources: list[tuple[str, Path]] = []
    seen: set[str] = set()

    def _add(name: str, rel_path: str | None) -> None:
        if not rel_path:
            return
        key = f"{name}:{rel_path}"
        if key in seen:
            return
        seen.add(key)
        sources.append((name, REPO_ROOT / rel_path))

    try:
        sys.path.insert(0, str(REPO_ROOT))
        from audit_trail.dashboard_generator import JSON_PICK_SOURCES  # type: ignore[import]
        for entry in JSON_PICK_SOURCES:
            name = entry[0]
            active = entry[1] if len(entry) > 1 else None
            closed = entry[2] if len(entry) > 2 else None
            _add(f"{name}:active", active)
            _add(f"{name}:closed", closed)
        return sources
    except Exception:
        pass

    FALLBACK = [
        ("alpha_engine:active", "alpha_engine/data/active_picks.json"),
        ("alpha_engine:closed", "alpha_engine/data/closed_picks.json"),
        ("kimi_riseoftheclaw:active", "KIMI_RISEOFTHECLAW/data/active_picks.json"),
        ("luxalgo_confluence:active", "luxalgo_confluence/data/active_picks.json"),
        ("crypto_signal_engine:active", "crypto_signal_engine/data/active_picks.json"),
        ("ml_reviver:active", "alpha_engine/enhanced_models/live_picks/active_picks.json"),
        ("claude_gainer_ml:closed", "claude_gainer_ml/tracker/short_term_closed.json"),
        ("non_crypto_agent:active", "non_crypto_agent/data/non_crypto_picks.json"),
        ("bond_agent:active", "non_crypto_agent/data/bond_picks.json"),
        ("skyrocket_detector:active", "alpha_engine/data/skyrocket_picks.json"),
        ("tradingagents:active", "alpha_engine/data/tradingagents_picks.json"),
        ("penny_screener:active", "findstocks/portfolio2/data/penny_picks_latest.json"),
    ]
    for name, rel in FALLBACK:
        _add(name, rel)
    return sources


def _check_source(
    name: str,
    path: Path,
    snapshot: dict[str, Any],
    config: dict[str, Any],
    now_ts: float,
) -> dict[str, Any]:
    """Return a liveness record for a single source file."""
    base_name = name.split(":")[0]
    overrides = config.get("overrides", {}).get(base_name, {})
    defaults = config.get("defaults", {})
    expected_hours = float(overrides.get("expected_update_hours") or defaults.get("expected_update_hours", 26))
    drop_threshold = float(overrides.get("row_drop_threshold_pct") or defaults.get("row_drop_threshold_pct", 70))

    record: dict[str, Any] = {
        "source": name,
        "path": str(path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path),
        "status": "OK",
        "alerts": [],
    }

    if not path.exists():
        record["status"] = "MISSING"
        record["alerts"].append(f"File not found: {path}")
        record["mtime_iso"] = None
        record["age_hours"] = None
        record["row_count"] = None
        record["prev_row_count"] = snapshot.get(name, {}).get("row_count")
        return record

    stat = path.stat()
    mtime_ts = stat.st_mtime
    age_hours = round((now_ts - mtime_ts) / 3600.0, 2)
    mtime_iso = datetime.fromtimestamp(mtime_ts, tz=timezone.utc).isoformat()

    row_count = _count_rows(path)
    prev = snapshot.get(name, {})
    prev_row_count = prev.get("row_count")

    record["mtime_iso"] = mtime_iso
    record["age_hours"] = age_hours
    record["row_count"] = row_count
    record["prev_row_count"] = prev_row_count
    record["expected_update_hours"] = expected_hours

    alerts = []
    if age_hours > expected_hours:
        alerts.append(
            f"STALE: last modified {age_hours:.1f}h ago (expected ≤{expected_hours:.0f}h)"
        )
        record["status"] = "STALE"

    if (
        row_count is not None
        and prev_row_count is not None
        and prev_row_count > 0
    ):
        drop_pct = 100.0 * (prev_row_count - row_count) / prev_row_count
        if drop_pct >= drop_threshold:
            msg = (
                f"ROW_DROP: {prev_row_count} → {row_count} rows "
                f"({drop_pct:.1f}% drop, threshold {drop_threshold:.0f}%)"
            )
            alerts.append(msg)
            if record["status"] == "OK":
                record["status"] = "ROW_DROP"
            else:
                record["status"] = "STALE+ROW_DROP"

    record["alerts"] = alerts
    return record


def run(
    *,
    warn_only: bool = True,
    sources: list[tuple[str, Path]] | None = None,
    report_path: Path | None = None,
    snapshot_path: Path | None = None,
) -> dict[str, Any]:
    """Run the watchdog and return the full report dict."""
    rp = report_path or REPORT_PATH
    sp = snapshot_path or SNAPSHOT_PATH
    now_ts = time.time()
    now_iso = datetime.fromtimestamp(now_ts, tz=timezone.utc).isoformat()
    config = _load_config()
    snapshot = _load_snapshot(sp)

    if sources is None:
        sources = _get_source_paths()

    records = [
        _check_source(name, path, snapshot, config, now_ts)
        for name, path in sources
    ]

    alerts_total = [r for r in records if r["status"] != "OK"]
    missing = [r for r in records if r["status"] == "MISSING"]
    stale = [r for r in records if "STALE" in r["status"]]
    row_drops = [r for r in records if "ROW_DROP" in r["status"]]

    report: dict[str, Any] = {
        "generated_at": now_iso,
        "total_sources": len(records),
        "ok_count": len(records) - len(alerts_total),
        "alert_count": len(alerts_total),
        "missing_count": len(missing),
        "stale_count": len(stale),
        "row_drop_count": len(row_drops),
        "sources": records,
    }

    new_snapshot = dict(snapshot)
    for r in records:
        if r["status"] != "MISSING":
            new_snapshot[r["source"]] = {
                "mtime_iso": r["mtime_iso"],
                "row_count": r["row_count"],
                "last_ok_ts": now_iso if r["status"] == "OK" else snapshot.get(r["source"], {}).get("last_ok_ts"),
            }

    sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps(new_snapshot, indent=2), encoding="utf-8")
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def _print_summary(report: dict[str, Any]) -> None:
    total = report["total_sources"]
    ok = report["ok_count"]
    alerts = report["alert_count"]
    print(f"\nSource-liveness watchdog — {report['generated_at']}")
    print(f"  {total} sources checked: {ok} OK, {alerts} alerts")
    if report["missing_count"]:
        print(f"  MISSING ({report['missing_count']}):", end=" ")
        print(", ".join(r["source"] for r in report["sources"] if r["status"] == "MISSING"))
    if report["stale_count"]:
        print(f"  STALE ({report['stale_count']}):", end=" ")
        print(", ".join(r["source"] for r in report["sources"] if "STALE" in r["status"]))
    if report["row_drop_count"]:
        print(f"  ROW_DROP ({report['row_drop_count']}):", end=" ")
        print(", ".join(r["source"] for r in report["sources"] if "ROW_DROP" in r["status"]))
    for r in report["sources"]:
        for alert in r.get("alerts", []):
            print(f"  ⚠  {r['source']}: {alert}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--report-out",
        default=str(REPORT_PATH),
        help="Path for the JSON report output",
    )
    ap.add_argument(
        "--snapshot-out",
        default=str(SNAPSHOT_PATH),
        help="Path for the snapshot JSON (rolling baseline)",
    )
    ap.add_argument(
        "--warn-only",
        action="store_true",
        default=True,
        help="Exit 0 even if alerts fire (default: True; use --no-warn-only to gate CI)",
    )
    ap.add_argument(
        "--no-warn-only",
        dest="warn_only",
        action="store_false",
        help="Exit non-zero if any alert fires",
    )
    args = ap.parse_args()

    report = run(
        warn_only=args.warn_only,
        report_path=Path(args.report_out),
        snapshot_path=Path(args.snapshot_out),
    )
    _print_summary(report)

    if not args.warn_only and report["alert_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
