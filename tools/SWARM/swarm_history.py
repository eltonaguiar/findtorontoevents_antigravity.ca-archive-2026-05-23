#!/usr/bin/env python3
"""
Swarm History Command — Review recent swarm runs across ruflo and tools/swarm.

Scans both swarm_runs/ruflo-insights/ (Hermes-ruflo orchestrated runs)
and swarm_runs/ (tools/swarm multi-agent runs) to provide a unified
history view with filtering, summarization, and insight retrieval.

Usage:
    python3 tools/SWARM/swarm_history.py                    # List all recent runs
    python3 tools/SWARM/swarm_history.py --last 5           # Last 5 runs only
    python3 tools/SWARM/swarm_history.py --swarm audit      # Filter by swarm type
    python3 tools/SWARM/swarm_history.py --since 2026-05-04 # Since date
    python3 tools/SWARM/swarm_history.py --summary          # Summary stats only
    python3 tools/SWARM/swarm_history.py --insight bugs     # Show specific insight
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict


REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
RUFLO_INSIGHTS = f"{REPO_ROOT}/swarm_runs/ruflo-insights"
SWARM_RUNS = f"{REPO_ROOT}/swarm_runs"
COMPILED_PATH = f"{RUFLO_INSIGHTS}/COMPILED_latest.json"


def now_iso():
    return datetime.now(timezone.utc)


def parse_iso(ts_str):
    """Parse ISO timestamp, return datetime or None."""
    if not ts_str:
        return None
    # Normalize colons in timezone offset (Python can't handle +00-00)
    ts_str = ts_str.replace("+00-00", "+00:00").replace("-00-00", "-00:00")
    # Handle the colon-in-timezone format: 2026-05-05T17-14-20.482685+00-00
    # Replace the date-time separator T, then fix the time separators
    if "T" in ts_str:
        pass  # ISO format
    try:
        # Try standard ISO
        return datetime.fromisoformat(ts_str)
    except ValueError:
        pass
    try:
        # Try without timezone
        ts_str_no_tz = ts_str.rsplit("+", 1)[0].rsplit("-", 1)[0]
        # Replace time separators that are dashes not colons
        if "T" in ts_str_no_tz:
            date_part, time_part = ts_str_no_tz.split("T")
            time_part = time_part.replace("-", ":")
            ts_str_no_tz = f"{date_part}T{time_part}"
        return datetime.fromisoformat(ts_str_no_tz)
    except ValueError:
        return None


def load_ruflo_insights():
    """Load individual ruflo insight JSON files, sorted newest-first."""
    insights = []
    if not os.path.isdir(RUFLO_INSIGHTS):
        return insights

    for fname in sorted(os.listdir(RUFLO_INSIGHTS), reverse=True):
        if fname == "COMPILED_latest.json":
            continue
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(RUFLO_INSIGHTS, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            insights.append({
                "source": "ruflo",
                "file": fname,
                "path": fpath,
                "swarm": data.get("swarm", "unknown"),
                "agent": data.get("agent", "unknown"),
                "timestamp": data.get("timestamp", ""),
                "output_format": data.get("output_format", "unknown"),
                "output": data.get("output", ""),
            })
        except Exception:
            pass
    return insights


def load_swarm_runs_sessions():
    """Load tools/swarm session data from _calls.jsonl and _sessions.db."""
    sessions = []
    calls_path = os.path.join(SWARM_RUNS, "_calls.jsonl")
    if os.path.exists(calls_path):
        try:
            with open(calls_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        sessions.append({
                            "source": "swarm",
                            "type": "call",
                            "timestamp": entry.get("timestamp", ""),
                            "provider": entry.get("provider", ""),
                            "model": entry.get("model", ""),
                            "prompt_preview": (entry.get("prompt", "") or "")[:100],
                            "output_preview": (entry.get("output", "") or "")[:100],
                        })
                    except json.JSONDecodeError:
                        pass
        except Exception:
            pass
    return sessions


def filter_by_date(items, since_str):
    """Filter items by a since date string."""
    since_dt = None
    try:
        since_dt = datetime.fromisoformat(since_str)
    except ValueError:
        try:
            since_dt = datetime.strptime(since_str, "%Y-%m-%d")
        except ValueError:
            return items

    if since_dt is None:
        return items

    filtered = []
    for item in items:
        ts = parse_iso(item.get("timestamp", ""))
        if ts and ts >= since_dt:
            filtered.append(item)
    return filtered


def categorize_output(output):
    """Categorize output quality: success, failed, unable_to_verify."""
    if not output:
        return "empty"
    if "API call failed" in output:
        return "failed"
    if "unable_to_verify" in output.lower():
        return "unable_to_verify"
    if output.startswith("{") or output.startswith("["):
        try:
            json.loads(output)
            return "json_valid"
        except json.JSONDecodeError:
            pass
    return "text"


def show_history(args):
    """Display swarm history."""
    ruflo = load_ruflo_insights()
    swarm_sessions = load_swarm_runs_sessions()

    # Filter
    if args.since:
        ruflo = filter_by_date(ruflo, args.since)
        swarm_sessions = filter_by_date(swarm_sessions, args.since)

    # Restrict count
    if args.last:
        ruflo = ruflo[:args.last]
        swarm_sessions = swarm_sessions[:args.last]

    # Filter by swarm type
    if args.swarm:
        ruflo = [r for r in ruflo if r.get("swarm", "").startswith(args.swarm)]

    # Summary mode
    if args.summary:
        show_summary(ruflo, swarm_sessions)
        return

    # Detailed mode
    print(f"\n{'=' * 70}")
    print(f"  SWARM HISTORY")
    print(f"{'=' * 70}")

    # Ruflo insights
    if ruflo:
        print(f"\n  ── Ruflo Swarm Runs ({len(ruflo)} entries) ──")
        print(f"  {'Timestamp':<28} {'Swarm':<20} {'Agent':<22} {'Status'}")
        print(f"  {'─' * 27}  {'─' * 19}  {'─' * 21}  {'─' * 15}")
        for r in ruflo:
            ts = r.get("timestamp", "unknown")[:19]
            swarm = r.get("swarm", "?")
            agent = r.get("agent", "?")
            status = categorize_output(r.get("output", ""))
            # Status icon
            icons = {
                "json_valid": "✅",
                "text": "📝",
                "failed": "❌",
                "unable_to_verify": "⚠️",
                "empty": "📭",
            }
            icon = icons.get(status, "❓")
            print(f"  {ts:<28} {swarm:<20} {agent:<22} {icon} {status}")
    else:
        print("\n  No ruflo swarm runs found.")

    # Swarm sessions
    if swarm_sessions and not args.swarm:
        print(f"\n  ── tools/swarm Calls ({len(swarm_sessions)} entries) ──")
        print(f"  {'Timestamp':<28} {'Provider':<15} {'Model':<25} {'Preview'}")
        print(f"  {'─' * 27}  {'─' * 14}  {'─' * 24}  {'─' * 30}")
        for s in swarm_sessions[:20]:  # Cap at 20 for display
            ts = s.get("timestamp", "unknown")[:19]
            provider = s.get("provider", "?")
            model = s.get("model", "?")
            preview = (s.get("output_preview", "") or "")[:50]
            print(f"  {ts:<28} {provider:<15} {model:<25} {preview}")

    print(f"\n{'=' * 70}")
    print(f"  Total ruflo runs: {len(ruflo)}")
    print(f"  Total swarm calls: {len(swarm_sessions)}")
    print(f"{'=' * 70}\n")


def show_summary(ruflo, swarm_sessions):
    """Show summary statistics of swarm runs."""
    print(f"\n{'=' * 70}")
    print(f"  SWARM HISTORY — SUMMARY")
    print(f"{'=' * 70}")

    # By swarm type
    swarm_counts = defaultdict(int)
    agent_counts = defaultdict(int)
    status_counts = defaultdict(int)

    for r in ruflo:
        swarm_counts[r.get("swarm", "unknown")] += 1
        agent_counts[r.get("agent", "unknown")] += 1
        status_counts[categorize_output(r.get("output", ""))] += 1

    print(f"\n  Runs by swarm type:")
    for swarm, count in sorted(swarm_counts.items()):
        print(f"    {swarm:<25} {count:>4}")

    print(f"\n  Runs by agent:")
    for agent, count in sorted(agent_counts.items()):
        print(f"    {agent:<25} {count:>4}")

    print(f"\n  Output quality:")
    for status, count in sorted(status_counts.items()):
        print(f"    {status:<25} {count:>4}")

    # Compiled insights stats
    if os.path.exists(COMPILED_PATH):
        try:
            with open(COMPILED_PATH, "r", encoding="utf-8") as f:
                compiled = json.load(f)
            if isinstance(compiled, list):
                print(f"\n  Compiled insights: {len(compiled)} entries")
            else:
                print(f"\n  Compiled insights: 1 entry")
        except Exception:
            pass

    print(f"\n  Total swarm API calls: {len(swarm_sessions)}")
    print(f"{'=' * 70}\n")


def show_insight(args):
    """Show a specific insight by swarm type or file."""
    ruflo = load_ruflo_insights()

    if args.insight:
        matched = [r for r in ruflo if r.get("swarm", "").startswith(args.insight)]
        if not matched:
            print(f"No insights found for swarm '{args.insight}'")
            return

        print(f"\n{'=' * 70}")
        print(f"  INSIGHT: {args.insight} ({len(matched)} entries)")
        print(f"{'=' * 70}")

        for m in matched[:args.last or 10]:
            ts = m.get("timestamp", "unknown")[:19]
            agent = m.get("agent", "?")
            output = m.get("output", "")
            status = categorize_output(output)
            icons = {
                "json_valid": "✅",
                "text": "📝",
                "failed": "❌",
                "unable_to_verify": "⚠️",
                "empty": "📭",
            }
            icon = icons.get(status, "❓")
            print(f"\n  [{ts}] {icon} {agent}")
            if status == "json_valid":
                try:
                    data = json.loads(output)
                    if isinstance(data, dict):
                        for key, val in data.items():
                            if isinstance(val, (list, dict)):
                                val = json.dumps(val, indent=2)[:200]
                            else:
                                val = str(val)[:200]
                            print(f"    {key}: {val}")
                    else:
                        print(f"    {str(data)[:300]}")
                except Exception:
                    print(f"    {output[:300]}")
            elif status == "text":
                print(f"    {output[:300]}")
            else:
                print(f"    {output[:200]}")
        print(f"\n{'=' * 70}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Swarm History — Review recent swarm runs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 tools/SWARM/swarm_history.py                    # All runs
  python3 tools/SWARM/swarm_history.py --last 5           # Last 5 ruflo runs
  python3 tools/SWARM/swarm_history.py --swarm audit      # Audit swarm only
  python3 tools/SWARM/swarm_history.py --since 2026-05-04 # Since date
  python3 tools/SWARM/swarm_history.py --summary          # Summary stats
  python3 tools/SWARM/swarm_history.py --insight bugs     # Show bug hunter outputs
""",
    )
    parser.add_argument("--last", type=int, default=None,
                        help="Show only last N runs")
    parser.add_argument("--swarm", type=str, default=None,
                        help="Filter by swarm type (audit, github, strategy, bugs, brainstorm_review)")
    parser.add_argument("--since", type=str, default=None,
                        help="Show runs since date (YYYY-MM-DD)")
    parser.add_argument("--summary", action="store_true",
                        help="Show summary statistics only")
    parser.add_argument("--insight", type=str, default=None,
                        help="Show full insight for a specific swarm type")

    args = parser.parse_args()

    if args.insight:
        show_insight(args)
    else:
        show_history(args)


if __name__ == "__main__":
    main()
