"""B28 — UEPS JSON_PICK_SOURCES registration tests.

Verifies that:
1. JSON_PICK_SOURCES contains an entry for "ueps" pointing at
   audit_dashboard/data/ueps_picks.json.
2. _extract_picks() returns picks from ueps_picks.json's "long_picks" key.
3. A fixture with the real schema (long_picks / swing_picks / short_picks)
   round-trips through _extract_picks without data loss.

Root cause documented in reports/REMAINING_ACTION_ITEMS_2026_04_30.md §6.7:
competing crons overwrote alpha_engine/data/active_picks.json, wiping UEPS
rows inserted by sync_to_active_picks(). Fix: own-file registration (B28).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from audit_trail.dashboard_generator import JSON_PICK_SOURCES, _extract_picks

ROOT = Path(__file__).resolve().parents[1]
UEPS_PICKS_PATH = ROOT / "audit_dashboard" / "data" / "ueps_picks.json"


# ── Registration check ────────────────────────────────────────────────────────

def test_ueps_registered_in_json_pick_sources():
    """JSON_PICK_SOURCES must contain a ('ueps', ...) entry."""
    names = [s[0] for s in JSON_PICK_SOURCES]
    assert "ueps" in names, (
        "B28 regression: 'ueps' missing from JSON_PICK_SOURCES. "
        "Re-register audit_dashboard/data/ueps_picks.json."
    )


def test_ueps_source_points_to_correct_path():
    """The 'ueps' entry must point at audit_dashboard/data/ueps_picks.json."""
    entry = next((s for s in JSON_PICK_SOURCES if s[0] == "ueps"), None)
    assert entry is not None
    _, active_path, _ = entry
    assert active_path == "audit_dashboard/data/ueps_picks.json", (
        f"Expected 'audit_dashboard/data/ueps_picks.json', got '{active_path}'"
    )


def test_ueps_source_has_no_closed_path():
    """UEPS closed picks settle via universal_pick_resolver; closed path should be None."""
    entry = next((s for s in JSON_PICK_SOURCES if s[0] == "ueps"), None)
    assert entry is not None
    _, _, closed_path = entry
    assert closed_path is None


# ── _extract_picks key coverage ───────────────────────────────────────────────

def test_extract_picks_long_picks_key():
    """_extract_picks returns items from the 'long_picks' key."""
    data = {"long_picks": [{"symbol": "AAPL", "direction": "LONG"}], "swing_picks": [], "short_picks": []}
    result = _extract_picks(data)
    assert len(result) == 1
    assert result[0]["symbol"] == "AAPL"


def test_extract_picks_swing_picks_key():
    """_extract_picks returns items from 'swing_picks' when long_picks is empty."""
    data = {"long_picks": [], "swing_picks": [{"symbol": "MSFT", "direction": "LONG"}], "short_picks": []}
    result = _extract_picks(data)
    assert len(result) == 1
    assert result[0]["symbol"] == "MSFT"


def test_extract_picks_short_picks_key():
    """_extract_picks returns items from 'short_picks' when long/swing are empty."""
    data = {"long_picks": [], "swing_picks": [], "short_picks": [{"symbol": "TSLA", "direction": "SHORT"}]}
    result = _extract_picks(data)
    assert len(result) == 1
    assert result[0]["symbol"] == "TSLA"


def test_extract_picks_prefers_long_picks_over_swing():
    """When both long_picks and swing_picks are non-empty, long_picks takes precedence."""
    data = {
        "long_picks": [{"symbol": "AAPL"}, {"symbol": "GOOG"}],
        "swing_picks": [{"symbol": "MSFT"}],
        "short_picks": [],
    }
    result = _extract_picks(data)
    assert len(result) == 2
    symbols = {p["symbol"] for p in result}
    assert "AAPL" in symbols and "GOOG" in symbols


# ── Live file round-trip ──────────────────────────────────────────────────────

@pytest.mark.skipif(
    not UEPS_PICKS_PATH.exists(),
    reason="audit_dashboard/data/ueps_picks.json not present on this runner",
)
def test_extract_picks_live_ueps_file():
    """_extract_picks returns ≥1 pick from the live ueps_picks.json."""
    data = json.loads(UEPS_PICKS_PATH.read_text(encoding="utf-8"))
    result = _extract_picks(data)
    assert len(result) >= 1, (
        "ueps_picks.json exists but _extract_picks returned 0 picks. "
        "Check that 'long_picks', 'swing_picks', or 'short_picks' key is populated."
    )


@pytest.mark.skipif(
    not UEPS_PICKS_PATH.exists(),
    reason="audit_dashboard/data/ueps_picks.json not present on this runner",
)
def test_live_ueps_file_schema():
    """Live ueps_picks.json has the expected top-level keys."""
    data = json.loads(UEPS_PICKS_PATH.read_text(encoding="utf-8"))
    for required_key in ("long_picks", "generated_at", "summary"):
        assert required_key in data, f"ueps_picks.json missing key: {required_key}"
