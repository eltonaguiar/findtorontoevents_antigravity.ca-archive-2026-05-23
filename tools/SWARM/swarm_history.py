#!/usr/bin/env python3
r'''
Swarm History — Track, compare, and trend swarm runs over time
==============================================================

Logs each swarm run with metadata (timestamp, participants, verdicts, scores)
and lets you compare runs, trend performance, and find patterns.

Usage:
  python tools/SWARM/swarm_history.py log --branch feature-branch --run-id abc123 --participants kimi,hermes,buffy
  python tools/SWARM/swarm_history.py compare --run-id abc123 --run-id def456
  python tools/SWARM/swarm_history.py trend --days 30
  python tools/SWARM/swarm_history.py stats --participant kimi
  python tools/SWARM/swarm_history.py find --verdict TRUE --min-score 8
'''

import json
import sys
import argparse
import os
import uuid
import difflib
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict
from typing import Optional

HISTORY_FILE = Path.home() / '.swarm_history.json'

# ---------------------------------------------------------------------------
# New: JSONL persistence + colored output helpers
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
HISTORY_DIR = SCRIPT_DIR / "history"
HISTORY_DIR.mkdir(parents=True, exist_ok=True)

RUNS_FILE = HISTORY_DIR / "swarm_runs.jsonl"
MEMORY_FILE = HISTORY_DIR / "swarm_memory.json"

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1}

# ANSI color helpers (no external deps)
C = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
    "bg_red": "\033[41m",
    "bg_green": "\033[42m",
    "bg_yellow": "\033[43m",
}


def _c(text: str, color: str) -> str:
    """Wrap text in ANSI color codes (respects NO_COLOR)."""
    if os.environ.get("NO_COLOR"):
        return text
    return f"{C.get(color, '')}{text}{C['reset']}"


def _header(text: str, level: int = 1) -> str:
    """Return a styled header string."""
    if level == 1:
        return _c(f"\n{'='*60}\n  {text}\n{'='*60}\n", "bold") + _c("", "reset")
    elif level == 2:
        return _c(f"\n{'─'*50}\n  {text}\n{'─'*50}", "cyan")
    else:
        return _c(f"  ▸ {text}", "cyan")


# ---------------------------------------------------------------------------
# New: Data I/O helpers (JSONL)
# ---------------------------------------------------------------------------

def _load_all_runs() -> list[dict]:
    """Load all run records from the JSONL file, newest last."""
    runs = []
    if not RUNS_FILE.exists():
        return runs
    with RUNS_FILE.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                runs.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"{_c('WARN', 'yellow')}: skipping malformed line {line_no}: {exc}")
    return runs


def _save_run(record: dict) -> None:
    """Append a single run record to the JSONL file (atomic)."""
    tmp = RUNS_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    with tmp.open("r", encoding="utf-8") as fh_in, RUNS_FILE.open("a", encoding="utf-8") as fh_out:
        fh_out.write(fh_in.read())
    tmp.unlink(missing_ok=True)


def _rewrite_all(runs: list[dict]) -> None:
    """Overwrite the entire JSONL file with the provided list."""
    tmp = RUNS_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in runs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(RUNS_FILE)


def _find_run(runs: list[dict], run_id: str) -> dict | None:
    """Return the first run whose run_id starts with the given prefix."""
    matches = [r for r in runs
               if isinstance(r, dict) and 'run_id' in r
               and str(r['run_id']).startswith(run_id)]
    if len(matches) == 1:
        return matches[0]
    elif not matches:
        return None
    else:
        return matches[0]  # multiple matches → return first


def _find_run_exact(runs: list[dict], run_id: str) -> dict | None:
    """Return the run with the exact run_id or None."""
    for r in runs:
        if isinstance(r, dict) and r.get('run_id') == run_id:
            return r
    return None


# ---------------------------------------------------------------------------
# New: Interactive helpers
# ---------------------------------------------------------------------------

def _ask(prompt: str, default: str = "") -> str:
    """Ask the user for text input."""
    display = f"{_c('?', 'cyan')} {prompt}"
    if default:
        display += f" [{default}]"
    display += ": "
    val = input(display).strip()
    return val if val else default


def _ask_choice(prompt: str, choices: list[str], default: str = "") -> str:
    """Ask user to pick from a list of choices."""
    print(_c(f"  {prompt}", "cyan"))
    for i, ch in enumerate(choices, 1):
        marker = " *" if ch == default else ""
        print(f"    {i}. {ch}{marker}")
    val = input(_c("  Select (number or name): ", "cyan")).strip()
    if val.isdigit() and 1 <= int(val) <= len(choices):
        return choices[int(val) - 1]
    return val if val in choices else default


def _confirm(prompt: str) -> bool:
    """Yes/no confirmation."""
    val = input(f"{_c('?', 'cyan')} {prompt} [y/N]: ").strip().lower()
    return val in ("y", "yes")


def _input_list(prompt: str, singular: str = "item") -> list[str]:
    """Collect a list of strings from the user."""
    items = []
    print(_c(f"  {prompt} (empty line to finish)", "cyan"))
    while True:
        item = input(f"    {singular}: ").strip()
        if not item:
            break
        items.append(item)
    return items


# ---------------------------------------------------------------------------
# New: Auto-detection helpers
# ---------------------------------------------------------------------------

def _detect_previous_run(runs: list[dict], mission: str) -> str | None:
    """
    Auto-detect if this mission is a continuation of a previous run
    by matching mission similarity (> 0.6 ratio via difflib).
    """
    if not runs:
        return None
    best_match = None
    best_ratio = 0.0
    for r in runs:
        ratio = difflib.SequenceMatcher(None, mission.lower(), r.get("mission", "").lower()).ratio()
        if ratio > best_ratio and ratio >= 0.6:
            best_ratio = ratio
            best_match = r["run_id"]
    return best_match


def _make_run_id() -> str:
    """Generate a short-ish UUID for display comfort."""
    return str(uuid.uuid4())[:8]


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# New: Display helpers
# ---------------------------------------------------------------------------

def _severity_color(sev: str) -> str:
    return {"critical": "bg_red", "high": "red", "medium": "yellow", "low": "dim"}.get(sev, "reset")


def _status_color(st: str) -> str:
    return {"fixed": "green", "open": "yellow", "wontfix": "dim"}.get(st, "reset")


def _print_table(headers: list[str], rows: list[list[str]], col_widths: list[int] | None = None) -> None:
    """Print a simple aligned table to stdout."""
    if not rows:
        print(_c("  (no rows)", "dim"))
        return
    # compute widths
    widths = col_widths or []
    if not widths:
        widths = [max(len(str(r[i])) for r in [headers] + rows) + 2 for i in range(len(headers))]
    # header
    header_line = "│".join(f" {_c(h, 'bold'):<{w-1}}" for h, w in zip(headers, widths))
    print("┌" + "┬".join("─" * w for w in widths) + "┐")
    print("│" + header_line + "│")
    print("├" + "┼".join("─" * w for w in widths) + "┤")
    for row in rows:
        print("│" + "│".join(f" {str(v):<{w-1}}" for v, w in zip(row, widths)) + "│")
    print("└" + "┴".join("─" * w for w in widths) + "┘")


def load_history() -> dict:
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {'runs': [], 'meta': {}}
    return {'runs': [], 'meta': {}}

def save_history(history: dict) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)

def log_run(args: argparse.Namespace) -> None:
    history = load_history()
    run = {
        'run_id': args.run_id or datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'),
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'branch': args.branch or '',
        'participants': args.participants or [],
        'verdict': args.verdict or '',
        'score': args.score or 0.0,
        'summary': args.summary or '',
        'tags': args.tags or [],
        'files_changed': args.files_changed or [],
        'lines_added': args.lines_added or 0,
        'lines_removed': args.lines_removed or 0,
        'duration_seconds': args.duration or 0,
        'model': args.model or '',
        'issues_found': args.issues or [],
    }
    history['runs'].insert(0, run)
    # Keep last 1000 runs
    history['runs'] = history['runs'][:1000]
    save_history(history)
    print(f"Logged run {run['run_id']} ({len(history['runs'])} total runs)")

def compare_runs(args: argparse.Namespace) -> None:
    history = load_history()
    run_ids = args.run_ids
    runs = [r for r in history['runs']
            if isinstance(r, dict) and 'run_id' in r and r['run_id'] in run_ids]
    if len(runs) < 2:
        print(f"Need at least 2 runs to compare. Found: {[r.get('run_id', '?') for r in runs]}")
        return
    print(f"\n=== Comparing {len(runs)} runs ===\n")
    for r in runs:
        print(f"Run: {r.get('run_id', '?')}")
        print(f"  When:    {r.get('timestamp', '?')}")
        print(f"  Branch:  {r.get('branch', '?')}")
        print(f"  Verdict: {r.get('verdict', '?')} | Score: {r.get('score', 0)}")
        print(f"  Files:   {len(r.get('files_changed', []))} | +{r.get('lines_added',0)} -{r.get('lines_removed',0)}")
        print(f"  Agents:  {r.get('participants', [])}")
        print(f"  Tags:    {r.get('tags', [])}")
        print()

def trend_report(args: argparse.Namespace) -> None:
    history = load_history()
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    runs = [r for r in history['runs']
            if isinstance(r, dict) and 'timestamp' in r
            and datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')) > cutoff]
    
    if not runs:
        print(f'No runs in the last {args.days} days.')
        return
    
    total = len(runs)
    verdicts = defaultdict(int)
    participants = defaultdict(int)
    scores = []
    
    for r in runs:
        verdicts[r.get('verdict', 'UNKNOWN')] += 1
        scores.append(r.get('score', 0))
        for p in r.get('participants', []):
            participants[p] += 1
    
    avg_score = sum(scores) / len(scores) if scores else 0
    print(f'\n=== Swarm Trend — Last {args.days} days ===')
    print(f'Total runs: {total}')
    print(f'Avg score:  {avg_score:.2f}')
    print(f'\nVerdicts:')
    for v, c in sorted(verdicts.items(), key=lambda x: -x[1]):
        pct = c/total*100
        bar = '█' * int(pct/2)
        print(f'  {v:10s} {c:4d} ({pct:.1f}%) {bar}')
    print(f'\nTop participants:')
    for p, c in sorted(participants.items(), key=lambda x: -x[1])[:5]:
        print(f'  {p:20s} {c} runs')

def participant_stats(args: argparse.Namespace) -> None:
    history = load_history()
    runs = [r for r in history['runs']
            if isinstance(r, dict) and args.participant in r.get('participants', [])]
    verdicts = defaultdict(int)
    scores = []
    for r in runs:
        verdicts[r.get('verdict', 'UNKNOWN')] += 1
        scores.append(r.get('score', 0))
    print(f'\n=== {args.participant} — {len(runs)} runs ===')
    print(f'Avg score: {sum(scores)/len(scores) if scores else 0:.2f}')
    for v, c in sorted(verdicts.items(), key=lambda x: -x[1]):
        print(f'  {v}: {c}')

def find_runs(args: argparse.Namespace) -> None:
    history = load_history()
    runs = history['runs']
    runs = [r for r in runs if isinstance(r, dict)]
    if args.verdict:
        runs = [r for r in runs if r.get('verdict') == args.verdict]
    if args.min_score:
        runs = [r for r in runs if r.get('score', 0) >= args.min_score]
    if args.tag:
        runs = [r for r in runs if args.tag in r.get('tags', [])]
    if args.branch:
        runs = [r for r in runs if args.branch in r.get('branch', '')]

    print(f"\nFound {len(runs)} matching runs:\n")
    for r in runs[:50]:
        ts = r.get('timestamp', '?')[:10]
        print(f"  {r.get('run_id','?')} | {ts} | {r.get('verdict','?')} | score={r.get('score',0)} | {r.get('branch','')}")

# ===========================================================================
# NEW COMMANDS (ruflo-style swarm history)
# ===========================================================================

def _fingerprint(finding: dict) -> str:
    """Simple fingerprint for deduplicating findings across runs."""
    d = finding.get("description", "")
    cat = finding.get("category", "")
    return f"{cat}::{d[:80]}"


def cmd_list(args: argparse.Namespace) -> int:
    """List recent swarm runs with filtering."""
    runs = _load_all_runs()
    if not runs:
        print(_c("No runs recorded yet. Use 'interactive-log' to add one.", "yellow"))
        return 0

    # filters
    filtered = runs[:]
    if getattr(args, "tag", None):
        filtered = [r for r in filtered if args.tag in r.get("tags", [])]
    if getattr(args, "status", None):
        filtered = [r for r in filtered if any(
            f.get("status") == args.status for f in r.get("findings", [])
        )]
    if getattr(args, "mission", None):
        filtered = [r for r in filtered if args.mission.lower() in r.get("mission", "").lower()]

    limit = getattr(args, "limit", 20)
    filtered = filtered[-limit:]  # most recent N

    print(_header("Swarm Run History", 1))
    print(f"  Showing {len(filtered)} of {len(runs)} total runs\n")

    rows = []
    for r in filtered:
        ts = r.get("timestamp", "?")[:19]
        rid = r.get("run_id", "?")
        mission = r.get("mission", "")[:40]
        num_agents = len(r.get("agents", []))
        findings = r.get("findings", [])
        key_count = len(findings)
        # derive status
        if not findings:
            status = _c("clean", "green")
        elif any(f.get("status") == "open" for f in findings):
            status = _c("open", "yellow")
        elif all(f.get("status") == "fixed" for f in findings):
            status = _c("fixed", "green")
        else:
            status = _c("mixed", "cyan")
        rows.append([rid, ts, mission, str(num_agents), status, str(key_count)])

    headers = ["Run ID", "Timestamp", "Mission", "Agents", "Status", "Findings"]
    widths = [10, 21, 42, 8, 10, 10]
    _print_table(headers, rows, widths)
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show detailed view of a specific run."""
    runs = _load_all_runs()
    run = _find_run(runs, args.run_id) or _find_run_exact(runs, args.run_id)
    if run is None:
        print(_c(f"Run '{args.run_id}' not found.", "red"))
        return 1
    return _display_run(run)


def _display_run(run: dict) -> int:
    """Render a single run in detail."""
    print(_header(f"Run {run['run_id']}", 1))
    print(f"  {_c('Timestamp:', 'bold')} {run.get('timestamp', '?')}")
    print(f"  {_c('Mission:', 'bold')}  {run.get('mission', '?')}")
    print(f"  {_c('Tags:', 'bold')}     {', '.join(run.get('tags', [])) or '(none)'}")
    if run.get("previous_run_id"):
        print(f"  {_c('Previous:', 'bold')} {run['previous_run_id']}")

    # metrics
    m = run.get("metrics", {})
    print(_header("Metrics", 2))
    print(f"    Picks analyzed : {m.get('picks_analyzed', 0)}")
    print(f"    Issues found   : {m.get('issues_found', 0)}")
    print(f"    Fixes applied  : {m.get('fixes_applied', 0)}")
    print(f"    Accuracy       : {m.get('accuracy', 0.0):.1%}")

    # agents
    print(_header(f"Agents ({len(run.get('agents', []))})", 2))
    for a in run.get("agents", []):
        print(f"    {_c('•', 'cyan')} {_c(a.get('name', '?'), 'bold')} – {a.get('role', '?')}")
        for f in a.get("findings", []):
            print(f"      – {f}")

    # findings
    findings = run.get("findings", [])
    print(_header(f"Findings ({len(findings)})", 2))
    for f in findings:
        sev = _c(f.get("severity", "?").upper(), _severity_color(f.get("severity", "")))
        st = _c(f.get("status", "?"), _status_color(f.get("status", "")))
        cat = f.get("category", "?")
        desc = f.get("description", "?")
        asset = f.get("asset_class", "")
        asset_str = f" [{asset}]" if asset else ""
        print(f"    [{sev}] {st}{asset_str} {cat}: {desc}")

    # actions
    actions = run.get("actions_taken", [])
    print(_header(f"Actions Taken ({len(actions)})", 2))
    for a in actions:
        print(f"    {_c('✓', 'green')} {a}")

    # learning
    learning = run.get("learning", {})
    if learning:
        print(_header("Learning", 2))
        rating = learning.get("approach_rating", 0)
        stars = "★" * rating + "☆" * (5 - rating)
        print(f"    Rating: {_c(stars, 'yellow')}")
        if learning.get("what_worked"):
            print(f"    Worked: {learning['what_worked']}")
        if learning.get("what_to_avoid"):
            print(f"    Avoid:  {learning['what_to_avoid']}")
    return 0


def cmd_latest(args: argparse.Namespace) -> int:
    """Show the most recent run."""
    runs = _load_all_runs()
    if not runs:
        print(_c("No runs recorded yet.", "yellow"))
        return 1
    return _display_run(runs[-1])


def cmd_ruflo_compare(args: argparse.Namespace) -> int:
    """Compare two runs and display deltas."""
    runs = _load_all_runs()
    run1 = _find_run(runs, args.run_id_1) or _find_run_exact(runs, args.run_id_1)
    run2 = _find_run(runs, args.run_id_2) or _find_run_exact(runs, args.run_id_2)
    if run1 is None:
        print(_c(f"Run '{args.run_id_1}' not found.", "red"))
        return 1
    if run2 is None:
        print(_c(f"Run '{args.run_id_2}' not found.", "red"))
        return 1

    print(_header(f"Comparing {run1['run_id']} → {run2['run_id']}", 1))
    print(f"  Left : {run1.get('timestamp', '?')} – {run1.get('mission', '')[:50]}")
    print(f"  Right: {run2.get('timestamp', '?')} – {run2.get('mission', '')[:50]}")

    # --- metrics delta ---
    m1 = run1.get("metrics", {})
    m2 = run2.get("metrics", {})
    print(_header("Metrics Delta", 2))
    for key in ("picks_analyzed", "issues_found", "fixes_applied"):
        v1 = m1.get(key, 0)
        v2 = m2.get(key, 0)
        delta = v2 - v1
        color = "green" if delta > 0 else ("red" if delta < 0 else "dim")
        sign = "+" if delta > 0 else ""
        print(f"    {key:<18} : {v1} → {v2}  ({_c(f'{sign}{delta}', color)})")
    acc1 = m1.get("accuracy", 0.0)
    acc2 = m2.get("accuracy", 0.0)
    acc_delta = acc2 - acc1
    acc_color = "green" if acc_delta > 0 else ("red" if acc_delta < 0 else "dim")
    acc_sign = "+" if acc_delta > 0 else ""
    print(f"    {'accuracy':<18} : {acc1:.1%} → {acc2:.1%}  ({_c(f'{acc_sign}{acc_delta:+.1%}', acc_color)})")

    # --- findings: what changed ---
    f1 = {_fingerprint(f) for f in run1.get("findings", [])}
    f2_all = run2.get("findings", [])
    f2_set = {_fingerprint(f) for f in f2_all}

    # fixed = in run1 but not run2 (and status changed to fixed)
    fixed = [f for f in run1.get("findings", []) if _fingerprint(f) not in f2_set]
    # new issues in run2
    new = [f for f in f2_all if _fingerprint(f) not in f1]
    # still open (in both)
    still_open = [f for f in f2_all if f.get("status") == "open" and _fingerprint(f) in f1]

    print(_header("Findings Changes", 2))
    print(f"    {_c('Fixed', 'green')}:   {len(fixed)} issue(s) resolved")
    for f in fixed:
        print(f"      {_c('✓', 'green')} [{f.get('severity', '?')}] {f.get('description', '')[:60]}")
    print(f"    {_c('New', 'red')}:     {len(new)} issue(s) introduced")
    for f in new:
        print(f"      {_c('✗', 'red')} [{f.get('severity', '?')}] {f.get('description', '')[:60]}")
    print(f"    {_c('Open', 'yellow')}:   {len(still_open)} issue(s) still open")
    for f in still_open:
        print(f"      {_c('◆', 'yellow')} [{f.get('severity', '?')}] {f.get('description', '')[:60]}")

    # --- actions diff ---
    a1 = set(run1.get("actions_taken", []))
    a2 = set(run2.get("actions_taken", []))
    added_actions = a2 - a1
    removed_actions = a1 - a2
    if added_actions or removed_actions:
        print(_header("Actions Diff", 2))
        for a in sorted(added_actions):
            print(f"    {_c('+'+a, 'green')}")
        for a in sorted(removed_actions):
            print(f"    {_c('-'+a, 'red')}")

    # --- learning comparison ---
    l1 = run1.get("learning", {})
    l2 = run2.get("learning", {})
    if l1 or l2:
        print(_header("Learning Comparison", 2))
        r1 = l1.get("approach_rating", 0)
        r2 = l2.get("approach_rating", 0)
        print(f"    Rating: {r1} → {r2}")
        if l1.get("what_worked") != l2.get("what_worked"):
            print(f"    Worked: {l1.get('what_worked', '—')} → {l2.get('what_worked', '—')}")
        if l1.get("what_to_avoid") != l2.get("what_to_avoid"):
            print(f"    Avoid:  {l1.get('what_to_avoid', '—')} → {l2.get('what_to_avoid', '—')}")

    # --- summary verdict ---
    print(_header("Verdict", 2))
    verdict = ""
    v_color = "green"
    if acc_delta > 0 and len(new) == 0:
        verdict = "Improvement — accuracy up, no new issues"
    elif acc_delta > 0 and len(new) > 0:
        verdict = "Mixed — accuracy up but new issues found"
        v_color = "yellow"
    elif acc_delta < 0:
        verdict = "Regression — accuracy decreased"
        v_color = "red"
    elif acc_delta == 0 and len(new) == 0 and len(fixed) > 0:
        verdict = "Stable — issues fixed, accuracy maintained"
    else:
        verdict = "Neutral — no significant change"
        v_color = "dim"
    print(f"    {_c(verdict, v_color)}")

    return 0


def cmd_interactive_log(args: argparse.Namespace) -> int:
    """Interactive prompt to log a new swarm run."""
    print(_header("Log a New Swarm Run", 1))

    runs = _load_all_runs()

    mission = _ask("Mission description")
    if not mission:
        print(_c("Mission is required. Aborting.", "red"))
        return 1

    # auto-detect previous run
    prev = _detect_previous_run(runs, mission)
    previous_run_id = None
    if prev:
        if _confirm(f"Link to previous run '{prev}'?"):
            previous_run_id = prev

    # agents
    agents = []
    print(_c("\n  Agents (empty name to finish)", "cyan"))
    while True:
        name = _ask("Agent name").strip()
        if not name:
            break
        role = _ask("  Role")
        findings = _input_list("  Findings (one per line)", "finding")
        agents.append({"name": name, "role": role, "findings": findings})

    # findings
    findings = []
    print(_c("\n  Key Findings (empty description to finish)", "cyan"))
    while True:
        desc = _ask("Description").strip()
        if not desc:
            break
        severity = _ask_choice("Severity", ["critical", "high", "medium", "low"], "medium")
        category = _ask("Category (e.g., data-quality, regime-detection)")
        asset_class = _ask("Asset class (e.g., forex, equities, crypto)")
        status = _ask_choice("Status", ["open", "fixed", "wontfix"], "open")
        findings.append({
            "severity": severity,
            "category": category,
            "description": desc,
            "asset_class": asset_class,
            "status": status,
        })

    # actions
    actions_taken = _input_list("Actions taken (fixes applied)", "action")

    # metrics
    print(_c("\n  Metrics", "cyan"))
    picks = int(_ask("Picks analyzed", "0") or "0")
    issues = int(_ask("Issues found", str(len(findings))) or str(len(findings)))
    fixes = int(_ask("Fixes applied", str(len(actions_taken))) or str(len(actions_taken)))
    acc_str = _ask("Accuracy (0-1)", "0.0")
    try:
        accuracy = float(acc_str) if acc_str else 0.0
    except ValueError:
        accuracy = 0.0

    # tags
    tags = _input_list("Tags (e.g., asset-class-forex)", "tag")

    # learning
    print(_c("\n  Learning", "cyan"))
    what_worked = _ask("What worked well?")
    what_to_avoid = _ask("What should be avoided next time?")
    rating_str = _ask("Approach rating (1-5)", "3")
    try:
        rating = int(rating_str)
        rating = max(1, min(5, rating))
    except ValueError:
        rating = 3

    record = {
        "run_id": _make_run_id(),
        "timestamp": _now_iso(),
        "mission": mission,
        "agents": agents,
        "findings": findings,
        "actions_taken": actions_taken,
        "metrics": {
            "picks_analyzed": picks,
            "issues_found": issues,
            "fixes_applied": fixes,
            "accuracy": accuracy,
        },
        "tags": tags,
        "previous_run_id": previous_run_id,
        "learning": {
            "what_worked": what_worked,
            "what_to_avoid": what_to_avoid,
            "approach_rating": rating,
        },
    }

    _save_run(record)
    print(_c(f"\n✓ Saved run {record['run_id']} at {record['timestamp']}", "green"))
    return 0


def cmd_trends(args: argparse.Namespace) -> int:
    """Show trends over time."""
    runs = _load_all_runs()
    if not runs:
        print(_c("No runs recorded yet.", "yellow"))
        return 0

    days = getattr(args, "days", 30)
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    recent = [r for r in runs if datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).replace(tzinfo=None) >= cutoff]

    print(_header(f"Trends (last {days} days)", 1))
    print(f"  Total runs in period: {len(recent)}\n")

    if not recent:
        print(_c("No runs in this period.", "yellow"))
        return 0

    # accuracy trend
    acc_values = [r.get("metrics", {}).get("accuracy", 0.0) for r in recent]
    avg_acc = sum(acc_values) / len(acc_values) if acc_values else 0
    trend = "↑" if len(acc_values) > 1 and acc_values[-1] > acc_values[0] else "↓" if len(acc_values) > 1 and acc_values[-1] < acc_values[0] else "→"
    trend_color = "green" if trend == "↑" else ("red" if trend == "↓" else "dim")
    print(f"  {_c('Accuracy trend:', 'bold')} {_c(trend, trend_color)}  avg={avg_acc:.1%}  latest={acc_values[-1]:.1%}")

    # findings over time
    findings_counts = [len(r.get("findings", [])) for r in recent]
    total_findings = sum(findings_counts)
    avg_findings = total_findings / len(findings_counts) if findings_counts else 0
    print(f"  {_c('Findings/run:', 'bold')}    avg={avg_findings:.1f}  total={total_findings}")

    # fixes
    fixes_counts = [r.get("metrics", {}).get("fixes_applied", 0) for r in recent]
    total_fixes = sum(fixes_counts)
    print(f"  {_c('Fixes applied:', 'bold')}   total={total_fixes}")

    # fix rate
    total_issues_found = sum(r.get("metrics", {}).get("issues_found", 0) for r in recent)
    fix_rate = total_fixes / total_issues_found if total_issues_found else 0
    fix_color = "green" if fix_rate > 0.8 else ("yellow" if fix_rate > 0.5 else "red")
    print(f"  {_c('Fix rate:', 'bold')}        {_c(f'{fix_rate:.1%}', fix_color)}  ({total_fixes}/{total_issues_found})")

    # severity distribution (recent)
    sev_counts = Counter()
    for r in recent:
        for f in r.get("findings", []):
            sev_counts[f.get("severity", "unknown")] += 1
    if sev_counts:
        print(f"\n  {_c('Severity distribution:', 'bold')}")
        for sev in ("critical", "high", "medium", "low"):
            if sev in sev_counts:
                bar = "█" * sev_counts[sev]
                print(f"    {sev:<10} : {sev_counts[sev]:>3} {bar}")

    # recurring categories
    cat_counts = Counter()
    for r in recent:
        for f in r.get("findings", []):
            cat_counts[f.get("category", "unknown")] += 1
    if cat_counts:
        print(f"\n  {_c('Recurring categories:', 'bold')}")
        for cat, cnt in cat_counts.most_common(5):
            print(f"    {cat:<20} : {cnt}")

    # timeline mini-chart
    print(f"\n  {_c('Timeline:', 'bold')}")
    for r in recent[-10:]:  # last 10
        ts = r.get("timestamp", "?")[:10]
        rid = r.get("run_id", "?")
        fcount = len(r.get("findings", []))
        bar = "█" * fcount if fcount else "·"
        acc = r.get("metrics", {}).get("accuracy", 0.0)
        print(f"    {ts}  {rid}  findings:{fcount:<3}  [{bar}]  acc:{acc:.0%}")

    return 0


def cmd_aggregate_stats(args: argparse.Namespace) -> int:
    """Summary statistics across all runs."""
    runs = _load_all_runs()
    if not runs:
        print(_c("No runs recorded yet.", "yellow"))
        return 0

    print(_header("Swarm History Stats", 1))
    total_runs = len(runs)
    total_findings = sum(len(r.get("findings", [])) for r in runs)
    total_issues = sum(r.get("metrics", {}).get("issues_found", 0) for r in runs)
    total_fixes = sum(r.get("metrics", {}).get("fixes_applied", 0) for r in runs)
    fix_rate = total_fixes / total_issues if total_issues else 0
    accuracies = [r.get("metrics", {}).get("accuracy", 0.0) for r in runs]
    avg_acc = sum(accuracies) / len(accuracies) if accuracies else 0

    # status breakdown
    status_counts = Counter()
    for r in runs:
        for f in r.get("findings", []):
            status_counts[f.get("status", "unknown")] += 1

    # top tags
    tag_counts = Counter()
    for r in runs:
        for t in r.get("tags", []):
            tag_counts[t] += 1

    # date range
    first = min(r.get("timestamp", "") for r in runs)[:10]
    last = max(r.get("timestamp", "") for r in runs)[:10]

    print(f"  {_c('Date range:', 'bold')}      {first} → {last}")
    print(f"  {_c('Total runs:', 'bold')}      {total_runs}")
    print(f"  {_c('Total findings:', 'bold')}  {total_findings}")
    print(f"  {_c('Fix rate:', 'bold')}        {_c(f'{fix_rate:.1%}', 'green' if fix_rate > 0.8 else 'yellow')}")
    print(f"  {_c('Avg accuracy:', 'bold')}    {_c(f'{avg_acc:.1%}', 'green' if avg_acc > 0.8 else 'yellow')}")

    print(f"\n  {_c('Findings by status:', 'bold')}")
    for st, cnt in status_counts.most_common():
        color = _status_color(st)
        print(f"    {st:<12} : {cnt}")

    if tag_counts:
        print(f"\n  {_c('Top tags:', 'bold')}")
        for tag, cnt in tag_counts.most_common(8):
            print(f"    {tag:<20} : {cnt}")

    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Export runs to JSON or Markdown format."""
    runs = _load_all_runs()
    if not runs:
        print(_c("No runs to export.", "yellow"))
        return 0

    fmt = getattr(args, "format", "json")
    since = getattr(args, "since", None)
    output = getattr(args, "output", None)

    # filter by date
    filtered = runs[:]
    if since:
        try:
            since_dt = datetime.strptime(since, "%Y-%m-%d")
            filtered = [r for r in filtered if datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).replace(tzinfo=None) >= since_dt]
        except ValueError:
            print(_c(f"Invalid --since date: {since} (use YYYY-MM-DD)", "red"))
            return 1

    if not filtered:
        print(_c("No runs match the export criteria.", "yellow"))
        return 0

    # determine output path
    if output:
        out_path = Path(output)
    else:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = HISTORY_DIR / f"swarm_export_{ts}.{fmt if fmt == 'json' else 'md'}"

    if fmt == "json":
        with out_path.open("w", encoding="utf-8") as fh:
            json.dump(filtered, fh, indent=2, ensure_ascii=False)
    elif fmt == "markdown":
        _export_markdown(filtered, out_path)
    else:
        print(_c(f"Unknown format: {fmt}", "red"))
        return 1

    print(_c(f"Exported {len(filtered)} runs to {out_path}", "green"))
    return 0


def _export_markdown(runs: list[dict], out_path: Path) -> None:
    """Write a human-readable Markdown report."""
    lines = []
    lines.append("# Swarm Run Report\n")
    lines.append(f"*Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*\n")
    lines.append(f"*Total runs: {len(runs)}*\n")

    for r in runs:
        lines.append(f"## Run {r['run_id']} — {r.get('timestamp', '?')[:19]}\n")
        lines.append(f"**Mission:** {r.get('mission', '?')}\n")
        if r.get("previous_run_id"):
            lines.append(f"**Previous run:** `{r['previous_run_id']}`\n")
        lines.append(f"**Tags:** {', '.join(r.get('tags', [])) or '—'}\n")

        m = r.get("metrics", {})
        lines.append("### Metrics\n")
        lines.append(f"- Picks analyzed: {m.get('picks_analyzed', 0)}\n")
        lines.append(f"- Issues found: {m.get('issues_found', 0)}\n")
        lines.append(f"- Fixes applied: {m.get('fixes_applied', 0)}\n")
        lines.append(f"- Accuracy: {m.get('accuracy', 0.0):.1%}\n")

        if r.get("agents"):
            lines.append("### Agents\n")
            for a in r["agents"]:
                lines.append(f"- **{a.get('name', '?')}** — {a.get('role', '?')}\n")
                for f in a.get("findings", []):
                    lines.append(f"  - {f}\n")

        if r.get("findings"):
            lines.append("### Findings\n")
            for f in r["findings"]:
                lines.append(f"- **[{f.get('severity', '?').upper()}]** {f.get('status', '?')} — ")
                lines.append(f"{f.get('category', '?')}: {f.get('description', '?')}\n")

        if r.get("actions_taken"):
            lines.append("### Actions Taken\n")
            for a in r["actions_taken"]:
                lines.append(f"- {a}\n")

        learning = r.get("learning", {})
        if learning:
            lines.append("### Learning\n")
            lines.append(f"- Rating: {learning.get('approach_rating', 0)}/5\n")
            if learning.get("what_worked"):
                lines.append(f"- What worked: {learning['what_worked']}\n")
            if learning.get("what_to_avoid"):
                lines.append(f"- What to avoid: {learning['what_to_avoid']}\n")

        lines.append("---\n")

    with out_path.open("w", encoding="utf-8") as fh:
        fh.writelines(lines)


def main():
    p = argparse.ArgumentParser(description='Swarm History CLI')
    sub = p.add_subparsers(dest='cmd', required=True)

    # --- Existing subcommands (preserved) ---
    log = sub.add_parser('log', help='Log a new swarm run')
    log.add_argument('--run-id')
    log.add_argument('--branch')
    log.add_argument('--participants', nargs='+')
    log.add_argument('--verdict')
    log.add_argument('--score', type=float)
    log.add_argument('--summary')
    log.add_argument('--tags', nargs='+')
    log.add_argument('--files-changed', nargs='+')
    log.add_argument('--lines-added', type=int, default=0)
    log.add_argument('--lines-removed', type=int, default=0)
    log.add_argument('--duration', type=int, default=0)
    log.add_argument('--model')
    log.add_argument('--issues', nargs='+')

    cmp = sub.add_parser('compare', help='Compare two runs side by side')
    cmp.add_argument('--run-ids', nargs=2, required=True)

    trend = sub.add_parser('trend', help='Trend report over N days')
    trend.add_argument('--days', type=int, default=30)

    stats = sub.add_parser('stats', help='Per-participant stats')
    stats.add_argument('--participant', required=True)

    find = sub.add_parser('find', help='Find runs by criteria')
    find.add_argument('--verdict')
    find.add_argument('--min-score', type=float)
    find.add_argument('--tag')
    find.add_argument('--branch')

    # --- New subcommands (merged from ruflo version) ---
    p_list = sub.add_parser('list', help='List recent swarm runs')
    p_list.add_argument('--tag', default='', help='Filter by tag')
    p_list.add_argument('--status', default='', choices=['open', 'fixed', 'wontfix'], help='Filter by finding status')
    p_list.add_argument('--mission', default='', help='Filter by mission substring')
    p_list.add_argument('--limit', type=int, default=20, help='Max runs to show (default 20)')

    p_show = sub.add_parser('show', help='Show detailed view of a run')
    p_show.add_argument('run_id', help='Run ID (full or prefix)')

    sub.add_parser('latest', help='Show the most recent run')

    p_ruflo_cmp = sub.add_parser('ruflo-compare', help='Compare two runs (rich delta view)')
    p_ruflo_cmp.add_argument('run_id_1', help='First run ID')
    p_ruflo_cmp.add_argument('run_id_2', help='Second run ID')

    sub.add_parser('interactive-log', help='Interactively log a new swarm run')

    p_trends = sub.add_parser('trends', help='Show trends over time')
    p_trends.add_argument('--days', type=int, default=30, help='Number of days to look back (default 30)')

    sub.add_parser('aggregate-stats', help='Show aggregate statistics across all runs')

    p_exp = sub.add_parser('export', help='Export runs to file')
    p_exp.add_argument('--format', choices=['json', 'markdown'], default='json', help='Export format')
    p_exp.add_argument('--since', default='', help='Export runs since date (YYYY-MM-DD)')
    p_exp.add_argument('--output', default='', help='Output file path')

    args = p.parse_args()

    if args.cmd == 'log':
        log_run(args)
    elif args.cmd == 'compare':
        compare_runs(args)
    elif args.cmd == 'trend':
        trend_report(args)
    elif args.cmd == 'stats':
        participant_stats(args)
    elif args.cmd == 'find':
        find_runs(args)
    elif args.cmd == 'list':
        cmd_list(args)
    elif args.cmd == 'show':
        cmd_show(args)
    elif args.cmd == 'latest':
        cmd_latest(args)
    elif args.cmd == 'ruflo-compare':
        cmd_ruflo_compare(args)
    elif args.cmd == 'interactive-log':
        cmd_interactive_log(args)
    elif args.cmd == 'trends':
        cmd_trends(args)
    elif args.cmd == 'aggregate-stats':
        cmd_aggregate_stats(args)
    elif args.cmd == 'export':
        cmd_export(args)

if __name__ == '__main__':
    sys.exit(main())