#!/usr/bin/env python3
"""B12 (2026-05-01) — Source-liveness watchdog.

Measures source-file modification-time + row-count delta for every source
registered in audit_trail.dashboard_generator.JSON_PICK_SOURCES.

Design principle (from reports/silent_failure_investigation_2026_04_29.md Fix 4):
    The watchdog MUST measure at the source-file layer, NOT at the dashboard layer.
    Counting source_system cardinality in dashboard_data.json is a lossy proxy
    (3,500-pick cap + stratified reservation distort counts). A silent emitter
    failure is diagnosed by checking the source JSON file's mtime and row count,
    not the dashboard's derived view.

Output:
    tools/data/source_liveness_state.json   — persisted state across runs
    reports/source_liveness_<date>.md        — daily human-readable artifact

Wire-Up Rule: opt-in sidecar (warn-only, no production caller yet).
Wiring plan: add as a pre-step in .github/workflows/audit-dashboard.yml in a
follow-up PR so stale-source warnings surface before each dashboard rebuild.

Run: python tools/source_liveness_watchdog.py [--emit-artifact]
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
sys.path.insert(0, str(REPO_ROOT))

STATE_FILE = REPO_ROOT / "tools" / "data" / "source_liveness_state.json"
REPORT_DIR = REPO_ROOT / "reports"

# Alert thresholds
STALE_HOURS_DEFAULT = 26  # expect at least one daily update
VOLUME_DROP_PCT = 70  # alert if row count drops by >70% vs previous state


def _count_rows(data: Any) -> int:
    """Count the number of pick rows in a loaded JSON payload."""
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for key in (
            "long_picks",
            "picks",
            "active_picks",
            "consensus_picks",
            "open_picks",
            "activePicks",
            "super_signals",
            "signals",
            "predictions",
            "trades",
            "open_trades",
        ):
            if key in data and isinstance(data[key], list):
                return len(data[key])
        # sum all list-type values as a fallback
        total = 0
        for v in data.values():
            if isinstance(v, list):
                total += len(v)
        return total
    return 0


def _load_state(state_file: Path | None = None) -> dict:
    path = state_file or STATE_FILE
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_state(state: dict, state_file: Path | None = None) -> None:
    path = state_file or STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")


def check_sources(
    sources: list[tuple] | None = None,
    repo_root: Path | None = None,
    state_file: Path | None = None,
) -> list[dict]:
    """Check source files and return a list of source status dicts.

    Args:
        sources: list of (sys_name, active_path, closed_path) tuples.
            Defaults to JSON_PICK_SOURCES from dashboard_generator.
        repo_root: base path for resolving relative source paths.
            Defaults to REPO_ROOT.
        state_file: path to state JSON file.
            Defaults to STATE_FILE.
    """
    if sources is None:
        try:
            from audit_trail.dashboard_generator import JSON_PICK_SOURCES  # noqa: PLC0415
            sources = JSON_PICK_SOURCES
        except ImportError as exc:
            return [{"error": f"Could not import JSON_PICK_SOURCES: {exc}"}]

    _root = repo_root or REPO_ROOT
    _state_file = state_file or STATE_FILE

    now_ts = time.time()
    now_iso = datetime.now(timezone.utc).isoformat()
    prev_state = _load_state(_state_file)
    new_state: dict[str, Any] = {}
    results: list[dict] = []

    for sys_name, active_path, _closed_path in sources:
        if not active_path:
            continue
        # active_path may be absolute (from tests) or relative (from production)
        _ap = Path(active_path)
        src_path = _ap if _ap.is_absolute() else _root / active_path
        entry: dict[str, Any] = {
            "source": sys_name,
            "path": active_path,
            "checked_at": now_iso,
            "exists": src_path.exists(),
        }

        if not src_path.exists():
            entry["status"] = "MISSING"
            entry["alerts"] = [f"Source file not found: {active_path}"]
            results.append(entry)
            new_state[sys_name] = entry
            continue

        try:
            mtime = src_path.stat().st_mtime
            age_hours = (now_ts - mtime) / 3600
            entry["mtime_iso"] = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
            entry["age_hours"] = round(age_hours, 1)

            with src_path.open(encoding="utf-8") as fh:
                data = json.load(fh)
            row_count = _count_rows(data)
            entry["row_count"] = row_count
        except (OSError, json.JSONDecodeError) as exc:
            entry["status"] = "UNREADABLE"
            entry["alerts"] = [f"Cannot read {active_path}: {exc}"]
            results.append(entry)
            new_state[sys_name] = entry
            continue

        alerts: list[str] = []
        stale_hours = STALE_HOURS_DEFAULT
        if age_hours > stale_hours:
            alerts.append(
                f"STALE: last updated {age_hours:.1f}h ago (threshold {stale_hours}h)"
            )

        prev = prev_state.get(sys_name, {})
        prev_count = prev.get("row_count")
        if prev_count is not None and prev_count > 0 and row_count < prev_count:
            drop_pct = (prev_count - row_count) / prev_count * 100
            if drop_pct >= VOLUME_DROP_PCT:
                alerts.append(
                    f"VOLUME DROP: {prev_count} → {row_count} rows "
                    f"({drop_pct:.0f}% drop, threshold {VOLUME_DROP_PCT}%)"
                )

        entry["status"] = "WARN" if alerts else "OK"
        entry["alerts"] = alerts
        results.append(entry)
        new_state[sys_name] = {
            "row_count": row_count,
            "mtime_iso": entry.get("mtime_iso"),
            "checked_at": now_iso,
        }

    _save_state(new_state, _state_file)
    return results


def emit_artifact(results: list[dict]) -> Path:
    """Write a markdown artifact to reports/source_liveness_<date>.md."""
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_path = REPORT_DIR / f"source_liveness_{date_str}.md"

    warn_count = sum(1 for r in results if r.get("status") in ("WARN", "MISSING", "UNREADABLE"))
    ok_count = sum(1 for r in results if r.get("status") == "OK")

    lines: list[str] = [
        f"# Source-Liveness Report — {date_str}",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        f"**{ok_count} OK / {warn_count} warnings** across {len(results)} sources",
        "",
    ]

    if warn_count:
        lines += ["## Warnings", ""]
        for r in results:
            if r.get("status") not in ("OK",):
                lines.append(f"### {r['source']} — {r['status']}")
                lines.append(f"- Path: `{r.get('path', 'n/a')}`")
                if r.get("age_hours") is not None:
                    lines.append(f"- Age: {r['age_hours']}h")
                if r.get("row_count") is not None:
                    lines.append(f"- Row count: {r['row_count']}")
                for alert in r.get("alerts", []):
                    lines.append(f"- **{alert}**")
                lines.append("")

    lines += ["## Full source status", "", "| Source | Status | Age (h) | Rows | Alerts |", "|---|---|---|---|---|"]
    for r in results:
        status = r.get("status", "?")
        icon = "✅" if status == "OK" else "⚠️"
        age = r.get("age_hours", "—")
        rows = r.get("row_count", "—")
        alerts = "; ".join(r.get("alerts", [])) or "—"
        lines.append(f"| {r['source']} | {icon} {status} | {age} | {rows} | {alerts} |")

    lines += ["", "---", "", "_Thresholds: stale > 26h; volume drop > 70% vs previous run._"]

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Source-liveness watchdog")
    parser.add_argument(
        "--emit-artifact", action="store_true",
        help="Write markdown report to reports/source_liveness_<date>.md"
    )
    parser.add_argument(
        "--fail-on-warn", action="store_true",
        help="Exit non-zero if any source is WARN/MISSING"
    )
    args = parser.parse_args(argv)

    results = check_sources()
    warn_count = sum(1 for r in results if r.get("status") not in ("OK",))

    if args.emit_artifact:
        report_path = emit_artifact(results)
        print(f"Report written: {report_path}")

    # Always print summary to stdout
    for r in results:
        status = r.get("status", "?")
        age = f"{r['age_hours']:.1f}h" if r.get("age_hours") is not None else "n/a"
        rows = r.get("row_count", "n/a")
        icon = "OK" if status == "OK" else "WARN"
        line = f"[{icon}] {r['source']:40s} age={age:>7s}  rows={str(rows):>6s}"
        if r.get("alerts"):
            line += f"  | {r['alerts'][0]}"
        print(line)

    print(f"\nTotal: {len(results)} sources, {warn_count} warnings")

    if args.fail_on_warn and warn_count:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
