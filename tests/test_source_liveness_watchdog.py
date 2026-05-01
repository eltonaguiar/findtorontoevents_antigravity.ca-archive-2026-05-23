"""Tests for tools/source_liveness_watchdog.py (B12, 2026-05-01).

Tests the core logic in isolation — no live dashboard_generator import needed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from tools.source_liveness_watchdog import (
    _count_picks,
    _mtime_hours_ago,
    build_report,
    scan_sources,
)


# ---------------------------------------------------------------------------
# _count_picks
# ---------------------------------------------------------------------------

def test_count_picks_list(tmp_path):
    f = tmp_path / "picks.json"
    f.write_text(json.dumps([{"id": "a"}, {"id": "b"}]))
    assert _count_picks(f) == 2


def test_count_picks_dict_picks_key(tmp_path):
    f = tmp_path / "picks.json"
    f.write_text(json.dumps({"picks": [{"id": "x"}], "other": "y"}))
    assert _count_picks(f) == 1


def test_count_picks_dict_active_picks_key(tmp_path):
    f = tmp_path / "picks.json"
    f.write_text(json.dumps({"active_picks": [1, 2, 3]}))
    assert _count_picks(f) == 3


def test_count_picks_empty_file(tmp_path):
    f = tmp_path / "picks.json"
    f.write_text(json.dumps({"picks": []}))
    assert _count_picks(f) == 0


def test_count_picks_unreadable(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text("not json {{{{")
    assert _count_picks(f) == -1


# ---------------------------------------------------------------------------
# _mtime_hours_ago
# ---------------------------------------------------------------------------

def test_mtime_hours_ago_fresh_file(tmp_path):
    f = tmp_path / "recent.json"
    f.write_text("{}")
    age = _mtime_hours_ago(f)
    assert age is not None
    assert age < 0.1  # just written


def test_mtime_hours_ago_missing_file(tmp_path):
    f = tmp_path / "ghost.json"
    assert _mtime_hours_ago(f) is None


# ---------------------------------------------------------------------------
# scan_sources (isolated — no dashboard_generator import)
# ---------------------------------------------------------------------------

def _make_sources_fixture(tmp_path: Path) -> tuple[list, dict]:
    """Create temp JSON files and a mock JSON_PICK_SOURCES list."""
    fresh = tmp_path / "fresh.json"
    fresh.write_text(json.dumps({"picks": [{"id": "1"}, {"id": "2"}]}))

    stale = tmp_path / "stale.json"
    stale.write_text(json.dumps({"picks": [{"id": "3"}]}))
    # backdate mtime to 48h ago
    old_time = time.time() - 48 * 3600
    import os
    os.utime(stale, (old_time, old_time))

    missing = tmp_path / "missing.json"  # intentionally not created

    sources = [
        ("sys_fresh", str(fresh.relative_to(tmp_path)), None),
        ("sys_stale", str(stale.relative_to(tmp_path)), None),
        ("sys_missing", str(missing.relative_to(tmp_path)), None),
    ]
    return sources, {}


def _patched_scan(tmp_path: Path, sources: list, previous_state: dict,
                  stale_hours: float = 36.0, drop_pct: float = 50.0):
    """Run scan_sources with ROOT overridden to tmp_path."""
    import tools.source_liveness_watchdog as mod
    original_root = mod.ROOT
    mod.ROOT = tmp_path
    try:
        results, new_state = mod.scan_sources(
            stale_threshold_hours=stale_hours,
            row_drop_threshold_pct=drop_pct,
            previous_state=previous_state,
        )
    finally:
        mod.ROOT = original_root
    return results, new_state


def test_stale_detection(tmp_path, monkeypatch):
    sources, prev = _make_sources_fixture(tmp_path)
    import audit_trail.dashboard_generator as dg
    monkeypatch.setattr(dg, "JSON_PICK_SOURCES", sources)

    results, _ = _patched_scan(tmp_path, sources, prev, stale_hours=36.0)
    by_sys = {r["source_system"]: r for r in results}

    assert not by_sys["sys_fresh"]["stale"]
    assert by_sys["sys_stale"]["stale"]
    assert by_sys["sys_missing"]["stale"]  # missing → mtime is None → stale=True


def test_row_drop_detection(tmp_path, monkeypatch):
    sources, _ = _make_sources_fixture(tmp_path)
    import audit_trail.dashboard_generator as dg
    monkeypatch.setattr(dg, "JSON_PICK_SOURCES", sources)

    # Previous state had 10 picks for sys_fresh; current is 2 → 80% drop
    prev = {"sys_fresh": 10, "sys_stale": 1, "sys_missing": 0}
    results, _ = _patched_scan(tmp_path, sources, prev, drop_pct=50.0)
    by_sys = {r["source_system"]: r for r in results}

    assert by_sys["sys_fresh"]["dropped"]
    assert not by_sys["sys_stale"]["dropped"]  # 1→1, no drop


def test_row_delta_computed(tmp_path, monkeypatch):
    sources, _ = _make_sources_fixture(tmp_path)
    import audit_trail.dashboard_generator as dg
    monkeypatch.setattr(dg, "JSON_PICK_SOURCES", sources)

    prev = {"sys_fresh": 1}
    results, new_state = _patched_scan(tmp_path, sources, prev)
    by_sys = {r["source_system"]: r for r in results}

    assert by_sys["sys_fresh"]["row_delta"] == 1  # 2 - 1
    assert new_state["sys_fresh"] == 2


# ---------------------------------------------------------------------------
# build_report structure
# ---------------------------------------------------------------------------

def test_build_report_structure(tmp_path, monkeypatch):
    sources, _ = _make_sources_fixture(tmp_path)
    import audit_trail.dashboard_generator as dg
    import tools.source_liveness_watchdog as mod
    monkeypatch.setattr(dg, "JSON_PICK_SOURCES", sources)
    monkeypatch.setattr(mod, "ROOT", tmp_path)

    report, _ = build_report(stale_threshold_hours=36.0, row_drop_threshold_pct=50.0, previous_state={})

    assert "generated_at" in report
    assert "total_sources" in report
    assert report["total_sources"] == 3
    assert "stale_sources" in report
    assert "dropped_sources" in report
    assert "missing_sources" in report
    assert isinstance(report["sources"], list)
    assert len(report["sources"]) == 3


def test_missing_source_in_missing_list(tmp_path, monkeypatch):
    sources, _ = _make_sources_fixture(tmp_path)
    import audit_trail.dashboard_generator as dg
    import tools.source_liveness_watchdog as mod
    monkeypatch.setattr(dg, "JSON_PICK_SOURCES", sources)
    monkeypatch.setattr(mod, "ROOT", tmp_path)

    report, _ = build_report(previous_state={})
    assert "sys_missing" in report["missing_sources"]
