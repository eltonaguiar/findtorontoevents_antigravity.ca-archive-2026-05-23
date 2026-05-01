"""Tests for B28: UEPS registration in JSON_PICK_SOURCES.

Root cause (documented in reports/REMAINING_ACTION_ITEMS_2026_04_30.md §6.7):
PR #547's sync_to_active_picks() is insert-only at the row level, but other
crons wholesale-overwrite active_picks.json every ~4h, wiping UEPS rows. The
fix is to register audit_dashboard/data/ueps_picks.json directly in
JSON_PICK_SOURCES so the dashboard reads from that file without going through
the shared ledger.

Invariants pinned here:
1. JSON_PICK_SOURCES contains a "ueps" entry pointing at ueps_picks.json.
2. _extract_picks() recognises the "long_picks" key used by ueps_picks.json.
3. Both files must be present in the repo (they are already committed).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# 1. JSON_PICK_SOURCES contains ueps entry
# ---------------------------------------------------------------------------


def test_json_pick_sources_contains_ueps_entry() -> None:
    """JSON_PICK_SOURCES must include a 'ueps' entry for ueps_picks.json.

    Without this, the dashboard never reads UEPS picks from their own file,
    forcing reliance on the racing sync_to_active_picks() path that gets
    overwritten every ~4h.
    """
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES

    ueps_entries = [src for src in JSON_PICK_SOURCES if src[0] == "ueps"]
    assert ueps_entries, (
        "JSON_PICK_SOURCES must contain at least one entry with system_name='ueps'. "
        "B28 fix: append ('ueps', 'audit_dashboard/data/ueps_picks.json', None)."
    )


def test_ueps_pick_source_points_to_correct_file() -> None:
    """The ueps entry in JSON_PICK_SOURCES must point at ueps_picks.json."""
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES

    ueps_entries = [src for src in JSON_PICK_SOURCES if src[0] == "ueps"]
    assert ueps_entries, "No 'ueps' entry found in JSON_PICK_SOURCES"
    _sys, active_path, _closed = ueps_entries[0]
    assert "ueps_picks.json" in active_path, (
        f"ueps entry active_path should reference ueps_picks.json, got: {active_path!r}"
    )
    assert "audit_dashboard" in active_path, (
        f"ueps entry should point at audit_dashboard/data/ueps_picks.json, got: {active_path!r}"
    )


def test_ueps_pick_source_file_exists_in_repo() -> None:
    """audit_dashboard/data/ueps_picks.json must exist in the repo."""
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES

    ueps_entries = [src for src in JSON_PICK_SOURCES if src[0] == "ueps"]
    assert ueps_entries
    active_path = ueps_entries[0][1]
    full_path = REPO_ROOT / active_path
    assert full_path.exists(), (
        f"ueps_picks.json not found at {full_path}. "
        "The file must exist for the JSON_PICK_SOURCES registration to work."
    )


# ---------------------------------------------------------------------------
# 2. _extract_picks() recognises "long_picks" key
# ---------------------------------------------------------------------------


def test_extract_picks_recognises_long_picks_key() -> None:
    """_extract_picks must return items from a dict with a 'long_picks' key.

    ueps_picks.json uses 'long_picks' as the top-level key. Without this
    in _extract_picks(), the UEPS registration in JSON_PICK_SOURCES would
    load the file but return 0 picks silently.
    """
    from audit_trail.dashboard_generator import _extract_picks

    sample_pick = {
        "symbol": "ADBE",
        "direction": "LONG",
        "asset_class": "EQUITY",
        "source_system": "value_screener",
        "pick_type": "long_term_value",
    }
    data = {
        "generated_at": "2026-05-01T00:00:00Z",
        "long_picks": [sample_pick],
        "short_picks": [],
        "swing_picks": [],
    }
    result = _extract_picks(data)
    assert result, "_extract_picks returned [] for a dict with 'long_picks' key"
    assert result[0]["symbol"] == "ADBE", (
        f"Expected 'ADBE' but got {result[0].get('symbol')!r}"
    )


def test_extract_picks_long_picks_propagates_generated_at() -> None:
    """Parent-level generated_at must propagate to picks that lack a timestamp."""
    from audit_trail.dashboard_generator import _extract_picks

    pick_without_ts = {"symbol": "META", "direction": "LONG"}
    data = {
        "generated_at": "2026-05-01T10:00:00Z",
        "long_picks": [pick_without_ts],
    }
    result = _extract_picks(data)
    assert result, "_extract_picks returned [] unexpectedly"
    assert result[0].get("generated_at") == "2026-05-01T10:00:00Z", (
        "generated_at should propagate from the parent dict to picks without a timestamp"
    )


def test_extract_picks_empty_long_picks_returns_empty() -> None:
    """An empty 'long_picks' list should not cause _extract_picks to fall through."""
    from audit_trail.dashboard_generator import _extract_picks

    data = {"generated_at": "2026-05-01T00:00:00Z", "long_picks": []}
    result = _extract_picks(data)
    assert result == [], f"Expected [] for empty long_picks, got {result!r}"


# ---------------------------------------------------------------------------
# 3. ueps_picks.json schema compatibility
# ---------------------------------------------------------------------------


def test_ueps_picks_json_has_long_picks_key() -> None:
    """The live ueps_picks.json file must use 'long_picks' as its top-level key."""
    ueps_file = REPO_ROOT / "audit_dashboard" / "data" / "ueps_picks.json"
    if not ueps_file.exists():
        pytest.skip("ueps_picks.json not present in this environment")
    data = json.loads(ueps_file.read_text(encoding="utf-8"))
    assert "long_picks" in data, (
        "ueps_picks.json must have a 'long_picks' key for _extract_picks to work. "
        f"Found top-level keys: {list(data.keys())}"
    )
    assert isinstance(data["long_picks"], list), (
        f"long_picks must be a list, got {type(data['long_picks']).__name__}"
    )


def test_ueps_picks_json_contains_picks() -> None:
    """The live ueps_picks.json must have at least 1 pick (sanity guard)."""
    ueps_file = REPO_ROOT / "audit_dashboard" / "data" / "ueps_picks.json"
    if not ueps_file.exists():
        pytest.skip("ueps_picks.json not present in this environment")
    data = json.loads(ueps_file.read_text(encoding="utf-8"))
    picks = data.get("long_picks", [])
    assert picks, (
        "ueps_picks.json has an empty long_picks list — UEPS emitter may be broken."
    )


def test_ueps_picks_have_required_fields() -> None:
    """Each pick in long_picks must have the fields the dashboard pipeline expects."""
    ueps_file = REPO_ROOT / "audit_dashboard" / "data" / "ueps_picks.json"
    if not ueps_file.exists():
        pytest.skip("ueps_picks.json not present in this environment")
    data = json.loads(ueps_file.read_text(encoding="utf-8"))
    picks = data.get("long_picks", [])
    if not picks:
        pytest.skip("No picks in long_picks — nothing to validate")
    required = {"symbol", "direction", "asset_class", "source_system"}
    for i, pick in enumerate(picks[:5]):
        missing = required - set(pick.keys())
        assert not missing, (
            f"long_picks[{i}] missing required fields: {missing}. "
            f"Pick keys present: {set(pick.keys())}"
        )
