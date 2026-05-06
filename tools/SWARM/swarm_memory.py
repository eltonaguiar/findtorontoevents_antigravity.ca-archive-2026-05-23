#!/usr/bin/env python3
"""
swarm_memory.py - Memory and consolidation system for swarm runs.

Stores insights learned from past ruflo multi-agent swarm executions so that
future runs can benefit from accumulated knowledge. Supports categorised
key-value storage, fuzzy search, confidence decay, insight consolidation,
and mission-type-specific caveat lookup.

Categories
----------
approaches  – Strategies and approaches that worked well.
caveats     – Warnings and pitfalls to watch out for.
patterns    – Recurring patterns observed across runs.
remedies    – Fixes and remediation steps that resolved issues.

Usage
-----
    python swarm_memory.py list [--category CATEGORY]
    python swarm_memory.py add
    python swarm_memory.py search <query> [--category CATEGORY]
    python swarm_memory.py consolidate
    python swarm_memory.py forget <insight_id>
    python swarm_memory.py decay [--days N]
    python swarm_memory.py caveats <mission_type>
"""

import argparse
import json
import sys
import uuid
import difflib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import Counter, defaultdict

# ---------------------------------------------------------------------------
# Constants & paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
HISTORY_DIR = SCRIPT_DIR / "history"
HISTORY_DIR.mkdir(parents=True, exist_ok=True)

MEMORY_FILE = HISTORY_DIR / "swarm_memory.json"

CATEGORIES = ["approaches", "caveats", "patterns", "remedies"]

# ANSI color helpers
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
}


def _c(text: str, color: str) -> str:
    """Wrap text in ANSI color codes (respects NO_COLOR)."""
    import os
    if os.environ.get("NO_COLOR"):
        return text
    return f"{C.get(color, '')}{text}{C['reset']}"


def _header(text: str, level: int = 1) -> str:
    """Return a styled header string."""
    if level == 1:
        return _c(f"\n{'='*55}\n  {text}\n{'='*55}\n", "bold")
    elif level == 2:
        return _c(f"\n{'─'*45}\n  {text}\n{'─'*45}", "cyan")
    else:
        return _c(f"  ▸ {text}", "cyan")


# ---------------------------------------------------------------------------
# Data I/O
# ---------------------------------------------------------------------------

def _load_memory() -> dict:
    """Load the full memory store from disk."""
    if not MEMORY_FILE.exists():
        return {"version": 1, "last_updated": _now_iso(), "insights": []}
    with MEMORY_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _save_memory(data: dict) -> None:
    """Save the full memory store to disk atomically."""
    data["last_updated"] = _now_iso()
    tmp = MEMORY_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    tmp.replace(MEMORY_FILE)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(ts: str) -> datetime:
    """Parse ISO8601 timestamp to datetime (UTC)."""
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


# ---------------------------------------------------------------------------
# Core memory operations (callable as library or CLI)
# ---------------------------------------------------------------------------

def remember(insight: str, category: str = "patterns", confidence: float = 0.8,
             tags: list[str] | None = None, source_run_id: str = "") -> dict:
    """Store a new insight in swarm memory.

    Parameters
    ----------
    insight: The text of the insight (should be concise and actionable).
    category: One of 'approaches', 'caveats', 'patterns', 'remedies'.
    confidence: 0.0–1.0 score indicating certainty (decays over time).
    tags: Optional list of tags for filtering (e.g., ['forex', 'data-quality']).
    source_run_id: Optional run ID that produced this insight.

    Returns
    -------
    The created insight record.
    """
    if category not in CATEGORIES:
        raise ValueError(f"Unknown category '{category}'. Must be one of: {CATEGORIES}")

    data = _load_memory()
    record = {
        "id": str(uuid.uuid4())[:8],
        "insight": insight,
        "category": category,
        "confidence": max(0.0, min(1.0, float(confidence))),
        "created_at": _now_iso(),
        "last_reinforced": _now_iso(),
        "reinforce_count": 0,
        "tags": tags or [],
        "source_run_id": source_run_id,
    }
    data["insights"].append(record)
    _save_memory(data)
    return record


def recall(query: str, category: str | None = None, min_confidence: float = 0.0,
           limit: int = 10) -> list[dict]:
    """Search for insights matching a query string.

    Uses fuzzy substring matching + keyword overlap. Results are ranked by
    relevance (similarity score) and filtered by category and confidence.

    Parameters
    ----------
    query: Search string.
    category: If provided, restrict to this category.
    min_confidence: Minimum confidence threshold (0–1).
    limit: Maximum number of results.

    Returns
    -------
    List of matching insight records, sorted by relevance.
    """
    data = _load_memory()
    query_lower = query.lower()
    query_words = set(query_lower.split())
    scored = []

    for ins in data.get("insights", []):
        if category and ins.get("category") != category:
            continue
        if ins.get("confidence", 0) < min_confidence:
            continue

        text = ins.get("insight", "").lower()
        # similarity score
        ratio = difflib.SequenceMatcher(None, query_lower, text).ratio()
        # word overlap bonus
        text_words = set(text.split())
        overlap = len(query_words & text_words) / max(len(query_words), 1)
        score = ratio * 0.6 + overlap * 0.4

        if ratio > 0.3 or overlap > 0:
            scored.append((score, ins))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [ins for _, ins in scored[:limit]]


def reinforce(insight_id: str, amount: float = 0.1) -> dict | None:
    """Reinforce an insight (boost confidence, reset decay timer).

    Parameters
    ----------
    insight_id: The insight to reinforce.
    amount: Amount to add to confidence (clamped at 1.0).

    Returns
    -------
    The updated record, or None if not found.
    """
    data = _load_memory()
    for ins in data.get("insights", []):
        if ins["id"] == insight_id:
            ins["confidence"] = min(1.0, ins["confidence"] + amount)
            ins["last_reinforced"] = _now_iso()
            ins["reinforce_count"] = ins.get("reinforce_count", 0) + 1
            _save_memory(data)
            return ins
    return None


def forget(insight_id: str) -> bool:
    """Remove an insight from memory by ID.

    Returns True if found and removed, False otherwise.
    """
    data = _load_memory()
    original = len(data.get("insights", []))
    data["insights"] = [i for i in data["insights"] if i["id"] != insight_id]
    removed = original - len(data["insights"])
    if removed:
        _save_memory(data)
    return removed > 0


def consolidate(similarity_threshold: float = 0.75) -> list[dict]:
    """Merge insights that are sufficiently similar.

    Compares all pairs of insights within the same category. If their
    text similarity exceeds the threshold, they are merged into a single
    insight with combined confidence (capped at 1.0) and union of tags.
    The newer insight's creation time is kept.

    Parameters
    ----------
    similarity_threshold: difflib.SequenceMatcher ratio above which
                         two insights are considered duplicates.

    Returns
    -------
    List of merge records describing what was consolidated.
    """
    data = _load_memory()
    insights = data.get("insights", [])
    if len(insights) < 2:
        return []

    # group by category
    by_cat = defaultdict(list)
    for idx, ins in enumerate(insights):
        by_cat[ins.get("category", "patterns")].append((idx, ins))

    to_remove = set()
    merges = []

    for cat, items in by_cat.items():
        for i in range(len(items)):
            idx_i, ins_i = items[i]
            if idx_i in to_remove:
                continue
            for j in range(i + 1, len(items)):
                idx_j, ins_j = items[j]
                if idx_j in to_remove:
                    continue
                text_i = ins_i.get("insight", "").lower()
                text_j = ins_j.get("insight", "").lower()
                ratio = difflib.SequenceMatcher(None, text_i, text_j).ratio()
                if ratio >= similarity_threshold:
                    # merge j into i
                    ins_i["confidence"] = min(1.0, max(ins_i["confidence"], ins_j["confidence"]) + 0.05)
                    ins_i["tags"] = list(set(ins_i.get("tags", []) + ins_j.get("tags", [])))
                    ins_i["last_reinforced"] = _now_iso()
                    ins_i["reinforce_count"] = ins_i.get("reinforce_count", 0) + 1
                    to_remove.add(idx_j)
                    merges.append({
                        "kept_id": ins_i["id"],
                        "removed_id": ins_j["id"],
                        "similarity": round(ratio, 3),
                        "category": cat,
                        "combined_text": ins_i["insight"][:80] + "..." if len(ins_i["insight"]) > 80 else ins_i["insight"],
                    })

    if to_remove:
        data["insights"] = [ins for idx, ins in enumerate(insights) if idx not in to_remove]
        _save_memory(data)

    return merges


def decay(days: int = 30, decay_rate: float = 0.1) -> list[dict]:
    """Apply confidence decay to insights not reinforced recently.

    Each insight older than `days` without reinforcement loses
    `decay_rate` confidence (clamped at 0.1 minimum).

    Parameters
    ----------
    days: Number of days before decay kicks in.
    decay_rate: Amount to subtract from confidence per decay event.

    Returns
    -------
    List of decay events applied.
    """
    data = _load_memory()
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    events = []

    for ins in data.get("insights", []):
        reinforced = _parse_iso(ins.get("last_reinforced", ins["created_at"]))
        if reinforced < cutoff:
            old_conf = ins["confidence"]
            new_conf = max(0.1, old_conf - decay_rate)
            ins["confidence"] = round(new_conf, 3)
            events.append({
                "id": ins["id"],
                "old_confidence": old_conf,
                "new_confidence": ins["confidence"],
                "category": ins.get("category"),
            })

    if events:
        _save_memory(data)
    return events


def get_applicable_caveats(mission_type: str) -> list[dict]:
    """Return caveats relevant to a given mission type.

    Searches the 'caveats' category for insights whose tags or text
    overlap with the mission type string.

    Parameters
    ----------
    mission_type: E.g. 'forex-scalping', 'equities-swing', etc.

    Returns
    -------
    List of caveat insight records, sorted by confidence descending.
    """
    data = _load_memory()
    mission_lower = mission_type.lower()
    mission_words = set(mission_lower.replace("-", " ").split())
    matches = []

    for ins in data.get("insights", []):
        if ins.get("category") != "caveats":
            continue
        text = ins.get("insight", "").lower()
        tags = [t.lower() for t in ins.get("tags", [])]
        tag_words = set()
        for t in tags:
            tag_words.update(t.split())

        # check if mission words appear in tags or text
        if any(w in text or w in " ".join(tags) for w in mission_words):
            matches.append(ins)

    matches.sort(key=lambda x: x.get("confidence", 0), reverse=True)
    return matches


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _confidence_bar(conf: float) -> str:
    """Return a small visual bar for confidence."""
    filled = int(conf * 10)
    empty = 10 - filled
    bar = "█" * filled + "░" * empty
    return f"[{bar}] {conf:.1%}"


def _print_insight(ins: dict, show_id: bool = True) -> None:
    """Pretty-print a single insight record."""
    cat_colors = {
        "approaches": "green",
        "caveats": "red",
        "patterns": "blue",
        "remedies": "yellow",
    }
    cat = ins.get("category", "?")
    cat_col = cat_colors.get(cat, "white")
    conf_bar = _confidence_bar(ins.get("confidence", 0))
    rid = f" {_c(ins['id'], 'dim')}" if show_id else ""
    print(f"  {_c(f'[{cat}]', cat_col)}{rid} {conf_bar}")
    print(f"    {ins.get('insight', '')}")
    if ins.get("tags"):
        tags = " ".join(f"#{t}" for t in ins["tags"])
        print(f"    {_c(tags, 'dim')}")
    if ins.get("source_run_id"):
        print(f"    {_c('source:', 'dim')} {ins['source_run_id']}")
    print()


# ===========================================================================
# CLI Commands
# ===========================================================================

def cmd_list(args) -> int:
    """List insights, optionally filtered by category."""
    data = _load_memory()
    insights = data.get("insights", [])

    if not insights:
        print(_c("Memory is empty. Use 'add' to create insights.", "yellow"))
        return 0

    cat_filter = getattr(args, "category", None)
    if cat_filter:
        insights = [i for i in insights if i.get("category") == cat_filter]

    min_conf = getattr(args, "min_confidence", 0.0)
    if min_conf:
        insights = [i for i in insights if i.get("confidence", 0) >= min_conf]

    # sort by confidence desc
    insights.sort(key=lambda x: x.get("confidence", 0), reverse=True)

    cat_label = f" [{cat_filter}]" if cat_filter else ""
    print(_header(f"Swarm Memory{cat_label} — {len(insights)} insight(s)", 1))

    # group by category for display
    by_cat = defaultdict(list)
    for ins in insights:
        by_cat[ins.get("category", "unknown")].append(ins)

    for cat in CATEGORIES:
        if cat not in by_cat:
            continue
        print(_header(cat.capitalize(), 2))
        for ins in by_cat[cat]:
            _print_insight(ins)

    return 0


def cmd_add(args) -> int:
    """Interactively add a new insight."""
    print(_header("Add Insight to Swarm Memory", 1))

    insight_text = _ask("Insight text").strip()
    if not insight_text:
        print(_c("Insight text is required. Aborting.", "red"))
        return 1

    category = _ask_choice("Category", CATEGORIES, "patterns")
    conf_str = _ask("Confidence (0.0–1.0)", "0.8")
    try:
        confidence = float(conf_str) if conf_str else 0.8
        confidence = max(0.0, min(1.0, confidence))
    except ValueError:
        confidence = 0.8

    tags = _input_list("Tags (one per line, empty to finish)", "tag")
    source = _ask("Source run ID (optional)", "")

    record = remember(insight_text, category, confidence, tags, source)
    print(_c(f"\n✓ Added insight {record['id']} in [{record['category']}]", "green"))
    return 0


def cmd_search(args) -> int:
    """Search insights by query string."""
    query = args.query
    results = recall(query, getattr(args, "category", None),
                     getattr(args, "min_confidence", 0.0),
                     getattr(args, "limit", 10))

    print(_header(f'Search: "{query}" — {len(results)} result(s)', 1))
    if not results:
        print(_c("No matching insights found.", "yellow"))
        return 0

    for ins in results:
        _print_insight(ins)
    return 0


def cmd_consolidate(args) -> int:
    """Run consolidation to merge similar insights."""
    print(_header("Consolidating Swarm Memory", 1))

    data = _load_memory()
    before = len(data.get("insights", []))
    merges = consolidate(similarity_threshold=getattr(args, "threshold", 0.75))
    data = _load_memory()
    after = len(data.get("insights", []))

    print(f"  Insights before: {before}")
    print(f"  Insights after:  {after}")
    print(f"  Merged:          {len(merges)}\n")

    if merges:
        print(_c("  Merge log:", "bold"))
        for m in merges:
            sim_pct = f"{m['similarity']:.0%}"
            print(f"    {_c('→', 'green')} Kept {m['kept_id']}, removed {m['removed_id']} "
                  f"(similarity {sim_pct}) — {m['combined_text']}")

    return 0


def cmd_forget(args) -> int:
    """Remove an insight by ID."""
    if forget(args.insight_id):
        print(_c(f"✓ Removed insight {args.insight_id}", "green"))
        return 0
    print(_c(f"Insight {args.insight_id} not found.", "red"))
    return 1


def cmd_decay(args) -> int:
    """Apply confidence decay to old insights."""
    days = getattr(args, "days", 30)
    events = decay(days=days)
    print(_header(f"Confidence Decay (>{days} days old)", 1))
    if not events:
        print(_c("No insights needed decay.", "dim"))
        return 0

    print(f"  Decayed {len(events)} insight(s):\n")
    for ev in events:
        delta = ev["new_confidence"] - ev["old_confidence"]
        print(f"    {ev['id']} [{ev['category']}]  "
              f"{ev['old_confidence']:.2f} → {ev['new_confidence']:.2f} "
              f"({_c(f'{delta:+.2f}', 'yellow')})")
    return 0


def cmd_caveats(args) -> int:
    """Show caveats applicable to a mission type."""
    mission_type = args.mission_type
    caveats = get_applicable_caveats(mission_type)

    print(_header(f'Caveats for "{mission_type}"', 1))
    if not caveats:
        print(_c("No applicable caveats found.", "yellow"))
        return 0

    print(f"  Found {len(caveats)} relevant caution(s):\n")
    for c in caveats:
        _print_insight(c)
    return 0


def cmd_reinforce(args) -> int:
    """Boost confidence of an insight."""
    result = reinforce(args.insight_id, getattr(args, "amount", 0.1))
    if result is None:
        print(_c(f"Insight {args.insight_id} not found.", "red"))
        return 1
    print(_c(f"✓ Reinforced {result['id']}: confidence → {result['confidence']:.2f} "
             f"(reinforced {result.get('reinforce_count', 0)} time(s))", "green"))
    return 0


# ---------------------------------------------------------------------------
# Interactive helpers
# ---------------------------------------------------------------------------

def _ask(prompt: str, default: str = "") -> str:
    display = f"{_c('?', 'cyan')} {prompt}"
    if default:
        display += f" [{default}]"
    display += ": "
    val = input(display).strip()
    return val if val else default


def _ask_choice(prompt: str, choices: list[str], default: str = "") -> str:
    print(_c(f"  {prompt}", "cyan"))
    for i, ch in enumerate(choices, 1):
        marker = " *" if ch == default else ""
        print(f"    {i}. {ch}{marker}")
    val = input(_c("  Select (number or name): ", "cyan")).strip()
    if val.isdigit() and 1 <= int(val) <= len(choices):
        return choices[int(val) - 1]
    return val if val in choices else default


def _input_list(prompt: str, singular: str = "item") -> list[str]:
    items = []
    print(_c(f"  {prompt}", "cyan"))
    while True:
        item = input(f"    {singular}: ").strip()
        if not item:
            break
        items.append(item)
    return items


# ===========================================================================
# CLI entrypoint
# ===========================================================================

def build_parser() -> argparse.ArgumentParser:
    """Build the argparse CLI parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="swarm_memory.py",
        description="Memory and consolidation system for swarm runs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s list
  %(prog)s list --category caveats --min-confidence 0.5
  %(prog)s add
  %(prog)s search "data quality"
  %(prog)s search forex --category caveats
  %(prog)s consolidate --threshold 0.8
  %(prog)s forget a1b2c3d4
  %(prog)s decay --days 14
  %(prog)s caveats forex-scalping
  %(prog)s reinforce abc12345 --amount 0.15

Set NO_COLOR=1 to disable colored output.
        """,
    )
    sub = parser.add_subparsers(dest="command", help="Available commands")

    # list
    p_list = sub.add_parser("list", help="List all insights")
    p_list.add_argument("--category", choices=CATEGORIES, help="Filter by category")
    p_list.add_argument("--min-confidence", type=float, default=0.0, help="Minimum confidence (0–1)")

    # add
    sub.add_parser("add", help="Interactively add a new insight")

    # search
    p_search = sub.add_parser("search", help="Search insights by query")
    p_search.add_argument("query", help="Search text")
    p_search.add_argument("--category", choices=CATEGORIES, help="Restrict to category")
    p_search.add_argument("--min-confidence", type=float, default=0.0, help="Minimum confidence")
    p_search.add_argument("--limit", type=int, default=10, help="Max results")

    # consolidate
    p_con = sub.add_parser("consolidate", help="Merge similar insights")
    p_con.add_argument("--threshold", type=float, default=0.75, help="Similarity threshold (0–1)")

    # forget
    p_del = sub.add_parser("forget", help="Remove an insight by ID")
    p_del.add_argument("insight_id", help="Insight ID to remove")

    # reinforce
    p_reinf = sub.add_parser("reinforce", help="Boost confidence of an insight")
    p_reinf.add_argument("insight_id", help="Insight ID to reinforce")
    p_reinf.add_argument("--amount", type=float, default=0.1, help="Amount to add (default 0.1)")

    # decay
    p_decay = sub.add_parser("decay", help="Apply confidence decay to old insights")
    p_decay.add_argument("--days", type=int, default=30, help="Age in days before decay")

    # caveats
    p_cav = sub.add_parser("caveats", help="Show caveats for a mission type")
    p_cav.add_argument("mission_type", help="Mission type string (e.g., forex-scalping)")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Main entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        # default to list if no command
        args.command = "list"
        args.category = None
        args.min_confidence = 0.0

    commands = {
        "list": cmd_list,
        "add": cmd_add,
        "search": cmd_search,
        "consolidate": cmd_consolidate,
        "forget": cmd_forget,
        "reinforce": cmd_reinforce,
        "decay": cmd_decay,
        "caveats": cmd_caveats,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
