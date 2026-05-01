"""B28: UEPS dashboard wireup — pins the JSON_PICK_SOURCES registration.

Root cause of the UEPS V1 failure (2026-05-01): PR #547's
sync_to_active_picks() was insert-only but competing alpha-engine-live
crons overwrote active_picks.json wholesale every ~4h, wiping UEPS rows.

Fix: register "audit_dashboard/data/ueps_picks.json" directly in
JSON_PICK_SOURCES and teach _extract_picks() to handle the `long_picks`
key so UEPS picks reach /audit without routing through active_picks.json.

Reference: reports/REMAINING_ACTION_ITEMS_2026_04_30.md §6.7 (B28).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UEPS_JSON = ROOT / "audit_dashboard" / "data" / "ueps_picks.json"


# ── JSON_PICK_SOURCES registration ──────────────────────────────────────────

def test_ueps_registered_in_json_pick_sources() -> None:
    """dashboard_generator.JSON_PICK_SOURCES must contain the 'ueps' entry."""
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES
    sources = {entry[0] for entry in JSON_PICK_SOURCES}
    assert "ueps" in sources, (
        "JSON_PICK_SOURCES is missing the 'ueps' entry. "
        "Add: JSON_PICK_SOURCES.append(('ueps', 'audit_dashboard/data/ueps_picks.json', None))"
    )


def test_ueps_pick_sources_path_correct() -> None:
    """The path registered for 'ueps' must point to ueps_picks.json."""
    from audit_trail.dashboard_generator import JSON_PICK_SOURCES
    ueps_entries = [e for e in JSON_PICK_SOURCES if e[0] == "ueps"]
    assert ueps_entries, "No 'ueps' entry in JSON_PICK_SOURCES"
    path_registered = ueps_entries[0][1]
    assert "ueps_picks.json" in path_registered, (
        f"Expected 'ueps_picks.json' in the registered path, got: {path_registered}"
    )


# ── _extract_picks handles long_picks key ───────────────────────────────────

def test_extract_picks_recognises_long_picks_key() -> None:
    """_extract_picks must return picks when data has a 'long_picks' key."""
    from audit_trail.dashboard_generator import _extract_picks
    sample_pick = {
        "symbol": "ADBE",
        "direction": "LONG",
        "source_system": "value_screener",
        "pick_type": "long_term_value",
        "status": "ACTIVE",
    }
    data = {
        "generated_at": "2026-05-01T00:00:00Z",
        "long_picks": [sample_pick],
        "swing_picks": [],
        "short_picks": [],
    }
    result = _extract_picks(data)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["symbol"] == "ADBE"


def test_extract_picks_long_picks_propagates_timestamp() -> None:
    """Parent generated_at must propagate to child picks missing a timestamp."""
    from audit_trail.dashboard_generator import _extract_picks
    sample_pick = {"symbol": "MSFT", "direction": "LONG"}
    data = {
        "generated_at": "2026-05-01T05:00:00Z",
        "long_picks": [sample_pick],
    }
    result = _extract_picks(data)
    assert result[0].get("generated_at") == "2026-05-01T05:00:00Z"


# ── Live file smoke test ─────────────────────────────────────────────────────

@pytest.mark.skipif(not UEPS_JSON.exists(), reason="ueps_picks.json not on disk")
def test_live_ueps_json_has_long_picks() -> None:
    """The live ueps_picks.json must have a non-empty long_picks list."""
    data = json.loads(UEPS_JSON.read_text(encoding="utf-8"))
    long_picks = data.get("long_picks", [])
    assert isinstance(long_picks, list)
    assert len(long_picks) >= 1, (
        f"Expected ≥1 long_picks in {UEPS_JSON}; got {len(long_picks)}"
    )


@pytest.mark.skipif(not UEPS_JSON.exists(), reason="ueps_picks.json not on disk")
def test_live_ueps_extract_picks_returns_all_long() -> None:
    """_extract_picks on the live ueps_picks.json must return ≥1 pick."""
    from audit_trail.dashboard_generator import _extract_picks
    data = json.loads(UEPS_JSON.read_text(encoding="utf-8"))
    result = _extract_picks(data)
    assert len(result) >= 1, (
        "_extract_picks returned [] on the live ueps_picks.json — "
        "check that 'long_picks' is in the key list."
    )
