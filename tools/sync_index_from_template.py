"""Sync audit_dashboard/index.html from audit_dashboard/template.html.

Emergency sync tool for the "template is correct, index.html is stale" case.
Replicates ONLY the HTML build step from audit_trail/dashboard_generator.py
build_html() — placeholder substitution + optional data embedding. Does NOT
touch anything else:
  - no scanner run
  - no dashboard_data.json regen
  - no strategy stats rollup
  - no pick ingestion

Use when template.html has been updated with frontend fixes (feature additions,
bug fixes, UI adjustments) that need to reach the deployed index.html, but
re-running the full dashboard generator pipeline is unsafe (per CLAUDE.md,
dashboard generators overwrite live HTML files when run locally).

Logic:
  1. Read template.html (source of truth).
  2. Extract the existing `window.DASHBOARD_DATA = {...}` injection from the
     current index.html (preserves the live data payload).
  3. Substitute the payload into template.html's placeholder.
  4. Write the result to index.html.

If the current index.html has no embedded data (external-data mode per
dashboard_generator.py v101 at 12108), the placeholder is replaced with
the external-data comment and the client's loadExternalDashboardDataIfFresher()
handles loading from audit_dashboard/data/dashboard_data.json.

Trigger: 2026-04-11 user complaint — "2-Hour Timeframe Stats table shows
SPORTS, UTC times, and no drill-down". Template at 7971-8224 has all 3
fixes (EST via America/New_York, _TF_EXCLUDED_AC, toggle2hDetail), but
index.html at 8071-8098 still has the old UTC-only function.

Usage:
    python tools/sync_index_from_template.py
    python tools/sync_index_from_template.py --check  (dry run, show diff summary)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = REPO_ROOT / "audit_dashboard" / "template.html"
INDEX_PATH = REPO_ROOT / "audit_dashboard" / "index.html"
MARKER = "// __DASHBOARD_DATA_PLACEHOLDER__"


def _extract_injected_data(index_html: str) -> str | None:
    """Find the `window.DASHBOARD_DATA = ...;` line from the current index.html.

    Returns the full injection replacement string (one line or the external-data
    comment), or None if no injection is present.
    """
    # External-data fallback pattern from build_html v101
    ext_pattern = re.search(
        r"// Data too large to embed \(\d+MB\)\. Loading from data/dashboard_data\.json instead\.",
        index_html,
    )
    if ext_pattern:
        return ext_pattern.group(0)

    # Embedded data pattern: window.DASHBOARD_DATA = {...}; (can be very large, non-greedy up to ;)
    # Anchor to script tag or the explicit assignment at a line start.
    embedded = re.search(
        r"window\.DASHBOARD_DATA\s*=\s*\{.*?\};", index_html, re.DOTALL
    )
    if embedded:
        return embedded.group(0)

    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="dry run; report without writing")
    args = ap.parse_args()

    if not TEMPLATE_PATH.exists():
        print(f"[error] {TEMPLATE_PATH} not found", file=sys.stderr)
        return 2
    if not INDEX_PATH.exists():
        print(f"[error] {INDEX_PATH} not found", file=sys.stderr)
        return 2

    template = TEMPLATE_PATH.read_text(encoding="utf-8", errors="replace")
    current_index = INDEX_PATH.read_text(encoding="utf-8", errors="replace")

    if MARKER not in template:
        print(f"[error] placeholder '{MARKER}' not in template", file=sys.stderr)
        return 2

    injected = _extract_injected_data(current_index)
    if injected is None:
        # No data found in current index — use external-data fallback
        injected = "// Data too large to embed (auto). Loading from data/dashboard_data.json instead."
        print(f"[info] no embedded data in current index.html, using external-data fallback")
    else:
        kb = len(injected) / 1024
        snippet = injected[:80]
        print(f"[info] extracted injection ({kb:.1f} KB): {snippet}...")

    new_index = template.replace(MARKER, injected)

    if len(new_index) < 1000:
        print(f"[error] post-substitution size ({len(new_index)} bytes) too small — abort", file=sys.stderr)
        return 2

    old_size = len(current_index)
    new_size = len(new_index)
    diff = new_size - old_size

    # Quick fingerprint of the 2h table region presence
    has_est = "America/New_York" in new_index and "fmtBucketTime" in new_index
    has_sports_exclude = "_TF_EXCLUDED_AC" in new_index and "'SPORTS'" in new_index
    has_drilldown = "toggle2hDetail" in new_index

    print(f"[info] template {len(template)/1024:.0f}KB -> index {new_size/1024:.0f}KB (diff {diff:+d})")
    print(f"[info] 2h-table fingerprint:")
    print(f"       America/New_York + fmtBucketTime: {has_est}")
    print(f"       _TF_EXCLUDED_AC + 'SPORTS':       {has_sports_exclude}")
    print(f"       toggle2hDetail drill-down:        {has_drilldown}")

    if args.check:
        print("[check] dry run — not writing")
        return 0

    if not (has_est and has_sports_exclude and has_drilldown):
        print("[error] fingerprint check failed — template does not contain expected fixes", file=sys.stderr)
        return 2

    INDEX_PATH.write_text(new_index, encoding="utf-8")
    print(f"[ok] wrote {INDEX_PATH.relative_to(REPO_ROOT)} ({new_size/1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
