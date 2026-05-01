"""B28: UEPS direct JSON_PICK_SOURCES registration + _extract_picks multi-list.

Verifies that:
1. JSON_PICK_SOURCES contains an entry pointing to ueps_picks.json.
2. _extract_picks() returns all picks from long_picks + swing_picks + short_picks
   when all three keys are present (UEPS multi-list format).
3. _extract_picks() propagates parent-level generated_at into child picks that
   lack a timestamp field.
4. _extract_picks() returns only the non-empty sublists without duplicating picks.
5. The ueps source entry uses the correct file path relative to repo root.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from audit_trail import dashboard_generator as dg

ROOT = Path(__file__).resolve().parent.parent


# ── Fixture helpers ────────────────────────────────────────────────────────

def _ueps_payload(n_long=2, n_swing=1, n_short=0, generated_at="2026-05-01T00:00:00Z"):
    """Build a minimal ueps_picks.json-style dict."""
    def _pick(sym, direction, pick_type):
        return {
            "symbol": sym,
            "direction": direction,
            "asset_class": "EQUITY",
            "source_system": "ueps",
            "strategy": "ueps_long_term_value",
            "pick_type": pick_type,
        }

    return {
        "generated_at": generated_at,
        "long_picks": [_pick(f"SYM{i}", "LONG", "long_term_value") for i in range(n_long)],
        "swing_picks": [_pick(f"SW{i}", "LONG", "swing") for i in range(n_swing)],
        "short_picks": [_pick(f"SH{i}", "SHORT", "short") for i in range(n_short)],
        "summary": {"n_long": n_long, "n_swing": n_swing, "n_short": n_short},
    }


# ── Test 1: JSON_PICK_SOURCES registration ─────────────────────────────────

def test_ueps_in_json_pick_sources():
    """ueps source must be registered in JSON_PICK_SOURCES."""
    sources = {sys_name: path for sys_name, path, _ in dg.JSON_PICK_SOURCES}
    assert "ueps" in sources, "ueps not found in JSON_PICK_SOURCES"


def test_ueps_pick_sources_path():
    """UEPS path must point to audit_dashboard/data/ueps_picks.json."""
    sources = {sys_name: path for sys_name, path, _ in dg.JSON_PICK_SOURCES}
    assert sources["ueps"] == "audit_dashboard/data/ueps_picks.json"


def test_ueps_picks_file_exists():
    """The registered ueps_picks.json file must exist on disk."""
    sources = {sys_name: path for sys_name, path, _ in dg.JSON_PICK_SOURCES}
    path = ROOT / sources["ueps"]
    assert path.exists(), f"ueps_picks.json not found at {path}"


# ── Test 2: _extract_picks multi-list concatenation ────────────────────────

def test_extract_picks_ueps_concatenates_all_lists():
    """_extract_picks must return long_picks + swing_picks from a UEPS payload."""
    payload = _ueps_payload(n_long=2, n_swing=1, n_short=0)
    result = dg._extract_picks(payload)
    assert len(result) == 3, f"expected 3 picks (2 long + 1 swing), got {len(result)}"


def test_extract_picks_ueps_includes_short_picks():
    """_extract_picks includes short_picks when present."""
    payload = _ueps_payload(n_long=1, n_swing=0, n_short=2)
    result = dg._extract_picks(payload)
    assert len(result) == 3, f"expected 3 picks (1 long + 2 short), got {len(result)}"


def test_extract_picks_ueps_empty_sublists():
    """_extract_picks on an all-empty UEPS payload returns []."""
    payload = _ueps_payload(n_long=0, n_swing=0, n_short=0)
    result = dg._extract_picks(payload)
    assert result == []


def test_extract_picks_ueps_only_long():
    """_extract_picks works when only long_picks is non-empty (current prod state)."""
    payload = _ueps_payload(n_long=30, n_swing=0, n_short=0)
    result = dg._extract_picks(payload)
    assert len(result) == 30


# ── Test 3: parent-level timestamp propagation ─────────────────────────────

def test_extract_picks_ueps_propagates_generated_at():
    """Parent generated_at must be stamped onto child picks that lack any timestamp."""
    ts = "2026-05-01T12:00:00Z"
    payload = _ueps_payload(n_long=1, n_swing=0, n_short=0, generated_at=ts)
    result = dg._extract_picks(payload)
    assert result[0].get("generated_at") == ts, "generated_at not propagated"


def test_extract_picks_ueps_does_not_overwrite_existing_timestamp():
    """An existing timestamp on a child pick must not be overwritten."""
    payload = _ueps_payload(n_long=1, generated_at="2026-05-01T00:00:00Z")
    payload["long_picks"][0]["timestamp"] = "2026-04-30T00:00:00Z"
    result = dg._extract_picks(payload)
    assert result[0].get("timestamp") == "2026-04-30T00:00:00Z"
    # generated_at from parent should NOT overwrite because timestamp exists
    assert result[0].get("generated_at") is None or result[0].get("generated_at") == "2026-04-30T00:00:00Z"


# ── Test 4: live ueps_picks.json schema ────────────────────────────────────

def test_live_ueps_picks_loadable_by_extract_picks():
    """_extract_picks on the live ueps_picks.json must return at least 1 pick."""
    path = ROOT / "audit_dashboard" / "data" / "ueps_picks.json"
    if not path.exists():
        pytest.skip("ueps_picks.json not present in this environment")
    data = json.loads(path.read_text())
    result = dg._extract_picks(data)
    assert len(result) >= 1, "Live ueps_picks.json returned 0 picks from _extract_picks"


def test_live_ueps_picks_have_required_fields():
    """Every pick extracted from the live file must carry symbol, direction, source_system."""
    path = ROOT / "audit_dashboard" / "data" / "ueps_picks.json"
    if not path.exists():
        pytest.skip("ueps_picks.json not present in this environment")
    data = json.loads(path.read_text())
    picks = dg._extract_picks(data)
    for p in picks:
        assert p.get("symbol"), f"pick missing symbol: {p}"
        assert p.get("direction"), f"pick missing direction: {p}"
        assert p.get("source_system"), f"pick missing source_system: {p}"
