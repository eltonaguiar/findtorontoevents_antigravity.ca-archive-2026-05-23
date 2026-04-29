"""Smoke test for the past-dated event staleness filter in
TORONTOEVENTS_ANTIGRAVITY/index.html.

Per CLAUDE.md Goal #3 ("zero stale events on the page") and the 4-AI panel
unanimous P0 verdict in reports/findings_validation_synthesis_2026_04_29.md
(Finding 8): 3,625 past-dated events still tagged status=UPCOMING were
inflating the events grid as of 2026-04-29.

The fix lives at the fetch-interceptor in index.html (Path A — frontend
filter) so the React grid, applyThumbnails(), and _thumbLookupMap all
consume only fresh events without mutating events.json.

This test is a regression guard: if anyone deletes the filter or the
sentinel comment, the page will silently re-inflate with stale events.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX_HTML = ROOT / "TORONTOEVENTS_ANTIGRAVITY" / "index.html"


def _read_html() -> str:
    assert INDEX_HTML.exists(), f"missing: {INDEX_HTML}"
    return INDEX_HTML.read_text(encoding="utf-8", errors="replace")


def test_staleness_filter_sentinel_comment_present():
    """The filter must carry the sentinel comment so reviewers and
    future audits can find it via grep."""
    html = _read_html()
    assert "Filter out past-dated events still tagged UPCOMING" in html, (
        "Date-staleness filter sentinel comment missing from index.html. "
        "See reports/findings_validation_synthesis_2026_04_29.md Finding 8."
    )


def test_staleness_filter_uses_today_iso_slice():
    """Filter must compute today as YYYY-MM-DD and compare via slice(0, 10)."""
    html = _read_html()
    assert "new Date().toISOString().slice(0, 10)" in html, (
        "Filter must compute today as ISO YYYY-MM-DD via "
        "new Date().toISOString().slice(0, 10)."
    )


def test_staleness_filter_handles_multiple_date_fields():
    """Filter must check date, start_date, and startDate to cover all
    event payload variants seen in events.json."""
    html = _read_html()
    # Looser check: the filter line references all three field names.
    assert "e.date" in html, "filter must read e.date"
    assert "e.start_date" in html, "filter must read e.start_date (snake_case)"
    assert "e.startDate" in html, "filter must read e.startDate (camelCase)"


def test_staleness_filter_runs_before_raw_events_assignment():
    """The filter must execute BEFORE window.__RAW_EVENTS__ = events so
    every consumer (applyThumbnails, _thumbLookupMap, React grid) sees
    only fresh events."""
    html = _read_html()
    sentinel_idx = html.find("Filter out past-dated events still tagged UPCOMING")
    assert sentinel_idx != -1, "sentinel comment missing"
    # The first __RAW_EVENTS__ assignment after the sentinel must exist.
    assign_idx = html.find("window.__RAW_EVENTS__ = events;", sentinel_idx)
    assert assign_idx != -1, (
        "could not find window.__RAW_EVENTS__ assignment after the filter"
    )
    # And the assignment must come AFTER the sentinel (i.e., filter runs first).
    assert assign_idx > sentinel_idx, (
        "filter must run before window.__RAW_EVENTS__ assignment"
    )
