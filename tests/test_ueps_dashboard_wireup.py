"""Pin tests for B28: UEPS JSON_PICK_SOURCES registration.

Verifies that:
1. `("ueps", "audit_dashboard/data/ueps_picks.json", None)` is registered
   in JSON_PICK_SOURCES so UEPS picks surface on /audit without racing
   against alpha-engine-live.yml's active_picks.json overwrites.
2. `_extract_picks()` handles the `long_picks` key used by ueps_picks.json.
3. A real sample pick from ueps_picks.json is schema-compatible with the
   _normalize_pick() pipeline (has symbol, direction, asset_class, source_system).

Reference: reports/REMAINING_ACTION_ITEMS_2026_04_30.md §6.7 (B28).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from audit_trail import dashboard_generator as dg

ROOT = Path(__file__).resolve().parent.parent
UEPS_FILE = ROOT / "audit_dashboard" / "data" / "ueps_picks.json"


# ---------------------------------------------------------------------------
# 1. JSON_PICK_SOURCES registration pin
# ---------------------------------------------------------------------------


def test_ueps_registered_in_json_pick_sources():
    """'ueps' source must appear in JSON_PICK_SOURCES pointing at ueps_picks.json."""
    sources = {sys_name: (active, closed) for sys_name, active, closed in dg.JSON_PICK_SOURCES}
    assert "ueps" in sources, (
        "ueps not found in JSON_PICK_SOURCES — B28 registration is missing"
    )
    active_path, closed_path = sources["ueps"]
    assert active_path == "audit_dashboard/data/ueps_picks.json", (
        f"Expected 'audit_dashboard/data/ueps_picks.json', got {active_path!r}"
    )
    assert closed_path is None, (
        "ueps closed_path should be None (outcomes settle via resolver)"
    )


def test_tradingagents_and_skyrocket_still_registered():
    """Regression: B28 must not accidentally remove tradingagents or skyrocket entries."""
    names = {sys_name for sys_name, _, _ in dg.JSON_PICK_SOURCES}
    assert "tradingagents" in names, "tradingagents unexpectedly dropped from JSON_PICK_SOURCES"
    assert "skyrocket_detector" in names, "skyrocket_detector unexpectedly dropped from JSON_PICK_SOURCES"


# ---------------------------------------------------------------------------
# 2. _extract_picks handles the long_picks key
# ---------------------------------------------------------------------------


def test_extract_picks_handles_long_picks_key():
    """`_extract_picks` must return picks from a dict with `long_picks` key."""
    sample_pick = {"symbol": "AAPL", "direction": "LONG", "pick_type": "long_term_value"}
    data = {"generated_at": "2026-05-01T00:00:00Z", "long_picks": [sample_pick]}
    result = dg._extract_picks(data)
    assert result == [sample_pick], (
        "_extract_picks returned [] for long_picks key — key missing from key list"
    )


def test_extract_picks_long_picks_empty_list_returns_empty():
    """Empty long_picks list falls through to next key (returns [])."""
    data = {"long_picks": [], "picks": [{"symbol": "MSFT"}]}
    # Empty long_picks is falsy — should fall through to "picks"
    result = dg._extract_picks(data)
    assert result == [{"symbol": "MSFT"}]


def test_extract_picks_propagates_generated_at_into_long_picks():
    """Parent-level generated_at must be propagated into picks lacking a timestamp."""
    pick = {"symbol": "GOOGL", "direction": "LONG"}
    data = {"generated_at": "2026-05-01T09:00:00Z", "long_picks": [pick]}
    result = dg._extract_picks(data)
    assert len(result) == 1
    assert result[0].get("generated_at") == "2026-05-01T09:00:00Z", (
        "generated_at not propagated into long_picks entries"
    )


# ---------------------------------------------------------------------------
# 3. Real ueps_picks.json schema compatibility
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not UEPS_FILE.exists(), reason="ueps_picks.json not present on disk")
def test_real_ueps_picks_file_schema_compatible():
    """Every pick in the real ueps_picks.json must have symbol, direction, asset_class,
    source_system — the fields _normalize_pick() requires to classify the pick correctly."""
    data = json.loads(UEPS_FILE.read_text(encoding="utf-8"))
    picks = data.get("long_picks", [])
    assert picks, "ueps_picks.json has an empty long_picks list"

    required = {"symbol", "direction", "asset_class", "source_system"}
    for pick in picks:
        missing = required - set(pick.keys())
        assert not missing, (
            f"Pick for {pick.get('symbol', '?')} is missing fields: {missing}"
        )
        assert pick["asset_class"] == "EQUITY", (
            f"Expected EQUITY for UEPS pick {pick['symbol']}, got {pick['asset_class']!r}"
        )
        assert pick["direction"] in ("LONG", "SHORT"), (
            f"Unexpected direction {pick['direction']!r} for {pick['symbol']}"
        )


@pytest.mark.skipif(not UEPS_FILE.exists(), reason="ueps_picks.json not present on disk")
def test_real_ueps_picks_extract_returns_all_longs():
    """_extract_picks on the real file must return all long_picks entries."""
    data = json.loads(UEPS_FILE.read_text(encoding="utf-8"))
    expected_count = len(data.get("long_picks", []))
    result = dg._extract_picks(data)
    assert len(result) == expected_count, (
        f"_extract_picks returned {len(result)} picks, expected {expected_count}"
    )


# ---------------------------------------------------------------------------
# 4. Workflow YAML no longer stages active_picks.json
# ---------------------------------------------------------------------------


def test_ueps_runner_workflow_does_not_stage_active_picks():
    """ueps-pick-runner.yml must not git-add active_picks.json (B28 race fix)."""
    workflow = ROOT / ".github" / "workflows" / "ueps-pick-runner.yml"
    assert workflow.exists(), "ueps-pick-runner.yml not found"
    content = workflow.read_text(encoding="utf-8")
    # The git add line should NOT contain active_picks.json anymore
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("git add") or (
            "active_picks.json" in stripped and "git add" in content[max(0, content.index(stripped)-200):content.index(stripped)]
        ):
            assert "active_picks.json" not in stripped, (
                f"Found active_picks.json in git add line: {stripped!r}. "
                "B28 requires removing it to fix the cron race condition."
            )
