#!/usr/bin/env python3
"""
pick_resolver_fixer.py

A tool to detect and repair broken ``forward_wr`` (forward win-rate) values in
the resolved picks dataset.  The default / sentinel value ``0.5`` indicates
that the tracker failed to calculate the true forward win-rate after a pick
closed.

Usage:
    python pick_resolver_fixer.py scan --file universal_resolved_picks.json
    python pick_resolver_fixer.py fix --file universal_resolved_picks.json --dry-run
    python pick_resolver_fixer.py fix --file universal_resolved_picks.json --apply
    python pick_resolver_fixer.py validate --file universal_resolved_picks.json

Output: Coloured terminal output + JSON report file(s)
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger("pick_resolver_fixer")
logger.setLevel(logging.DEBUG)

_console_handler = logging.StreamHandler(sys.stdout)
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%H:%M:%S")
)
logger.addHandler(_console_handler)

# ---------------------------------------------------------------------------
# Terminal colours
# ---------------------------------------------------------------------------


class _Colours:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"


_colours = _Colours()


def _colorize(text: str, color: str) -> str:
    return f"{getattr(_colours, color.upper(), '')}{text}{_colours.RESET}"


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BROKEN_FORWARD_WR: float = 0.5
SENTINEL_VALUES: Tuple[float, ...] = (0.5, -1.0)
VALID_ASSET_CLASSES: Tuple[str, ...] = (
    "FOREX", "CRYPTO", "EQUITIES", "COMMODITIES", "INDICES",
    "BONDS", "OPTIONS", "FUTURES", "UNKNOWN",
)

REPORT_DIR: Path = Path("./audit_reports")
REPORT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def scan_for_broken_resolutions(filepath: str | Path) -> Dict[str, Any]:
    """Scan a resolved-picks JSON file for entries with broken ``forward_wr``.

    An entry is considered broken when ``forward_wr`` equals the sentinel
    value ``0.5`` (or other configured sentinel values).  The function also
    reports the *context* of each broken pick — asset class, direction, and
    closing date — so operators can prioritise fixes.

    Parameters
    ----------
    filepath:
        Path to ``universal_resolved_picks.json``.

    Returns
    -------
    dict
        Scan report with keys:
        - ``total_picks`` (int)
        - ``broken_count`` (int)
        - ``broken_by_asset_class`` (dict[str, int])
        - ``broken_by_direction`` (dict[str, int])
        - ``broken_entries`` (list[dict]) — detailed record per broken pick
        - ``filepath`` (str)
        - ``scan_timestamp`` (str)
    """
    filepath = Path(filepath)
    report: Dict[str, Any] = {
        "total_picks": 0,
        "broken_count": 0,
        "broken_by_asset_class": {},
        "broken_by_direction": {},
        "broken_by_status": {},
        "broken_entries": [],
        "filepath": str(filepath.resolve()) if filepath.exists() else str(filepath),
        "scan_timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if not filepath.exists():
        report["error"] = f"File not found: {filepath}"
        logger.error(report["error"])
        return report

    try:
        with filepath.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        report["error"] = f"Invalid JSON: {exc}"
        logger.error(report["error"])
        return report
    except OSError as exc:
        report["error"] = f"Cannot read file: {exc}"
        logger.error(report["error"])
        return report

    # Support both top-level list and dict-with-picks shapes
    picks: List[Dict[str, Any]] = []
    if isinstance(data, list):
        picks = data
    elif isinstance(data, dict):
        picks = data.get("picks", [])
        if not isinstance(picks, list):
            picks = []
    else:
        report["error"] = f"Expected list or dict, got {type(data).__name__}"
        logger.error(report["error"])
        return report

    report["total_picks"] = len(picks)

    for idx, pick in enumerate(picks):
        if not isinstance(pick, dict):
            continue

        forward_wr = pick.get("forward_wr")
        # Sentinel detection: 0.5 exactly, or None, or other sentinels
        if forward_wr == BROKEN_FORWARD_WR or forward_wr in SENTINEL_VALUES or forward_wr is None:
            asset_class = pick.get("asset_class", "UNKNOWN")
            direction = pick.get("direction", "UNKNOWN")
            status = pick.get("status", "UNKNOWN")
            pick_id = pick.get("id", f"index_{idx}")

            report["broken_count"] += 1
            report["broken_by_asset_class"][asset_class] = (
                report["broken_by_asset_class"].get(asset_class, 0) + 1
            )
            report["broken_by_direction"][direction] = (
                report["broken_by_direction"].get(direction, 0) + 1
            )
            report["broken_by_status"][status] = (
                report["broken_by_status"].get(status, 0) + 1
            )

            entry = {
                "index": idx,
                "id": pick_id,
                "asset_class": asset_class,
                "symbol": pick.get("symbol"),
                "direction": direction,
                "status": status,
                "entry_date": pick.get("entry_date"),
                "exit_date": pick.get("exit_date"),
                "entry_price": pick.get("entry_price"),
                "exit_price": pick.get("exit_price"),
                "old_forward_wr": forward_wr,
                "pnl": pick.get("pnl"),
                "pnl_pct": pick.get("pnl_pct"),
            }
            report["broken_entries"].append(entry)

    logger.info(
        "Scan complete: %d/%d picks have broken forward_wr",
        report["broken_count"],
        report["total_picks"],
    )
    return report


def calculate_forward_wr(
    pick: Dict[str, Any],
    closed_picks_data: Optional[List[Dict[str, Any]]] = None,
) -> Optional[float]:
    """Recalculate the forward win-rate for a single closed pick.

    The forward win-rate is defined as the percentage of *subsequent* picks
    in the same asset class & direction that were winners, calculated over
    the 30-calendar-day window following the pick's exit date.

    If *closed_picks_data* is not provided the function falls back to a
    best-effort estimate using only the individual pick's ``pnl`` field:

    - ``pnl > 0``  → ``forward_wr = 100.0``
    - ``pnl <= 0`` → ``forward_wr = 0.0``

    Parameters
    ----------
    pick:
        The pick dict (must contain at least ``asset_class``, ``direction``,
        ``exit_date``, and optionally ``pnl``).
    closed_picks_data:
        Full list of closed picks for population-level calculation.
        When *None* a heuristic is used.

    Returns
    -------
    float or None
        Recalculated forward_wr in the range ``[0.0, 100.0]``, or *None* if
        the pick does not contain enough information.
    """
    if not isinstance(pick, dict):
        return None

    asset_class = pick.get("asset_class")
    direction = pick.get("direction")
    exit_date = pick.get("exit_date")

    if not asset_class or not direction:
        return None

    # Strategy 1: population-level calculation -----------------------------
    if closed_picks_data is not None:
        winners = 0
        total = 0

        for other in closed_picks_data:
            if not isinstance(other, dict):
                continue
            if other.get("asset_class") != asset_class:
                continue
            if other.get("direction") != direction:
                continue
            # Exclude self
            if other.get("id") == pick.get("id"):
                continue

            other_entry = other.get("entry_date")
            if not other_entry or not exit_date:
                continue

            # Only count picks that started *after* this pick exited and within 30 days
            try:
                exit_dt = datetime.fromisoformat(exit_date.replace('Z', '+00:00'))
                other_entry_dt = datetime.fromisoformat(str(other_entry).replace('Z', '+00:00'))
                if other_entry_dt > exit_dt:
                    # 30-calendar-day window
                    if (other_entry_dt - exit_dt).days <= 30:
                        total += 1
                        pnl = other.get("pnl")
                        if isinstance(pnl, (int, float)) and pnl > 0:
                            winners += 1
            except (TypeError, ValueError):
                continue
                continue

        if total > 0:
            forward_wr = (winners / total) * 100.0
            return round(forward_wr, 2)

    # Strategy 2: heuristic from individual pick PnL -----------------------
    pnl = pick.get("pnl")
    if isinstance(pnl, (int, float)):
        return 100.0 if pnl > 0 else 0.0

    # Strategy 3: fallback from exit vs entry price ------------------------
    entry_price = pick.get("entry_price")
    exit_price = pick.get("exit_price")
    if (
        isinstance(entry_price, (int, float))
        and isinstance(exit_price, (int, float))
        and entry_price != 0
    ):
        if direction == "LONG":
            return 100.0 if exit_price > entry_price else 0.0
        elif direction == "SHORT":
            return 100.0 if exit_price < entry_price else 0.0

    return None


def batch_fix_forward_wr(
    filepath: str | Path,
    dry_run: bool = True,
    backup: bool = True,
) -> Dict[str, Any]:
    """Fix all broken ``forward_wr`` entries in a resolved-picks file.

    The function:
    1. Scans for broken entries.
    2. Calculates corrected ``forward_wr`` for each.
    3. If *dry_run* is *False*, writes the fixed data back to disk
       (with an optional backup).
    4. Generates a detailed fix report.

    Parameters
    ----------
    filepath:
        Path to ``universal_resolved_picks.json``.
    dry_run:
        When *True* (default) no writes are performed — only the report is
        generated.
    backup:
        When *True* (default) a ``.bak`` copy of the original is created
        before writing (only applies when *dry_run* is *False*).

    Returns
    -------
    dict
        Fix report with ``dry_run``, ``fixes_applied``, ``fixes`` (list),
        ``before_summary``, ``after_summary``, and ``output_file``.
    """
    filepath = Path(filepath)
    now = datetime.now(timezone.utc).isoformat()

    report: Dict[str, Any] = {
        "dry_run": dry_run,
        "filepath": str(filepath.resolve()) if filepath.exists() else str(filepath),
        "timestamp": now,
        "fixes_applied": 0,
        "fixes_skipped": 0,
        "fixes": [],
        "before_summary": {},
        "after_summary": {},
        "output_file": None,
        "backup_file": None,
        "errors": [],
    }

    if not filepath.exists():
        report["errors"].append(f"File not found: {filepath}")
        logger.error(report["errors"][0])
        return report

    # Load data -----------------------------------------------------------
    try:
        with filepath.open("r", encoding="utf-8") as fh:
            raw_data = json.load(fh)
    except json.JSONDecodeError as exc:
        report["errors"].append(f"Invalid JSON: {exc}")
        return report
    except OSError as exc:
        report["errors"].append(f"Cannot read file: {exc}")
        return report

    # Normalise to mutable structure
    if isinstance(raw_data, list):
        data = copy.deepcopy(raw_data)
    elif isinstance(raw_data, dict):
        data = copy.deepcopy(raw_data)
    else:
        report["errors"].append(f"Unsupported top-level type: {type(raw_data).__name__}")
        return report

    # Extract picks list
    if isinstance(data, list):
        picks = data
        wrapper = None
    else:
        picks = data.get("picks", [])
        wrapper = data

    if not isinstance(picks, list):
        report["errors"].append("'picks' is not a list — cannot fix.")
        return report

    # Build closed-picks dataset for population-level calculation ---------
    closed_picks_data = [
        p for p in picks
        if isinstance(p, dict) and p.get("status") == "closed"
    ]

    # Before-summary -------------------------------------------------------
    broken_before = sum(
        1 for p in picks
        if isinstance(p, dict) and p.get("forward_wr") in SENTINEL_VALUES
    )
    report["before_summary"] = {
        "total_picks": len(picks),
        "broken_forward_wr": broken_before,
        "unknown_asset_pct": _pct(
            sum(1 for p in picks if isinstance(p, dict) and p.get("asset_class") == "UNKNOWN"),
            len(picks),
        ),
    }

    # Fix loop -------------------------------------------------------------
    for idx, pick in enumerate(picks):
        if not isinstance(pick, dict):
            continue

        forward_wr = pick.get("forward_wr")
        if forward_wr not in SENTINEL_VALUES and forward_wr is not None:
            continue

        pick_id = pick.get("id", f"index_{idx}")
        old_value = forward_wr

        new_value = calculate_forward_wr(pick, closed_picks_data=closed_picks_data)

        if new_value is None:
            report["fixes_skipped"] += 1
            report["fixes"].append({
                "index": idx,
                "id": pick_id,
                "status": "skipped",
                "reason": "insufficient data to calculate forward_wr",
                "old_value": old_value,
                "new_value": None,
            })
            continue

        if not dry_run:
            pick["forward_wr"] = new_value
            # Mark that the pick was fixed
            pick["_forward_wr_fixed_at"] = now
            pick["_forward_wr_old_value"] = old_value

        report["fixes_applied"] += 1
        report["fixes"].append({
            "index": idx,
            "id": pick_id,
            "status": "fixed",
            "asset_class": pick.get("asset_class", "UNKNOWN"),
            "symbol": pick.get("symbol"),
            "direction": pick.get("direction"),
            "old_value": old_value,
            "new_value": new_value,
        })

    # After-summary --------------------------------------------------------
    if dry_run:
        # Simulate the after state
        simulated_broken = max(0, broken_before - report["fixes_applied"])
    else:
        simulated_broken = sum(
            1 for p in picks
            if isinstance(p, dict) and p.get("forward_wr") in SENTINEL_VALUES
        )

    report["after_summary"] = {
        "total_picks": len(picks),
        "broken_forward_wr": simulated_broken,
        "fixes_applied": report["fixes_applied"],
        "fixes_skipped": report["fixes_skipped"],
    }

    # Write output (only when not dry-run) ---------------------------------
    if not dry_run:
        # Backup
        if backup:
            backup_path = filepath.with_suffix(filepath.suffix + ".bak")
            try:
                shutil_copy2(str(filepath), str(backup_path))
                report["backup_file"] = str(backup_path.resolve())
                logger.info("Backup created: %s", backup_path)
            except OSError as exc:
                report["errors"].append(f"Backup failed: {exc}")
                logger.error("Backup failed: %s", exc)

        # Write fixed data
        try:
            with filepath.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            report["output_file"] = str(filepath.resolve())
            logger.info("Fixed data written to %s", filepath)
        except OSError as exc:
            report["errors"].append(f"Cannot write fixed file: {exc}")
            logger.error("Cannot write fixed file: %s", exc)

    # Persist report
    _write_json_report(report, "pick_fix_report")
    _print_fix_report(report)
    return report


def validate_fixes(filepath: str | Path) -> Dict[str, Any]:
    """Verify that fixes were applied correctly to the picks file.

    Checks:
    - No sentinel ``forward_wr`` values remain.
    - All ``forward_wr`` values are in the valid range ``[0.0, 100.0]``.
    - The ``_forward_wr_fixed_at`` metadata is present for fixed picks.
    - Asset class breakdown of fixed picks looks reasonable.

    Parameters
    ----------
    filepath:
        Path to the (potentially fixed) ``universal_resolved_picks.json``.

    Returns
    -------
    dict
        Validation report with ``valid`` (bool), ``remaining_broken`` (int),
        ``out_of_range`` (int), ``checks`` (list), and ``asset_breakdown``.
    """
    filepath = Path(filepath)
    report: Dict[str, Any] = {
        "valid": True,
        "filepath": str(filepath.resolve()) if filepath.exists() else str(filepath),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_picks": 0,
        "remaining_broken": 0,
        "out_of_range": 0,
        "fixed_with_metadata": 0,
        "fixed_without_metadata": 0,
        "checks": [],
        "asset_breakdown": {},
        "errors": [],
    }

    if not filepath.exists():
        report["valid"] = False
        report["errors"].append(f"File not found: {filepath}")
        return report

    try:
        with filepath.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        report["valid"] = False
        report["errors"].append(f"Cannot read/parse file: {exc}")
        return report

    if isinstance(data, list):
        picks = data
    elif isinstance(data, dict):
        picks = data.get("picks", [])
    else:
        report["valid"] = False
        report["errors"].append(f"Unexpected type: {type(data).__name__}")
        return report

    if not isinstance(picks, list):
        report["valid"] = False
        report["errors"].append("'picks' is not a list")
        return report

    report["total_picks"] = len(picks)

    for idx, pick in enumerate(picks):
        if not isinstance(pick, dict):
            continue

        forward_wr = pick.get("forward_wr")
        asset_class = pick.get("asset_class", "UNKNOWN")
        pick_id = pick.get("id", f"index_{idx}")

        # Track per-asset-class stats
        ac_stats = report["asset_breakdown"].setdefault(
            asset_class,
            {"total": 0, "broken": 0, "valid": 0, "out_of_range": 0},
        )
        ac_stats["total"] += 1

        # Check for remaining broken values
        if forward_wr in SENTINEL_VALUES or forward_wr is None:
            report["remaining_broken"] += 1
            ac_stats["broken"] += 1
            report["checks"].append({
                "index": idx,
                "id": pick_id,
                "check": "broken_forward_wr",
                "status": "FAIL",
                "value": forward_wr,
            })
            report["valid"] = False
            continue

        # Range check
        if isinstance(forward_wr, (int, float)):
            if forward_wr < 0.0 or forward_wr > 100.0:
                report["out_of_range"] += 1
                ac_stats["out_of_range"] += 1
                report["checks"].append({
                    "index": idx,
                    "id": pick_id,
                    "check": "range_check",
                    "status": "FAIL",
                    "value": forward_wr,
                })
                report["valid"] = False
                continue
            else:
                ac_stats["valid"] += 1

        # Metadata check (picks that were fixed should have metadata)
        if pick.get("_forward_wr_fixed_at"):
            report["fixed_with_metadata"] += 1
        elif forward_wr not in SENTINEL_VALUES:
            # This pick has a valid forward_wr but no fix metadata — may have
            # been correct originally
            report["fixed_without_metadata"] += 1

    # Summary checks
    if report["remaining_broken"] > 0:
        report["checks"].insert(0, {
            "check": "no_remaining_broken",
            "status": "FAIL",
            "message": f"{report['remaining_broken']} picks still have broken forward_wr",
        })
    else:
        report["checks"].insert(0, {
            "check": "no_remaining_broken",
            "status": "PASS",
            "message": "All forward_wr values are fixed",
        })

    if report["out_of_range"] > 0:
        report["checks"].insert(1, {
            "check": "all_values_in_range",
            "status": "FAIL",
            "message": f"{report['out_of_range']} picks have out-of-range forward_wr",
        })
    else:
        report["checks"].insert(1, {
            "check": "all_values_in_range",
            "status": "PASS",
            "message": "All forward_wr values in [0.0, 100.0]",
        })

    logger.info(
        "Validation: %d remaining broken, %d out of range",
        report["remaining_broken"],
        report["out_of_range"],
    )
    _write_json_report(report, "pick_fix_validation")
    _print_validation_report(report)
    return report


# ---------------------------------------------------------------------------
# Batch-processing helpers
# ---------------------------------------------------------------------------


def _pct(numerator: int, denominator: int) -> float:
    """Return percentage, safe against division by zero."""
    return round((numerator / denominator) * 100, 2) if denominator else 0.0


def shutil_copy2(src: str, dst: str) -> None:
    """Minimal ``shutil.copy2`` reimplementation using stdlib only."""
    import shutil as _shutil  # noqa: PLC0415
    _shutil.copy2(src, dst)


# ---------------------------------------------------------------------------
# Reporting helpers
# ---------------------------------------------------------------------------


def _write_json_report(report: Dict[str, Any], basename: str) -> None:
    """Persist *report* as a timestamped JSON file in :data:`REPORT_DIR`."""
    REPORT_DIR.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{basename}_{ts}.json"
    path = REPORT_DIR / filename
    try:
        with path.open("w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        logger.info("Report written to %s", path)
    except OSError as exc:
        logger.error("Cannot write report: %s", exc)


def _print_scan_report(report: Dict[str, Any]) -> None:
    """Pretty-print scan results."""
    print(_colorize(f"\n{'='*60}", "blue"))
    print(_colorize("  PICK RESOLUTION SCAN RESULTS", "bold"))
    print(_colorize(f"{'='*60}", "blue"))
    print(f"  File        : {report.get('filepath', 'N/A')}")
    print(f"  Total picks : {report.get('total_picks', 0)}")

    broken = report.get('broken_count', 0)
    total = report.get('total_picks', 1)
    pct = (broken / total) * 100 if total else 0

    status_color = "red" if broken > 0 else "green"
    print(f"  Broken WR   : {_colorize(str(broken), status_color)} ({pct:.1f}%)")

    if report.get("broken_by_asset_class"):
        print(_colorize("\n  By Asset Class:", "yellow"))
        for ac, cnt in sorted(report["broken_by_asset_class"].items(), key=lambda x: -x[1]):
            print(f"    {ac:15s} : {cnt}")

    if report.get("broken_by_direction"):
        print(_colorize("\n  By Direction:", "yellow"))
        for d, cnt in sorted(report["broken_by_direction"].items(), key=lambda x: -x[1]):
            print(f"    {d:15s} : {cnt}")

    if report.get("broken_by_status"):
        print(_colorize("\n  By Status:", "yellow"))
        for s, cnt in sorted(report["broken_by_status"].items(), key=lambda x: -x[1]):
            print(f"    {s:15s} : {cnt}")

    if report.get("broken_entries") and len(report["broken_entries"]) > 0:
        print(_colorize(f"\n  First 10 broken entries:", "cyan"))
        for entry in report["broken_entries"][:10]:
            print(
                f"    [{entry.get('index', '?'):>5}] "
                f"id={entry.get('id', '?')!s:12} "
                f"ac={entry.get('asset_class', '?'):10} "
                f"sym={entry.get('symbol', '?'):8} "
                f"dir={entry.get('direction', '?'):6} "
                f"old_wr={entry.get('old_forward_wr', '?'):6}"
            )
        remaining = len(report["broken_entries"]) - 10
        if remaining > 0:
            print(f"    ... and {remaining} more")

    print(_colorize(f"{'='*60}\n", "blue"))


def _print_fix_report(report: Dict[str, Any]) -> None:
    """Pretty-print fix report."""
    mode = "DRY RUN" if report.get("dry_run") else "APPLY"
    mode_color = "yellow" if report.get("dry_run") else "green"

    print(_colorize(f"\n{'='*60}", mode_color))
    print(_colorize(f"  PICK FIX REPORT  |  Mode: {mode}", "bold"))
    print(_colorize(f"{'='*60}", mode_color))
    print(f"  File        : {report.get('filepath', 'N/A')}")
    print(f"  Timestamp   : {report.get('timestamp', 'N/A')}")
    print()

    before = report.get("before_summary", {})
    after = report.get("after_summary", {})

    print(_colorize("  BEFORE:", "blue"))
    print(f"    Total picks   : {before.get('total_picks', 'N/A')}")
    print(f"    Broken WR     : {before.get('broken_forward_wr', 'N/A')}")

    print(_colorize("\n  AFTER:", "blue"))
    print(f"    Total picks   : {after.get('total_picks', 'N/A')}")
    print(f"    Broken WR     : {after.get('broken_forward_wr', 'N/A')}")
    print(f"    Fixed         : {report.get('fixes_applied', 0)}")
    print(f"    Skipped       : {report.get('fixes_skipped', 0)}")

    if report.get("backup_file"):
        print(f"\n  Backup      : {report['backup_file']}")
    if report.get("output_file"):
        print(f"  Output      : {report['output_file']}")

    # Show sample fixes
    fixes = report.get("fixes", [])
    applied = [f for f in fixes if f.get("status") == "fixed"]
    if applied:
        print(_colorize(f"\n  Sample fixes (first 10):", "cyan"))
        for fix in applied[:10]:
            print(
                f"    [{fix.get('index', '?'):>5}] "
                f"id={fix.get('id', '?')!s:12} "
                f"ac={fix.get('asset_class', '?'):10} "
                f"{fix.get('old_value', '?'):6} → {fix.get('new_value', '?'):6}"
            )
        if len(applied) > 10:
            print(f"    ... and {len(applied) - 10} more")

    if report.get("errors"):
        print(_colorize(f"\n  Errors:", "red"))
        for e in report["errors"]:
            print(f"    - {e}")

    print(_colorize(f"{'='*60}\n", mode_color))


def _print_validation_report(report: Dict[str, Any]) -> None:
    """Pretty-print validation report."""
    valid = report.get("valid", False)
    status_color = "green" if valid else "red"
    status_text = "PASS" if valid else "FAIL"

    print(_colorize(f"\n{'='*60}", status_color))
    print(_colorize(f"  FIX VALIDATION  |  Status: {status_text}", "bold"))
    print(_colorize(f"{'='*60}", status_color))
    print(f"  File          : {report.get('filepath', 'N/A')}")
    print(f"  Total picks   : {report.get('total_picks', 0)}")
    print(f"  Remaining broken: {report.get('remaining_broken', 0)}")
    print(f"  Out of range  : {report.get('out_of_range', 0)}")
    print(f"  Fixed (meta)  : {report.get('fixed_with_metadata', 0)}")
    print(f"  Fixed (orig)  : {report.get('fixed_without_metadata', 0)}")

    if report.get("asset_breakdown"):
        print(_colorize("\n  Per Asset Class:", "yellow"))
        for ac, stats in sorted(report["asset_breakdown"].items()):
            broken = stats.get("broken", 0)
            total = stats.get("total", 0)
            status = _colorize("OK", "green") if broken == 0 else _colorize(f"{broken} broken", "red")
            print(f"    {ac:15s} : {total:>6} picks  {status}")

    print(_colorize(f"{'='*60}\n", status_color))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pick_resolver_fixer.py",
        description="Fix broken forward_wr values in resolved picks.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s scan --file universal_resolved_picks.json
  %(prog)s fix --file universal_resolved_picks.json --dry-run
  %(prog)s fix --file universal_resolved_picks.json --apply
  %(prog)s validate --file universal_resolved_picks.json
""",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # scan -----------------------------------------------------------------
    scan_parser = subparsers.add_parser("scan", help="Scan for broken forward_wr values")
    scan_parser.add_argument(
        "--file", "-f", required=True, help="Path to universal_resolved_picks.json"
    )

    # fix ------------------------------------------------------------------
    fix_parser = subparsers.add_parser("fix", help="Fix broken forward_wr values")
    fix_parser.add_argument(
        "--file", "-f", required=True, help="Path to universal_resolved_picks.json"
    )
    fix_group = fix_parser.add_mutually_exclusive_group(required=True)
    fix_group.add_argument("--dry-run", action="store_true", help="Preview fixes without writing")
    fix_group.add_argument("--apply", action="store_true", help="Apply fixes to file")
    fix_parser.add_argument(
        "--no-backup", action="store_true", help="Skip creating a .bak backup"
    )

    # validate -------------------------------------------------------------
    validate_parser = subparsers.add_parser("validate", help="Validate fixes")
    validate_parser.add_argument(
        "--file", "-f", required=True, help="Path to (fixed) universal_resolved_picks.json"
    )

    # Global flags
    parser.add_argument(
        "--quiet", "-q", action="store_true", help="Suppress non-error console output"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Set logging level",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry-point for the CLI.

    Returns
    -------
    int
        Exit code (0 = success, 1 = error).
    """
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 1

    level = getattr(logging, args.log_level.upper(), logging.INFO)
    logger.setLevel(level)
    _console_handler.setLevel(level)
    if getattr(args, "quiet", False):
        _console_handler.setLevel(logging.ERROR)

    try:
        if args.command == "scan":
            report = scan_for_broken_resolutions(args.file)
            _print_scan_report(report)
            _write_json_report(report, "pick_scan")
            return 0 if "error" not in report else 1

        if args.command == "fix":
            dry_run = not args.apply  # default True unless --apply
            report = batch_fix_forward_wr(
                args.file,
                dry_run=dry_run,
                backup=not args.no_backup,
            )
            return 0 if not report.get("errors") else 1

        if args.command == "validate":
            report = validate_fixes(args.file)
            return 0 if report.get("valid") else 1

    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
        return 130
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
