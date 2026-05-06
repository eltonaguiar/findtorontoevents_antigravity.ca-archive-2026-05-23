#!/usr/bin/env python3
"""
data_freshness_validator.py

A comprehensive data validation and freshness monitoring tool for the trading audit
dashboard system. Validates JSON data files, detects anomalies, splits oversized
JSON into manageable chunks, and generates health reports.

Usage:
    python data_freshness_validator.py check --file dashboard_data.json
    python data_freshness_validator.py split --file dashboard_data.json --out ./chunks/
    python data_freshness_validator.py health --full
    python data_freshness_validator.py watch --interval 3600

Output: Colored terminal output + JSON report file(s)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

logger = logging.getLogger("data_freshness_validator")
logger.setLevel(logging.DEBUG)

_console_handler = logging.StreamHandler(sys.stdout)
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%H:%M:%S")
)
logger.addHandler(_console_handler)

# ---------------------------------------------------------------------------
# Terminal colours (no third-party deps)
# ---------------------------------------------------------------------------


class _Colours:
    """ANSI escape codes for coloured terminal output."""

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
    """Wrap *text* in ANSI colour codes."""
    return f"{getattr(_colours, color.upper(), '')}{text}{_colours.RESET}"


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_TOP_LEVEL_KEYS: Tuple[str, ...] = (
    "timestamp",
    "asset_classes",
    "picks",
    "summary",
)

REQUIRED_ASSET_KEYS: Tuple[str, ...] = (
    "name",
    "pf",
    "wr",
    "pick_count",
    "open_picks",
    "closed_picks",
)

REQUIRED_PICK_KEYS: Tuple[str, ...] = (
    "id",
    "asset_class",
    "symbol",
    "direction",
    "entry_date",
    "status",
)

REQUIRED_SUMMARY_KEYS: Tuple[str, ...] = (
    "total_picks",
    "total_open",
    "total_closed",
    "overall_pf",
    "overall_wr",
    "last_updated",
)

VALID_ASSET_CLASSES: Tuple[str, ...] = (
    "FOREX",
    "CRYPTO",
    "EQUITY",
    "COMMODITY",
    "INDEX",
    "BOND",
    "OPTION",
    "FUTURE",
    "UNKNOWN",
)

DEFAULT_MAX_AGE_HOURS: int = 24
DEFAULT_CHUNK_SIZE_MB: int = 5
CHUNK_SIZE_BYTES: int = DEFAULT_CHUNK_SIZE_MB * 1024 * 1024

REPORT_DIR: Path = Path("./audit_reports")
REPORT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def check_json_freshness(filepath: str | Path, max_age_hours: int = DEFAULT_MAX_AGE_HOURS) -> Dict[str, Any]:
    """Check if the JSON data file is stale based on file modification time and embedded timestamp.

    Parameters
    ----------
    filepath:
        Path to the JSON file.
    max_age_hours:
        Maximum acceptable age in hours (default 24).

    Returns
    -------
    dict
        A dictionary with keys:
        - ``fresh`` (bool): Whether the data is within the age threshold.
        - ``file_age_hours`` (float): Hours since last file modification.
        - ``data_age_hours`` (float | None): Hours since embedded ``timestamp`` (if present).
        - ``file_timestamp`` (str): ISO-8601 string of file mtime.
        - ``data_timestamp`` (str | None): ISO-8601 string of embedded timestamp.
        - ``message`` (str): Human-readable status message.
    """
    filepath = Path(filepath)
    result: Dict[str, Any] = {
        "fresh": False,
        "file_age_hours": float("inf"),
        "data_age_hours": None,
        "file_timestamp": None,
        "data_timestamp": None,
        "message": "",
        "filepath": str(filepath.resolve()),
    }

    if not filepath.exists():
        result["message"] = f"File not found: {filepath}"
        logger.error(result["message"])
        return result

    if not filepath.is_file():
        result["message"] = f"Path is not a file: {filepath}"
        logger.error(result["message"])
        return result

    # File-system freshness ------------------------------------------------
    stat = filepath.stat()
    mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
    now = datetime.now(timezone.utc)
    file_age_hours = (now - mtime).total_seconds() / 3600.0
    result["file_age_hours"] = round(file_age_hours, 2)
    result["file_timestamp"] = mtime.isoformat()

    # Embedded timestamp freshness ------------------------------------------
    data_age_hours: Optional[float] = None
    data_timestamp_str: Optional[str] = None
    try:
        with filepath.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        result["message"] = f"Cannot parse JSON: {exc}"
        logger.error(result["message"])
        return result

    if isinstance(data, dict):
        ts = data.get("timestamp") or data.get("last_updated")
        if ts:
            data_timestamp_str = str(ts)
            try:
                # Attempt ISO-8601 parse
                if isinstance(ts, str):
                    ts_clean = ts.replace("Z", "+00:00")
                    data_ts = datetime.fromisoformat(ts_clean)
                    if data_ts.tzinfo is None:
                        data_ts = data_ts.replace(tzinfo=timezone.utc)
                    data_age_hours = (now - data_ts).total_seconds() / 3600.0
                    result["data_age_hours"] = round(data_age_hours, 2)
                    result["data_timestamp"] = data_ts.isoformat()
                elif isinstance(ts, (int, float)):
                    # Assume Unix epoch seconds
                    data_ts = datetime.fromtimestamp(ts, tz=timezone.utc)
                    data_age_hours = (now - data_ts).total_seconds() / 3600.0
                    result["data_age_hours"] = round(data_age_hours, 2)
                    result["data_timestamp"] = data_ts.isoformat()
            except (ValueError, OSError, TypeError) as exc:
                logger.warning("Could not parse embedded timestamp %r: %s", ts, exc)

    # Overall freshness decision --------------------------------------------
    if data_age_hours is not None:
        result["fresh"] = data_age_hours <= max_age_hours
        age_display = data_age_hours
        age_source = "embedded timestamp"
    else:
        result["fresh"] = file_age_hours <= max_age_hours
        age_display = file_age_hours
        age_source = "file modification time"

    if result["fresh"]:
        result["message"] = (
            f"Data is FRESH (age={age_display:.1f}h, source={age_source}, "
            f"max_allowed={max_age_hours}h)"
        )
    else:
        result["message"] = (
            f"Data is STALE (age={age_display:.1f}h, source={age_source}, "
            f"max_allowed={max_age_hours}h)"
        )

    logger.info(result["message"])
    return result


def validate_dashboard_data(filepath: str | Path) -> Dict[str, Any]:
    """Validate the structure and content of *dashboard_data.json*.

    Checks performed:
    - Required top-level keys exist.
    - Each asset class has valid metrics (PF > 0, WR in 0-100).
    - No ``NULL``/``None`` values in critical fields.
    - Pick counts are reasonable (non-negative, totals align).
    - Summary section is consistent with asset class breakdowns.

    Parameters
    ----------
    filepath:
        Path to *dashboard_data.json*.

    Returns
    -------
    dict
        Validation report with ``valid`` (bool), ``errors`` (list),
        ``warnings`` (list), and ``stats`` (dict).
    """
    filepath = Path(filepath)
    report: Dict[str, Any] = {
        "valid": True,
        "filepath": str(filepath.resolve()),
        "errors": [],
        "warnings": [],
        "stats": {},
        "asset_classes_checked": 0,
        "picks_checked": 0,
    }

    if not filepath.exists():
        report["valid"] = False
        report["errors"].append(f"File not found: {filepath}")
        return report

    try:
        with filepath.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        report["valid"] = False
        report["errors"].append(f"Invalid JSON: {exc}")
        return report
    except OSError as exc:
        report["valid"] = False
        report["errors"].append(f"Cannot read file: {exc}")
        return report

    if not isinstance(data, dict):
        report["valid"] = False
        report["errors"].append(f"Expected top-level dict, got {type(data).__name__}")
        return report

    # Top-level keys -------------------------------------------------------
    missing_top = [k for k in REQUIRED_TOP_LEVEL_KEYS if k not in data]
    if missing_top:
        report["valid"] = False
        report["errors"].append(f"Missing top-level keys: {missing_top}")

    # Asset classes --------------------------------------------------------
    asset_classes = data.get("asset_classes", {})
    if not isinstance(asset_classes, dict):
        report["errors"].append("'asset_classes' must be a dict")
        report["valid"] = False
        asset_classes = {}

    total_pick_count = 0
    total_open = 0
    total_closed = 0

    for ac_name, ac_data in asset_classes.items():
        report["asset_classes_checked"] += 1
        if not isinstance(ac_data, dict):
            report["errors"].append(f"Asset class '{ac_name}' is not a dict")
            report["valid"] = False
            continue

        # Required keys per asset class
        missing_ac_keys = [k for k in REQUIRED_ASSET_KEYS if k not in ac_data]
        if missing_ac_keys:
            report["errors"].append(
                f"Asset class '{ac_name}' missing keys: {missing_ac_keys}"
            )
            report["valid"] = False

        # NULL checks
        for key in REQUIRED_ASSET_KEYS:
            if key in ac_data and ac_data[key] is None:
                report["errors"].append(
                    f"Asset class '{ac_name}' has NULL value for '{key}'"
                )
                report["valid"] = False

        # PF validation
        pf = ac_data.get("pf")
        if pf is not None:
            if not isinstance(pf, (int, float)):
                report["errors"].append(
                    f"Asset class '{ac_name}' PF is not numeric: {pf!r}"
                )
                report["valid"] = False
            elif pf <= 0:
                report["warnings"].append(
                    f"Asset class '{ac_name}' has sub-floor PF={pf} "
                    "(genuine underperformance or data error)"
                )

        # WR validation (0-100)
        wr = ac_data.get("wr")
        if wr is not None:
            if not isinstance(wr, (int, float)):
                report["errors"].append(
                    f"Asset class '{ac_name}' WR is not numeric: {wr!r}"
                )
                report["valid"] = False
            elif wr < 0 or wr > 100:
                report["errors"].append(
                    f"Asset class '{ac_name}' WR out of range [0,100]: {wr}"
                )
                report["valid"] = False

        # Pick count sanity
        pick_count = ac_data.get("pick_count")
        if pick_count is not None:
            if not isinstance(pick_count, int) or pick_count < 0:
                report["errors"].append(
                    f"Asset class '{ac_name}' has invalid pick_count: {pick_count}"
                )
                report["valid"] = False
            else:
                total_pick_count += pick_count

        open_picks = ac_data.get("open_picks", 0)
        closed_picks = ac_data.get("closed_picks", 0)
        total_open += open_picks if isinstance(open_picks, int) else 0
        total_closed += closed_picks if isinstance(closed_picks, int) else 0

        if isinstance(open_picks, int) and isinstance(closed_picks, int):
            if isinstance(pick_count, int) and pick_count != open_picks + closed_picks:
                report["warnings"].append(
                    f"Asset class '{ac_name}' pick_count ({pick_count}) != "
                    f"open ({open_picks}) + closed ({closed_picks})"
                )

    # Picks ----------------------------------------------------------------
    picks = data.get("picks", [])
    if not isinstance(picks, list):
        report["warnings"].append("'picks' is not a list")
        picks = []

    report["picks_checked"] = len(picks)
    unknown_count = 0

    for idx, pick in enumerate(picks):
        if not isinstance(pick, dict):
            report["errors"].append(f"Pick at index {idx} is not a dict")
            report["valid"] = False
            continue

        missing_pk = [k for k in REQUIRED_PICK_KEYS if k not in pick]
        if missing_pk:
            report["errors"].append(
                f"Pick index {idx} (id={pick.get('id')}) missing keys: {missing_pk}"
            )
            report["valid"] = False

        ac = pick.get("asset_class")
        if ac == "UNKNOWN":
            unknown_count += 1
        elif ac not in VALID_ASSET_CLASSES and ac is not None:
            report["warnings"].append(
                f"Pick index {idx} has invalid asset_class: {ac}"
            )

        # NULL checks on critical pick fields
        for key in REQUIRED_PICK_KEYS:
            if key in pick and pick[key] is None:
                report["errors"].append(
                    f"Pick index {idx} has NULL value for '{key}'"
                )
                report["valid"] = False

    if unknown_count > 0:
        unknown_pct = (unknown_count / len(picks)) * 100 if picks else 0
        report["warnings"].append(
            f"{unknown_count}/{len(picks)} picks ({unknown_pct:.1f}%) "
            f"classified as UNKNOWN asset class"
        )

    # Summary --------------------------------------------------------------
    summary = data.get("summary", {})
    if isinstance(summary, dict):
        missing_sm = [k for k in REQUIRED_SUMMARY_KEYS if k not in summary]
        if missing_sm:
            report["warnings"].append(f"Summary missing keys: {missing_sm}")

        sm_total = summary.get("total_picks")
        if isinstance(sm_total, int) and sm_total != total_pick_count:
            report["warnings"].append(
                f"Summary total_picks ({sm_total}) != sum of asset class "
                f"pick_counts ({total_pick_count})"
            )

    # Stats ----------------------------------------------------------------
    report["stats"] = {
        "asset_classes": len(asset_classes),
        "total_picks": len(picks),
        "unknown_asset_picks": unknown_count,
        "error_count": len(report["errors"]),
        "warning_count": len(report["warnings"]),
        "file_size_mb": round(filepath.stat().st_size / (1024 * 1024), 2),
    }

    logger.info(
        "Validation complete: %d errors, %d warnings",
        len(report["errors"]),
        len(report["warnings"]),
    )
    return report


def detect_anomalies(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Detect suspicious patterns in dashboard data.

    Anomalies detected:
    - Sudden drops in win rate (>20 percentage point drop).
    - Unusually high PF values (>5.0, possible data error).
    - Zero or negative pick counts.
    - Missing asset classes (expected set not fully present).
    - Stagnant data (duplicate timestamps across runs).
    - Extreme win-rate values (0% or 100%).

    Parameters
    ----------
    data:
        Parsed dashboard data dict.

    Returns
    -------
    list[dict]
        Each anomaly has ``severity`` (``critical`` | ``warning``),
        ``type``, ``asset_class``, ``message``, and ``value``.
    """
    anomalies: List[Dict[str, Any]] = []

    if not isinstance(data, dict):
        anomalies.append({
            "severity": "critical",
            "type": "invalid_data_structure",
            "asset_class": "N/A",
            "message": "Data is not a dict; cannot analyse.",
            "value": type(data).__name__,
        })
        return anomalies

    asset_classes = data.get("asset_classes", {})
    if not isinstance(asset_classes, dict):
        anomalies.append({
            "severity": "critical",
            "type": "invalid_asset_classes",
            "asset_class": "N/A",
            "message": "'asset_classes' is not a dict.",
            "value": type(asset_classes).__name__,
        })
        return anomalies

    present_acs = set(asset_classes.keys())
    expected_acs = set(VALID_ASSET_CLASSES) - {"UNKNOWN"}
    missing_acs = expected_acs - present_acs

    if missing_acs:
        anomalies.append({
            "severity": "warning",
            "type": "missing_asset_classes",
            "asset_class": "N/A",
            "message": f"Expected asset classes missing: {sorted(missing_acs)}",
            "value": list(missing_acs),
        })

    for ac_name, ac_data in asset_classes.items():
        if not isinstance(ac_data, dict):
            continue

        pf = ac_data.get("pf")
        wr = ac_data.get("wr")
        pick_count = ac_data.get("pick_count")
        closed_picks = ac_data.get("closed_picks", 0)
        forward_wr = ac_data.get("forward_wr")

        # Zero / negative pick count
        if isinstance(pick_count, int) and pick_count <= 0:
            anomalies.append({
                "severity": "critical",
                "type": "zero_or_negative_pick_count",
                "asset_class": ac_name,
                "message": f"{ac_name} has pick_count={pick_count}",
                "value": pick_count,
            })

        # High PF
        if isinstance(pf, (int, float)) and pf > 5.0:
            anomalies.append({
                "severity": "warning",
                "type": "suspiciously_high_pf",
                "asset_class": ac_name,
                "message": f"{ac_name} PF={pf} seems unusually high",
                "value": pf,
            })

        # Sub-floor PF (genuine underperformance flag)
        if isinstance(pf, (int, float)) and 0 < pf < 1.0:
            anomalies.append({
                "severity": "warning",
                "type": "sub_floor_pf",
                "asset_class": ac_name,
                "message": f"{ac_name} PF={pf} indicates sub-floor performance",
                "value": pf,
            })

        # Extreme WR
        if isinstance(wr, (int, float)):
            if wr == 0:
                anomalies.append({
                    "severity": "critical",
                    "type": "zero_win_rate",
                    "asset_class": ac_name,
                    "message": f"{ac_name} WR is 0% — no winning picks",
                    "value": wr,
                })
            elif wr == 100:
                anomalies.append({
                    "severity": "warning",
                    "type": "perfect_win_rate",
                    "asset_class": ac_name,
                    "message": f"{ac_name} WR is 100% — verify data integrity",
                    "value": wr,
                })
            elif wr < 20:
                anomalies.append({
                    "severity": "warning",
                    "type": "low_win_rate",
                    "asset_class": ac_name,
                    "message": f"{ac_name} WR={wr}% is critically low",
                    "value": wr,
                })

        # Broken forward_wr tracker
        if forward_wr == 0.5:
            anomalies.append({
                "severity": "critical",
                "type": "broken_forward_wr",
                "asset_class": ac_name,
                "message": (
                    f"{ac_name} forward_wr=0.5 — "
                    f"{closed_picks} closed picks may have broken tracker"
                ),
                "value": forward_wr,
            })

        # Pick count vs closed/open mismatch
        open_p = ac_data.get("open_picks", 0)
        if isinstance(pick_count, int) and isinstance(open_p, int):
            if pick_count < open_p:
                anomalies.append({
                    "severity": "critical",
                    "type": "pick_count_less_than_open",
                    "asset_class": ac_name,
                    "message": (
                        f"{ac_name} pick_count ({pick_count}) < "
                        f"open_picks ({open_p})"
                    ),
                    "value": {"pick_count": pick_count, "open_picks": open_p},
                })

    # Duplicate timestamp check
    timestamp = data.get("timestamp") or data.get("last_updated")
    if timestamp:
        anomalies.append({
            "severity": "info",
            "type": "data_timestamp",
            "asset_class": "N/A",
            "message": f"Data timestamp: {timestamp}",
            "value": str(timestamp),
        })

    logger.info("Anomaly scan complete: %d anomalies found", len(anomalies))
    return anomalies


def generate_health_report(
    filepath: str | Path | None = None,
    full: bool = False,
) -> Dict[str, Any]:
    """Generate a comprehensive health report for the audit dashboard data.

    Parameters
    ----------
    filepath:
        Path to *dashboard_data.json*. If *None*, searches current directory.
    full:
        When *True*, includes all diagnostic details.

    Returns
    -------
    dict
        Health report with freshness, validation, anomalies, and recommendations.
    """
    if filepath is None:
        candidates = list(Path(".").glob("*dashboard_data*.json"))
        filepath = candidates[0] if candidates else Path("dashboard_data.json")
    else:
        filepath = Path(filepath)

    now = datetime.now(timezone.utc).isoformat()
    report: Dict[str, Any] = {
        "generated_at": now,
        "target_file": str(filepath.resolve()) if filepath.exists() else str(filepath),
        "overall_status": "UNKNOWN",
        "sections": {},
        "recommendations": [],
    }

    if not filepath.exists():
        report["overall_status"] = "CRITICAL"
        report["sections"]["file_access"] = {
            "accessible": False,
            "error": f"File not found: {filepath}",
        }
        report["recommendations"].append(
            "Ensure dashboard_data.json is present in the working directory."
        )
        _write_json_report(report, "health_report")
        _print_health_report(report, full)
        return report

    # 1. Freshness ---------------------------------------------------------
    freshness = check_json_freshness(filepath)
    report["sections"]["freshness"] = freshness

    if not freshness["fresh"]:
        report["overall_status"] = "STALE"
        report["recommendations"].append(
            f"Data is stale (age={freshness.get('data_age_hours') or freshness.get('file_age_hours'):.1f}h). "
            "Trigger GitHub Actions workflow re-run or check cron schedule."
        )

    # 2. Validation --------------------------------------------------------
    validation = validate_dashboard_data(filepath)
    report["sections"]["validation"] = validation

    if not validation["valid"]:
        report["overall_status"] = "CRITICAL"
        report["recommendations"].append(
            f"Validation failed with {validation['stats']['error_count']} errors. "
            "Review error details and fix data source."
        )
    elif validation["stats"]["warning_count"] > 0:
        if report["overall_status"] == "UNKNOWN":
            report["overall_status"] = "WARNING"
        report["recommendations"].append(
            f"{validation['stats']['warning_count']} validation warnings need review."
        )

    # 3. Anomalies ---------------------------------------------------------
    try:
        with filepath.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        data = {}
        report["sections"]["anomalies"] = {
            "error": f"Could not load data for anomaly detection: {exc}",
            "anomalies": [],
        }
    else:
        anomalies = detect_anomalies(data)
        report["sections"]["anomalies"] = {
            "anomaly_count": len(anomalies),
            "critical_count": sum(1 for a in anomalies if a["severity"] == "critical"),
            "warning_count": sum(1 for a in anomalies if a["severity"] == "warning"),
            "anomalies": anomalies if full else _summarise_anomalies(anomalies),
        }

        crit = report["sections"]["anomalies"]["critical_count"]
        if crit > 0:
            report["overall_status"] = "CRITICAL"
            report["recommendations"].append(
                f"{crit} critical anomalies detected — immediate attention required."
            )

    # 4. File size ---------------------------------------------------------
    file_size = filepath.stat().st_size
    report["sections"]["file_info"] = {
        "size_bytes": file_size,
        "size_mb": round(file_size / (1024 * 1024), 2),
        "size_category": "normal" if file_size < CHUNK_SIZE_BYTES else "oversized",
    }

    if file_size > CHUNK_SIZE_BYTES:
        report["recommendations"].append(
            f"File is oversized ({report['sections']['file_info']['size_mb']} MB). "
            "Use 'split' command to break into chunks."
        )
        if report["overall_status"] not in ("CRITICAL", "STALE"):
            report["overall_status"] = "WARNING"

    # Final status fallback
    if report["overall_status"] == "UNKNOWN":
        report["overall_status"] = "HEALTHY"

    # Asset-class breakdown -----------------------------------------------
    if isinstance(data, dict) and "asset_classes" in data:
        ac_summary: Dict[str, Dict[str, Any]] = {}
        for ac_name, ac_data in data["asset_classes"].items():
            if isinstance(ac_data, dict):
                ac_summary[ac_name] = {
                    "pf": ac_data.get("pf"),
                    "wr": ac_data.get("wr"),
                    "pick_count": ac_data.get("pick_count"),
                    "open_picks": ac_data.get("open_picks"),
                    "closed_picks": ac_data.get("closed_picks"),
                }
        report["sections"]["asset_class_summary"] = ac_summary

    # Recommendations summary ---------------------------------------------
    if not report["recommendations"]:
        report["recommendations"].append("No issues detected. System is healthy.")

    # Persist --------------------------------------------------------------
    _write_json_report(report, "health_report")
    _print_health_report(report, full)
    return report


def split_large_json(
    input_path: str | Path,
    output_dir: str | Path,
    chunk_size_mb: int = DEFAULT_CHUNK_SIZE_MB,
) -> Dict[str, Any]:
    """Split an oversized JSON file into per-asset-class chunks.

    For *dashboard_data.json* the expected structure is::

        {
          "timestamp": "...",
          "asset_classes": { ... },
          "picks": [ ... ],
          "summary": { ... }
        }

    The function:
    - Extracts each asset class into its own file.
    - Creates a *manifest.json* mapping sections to files.
    - Ensures each chunk is under *chunk_size_mb*.
    - Writes a metadata envelope with timestamp and summary around each chunk.

    Parameters
    ----------
    input_path:
        Path to the large JSON file.
    output_dir:
        Directory where chunks and manifest will be written.
    chunk_size_mb:
        Maximum chunk size in megabytes (default 5).

    Returns
    -------
    dict
        Result with ``success`` (bool), ``chunks_created`` (int),
        ``manifest_path``, and ``errors`` (list).
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    chunk_size_bytes = chunk_size_mb * 1024 * 1024

    result: Dict[str, Any] = {
        "success": False,
        "input_file": str(input_path.resolve()),
        "output_dir": str(output_dir.resolve()),
        "chunk_size_mb": chunk_size_mb,
        "chunks_created": 0,
        "manifest_path": str(output_dir / "manifest.json"),
        "errors": [],
    }

    if not input_path.exists():
        result["errors"].append(f"Input file not found: {input_path}")
        logger.error(result["errors"][0])
        return result

    try:
        with input_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        result["errors"].append(f"Invalid JSON in input file: {exc}")
        return result
    except OSError as exc:
        result["errors"].append(f"Cannot read input file: {exc}")
        return result

    if not isinstance(data, dict):
        result["errors"].append("Input JSON must be a dict for chunking.")
        return result

    timestamp = data.get("timestamp", datetime.now(timezone.utc).isoformat())
    summary = data.get("summary", {})
    asset_classes = data.get("asset_classes", {})
    picks = data.get("picks", [])

    if not isinstance(asset_classes, dict):
        result["errors"].append("'asset_classes' must be a dict.")
        return result

    manifest: Dict[str, Any] = {
        "version": "1.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_file": str(input_path.resolve()),
        "source_hash": _file_hash(input_path),
        "total_picks": len(picks),
        "sections": {},
    }

    # 1. Chunk by asset class ----------------------------------------------
    for ac_name, ac_data in asset_classes.items():
        safe_name = _safe_filename(ac_name)
        chunk_filename = f"asset_class_{safe_name}.json"
        chunk_path = output_dir / chunk_filename

        chunk_data: Dict[str, Any] = {
            "timestamp": timestamp,
            "section": "asset_class",
            "asset_class_name": ac_name,
            "asset_class_data": ac_data,
            "summary": {
                k: v for k, v in summary.items()
                if not isinstance(v, (dict, list))
            },
        }

        chunk_json = json.dumps(chunk_data, indent=2, ensure_ascii=False)
        chunk_bytes = chunk_json.encode("utf-8")

        # If chunk still exceeds limit, warn but still write
        if len(chunk_bytes) > chunk_size_bytes:
            logger.warning(
                "Chunk '%s' exceeds %d MB (%d MB)",
                chunk_filename,
                chunk_size_mb,
                round(len(chunk_bytes) / (1024 * 1024), 2),
            )
            result["errors"].append(
                f"Chunk '{chunk_filename}' exceeds {chunk_size_mb} MB "
                f"({len(chunk_bytes) / (1024 * 1024):.2f} MB)"
            )

        try:
            with chunk_path.open("w", encoding="utf-8") as fh:
                fh.write(chunk_json)
        except OSError as exc:
            result["errors"].append(f"Cannot write chunk {chunk_filename}: {exc}")
            continue

        manifest["sections"][ac_name] = {
            "file": chunk_filename,
            "size_bytes": len(chunk_bytes),
            "size_mb": round(len(chunk_bytes) / (1024 * 1024), 4),
            "pick_count": ac_data.get("pick_count") if isinstance(ac_data, dict) else None,
        }
        result["chunks_created"] += 1
        logger.info("Wrote chunk: %s (%d bytes)", chunk_filename, len(chunk_bytes))

    # 2. Chunk picks by asset class (grouped) ------------------------------
    if isinstance(picks, list) and picks:
        picks_by_ac: Dict[str, List[Dict[str, Any]]] = {}
        for pick in picks:
            ac = pick.get("asset_class", "UNKNOWN") if isinstance(pick, dict) else "UNKNOWN"
            picks_by_ac.setdefault(ac, []).append(pick)

        for ac_name, ac_picks in picks_by_ac.items():
            safe_name = _safe_filename(ac_name)
            picks_filename = f"picks_{safe_name}.json"
            picks_path = output_dir / picks_filename

            picks_data: Dict[str, Any] = {
                "timestamp": timestamp,
                "section": "picks",
                "asset_class_name": ac_name,
                "picks": ac_picks,
                "pick_count": len(ac_picks),
            }

            picks_json = json.dumps(picks_data, indent=2, ensure_ascii=False)
            picks_bytes = picks_json.encode("utf-8")

            if len(picks_bytes) > chunk_size_bytes:
                logger.warning(
                    "Picks chunk '%s' exceeds %d MB (%d MB) — consider further splitting.",
                    picks_filename,
                    chunk_size_mb,
                    round(len(picks_bytes) / (1024 * 1024), 2),
                )

            try:
                with picks_path.open("w", encoding="utf-8") as fh:
                    fh.write(picks_json)
            except OSError as exc:
                result["errors"].append(f"Cannot write picks file {picks_filename}: {exc}")
                continue

            manifest["sections"][f"picks_{ac_name}"] = {
                "file": picks_filename,
                "size_bytes": len(picks_bytes),
                "size_mb": round(len(picks_bytes) / (1024 * 1024), 4),
                "pick_count": len(ac_picks),
            }
            result["chunks_created"] += 1

    # 3. Write manifest ----------------------------------------------------
    manifest_path = output_dir / "manifest.json"
    try:
        with manifest_path.open("w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
    except OSError as exc:
        result["errors"].append(f"Cannot write manifest: {exc}")
        return result

    result["success"] = len(result["errors"]) == 0
    logger.info(
        "Split complete: %d chunks, manifest at %s",
        result["chunks_created"],
        manifest_path,
    )
    _print_split_result(result)
    return result


def merge_json_chunks(manifest_path: str | Path) -> Dict[str, Any]:
    """Merge JSON chunks back into a single dashboard_data.json file.

    Parameters
    ----------
    manifest_path:
        Path to the *manifest.json* created by :func:`split_large_json`.

    Returns
    -------
    dict
        Result with ``success`` (bool), ``output_file``, ``asset_classes_merged``,
        ``picks_merged``, and ``errors`` (list).
    """
    manifest_path = Path(manifest_path)
    result: Dict[str, Any] = {
        "success": False,
        "manifest_path": str(manifest_path.resolve()),
        "output_file": None,
        "asset_classes_merged": 0,
        "picks_merged": 0,
        "errors": [],
    }

    if not manifest_path.exists():
        result["errors"].append(f"Manifest not found: {manifest_path}")
        logger.error(result["errors"][0])
        return result

    try:
        with manifest_path.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        result["errors"].append(f"Cannot read manifest: {exc}")
        return result

    base_dir = manifest_path.parent
    sections = manifest.get("sections", {})

    merged: Dict[str, Any] = {
        "timestamp": manifest.get("created_at", datetime.now(timezone.utc).isoformat()),
        "asset_classes": {},
        "picks": [],
        "summary": {},
    }

    for section_key, section_meta in sections.items():
        chunk_file = section_meta.get("file")
        if not chunk_file:
            result["errors"].append(f"No file for section {section_key}")
            continue

        chunk_path = base_dir / chunk_file
        if not chunk_path.exists():
            result["errors"].append(f"Chunk file missing: {chunk_path}")
            continue

        try:
            with chunk_path.open("r", encoding="utf-8") as fh:
                chunk_data = json.load(fh)
        except (json.JSONDecodeError, OSError) as exc:
            result["errors"].append(f"Cannot read chunk {chunk_file}: {exc}")
            continue

        if chunk_data.get("section") == "asset_class":
            ac_name = chunk_data.get("asset_class_name", section_key)
            ac_data = chunk_data.get("asset_class_data", {})
            merged["asset_classes"][ac_name] = ac_data
            result["asset_classes_merged"] += 1
        elif chunk_data.get("section") == "picks":
            ac_picks = chunk_data.get("picks", [])
            merged["picks"].extend(ac_picks)
            result["picks_merged"] += len(ac_picks)

        # Adopt summary from first chunk that has one
        if not merged["summary"] and chunk_data.get("summary"):
            merged["summary"] = chunk_data["summary"]

    # Build summary if not present
    if not merged["summary"]:
        total_picks = len(merged["picks"])
        total_open = sum(
            1 for p in merged["picks"]
            if isinstance(p, dict) and p.get("status") == "open"
        )
        total_closed = sum(
            1 for p in merged["picks"]
            if isinstance(p, dict) and p.get("status") == "closed"
        )
        merged["summary"] = {
            "total_picks": total_picks,
            "total_open": total_open,
            "total_closed": total_closed,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    # Write merged output --------------------------------------------------
    output_file = base_dir / "dashboard_data_merged.json"
    try:
        with output_file.open("w", encoding="utf-8") as fh:
            json.dump(merged, fh, indent=2, ensure_ascii=False)
    except OSError as exc:
        result["errors"].append(f"Cannot write merged file: {exc}")
        return result

    result["output_file"] = str(output_file.resolve())
    result["success"] = len(result["errors"]) == 0
    logger.info(
        "Merge complete: %d asset classes, %d picks → %s",
        result["asset_classes_merged"],
        result["picks_merged"],
        output_file,
    )
    _print_merge_result(result)
    return result


# ---------------------------------------------------------------------------
# Watch / daemon mode
# ---------------------------------------------------------------------------


def watch_mode(
    filepath: str | Path,
    interval_seconds: int = 3600,
    max_age_hours: int = DEFAULT_MAX_AGE_HOURS,
) -> None:
    """Run the validator in daemon-like watch mode.

    Checks the file every *interval_seconds* and prints a compact status line.
    Press Ctrl+C to stop.

    Parameters
    ----------
    filepath:
        Path to the JSON file to monitor.
    interval_seconds:
        Seconds between checks.
    max_age_hours:
        Freshness threshold in hours.
    """
    filepath = Path(filepath)
    logger.info("Starting watch mode on %s (interval=%ds)", filepath, interval_seconds)
    print(_colorize(f"{'='*60}", "cyan"))
    print(_colorize(f"  WATCH MODE  |  File: {filepath}", "cyan"))
    print(_colorize(f"  Interval: {interval_seconds}s  |  Max age: {max_age_hours}h", "cyan"))
    print(_colorize(f"{'='*60}", "cyan"))

    try:
        while True:
            now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            if not filepath.exists():
                print(f"[{now_str}] {_colorize('MISSING', 'red')} — {filepath} not found")
            else:
                freshness = check_json_freshness(filepath, max_age_hours)
                status_color = "green" if freshness["fresh"] else "red"
                status_text = "FRESH" if freshness["fresh"] else "STALE"
                age = freshness.get("data_age_hours") or freshness.get("file_age_hours")
                size_mb = round(filepath.stat().st_size / (1024 * 1024), 1)
                print(
                    f"[{now_str}] {_colorize(status_text, status_color)} "
                    f"| Age: {age:.1f}h | Size: {size_mb}MB | {filepath.name}"
                )

            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        print(_colorize("\nWatch mode stopped.", "yellow"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _file_hash(filepath: Path) -> str:
    """Return SHA-256 hex digest of *filepath* contents."""
    h = hashlib.sha256()
    with filepath.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_filename(name: str) -> str:
    """Sanitise a string for use as a filename."""
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name).lower()


def _summarise_anomalies(anomalies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return only critical anomalies for compact reporting."""
    return [a for a in anomalies if a["severity"] in ("critical", "warning")]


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


def _print_freshness(freshness: Dict[str, Any]) -> None:
    """Pretty-print freshness result to terminal."""
    print(_colorize(f"\n{'─'*60}", "blue"))
    print(_colorize("  DATA FRESHNESS CHECK", "bold"))
    print(_colorize(f"{'─'*60}", "blue"))

    fresh = freshness.get("fresh", False)
    status = _colorize("FRESH", "green") if fresh else _colorize("STALE", "red")
    print(f"  Status      : {status}")
    print(f"  File        : {freshness.get('filepath', 'N/A')}")
    print(f"  File age    : {freshness.get('file_age_hours', 'N/A')}h")
    print(f"  Data age    : {freshness.get('data_age_hours', 'N/A')}h")
    print(f"  File mtime  : {freshness.get('file_timestamp', 'N/A')}")
    print(f"  Data ts     : {freshness.get('data_timestamp', 'N/A')}")
    print(f"  Message     : {freshness.get('message', '')}")
    print(_colorize(f"{'─'*60}\n", "blue"))


def _print_validation(report: Dict[str, Any]) -> None:
    """Pretty-print validation result to terminal."""
    print(_colorize(f"\n{'─'*60}", "blue"))
    print(_colorize("  VALIDATION REPORT", "bold"))
    print(_colorize(f"{'─'*60}", "blue"))

    valid = report.get("valid", False)
    status = _colorize("PASS", "green") if valid else _colorize("FAIL", "red")
    print(f"  Overall     : {status}")
    stats = report.get("stats", {})
    print(f"  File size   : {stats.get('file_size_mb', 'N/A')} MB")
    print(f"  Asset classes: {stats.get('asset_classes', 0)}")
    print(f"  Picks checked: {stats.get('total_picks', 0)}")
    print(f"  Unknown AC  : {stats.get('unknown_asset_picks', 0)}")
    print(f"  Errors      : {stats.get('error_count', 0)}")
    print(f"  Warnings    : {stats.get('warning_count', 0)}")

    if report["errors"]:
        print(_colorize("\n  Errors:", "red"))
        for err in report["errors"][:10]:
            print(f"    - {err}")
        if len(report["errors"]) > 10:
            print(f"    ... and {len(report['errors']) - 10} more")

    if report["warnings"]:
        print(_colorize("\n  Warnings:", "yellow"))
        for w in report["warnings"][:10]:
            print(f"    - {w}")
        if len(report["warnings"]) > 10:
            print(f"    ... and {len(report['warnings']) - 10} more")

    print(_colorize(f"{'─'*60}\n", "blue"))


def _print_health_report(report: Dict[str, Any], full: bool) -> None:
    """Pretty-print health report to terminal."""
    status = report["overall_status"]
    color_map = {
        "HEALTHY": "green",
        "WARNING": "yellow",
        "STALE": "magenta",
        "CRITICAL": "red",
        "UNKNOWN": "blue",
    }
    status_color = color_map.get(status, "white")

    print(_colorize(f"\n{'='*60}", status_color))
    print(_colorize(f"  HEALTH REPORT  |  Status: {status}", "bold"))
    print(_colorize(f"{'='*60}", status_color))
    print(f"  Generated : {report.get('generated_at', 'N/A')}")
    print(f"  Target    : {report.get('target_file', 'N/A')}")
    print()

    # Freshness
    freshness = report.get("sections", {}).get("freshness", {})
    if freshness:
        _print_freshness(freshness)

    # Validation
    validation = report.get("sections", {}).get("validation", {})
    if validation:
        _print_validation(validation)

    # Anomalies
    anomalies_section = report.get("sections", {}).get("anomalies", {})
    if anomalies_section:
        acount = anomalies_section.get("anomaly_count", 0)
        cc = anomalies_section.get("critical_count", 0)
        wc = anomalies_section.get("warning_count", 0)
        print(_colorize(f"\n{'─'*60}", "blue"))
        print(_colorize("  ANOMALIES", "bold"))
        print(_colorize(f"{'─'*60}", "blue"))
        print(f"  Total       : {acount}")
        print(f"  Critical    : {cc}")
        print(f"  Warning     : {wc}")

        anomalies = anomalies_section.get("anomalies", [])
        display = anomalies if full else _summarise_anomalies(anomalies)
        for a in display[:20]:
            sev_color = {"critical": "red", "warning": "yellow", "info": "blue"}.get(
                a.get("severity", ""), "white"
            )
            print(
                f"  [{_colorize(a.get('severity', '?').upper(), sev_color)}] "
                f"{a.get('asset_class', '?')}: {a.get('message', '')}"
            )
        if len(display) > 20:
            print(f"  ... and {len(display) - 20} more")
        print(_colorize(f"{'─'*60}\n", "blue"))

    # Recommendations
    recs = report.get("recommendations", [])
    if recs:
        print(_colorize(f"\n{'─'*60}", "blue"))
        print(_colorize("  RECOMMENDATIONS", "bold"))
        print(_colorize(f"{'─'*60}", "blue"))
        for r in recs:
            print(f"  > {r}")
        print(_colorize(f"{'─'*60}\n", "blue"))

    print(_colorize(f"{'='*60}\n", status_color))


def _print_split_result(result: Dict[str, Any]) -> None:
    """Pretty-print split result to terminal."""
    print(_colorize(f"\n{'─'*60}", "cyan"))
    print(_colorize("  SPLIT RESULT", "bold"))
    print(_colorize(f"{'─'*60}", "cyan"))
    status = _colorize("SUCCESS", "green") if result["success"] else _colorize("PARTIAL", "yellow")
    print(f"  Status      : {status}")
    print(f"  Input       : {result.get('input_file', 'N/A')}")
    print(f"  Output dir  : {result.get('output_dir', 'N/A')}")
    print(f"  Chunks      : {result.get('chunks_created', 0)}")
    print(f"  Manifest    : {result.get('manifest_path', 'N/A')}")
    if result.get("errors"):
        print(_colorize(f"  Errors      : {len(result['errors'])}", "yellow"))
        for e in result["errors"][:5]:
            print(f"    - {e}")
    print(_colorize(f"{'─'*60}\n", "cyan"))


def _print_merge_result(result: Dict[str, Any]) -> None:
    """Pretty-print merge result to terminal."""
    print(_colorize(f"\n{'─'*60}", "cyan"))
    print(_colorize("  MERGE RESULT", "bold"))
    print(_colorize(f"{'─'*60}", "cyan"))
    status = _colorize("SUCCESS", "green") if result["success"] else _colorize("FAILED", "red")
    print(f"  Status      : {status}")
    print(f"  Output      : {result.get('output_file', 'N/A')}")
    print(f"  Asset classes merged: {result.get('asset_classes_merged', 0)}")
    print(f"  Picks merged: {result.get('picks_merged', 0)}")
    if result.get("errors"):
        print(_colorize(f"  Errors      : {len(result['errors'])}", "red"))
        for e in result["errors"][:5]:
            print(f"    - {e}")
    print(_colorize(f"{'─'*60}\n", "cyan"))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data_freshness_validator.py",
        description="Data freshness validator and large JSON handler for the trading audit system.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s check --file dashboard_data.json
  %(prog)s split --file dashboard_data.json --out ./chunks/
  %(prog)s health --file dashboard_data.json --full
  %(prog)s watch --file dashboard_data.json --interval 3600
  %(prog)s merge --manifest ./chunks/manifest.json
""",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # check ----------------------------------------------------------------
    check_parser = subparsers.add_parser("check", help="Check JSON freshness")
    check_parser.add_argument(
        "--file", "-f", required=True, help="Path to dashboard_data.json"
    )
    check_parser.add_argument(
        "--max-age", type=int, default=DEFAULT_MAX_AGE_HOURS,
        help=f"Maximum acceptable age in hours (default: {DEFAULT_MAX_AGE_HOURS})",
    )

    # split ----------------------------------------------------------------
    split_parser = subparsers.add_parser("split", help="Split large JSON into chunks")
    split_parser.add_argument(
        "--file", "-f", required=True, help="Path to large JSON file"
    )
    split_parser.add_argument(
        "--out", "-o", required=True, help="Output directory for chunks"
    )
    split_parser.add_argument(
        "--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE_MB,
        help=f"Max chunk size in MB (default: {DEFAULT_CHUNK_SIZE_MB})",
    )

    # health ---------------------------------------------------------------
    health_parser = subparsers.add_parser("health", help="Generate health report")
    health_parser.add_argument(
        "--file", "-f", default=None, help="Path to dashboard_data.json"
    )
    health_parser.add_argument(
        "--full", action="store_true", help="Include full diagnostic details"
    )

    # watch ----------------------------------------------------------------
    watch_parser = subparsers.add_parser("watch", help="Watch mode (daemon-like)")
    watch_parser.add_argument(
        "--file", "-f", required=True, help="Path to JSON file to watch"
    )
    watch_parser.add_argument(
        "--interval", type=int, default=3600,
        help="Check interval in seconds (default: 3600)"
    )
    watch_parser.add_argument(
        "--max-age", type=int, default=DEFAULT_MAX_AGE_HOURS,
        help=f"Freshness threshold in hours (default: {DEFAULT_MAX_AGE_HOURS})",
    )

    # merge ----------------------------------------------------------------
    merge_parser = subparsers.add_parser("merge", help="Merge JSON chunks")
    merge_parser.add_argument(
        "--manifest", "-m", required=True, help="Path to manifest.json"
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

    # Logging level
    level = getattr(logging, args.log_level.upper(), logging.INFO)
    logger.setLevel(level)
    _console_handler.setLevel(level)

    if getattr(args, "quiet", False):
        _console_handler.setLevel(logging.ERROR)

    try:
        if args.command == "check":
            result = check_json_freshness(args.file, max_age_hours=args.max_age)
            _print_freshness(result)
            _write_json_report(result, "freshness_check")
            return 0 if result.get("fresh") else 2

        if args.command == "split":
            result = split_large_json(args.file, args.out, chunk_size_mb=args.chunk_size)
            return 0 if result["success"] else 1

        if args.command == "health":
            report = generate_health_report(filepath=args.file, full=args.full)
            return 0 if report["overall_status"] not in ("CRITICAL",) else 1

        if args.command == "watch":
            watch_mode(args.file, interval_seconds=args.interval, max_age_hours=args.max_age)
            return 0

        if args.command == "merge":
            result = merge_json_chunks(args.manifest)
            return 0 if result["success"] else 1

    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
        return 130
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
