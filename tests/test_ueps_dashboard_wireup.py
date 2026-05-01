"""B28 (2026-05-01) — verify UEPS is registered in JSON_PICK_SOURCES and
_extract_picks() handles the long_picks key.

Regression guard: a future refactor must NOT silently drop ueps from the
dashboard source registry or from _extract_picks's key list.
"""
import json
import os
import sys

import pytest

# ---------------------------------------------------------------------------
# Ensure repo root is on sys.path so we can import dashboard_generator
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, REPO_ROOT)


def _get_pick_sources():
    # Import lazily — dashboard_generator has top-level side effects when
    # run from certain CWDs, so we just grep the constant rather than fully
    # executing the module's top-level code.
    from audit_trail import dashboard_generator as dg  # noqa: PLC0415
    return dg.JSON_PICK_SOURCES


def _extract_picks(data):
    from audit_trail import dashboard_generator as dg  # noqa: PLC0415
    return dg._extract_picks(data)


# ---------------------------------------------------------------------------
# 1. Registration test
# ---------------------------------------------------------------------------

def test_ueps_in_json_pick_sources():
    sources = _get_pick_sources()
    sys_names = [s[0] for s in sources]
    assert "ueps" in sys_names, (
        "UEPS source not found in JSON_PICK_SOURCES. "
        "B28 registration in audit_trail/dashboard_generator.py may have been reverted."
    )


def test_ueps_pick_sources_path():
    sources = _get_pick_sources()
    ueps_entries = [(s[0], s[1]) for s in sources if s[0] == "ueps"]
    assert ueps_entries, "No ueps entry in JSON_PICK_SOURCES"
    _, path = ueps_entries[0]
    assert path == "audit_dashboard/data/ueps_picks.json", (
        f"UEPS path changed — expected 'audit_dashboard/data/ueps_picks.json', got '{path}'"
    )


# ---------------------------------------------------------------------------
# 2. _extract_picks handles long_picks key
# ---------------------------------------------------------------------------

UEPS_FIXTURE = {
    "generated_at": "2026-05-01T00:00:00Z",
    "universe_size": 500,
    "filtered_universe_size": 30,
    "long_picks": [
        {
            "symbol": "AAPL",
            "direction": "LONG",
            "source_system": "ueps",
            "pick_type": "long_term_value",
        },
        {
            "symbol": "MSFT",
            "direction": "LONG",
            "source_system": "ueps",
            "pick_type": "long_term_value",
        },
    ],
    "swing_picks": [],
    "short_picks": [],
    "summary": {"n_long": 2, "n_swing": 0, "n_short": 0},
}


def test_extract_picks_long_picks_key():
    picks = _extract_picks(UEPS_FIXTURE)
    assert len(picks) == 2, (
        f"_extract_picks should return 2 long_picks from UEPS fixture, got {len(picks)}. "
        "Ensure 'long_picks' is in _extract_picks key list."
    )
    symbols = {p["symbol"] for p in picks}
    assert symbols == {"AAPL", "MSFT"}


def test_extract_picks_propagates_generated_at():
    picks = _extract_picks(UEPS_FIXTURE)
    # Picks have no timestamp field of their own → parent generated_at should propagate
    for p in picks:
        has_ts = any(
            p.get(k)
            for k in ("timestamp", "generated_at", "entry_date", "entryDate",
                       "detected_at", "created_at")
        )
        assert has_ts, (
            f"Pick for {p['symbol']} has no timestamp after _extract_picks propagation"
        )


# ---------------------------------------------------------------------------
# 3. Sanity check against the live ueps_picks.json if it exists
# ---------------------------------------------------------------------------

UEPS_LIVE_PATH = os.path.join(REPO_ROOT, "audit_dashboard", "data", "ueps_picks.json")


@pytest.mark.skipif(
    not os.path.exists(UEPS_LIVE_PATH),
    reason="Live ueps_picks.json not present in repo",
)
def test_live_ueps_picks_extract():
    with open(UEPS_LIVE_PATH) as fh:
        data = json.load(fh)
    picks = _extract_picks(data)
    assert len(picks) >= 1, (
        "Live ueps_picks.json produced 0 picks from _extract_picks — "
        "check that the 'long_picks' key is present in the file."
    )
